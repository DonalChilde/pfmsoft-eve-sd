"""Immutable release snapshots backed by raw JSONL and schema files."""

import hashlib
import os
import re
import shutil
import tempfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import cast, overload

import msgspec

from pfmsoft.eve_sd.client import SdeClient
from pfmsoft.eve_sd.codecs import METADATA_DECODER, RECORD_DECODER
from pfmsoft.eve_sd.errors import (
    FileStoreError,
    FileStoreFormatError,
    FileStoreIntegrityError,
    FileStoreNotFoundError,
    FileStoreTenantMismatchError,
    ManifestError,
    ReleaseImportError,
    SchemaError,
)
from pfmsoft.eve_sd.freshness import compare_manifests
from pfmsoft.eve_sd.localization import (
    LocalizationError,
    LocalizedLanguage,
    normalize_localized_language,
    prepare_localization,
)
from pfmsoft.eve_sd.metadata import parse_record_schema, parse_release_manifest
from pfmsoft.eve_sd.model_generation.models import (
    ModelExerciseOptions,
    ModelFormat,
    ModelGenerationResult,
)
from pfmsoft.eve_sd.models import (
    DownloadProgress,
    FreshnessReport,
    ImportSummary,
    KeyType,
    ReleaseManifest,
    ReleaseSummary,
    RollbackResult,
)
from pfmsoft.eve_sd.storage import local_release, publish_directory

FILE_STORE_VERSION = 1
"""On-disk directory format version."""

_HASH_PATTERN = re.compile(r"[0-9a-f]{64}")
_CHUNK_SIZE = 1024 * 1024


@dataclass(frozen=True, slots=True)
class FileDatasetSummary:
    """Dataset metadata available from a file-store release."""

    release_id: str
    name: str
    version: str
    schema_hash: str
    key_field: str
    key_type: KeyType
    has_published: bool


@dataclass(frozen=True, slots=True)
class _Asset:
    path: str
    sha256: str
    size: int


@dataclass(frozen=True, slots=True)
class _StoredDataset:
    version: str
    data: _Asset
    schema: _Asset


@dataclass(frozen=True, slots=True)
class _Release:
    manifest: ReleaseManifest
    manifest_sha256: str
    datasets: dict[str, _StoredDataset]


class SdeFileStore:
    """Tenant-bound store of immutable release manifests and JSONL assets."""

    def __init__(self, path: Path, tenant: str) -> None:
        """Bind an instance to an existing store directory."""
        self.path = path
        self.tenant = tenant

    @classmethod
    def init(cls, path: Path, *, tenant: str) -> SdeFileStore:
        """Create an empty file store, refusing to replace an existing path."""
        if not tenant:
            raise ValueError("tenant must be a non-empty string.")
        root = path.expanduser()
        if root.exists() or root.is_symlink():
            raise FileExistsError(f"File store already exists: {root}")
        created = False
        try:
            root.mkdir(parents=True)
            created = True
            (root / "releases").mkdir()
            (root / ".staging").mkdir()
            store = cls(root.resolve(), tenant)
            store._write_json(
                store.path / "store.json",
                {"format_version": FILE_STORE_VERSION, "tenant": tenant},
            )
            return store
        except OSError as error:
            if created:
                shutil.rmtree(root, ignore_errors=True)
            raise FileStoreFormatError(
                f"Could not create file store at {root}: {error}"
            ) from error

    @classmethod
    def create(
        cls,
        path: Path,
        *,
        tenant: str,
        source: Path | SdeClient,
        progress: Callable[[DownloadProgress], None] | None = None,
    ) -> SdeFileStore:
        """Create and seed a store without exposing a partial destination.

        Args:
            path: Destination store directory.
            tenant: Tenant associated with the store.
            source: Complete release directory or caller-owned tenant client.
            progress: Optional callback for online asset downloads.

        Returns:
            The published file store.
        """
        destination = path.expanduser().absolute()
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(f"File store already exists: {destination}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(
            prefix=f".{destination.name}.", dir=destination.parent
        ) as directory:
            staging = Path(directory) / destination.name
            store = cls.init(staging, tenant=tenant)
            store.sync(source, progress=progress)
            staged_stat = staging.stat()
            publish_directory(staging, destination)
            try:
                return cls.open(destination, tenant=tenant)
            except FileStoreError, OSError:
                if os.path.samestat(staged_stat, destination.stat()):
                    shutil.rmtree(destination)
                raise

    @classmethod
    def open(cls, path: Path, *, tenant: str | None = None) -> SdeFileStore:
        """Open an existing store and validate its header and active release."""
        root = path.expanduser().resolve()
        if not root.is_dir():
            raise FileStoreNotFoundError(f"File store does not exist: {root}")
        values = cls._read_json(root / "store.json", "store metadata")
        version = values.get("format_version")
        stored_tenant = values.get("tenant")
        if type(version) is not int or version != FILE_STORE_VERSION:
            raise FileStoreFormatError(
                f"Unsupported file-store format version {version!r}; "
                f"expected {FILE_STORE_VERSION}."
            )
        if not isinstance(stored_tenant, str) or not stored_tenant:
            raise FileStoreFormatError("File store has an invalid tenant.")
        if tenant is not None and tenant != stored_tenant:
            raise FileStoreTenantMismatchError(
                f"File store tenant is {stored_tenant!r}, not {tenant!r}."
            )
        store = cls(root, stored_tenant)
        current = store.current_release_id
        if current is not None:
            store._load_release(current)
        return store

    @property
    def current_release_id(self) -> str | None:
        """Return the active release ID, or ``None`` for an empty store."""
        pointer = self.path / "current.json"
        if not pointer.exists():
            return None
        values = self._read_json(pointer, "current-release pointer")
        release_id = values.get("release_id")
        if not isinstance(release_id, str) or not release_id:
            raise FileStoreFormatError("Current-release pointer has an invalid ID.")
        self._validate_component(release_id, "release ID")
        return release_id

    def sync(
        self,
        source: Path | SdeClient,
        *,
        progress: Callable[[DownloadProgress], None] | None = None,
    ) -> ImportSummary:
        """Sync from a complete local release or a client's remote latest.

        Local sources must contain all assets; their tenant cannot be verified.
        Unchanged data is reused without checking the incoming record bytes.

        Args:
            source: Complete release directory or caller-owned tenant client.
            progress: Optional callback for online asset downloads.

        Returns:
            Dataset version changes from the previous current release.
        """
        match source:
            case Path():
                manifest_bytes, manifest = local_release(source, complete=True)
            case SdeClient():
                if source.tenant != self.tenant:
                    raise FileStoreTenantMismatchError(
                        f"File store tenant is {self.tenant!r}, not client tenant "
                        f"{source.tenant!r}."
                    )
                manifest_bytes, manifest = source._fetch_release_manifest(  # pyright: ignore[reportPrivateUsage]
                    "latest"
                )
            case _:
                raise TypeError("source must be a Path or SdeClient.")
        self._validate_component(manifest.release_id, "release ID")
        previous_id = self.current_release_id
        previous = self._load_release(previous_id) if previous_id is not None else None
        if previous is not None and (
            manifest.release_date,
            manifest.release_id,
        ) < (
            previous.manifest.release_date,
            previous.manifest.release_id,
        ):
            raise ReleaseImportError(
                f"Release {manifest.release_id!r} is older than current "
                f"release {previous_id!r}."
            )
        destination = self.path / "releases" / manifest.release_id
        retained = None
        if destination.exists() or destination.is_symlink():
            retained = self._load_release(manifest.release_id)
            if hashlib.sha256(manifest_bytes).hexdigest() != retained.manifest_sha256:
                raise FileStoreIntegrityError(
                    f"Release {manifest.release_id!r} conflicts with the stored manifest."
                )

        data_names = {
            name
            for name, dataset in manifest.tables.items()
            if retained is None
            and (
                previous is None
                or name not in previous.datasets
                or previous.datasets[name].version != dataset.version
            )
        }
        with tempfile.TemporaryDirectory(
            prefix="sync-", dir=self.path / ".staging"
        ) as directory:
            if isinstance(source, Path):
                downloaded = source.expanduser().resolve()
            else:
                downloaded = source._download_sync_release(  # pyright: ignore[reportPrivateUsage]
                    Path(directory),
                    manifest_bytes,
                    manifest,
                    data_names=data_names,
                    progress=progress,
                )
            if retained is not None:
                for name, dataset in retained.datasets.items():
                    schema_path = downloaded / "schemas" / f"{name}.schema.json"
                    try:
                        schema_bytes = schema_path.read_bytes()
                        parse_record_schema(schema_bytes)
                    except (OSError, SchemaError) as error:
                        raise ReleaseImportError(
                            f"Invalid or missing schema for dataset {name!r}: {error}"
                        ) from error
                    if (
                        hashlib.sha256(schema_bytes).hexdigest()
                        != dataset.schema.sha256
                        or self._hash_file(self._asset_path(dataset.schema))[0]
                        != dataset.schema.sha256
                    ):
                        raise FileStoreIntegrityError(
                            f"Release {manifest.release_id!r} schema {name!r} conflicts."
                        )
                self.verify(release=manifest.release_id)
                if previous_id != manifest.release_id:
                    self._write_current(manifest.release_id)
                return self._import_summary(manifest, previous)
            staged = Path(directory) / "publish" / manifest.release_id
            (staged / "data").mkdir(parents=True)
            (staged / "schemas").mkdir()
            staged_datasets: dict[str, dict[str, object]] = {}
            for name, dataset in sorted(manifest.tables.items()):
                self._validate_component(name, "dataset name")
                schema_source = downloaded / "schemas" / f"{name}.schema.json"
                try:
                    schema_bytes = schema_source.read_bytes()
                    schema = parse_record_schema(schema_bytes)
                except (OSError, SchemaError) as error:
                    raise ReleaseImportError(
                        f"Invalid or missing schema for dataset {name!r}: {error}"
                    ) from error
                old_dataset = (
                    previous.datasets.get(name) if previous is not None else None
                )
                schema_digest = hashlib.sha256(schema_bytes).hexdigest()
                if (
                    old_dataset is not None
                    and old_dataset.schema.sha256 == schema_digest
                    and old_dataset.schema.size == len(schema_bytes)
                ):
                    if self._hash_file(self._asset_path(old_dataset.schema)) != (
                        old_dataset.schema.sha256,
                        old_dataset.schema.size,
                    ):
                        raise FileStoreIntegrityError(
                            f"Dataset {name!r} schema asset failed its integrity check."
                        )
                    schema_asset = old_dataset.schema
                else:
                    schema_asset = self._copy_asset(
                        schema_source,
                        staged / "schemas" / f"{name}.schema.json",
                        downloaded,
                    )

                if name in data_names:
                    data_asset = self._copy_asset(
                        downloaded / "data" / f"{name}.jsonl",
                        staged / "data" / f"{name}.jsonl",
                        downloaded,
                    )
                else:
                    if old_dataset is None:
                        raise ReleaseImportError(
                            f"Missing reusable data for dataset {name!r}."
                        )
                    if self._hash_file(self._asset_path(old_dataset.data)) != (
                        old_dataset.data.sha256,
                        old_dataset.data.size,
                    ):
                        raise FileStoreIntegrityError(
                            f"Dataset {name!r} data asset failed its integrity check."
                        )
                    data_asset = old_dataset.data

                staged_datasets[name] = {
                    "version": dataset.version,
                    "data": self._asset_dict(
                        data_asset,
                        data_asset.path
                        or f"releases/{manifest.release_id}/data/{name}.jsonl",
                    ),
                    "schema": self._asset_dict(
                        schema_asset,
                        schema_asset.path
                        or f"releases/{manifest.release_id}/schemas/{name}.schema.json",
                    ),
                    "key_field": schema.key_field,
                    "key_type": schema.key_type,
                    "has_published": schema.has_published,
                }

            self._write_json(
                staged / f"{manifest.release_id}-manifest.json",
                None,
                raw=manifest_bytes,
            )
            self._write_json(
                staged / "store-manifest.json",
                {
                    "release_id": manifest.release_id,
                    "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
                    "datasets": staged_datasets,
                },
            )
            destination.parent.mkdir(parents=True, exist_ok=True)
            publish_directory(staged, destination)
            try:
                self._write_current(manifest.release_id)
            except OSError:
                shutil.rmtree(destination)
                raise
        return self._import_summary(manifest, previous)

    def freshness(self, source: Path | SdeClient) -> FreshnessReport:
        """Compare dataset versions without reading records or modifying the store.

        Args:
            source: Local release directory or caller-owned tenant client.

        Returns:
            Metadata comparison with the target release.
        """
        match source:
            case Path():
                _, target = local_release(source, complete=False)
            case SdeClient():
                if source.tenant != self.tenant:
                    raise FileStoreTenantMismatchError(
                        f"File store tenant is {self.tenant!r}, not client tenant "
                        f"{source.tenant!r}."
                    )
                target = source.get_release()
            case _:
                raise TypeError("source must be a Path or SdeClient.")
        current = self.current_release_id
        local = None if current is None else self.get_release(current)
        return compare_manifests(local, target)

    def get_release(self, release: str | None = None) -> ReleaseManifest:
        """Return the selected release manifest, defaulting to current."""
        selected = release or self.current_release_id
        if selected is None:
            raise FileStoreNotFoundError("File store has no current release.")
        return self._load_release(selected).manifest

    def list_releases(self) -> list[ReleaseSummary]:
        """List retained releases, newest first."""
        release_root = self.path / "releases"
        if not release_root.is_dir():
            raise FileStoreFormatError("File store is missing its releases directory.")
        releases: list[ReleaseSummary] = []
        current = self.current_release_id
        for directory in release_root.iterdir():
            if not directory.is_dir():
                continue
            release = self._load_release(directory.name)
            manifest = release.manifest
            releases.append(
                ReleaseSummary(
                    release_id=manifest.release_id,
                    build_number=manifest.build_number,
                    release_date=manifest.release_date,
                    is_current=manifest.release_id == current,
                )
            )
        return sorted(
            releases,
            key=lambda item: (item.release_date, item.release_id),
            reverse=True,
        )

    def list_datasets(self, release: str | None = None) -> list[FileDatasetSummary]:
        """Return schema and version metadata for one selected release."""
        selected = release or self.current_release_id
        if selected is None:
            raise FileStoreNotFoundError("File store has no current release.")
        stored = self._load_release(selected)
        result: list[FileDatasetSummary] = []
        for name, dataset in sorted(stored.datasets.items()):
            schema_bytes = self._asset_path(dataset.schema).read_bytes()
            try:
                schema = parse_record_schema(schema_bytes)
            except SchemaError as error:
                raise FileStoreIntegrityError(
                    f"Dataset {name!r} schema is invalid."
                ) from error
            result.append(
                FileDatasetSummary(
                    release_id=selected,
                    name=name,
                    version=dataset.version,
                    schema_hash=dataset.schema.sha256,
                    key_field=schema.key_field,
                    key_type=schema.key_type,
                    has_published=schema.has_published,
                )
            )
        return result

    def get_schema(
        self, dataset: str, *, release: str | None = None
    ) -> dict[str, object]:
        """Return the decoded schema object for a dataset."""
        selected = release or self.current_release_id
        if selected is None:
            raise FileStoreNotFoundError("File store has no current release.")
        stored = self._load_release(selected)
        try:
            asset = stored.datasets[dataset].schema
        except KeyError as error:
            raise FileStoreNotFoundError(
                f"Dataset {dataset!r} is not in release {selected!r}."
            ) from error
        try:
            return METADATA_DECODER.decode(self._asset_path(asset).read_bytes())
        except (OSError, msgspec.DecodeError) as error:
            raise FileStoreIntegrityError(
                f"Could not read schema for dataset {dataset!r}."
            ) from error

    def dataset_path(self, dataset: str, *, release: str | None = None) -> Path:
        """Return the validated JSONL path for one dataset."""
        selected = release or self.current_release_id
        if selected is None:
            raise FileStoreNotFoundError("File store has no current release.")
        stored = self._load_release(selected)
        try:
            asset = stored.datasets[dataset].data
        except KeyError as error:
            raise FileStoreNotFoundError(
                f"Dataset {dataset!r} is not in release {selected!r}."
            ) from error
        return self._asset_path(asset)

    @overload
    def iter_records(
        self,
        dataset: str,
        *,
        release: str | None = None,
        localized: str | LocalizedLanguage | None = None,
    ) -> Iterator[dict[str, object]]: ...

    @overload
    def iter_records[T](
        self,
        dataset: str,
        *,
        release: str | None = None,
        localized: str | LocalizedLanguage | None = None,
        converter: Callable[[dict[str, object]], T],
    ) -> Iterator[T]: ...

    def iter_records[T](
        self,
        dataset: str,
        *,
        release: str | None = None,
        localized: str | LocalizedLanguage | None = None,
        converter: Callable[[dict[str, object]], T] | None = None,
    ) -> Iterator[dict[str, object] | T]:
        """Yield decoded or converted records in file order.

        The iterator pins its release when iteration first begins and owns its
        file handle; exhaust or close it when finished. Do not update the store
        while an iterator is in use. Localized values are selected using that
        release's schema before the converter runs.

        Converter `TypeError`, `ValueError`, and `OSError` exceptions are
        wrapped in `FileStoreIntegrityError`, retaining the original cause.
        A converter `StopIteration` becomes a `RuntimeError` with the original
        exception as its cause. Other converter exceptions propagate unchanged.

        Raises:
            ValueError: If ``localized`` is not a supported language code.
            FileStoreIntegrityError: If a record cannot be read, decoded, or
                converted due to one of the exceptions described above.
        """
        language = (
            normalize_localized_language(localized) if localized is not None else None
        )
        selected = release or self.current_release_id
        if selected is None:
            raise FileStoreNotFoundError("File store has no current release.")
        localization = None
        if language is not None:
            try:
                localization = prepare_localization(
                    self.get_schema(dataset, release=selected), language
                )
            except LocalizationError as error:
                raise FileStoreIntegrityError(
                    f"Could not prepare localized reads for dataset {dataset!r} "
                    f"in release {selected!r}: {error}"
                ) from error
        data_path = self.dataset_path(dataset, release=selected)
        try:
            with data_path.open("rb") as source:
                for line_number, line in enumerate(source, start=1):
                    try:
                        record = RECORD_DECODER.decode(line)
                    except msgspec.DecodeError as error:
                        raise FileStoreIntegrityError(
                            f"Invalid JSON object in dataset {dataset!r} at line "
                            f"{line_number}: {error}"
                        ) from error
                    if localization is not None:
                        try:
                            record = localization.apply(
                                record,
                                release_id=selected,
                                dataset=dataset,
                                line_number=line_number,
                            )
                        except LocalizationError as error:
                            raise FileStoreIntegrityError(str(error)) from error
                    if converter is None:
                        yield record
                    else:
                        try:
                            yield converter(record)
                        except (TypeError, ValueError) as error:
                            raise FileStoreIntegrityError(
                                f"Could not convert dataset {dataset!r} record at "
                                f"line {line_number}: {error}"
                            ) from error
        except OSError as error:
            raise FileStoreIntegrityError(
                f"Could not read dataset {dataset!r} from {data_path}."
            ) from error

    def verify(self, *, release: str | None = None, dataset: str | None = None) -> None:
        """Recompute and check stored hashes and sizes on demand.

        `dataset` limits which data and schema assets are read in full and
        hashed. Metadata, paths, existence, and sizes are still checked for
        every dataset in the selected release.
        """
        selected = release or self.current_release_id
        if selected is None:
            raise FileStoreNotFoundError("File store has no current release.")
        stored = self._load_release(selected)
        if dataset is not None and dataset not in stored.datasets:
            raise FileStoreNotFoundError(
                f"Dataset {dataset!r} is not in release {selected!r}."
            )
        manifest_path = self.path / "releases" / selected / f"{selected}-manifest.json"
        manifest_digest, _ = self._hash_file(manifest_path)
        if manifest_digest != stored.manifest_sha256:
            raise FileStoreIntegrityError(
                f"Release {selected!r} manifest failed its integrity check."
            )
        for name, item in stored.datasets.items():
            if dataset is not None and name != dataset:
                continue
            for kind, asset in (("data", item.data), ("schema", item.schema)):
                path = self._asset_path(asset)
                digest, size = self._hash_file(path)
                if digest != asset.sha256 or size != asset.size:
                    raise FileStoreIntegrityError(
                        f"Dataset {name!r} {kind} asset failed its integrity check."
                    )

    def dataset_hashes(self, release: str | None = None) -> dict[str, str]:
        """Return the recorded JSONL digests for a selected release."""
        selected = release or self.current_release_id
        if selected is None:
            raise FileStoreNotFoundError("File store has no current release.")
        stored = self._load_release(selected)
        return {
            name: dataset.data.sha256
            for name, dataset in sorted(stored.datasets.items())
        }

    def generate_models(
        self,
        *,
        output: Path,
        formats: tuple[ModelFormat, ...],
        datasets: tuple[str, ...] | None = None,
        release: str | None = None,
        overwrite: bool = False,
        exercise: ModelExerciseOptions | None = None,
        localized: bool = False,
    ) -> ModelGenerationResult:
        """Generate models and optionally exercise them against this store.

        Set ``localized`` to model the records that localized reads return.
        """
        from pfmsoft.eve_sd.model_generation import generate_models

        return generate_models(
            self,
            output=output,
            formats=formats,
            datasets=datasets,
            release=release,
            overwrite=overwrite,
            exercise=exercise,
            localized=localized,
        )

    def rollback(self, *, release: str) -> RollbackResult:
        """Atomically set a retained release as current.

        Before switching, verify the target manifest and read all data and
        schema assets in full to check their hashes and sizes. An integrity
        failure leaves the current release unchanged. The target must not be
        newer than the current release, ordered by release date and then ID.

        Args:
            release: ID of the retained release to activate.

        Raises:
            ValueError: If the release ID is empty.
            FileStoreNotFoundError: If the target is not retained or there is
                no current release.
            FileStoreFormatError: If the release ID or store metadata is invalid.
            FileStoreIntegrityError: If release or asset integrity checks fail.
            ReleaseImportError: If the target is newer than the current release.
            OSError: If the current-release pointer cannot be written.
        """
        if not release:
            raise ValueError("release must be a non-empty string.")
        stored_target = self._load_release(release)
        target = stored_target.manifest
        current_id = self.current_release_id
        if current_id is None:
            raise FileStoreNotFoundError("File store has no current release.")
        current = self._load_release(current_id).manifest
        if (target.release_date, target.release_id) > (
            current.release_date,
            current.release_id,
        ):
            raise ReleaseImportError(
                f"Release {release!r} is newer than current release {current_id!r}."
            )
        self.verify(release=release)
        self._write_current(release)
        return RollbackResult(
            previous_release_id=current_id, current_release_id=release
        )

    def _load_release(self, release_id: str) -> _Release:
        """Validate one release's metadata and referenced paths."""
        self._validate_component(release_id, "release ID")
        release_dir = self.path / "releases" / release_id
        if not release_dir.is_dir():
            raise FileStoreNotFoundError(f"Release {release_id!r} is not retained.")
        manifest_path = release_dir / f"{release_id}-manifest.json"
        values = self._read_json(
            release_dir / "store-manifest.json", "release metadata"
        )
        if values.get("release_id") != release_id:
            raise FileStoreFormatError(
                f"Release directory {release_id!r} has mismatched metadata."
            )
        manifest_hash = values.get("manifest_sha256")
        if not isinstance(manifest_hash, str) or not _HASH_PATTERN.fullmatch(
            manifest_hash
        ):
            raise FileStoreFormatError("Release manifest digest is invalid.")
        try:
            manifest_bytes = manifest_path.read_bytes()
            manifest = parse_release_manifest(manifest_bytes)
        except (OSError, ManifestError) as error:
            raise FileStoreIntegrityError(
                f"Could not read release manifest for {release_id!r}."
            ) from error
        if (
            manifest.release_id != release_id
            or hashlib.sha256(manifest_bytes).hexdigest() != manifest_hash
        ):
            raise FileStoreIntegrityError(
                f"Release {release_id!r} manifest failed its integrity check."
            )

        raw_datasets_value = values.get("datasets")
        if not isinstance(raw_datasets_value, dict):
            raise FileStoreFormatError(
                f"Release {release_id!r} dataset metadata is invalid."
            )
        raw_datasets = cast(dict[str, object], raw_datasets_value)
        if set(raw_datasets) != set(manifest.tables):
            raise FileStoreFormatError(
                f"Release {release_id!r} dataset metadata does not match manifest."
            )
        datasets: dict[str, _StoredDataset] = {}
        for name, raw in raw_datasets.items():
            self._validate_component(name, "dataset name")
            if not isinstance(raw, dict):
                raise FileStoreFormatError(f"Dataset {name!r} metadata is invalid.")
            raw_dataset = cast(dict[str, object], raw)
            version = raw_dataset.get("version")
            if not isinstance(version, str) or version != manifest.tables[name].version:
                raise FileStoreIntegrityError(
                    f"Dataset {name!r} version does not match release manifest."
                )
            data = self._read_asset(raw_dataset.get("data"), f"dataset {name!r} data")
            schema = self._read_asset(
                raw_dataset.get("schema"), f"dataset {name!r} schema"
            )
            self._asset_path(data)
            self._asset_path(schema)
            datasets[name] = _StoredDataset(version, data, schema)
        return _Release(manifest, manifest_hash, datasets)

    def _read_asset(self, value: object, label: str) -> _Asset:
        if not isinstance(value, dict):
            raise FileStoreFormatError(f"{label} metadata is invalid.")
        raw_asset = cast(dict[str, object], value)
        path = raw_asset.get("path")
        digest = raw_asset.get("sha256")
        size = raw_asset.get("size")
        if (
            not isinstance(path, str)
            or not isinstance(digest, str)
            or not _HASH_PATTERN.fullmatch(digest)
            or type(size) is not int
            or size < 0
        ):
            raise FileStoreFormatError(f"{label} metadata is invalid.")
        asset = _Asset(path, digest, size)
        resolved = self._asset_path(asset)
        if not resolved.is_file():
            raise FileStoreIntegrityError(f"{label} file is missing: {path}")
        if resolved.stat().st_size != size:
            raise FileStoreIntegrityError(f"{label} file size does not match metadata.")
        return asset

    def _asset_path(self, asset: _Asset) -> Path:
        """Resolve a store-relative path while rejecting traversal and escapes."""
        if "\\" in asset.path:
            raise FileStoreFormatError("Asset paths must use POSIX separators.")
        relative = PurePosixPath(asset.path)
        if relative.is_absolute() or any(
            part in ("", ".", "..") for part in relative.parts
        ):
            raise FileStoreFormatError(f"Unsafe asset path: {asset.path!r}.")
        root = self.path.resolve()
        resolved = (root / Path(*relative.parts)).resolve()
        if not resolved.is_relative_to(root):
            raise FileStoreFormatError(f"Asset path escapes the store: {asset.path!r}.")
        return resolved

    def _write_current(self, release_id: str) -> None:
        self._validate_component(release_id, "release ID")
        self._write_json(
            self.path / "current.json", {"release_id": release_id}, atomic=True
        )

    @staticmethod
    def _read_json(path: Path, label: str) -> dict[str, object]:
        try:
            value = METADATA_DECODER.decode(path.read_bytes())
        except (OSError, msgspec.DecodeError) as error:
            raise FileStoreFormatError(f"Could not read {label}: {error}") from error
        return value

    @staticmethod
    def _write_json(
        path: Path, value: object, *, raw: bytes | None = None, atomic: bool = False
    ) -> None:
        content = raw if raw is not None else msgspec.json.encode(value)
        if not atomic:
            path.write_bytes(content)
            return
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", prefix=f".{path.name}.", dir=path.parent, delete=False
            ) as output:
                output.write(content)
                temporary_path = Path(output.name)
            os.replace(temporary_path, path)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    @staticmethod
    def _validate_component(value: object, label: str) -> None:
        if (
            not isinstance(value, str)
            or not value
            or value in {".", ".."}
            or "/" in value
            or "\\" in value
            or "\x00" in value
        ):
            raise FileStoreFormatError(f"Invalid {label}: {value!r}.")

    @staticmethod
    def _hash_file(path: Path) -> tuple[str, int]:
        digest = hashlib.sha256()
        size = 0
        try:
            with path.open("rb") as source:
                while chunk := source.read(_CHUNK_SIZE):
                    size += len(chunk)
                    digest.update(chunk)
        except OSError as error:
            raise FileStoreIntegrityError(f"Could not hash asset {path}.") from error
        return digest.hexdigest(), size

    @classmethod
    def _copy_asset(cls, source: Path, destination: Path, source_root: Path) -> _Asset:
        resolved_source = source.resolve()
        if not resolved_source.is_relative_to(source_root.resolve()):
            raise ReleaseImportError(f"Release asset escapes its directory: {source}")
        if not resolved_source.is_file():
            raise ReleaseImportError(f"Release asset is missing: {source}")
        digest = hashlib.sha256()
        size = 0
        try:
            with (
                resolved_source.open("rb") as input_file,
                destination.open("xb") as output,
            ):
                while chunk := input_file.read(_CHUNK_SIZE):
                    output.write(chunk)
                    digest.update(chunk)
                    size += len(chunk)
        except OSError as error:
            raise ReleaseImportError(
                f"Could not copy release asset {source}."
            ) from error
        return _Asset("", digest.hexdigest(), size)

    @staticmethod
    def _asset_dict(asset: _Asset, relative_path: str) -> dict[str, object]:
        return {"path": relative_path, "sha256": asset.sha256, "size": asset.size}

    def _import_summary(
        self, manifest: ReleaseManifest, previous: _Release | None
    ) -> ImportSummary:
        current_names = set(manifest.tables)
        old = previous.manifest.tables if previous is not None else {}
        added = tuple(sorted(current_names - set(old)))
        removed = tuple(sorted(set(old) - current_names))
        changed: list[str] = []
        reused: list[str] = []
        for name in sorted(current_names & set(old)):
            if manifest.tables[name].version == old[name].version:
                reused.append(name)
            else:
                changed.append(name)
        return ImportSummary(
            release_id=manifest.release_id,
            added=added,
            changed=tuple(changed),
            reused=tuple(reused),
            removed=removed,
        )

"""HTTP client for discovering and downloading EVE SDE releases.

Manifests are fetched and validated before asset URLs are trusted. Complete
downloads are staged under the output root and atomically renamed into place;
an existing release directory is never overwritten. Network retries are
bounded, and asset downloads use a configurable concurrency limit.
"""

from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep
from typing import Self
from urllib.parse import quote, urlsplit

from httpx2 import Client, HTTPStatusError, RequestError

from pfmsoft.eve_sd.errors import DownloadError, ManifestError, RemoteError
from pfmsoft.eve_sd.metadata import (
    parse_release_list,
    parse_release_manifest,
    parse_tenant_list,
)
from pfmsoft.eve_sd.models import (
    DatasetManifest,
    DownloadAssetType,
    DownloadProgress,
    ReleaseManifest,
    RemoteReleaseSummary,
    TenantSummary,
)
from pfmsoft.eve_sd.settings import (
    DEFAULT_TENANT,
    LATEST,
    RELEASE_URL,
    SERVICE_ROOT_URL,
    USER_AGENT,
)
from pfmsoft.eve_sd.storage import publish_directory

ProgressCallback = Callable[[DownloadProgress], None]


class SdeClient:
    """Discover remote SDE metadata and download complete pinned releases.

    The instance is bound to one tenant. Release manifests are fetched from
    that tenant, and their asset URLs pin all downloads to the selected
    release. Injected HTTP clients remain caller-owned; clients created here
    are closed by :meth:`close` or the context manager. Requests use the
    application user agent, overriding an injected client's default for those
    requests without changing its shared headers.
    """

    def __init__(
        self,
        tenant: str = DEFAULT_TENANT,
        *,
        client: Client | None = None,
        service_root_url: str = SERVICE_ROOT_URL,
        max_concurrency: int = 8,
        max_retries: int = 2,
    ) -> None:
        """Configure the tenant, HTTP transport, and bounded download behavior.

        Args:
            tenant: Tenant used by release operations.
            client: Optional reusable HTTP client. When supplied, it remains
                caller-owned and is not closed by this instance.
            service_root_url: Root URL for the SDE HTTP service.
            max_concurrency: Maximum simultaneous asset downloads.
            max_retries: Retries for network errors and transient HTTP statuses.

        Raises:
            ValueError: If tenant or download bounds are invalid.
        """
        if not tenant:
            raise ValueError("tenant must be a non-empty string.")
        if max_concurrency < 1:
            raise ValueError("max_concurrency must be at least one.")
        if max_retries < 0:
            raise ValueError("max_retries must be non-negative.")
        if not service_root_url.startswith(("http://", "https://")):
            raise ValueError("service_root_url must use HTTP or HTTPS.")

        self.tenant = tenant
        self.service_root_url = service_root_url.rstrip("/") + "/"
        self._tenant_release_url = (
            RELEASE_URL
            if (tenant == DEFAULT_TENANT and self.service_root_url == SERVICE_ROOT_URL)
            else f"{self.service_root_url}{quote(tenant, safe='')}/"
        )
        self.max_concurrency = max_concurrency
        self.max_retries = max_retries
        self._client = (
            client
            if client is not None
            else Client(follow_redirects=True, timeout=30.0)
        )
        self._owns_client = client is None

    def list_tenants(self) -> list[TenantSummary]:
        """List tenants published by the SDE service.

        Returns:
            Tenant names and their service URLs.

        Raises:
            RemoteError: If the service response is invalid or unavailable.
        """
        content = self._get_bytes(self.service_root_url, label="tenant list")
        tenants = parse_tenant_list(content)
        for tenant in tenants:
            _validate_http_url(tenant.tenant_url, "tenant URL")
        return tenants

    def list_releases(self) -> list[RemoteReleaseSummary]:
        """List retained releases for this client's tenant.

        Returns:
            Remote release IDs and their pinned service URLs.

        Raises:
            RemoteError: If the service response is invalid or unavailable.
        """
        content = self._get_bytes(self._tenant_release_url, label="release list")
        releases = parse_release_list(content)
        for release in releases:
            _validate_http_url(release.release_url, "release URL")
        return releases

    def get_release(self, release: str = LATEST) -> ReleaseManifest:
        """Fetch and parse the complete manifest for a selected release.

        Args:
            release: ``"latest"`` or a retained release ID.

        Returns:
            Parsed release metadata and the complete original manifest.

        Raises:
            ManifestError: If the manifest is malformed, incomplete, or does
                not match an explicitly selected release.
            RemoteError: If the manifest cannot be retrieved.
        """
        _, manifest = self._fetch_release_manifest(release)
        return manifest

    def download_release(
        self,
        output_root: Path,
        *,
        release: str = LATEST,
        progress: ProgressCallback | None = None,
    ) -> Path:
        """Download a complete release into an atomically published directory.

        Args:
            output_root: Root directory under which the release directory is
                created.
            release: ``"latest"`` or a retained release ID.
            progress: Optional callback invoked after each asset completes.
                Callbacks run from the download coordinator, after each
                successful asset. If a callback raises, the download fails
                and the staged directory is discarded.

        Returns:
            Path to the published release directory.

        Raises:
            FileExistsError: If the selected release destination already exists.
            ManifestError: If the manifest is malformed, incomplete, or does
                not match an explicitly selected release.
            RemoteError: If the manifest cannot be retrieved, or a release or
                dataset name is unsafe or an asset URL is invalid.
            DownloadError: If an asset cannot be downloaded.
            OSError: If the output directory cannot be created or published.
        """
        manifest_bytes, manifest = self._fetch_release_manifest(release)
        _validate_path_component(manifest.release_id, "release ID")
        root = output_root.expanduser()
        if root.exists() and not root.is_dir():
            raise NotADirectoryError(f"Output root is not a directory: {root}")
        root.mkdir(parents=True, exist_ok=True)
        destination = root / manifest.release_id
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(f"Release destination already exists: {destination}")

        jobs = _make_download_jobs(manifest.tables)
        with TemporaryDirectory(
            prefix=f".{manifest.release_id}.",
            dir=root,
        ) as staging_name:
            staging = Path(staging_name)
            data_dir = staging / "data"
            schemas_dir = staging / "schemas"
            data_dir.mkdir()
            schemas_dir.mkdir()
            (staging / f"{manifest.release_id}-manifest.json").write_bytes(
                manifest_bytes
            )

            self._run_download_jobs(staging, jobs, progress)

            if destination.exists() or destination.is_symlink():
                raise FileExistsError(
                    f"Release destination already exists: {destination}"
                )
            publish_directory(staging, destination)
        return destination

    def _download_sync_release(
        self,
        directory: Path,
        manifest_bytes: bytes,
        manifest: ReleaseManifest,
        *,
        data_names: set[str],
        progress: ProgressCallback | None,
    ) -> Path:
        """Download a sync staging directory with schemas and selected data."""
        _validate_path_component(manifest.release_id, "release ID")
        release_dir = directory / manifest.release_id
        data_dir = release_dir / "data"
        schemas_dir = release_dir / "schemas"
        data_dir.mkdir(parents=True)
        schemas_dir.mkdir()
        (release_dir / f"{manifest.release_id}-manifest.json").write_bytes(
            manifest_bytes
        )
        jobs = _make_download_jobs(manifest.tables, data_names=data_names)
        self._run_download_jobs(release_dir, jobs, progress)
        return release_dir

    def _run_download_jobs(
        self,
        staging: Path,
        jobs: list[tuple[str, DownloadAssetType, str, Path]],
        progress: ProgressCallback | None,
    ) -> None:
        """Download assets concurrently and report each successful completion.

        On the first failure, pending futures are cancelled and the exception
        is re-raised so the caller can discard the staging directory.
        """
        with ThreadPoolExecutor(max_workers=self.max_concurrency) as executor:
            future_jobs = {
                executor.submit(
                    self._download_asset,
                    job_url,
                    staging / relative_path,
                ): (dataset_name, asset_type)
                for dataset_name, asset_type, job_url, relative_path in jobs
            }
            try:
                for completed, future in enumerate(as_completed(future_jobs), start=1):
                    dataset_name, asset_type = future_jobs[future]
                    future.result()
                    if progress is not None:
                        progress(
                            DownloadProgress(
                                dataset=dataset_name,
                                asset_type=asset_type,
                                completed=completed,
                                total=len(jobs),
                            )
                        )
            except Exception:
                for future in future_jobs:
                    future.cancel()
                raise

    def close(self) -> None:
        """Close the HTTP client if this instance created it."""
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> Self:
        """Return this client as a context manager."""
        return self

    def __exit__(self, *_: object) -> None:
        """Close owned HTTP resources when leaving a context."""
        self.close()

    def _fetch_release_manifest(self, release: str) -> tuple[bytes, ReleaseManifest]:
        """Fetch and validate one manifest, retaining its original bytes.

        ``latest`` resolves through the service's latest-manifest endpoint;
        every other selector is URL-quoted and must match the manifest's ID.
        """
        if not release:
            raise ValueError("release must be a non-empty string.")
        path_segment = LATEST if release == LATEST else quote(release, safe="")
        url = f"{self._tenant_release_url}{path_segment}/"
        content = self._get_bytes(url, label=f"release {release!r} manifest")
        manifest = parse_release_manifest(content)
        if release != LATEST and release != manifest.release_id:
            raise ManifestError(
                f"Requested release {release!r}, but the manifest identifies "
                f"{manifest.release_id!r}."
            )
        return content, manifest

    def _get_bytes(self, url: str, *, label: str) -> bytes:
        """Fetch one complete metadata response with retryable failures.

        Only network errors, HTTP 408/429, and HTTP 5xx responses are retried.
        Other HTTP failures are surfaced immediately as :class:`RemoteError`.
        Metadata responses are buffered in memory; release assets use the
        streaming download path instead.
        """
        for attempt in range(self.max_retries + 1):
            try:
                response = self._client.get(
                    url, follow_redirects=True, headers={"User-Agent": USER_AGENT}
                )
                response.raise_for_status()
                return response.content
            except (HTTPStatusError, RequestError) as error:
                if not _is_retryable(error) or attempt >= self.max_retries:
                    raise RemoteError(
                        f"Could not fetch {label} from {url}: {error}"
                    ) from error
                sleep(_retry_delay(attempt))
        raise AssertionError("unreachable")

    def _download_asset(self, url: str, destination: Path) -> None:
        """Stream one asset to its staging path with bounded retries.

        Asset bodies are written in chunks rather than buffered in memory.
        Failed attempts are retried only for transient network or HTTP errors;
        the enclosing staging directory is discarded if the operation fails.
        """
        _validate_http_url(url, "asset URL")
        for attempt in range(self.max_retries + 1):
            try:
                with self._client.stream(
                    "GET",
                    url,
                    follow_redirects=True,
                    headers={"User-Agent": USER_AGENT},
                ) as response:
                    response.raise_for_status()
                    with destination.open("wb") as file:
                        for chunk in response.iter_bytes(chunk_size=64 * 1024):
                            file.write(chunk)
                return
            except (HTTPStatusError, RequestError) as error:
                if not _is_retryable(error) or attempt >= self.max_retries:
                    raise DownloadError(
                        f"Could not download asset from {url}: {error}"
                    ) from error
                sleep(_retry_delay(attempt))


def _make_download_jobs(
    tables: Mapping[str, DatasetManifest],
    *,
    data_names: set[str] | None = None,
) -> list[tuple[str, DownloadAssetType, str, Path]]:
    """Create validated data/schema jobs using paths under the release root.

    Complete downloads include every JSONL file and schema. Incremental sync
    passes ``data_names`` to select only missing or changed JSONL files; schemas
    are always included so the new release's schema metadata is recorded.
    """
    jobs: list[tuple[str, DownloadAssetType, str, Path]] = []
    for dataset_name, table in tables.items():
        _validate_path_component(dataset_name, "dataset name")
        if data_names is None or dataset_name in data_names:
            jobs.append(
                (
                    dataset_name,
                    "jsonl",
                    table.jsonl_url,
                    Path("data") / f"{dataset_name}.jsonl",
                ),
            )
        jobs.append(
            (
                dataset_name,
                "schema",
                table.schema_url,
                Path("schemas") / f"{dataset_name}.schema.json",
            )
        )
    return jobs


def _validate_path_component(value: str, label: str) -> None:
    """Reject manifest identifiers that could escape the release directory."""
    if not value or value in {".", ".."} or "/" in value or "\\" in value:
        raise RemoteError(f"Invalid {label}: {value!r}.")


def _validate_http_url(value: str, label: str) -> None:
    """Require service-provided URLs to use HTTP or HTTPS."""
    try:
        parsed = urlsplit(value)
    except ValueError as error:
        raise RemoteError(f"Invalid {label}: {value!r}.") from error
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise RemoteError(f"Invalid {label}: {value!r}.")


def _is_retryable(error: HTTPStatusError | RequestError) -> bool:
    """Return whether an HTTP failure is considered transient."""
    if isinstance(error, RequestError):
        return True
    status_code = error.response.status_code
    return status_code in {408, 429} or status_code >= 500


def _retry_delay(attempt: int) -> float:
    """Return a short exponential delay between retry attempts."""
    return min(0.25 * (2**attempt), 2.0)

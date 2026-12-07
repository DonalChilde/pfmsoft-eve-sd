"""Shared helpers for local release sources and atomic storage creation."""

import ctypes
import errno
import os
import sys
from pathlib import Path

from pfmsoft.eve_sd.errors import ManifestError, ReleaseImportError
from pfmsoft.eve_sd.metadata import parse_release_manifest
from pfmsoft.eve_sd.models import ReleaseManifest

_AT_FDCWD = -100
_RENAME_NOREPLACE = 1
_RENAME_EXCL = 4


def local_release(directory: Path, *, complete: bool) -> tuple[bytes, ReleaseManifest]:
    """Read a local release manifest and optionally require all its assets."""
    root = directory.expanduser().resolve()
    if not root.is_dir():
        raise ReleaseImportError(f"Release directory does not exist: {root}")
    path = root / f"{root.name}-manifest.json"
    if not path.resolve().is_relative_to(root) or not path.is_file():
        raise ReleaseImportError(f"Missing or unsafe release manifest: {path}")
    try:
        raw = path.read_bytes()
        manifest = parse_release_manifest(raw)
    except (OSError, ManifestError) as error:
        raise ReleaseImportError(f"Could not read release manifest: {error}") from error
    validate_component(manifest.release_id, "release ID")
    if manifest.release_id != root.name:
        raise ReleaseImportError(
            f"Release directory {root.name!r} does not match manifest "
            f"release ID {manifest.release_id!r}."
        )
    for name in manifest.tables:
        validate_component(name, "dataset name")
        if complete:
            for path in (
                root / "data" / f"{name}.jsonl",
                root / "schemas" / f"{name}.schema.json",
            ):
                resolved = path.resolve()
                if not resolved.is_relative_to(root) or not resolved.is_file():
                    raise ReleaseImportError(f"Missing or unsafe release asset: {path}")
    return raw, manifest


def validate_component(value: str, label: str) -> None:
    """Reject identifiers that are not safe path components."""
    if not value or value in {".", ".."} or any(c in value for c in "/\\\x00"):
        raise ReleaseImportError(f"Invalid {label}: {value!r}.")


def publish_directory(source: Path, destination: Path) -> None:
    """Atomically publish a directory without replacing any destination."""
    if sys.platform == "win32":
        os.rename(source, destination)
        return
    if sys.platform not in ("linux", "darwin"):
        raise OSError(
            errno.ENOTSUP, "Atomic no-clobber directory rename is unavailable"
        )
    libc = ctypes.CDLL(None, use_errno=True)
    try:
        rename = libc.renameat2 if sys.platform == "linux" else libc.renamex_np
    except AttributeError as error:
        raise OSError(
            errno.ENOTSUP, "Atomic no-clobber directory rename is unavailable"
        ) from error
    if sys.platform == "linux":
        rename.argtypes = [
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_uint,
        ]
        args = (
            _AT_FDCWD,
            os.fsencode(source),
            _AT_FDCWD,
            os.fsencode(destination),
            _RENAME_NOREPLACE,
        )
    else:
        rename.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
        args = (os.fsencode(source), os.fsencode(destination), _RENAME_EXCL)
    rename.restype = ctypes.c_int
    if rename(*args) != 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code), str(destination))

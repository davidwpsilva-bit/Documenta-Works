"""Conservative removal of authenticated release files, never personal integration/data."""

import hashlib
from pathlib import Path
from .release import verify_manifest, _safe_path, _no_symlinks, ReleaseError


def uninstall(release_dir: Path, manifest: dict, signature: bytes, trusted_key: bytes) -> dict:
    """Remove only regular files matching a trusted signed manifest.

    release_dir is one version directory, not the user home or releases parent.
    Data, credentials, profiles and the active pointer belong to the caller and are
    deliberately outside this API. Modified/unknown files are preserved, including links.
    Returns relative removed/preserved paths for caller diagnostics.
    """
    verify_manifest(manifest, signature, trusted_key)
    root = Path(release_dir).absolute()
    _no_symlinks(root)
    removed, preserved = [], []
    for name, digest in manifest["files"].items():
        target = root / _safe_path(name)
        try:
            _no_symlinks(target)
            if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != digest:
                preserved.append(name)
                continue
            target.unlink()
            removed.append(name)
        except (ReleaseError, OSError):
            preserved.append(name)
    # Never recursively delete directories: unknown files and user data survive.
    directories = {(root / _safe_path(name)).parent for name in manifest["files"]}
    for directory in sorted(directories, key=lambda p: len(p.parts), reverse=True):
        while directory != root:
            try:
                directory.rmdir()
            except OSError:
                break
            directory = directory.parent
    return {
        "removed": removed,
        "preserved": preserved,
        "data_removed": False,
        "credentials_disconnected": False,
    }

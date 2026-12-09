"""Authenticated ZIP releases. Sign canonical_manifest() with an external Ed25519 key.

Trusted keys are raw 32-byte public keys supplied by the caller, never by a package.
Activation uses immutable version directories and an atomic current.json pointer.
Callers must serialize install/uninstall operations and resolve current.json when launching.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import tempfile
import zipfile


class ReleaseError(ValueError):
    """Untrusted, malformed or unsafe release."""


def canonical_manifest(manifest: dict) -> bytes:
    return json.dumps(
        manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def _safe_path(name: str) -> Path:
    if not isinstance(name, str) or not name or "\\" in name or ":" in name or "\x00" in name:
        raise ReleaseError("Unsafe release path")
    if any(ord(c) < 32 or c in chr(34) + "<>|?*" for c in name):
        raise ReleaseError("Nonportable release path")
    parts = name.split("/")
    if any(p in ("", ".", "..") or p.endswith((".", " ")) for p in parts):
        raise ReleaseError("Unsafe release path")
    if PurePosixPath(name).is_absolute() or any(
        re.fullmatch(r"(?i)(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", p) for p in parts
    ):
        raise ReleaseError("Unsafe release path")
    return Path(*parts)


def _version(value: str) -> tuple[int, int, int]:
    if not isinstance(value, str) or not re.fullmatch(
        r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", value
    ):
        raise ReleaseError("Version must be numeric major.minor.patch")
    return tuple(map(int, value.split(".")))


def verify_manifest(manifest: dict, signature: bytes, trusted_key: bytes) -> None:
    """Authenticate and validate a manifest; missing crypto support fails closed."""
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

        Ed25519PublicKey.from_public_bytes(trusted_key).verify(
            signature, canonical_manifest(manifest)
        )
    except Exception as exc:
        raise ReleaseError("Manifest signature verification failed") from exc
    _version(manifest.get("version"))
    files = manifest.get("files")
    if not isinstance(files, dict) or not files:
        raise ReleaseError("Empty or invalid files manifest")
    seen = set()
    for name, digest in files.items():
        _safe_path(name)
        folded = name.casefold()
        if (
            folded in seen
            or not isinstance(digest, str)
            or not re.fullmatch("[0-9a-f]{64}", digest)
        ):
            raise ReleaseError("Invalid hash or colliding paths")
        seen.add(folded)
    for name in seen:
        if any("/".join(name.split("/")[:i]) in seen for i in range(1, len(name.split("/")))):
            raise ReleaseError("File/directory collision")


def _archive_contents(package, manifest):
    seen = set()
    total = 0
    try:
        with zipfile.ZipFile(package) as archive:
            for info in archive.infolist():
                _safe_path(info.filename)
                mode = info.external_attr >> 16
                if info.is_dir() or (stat.S_IFMT(mode) not in (0, stat.S_IFREG)):
                    raise ReleaseError("Only regular files allowed")
                if info.filename in seen or info.filename not in manifest["files"]:
                    raise ReleaseError("Duplicate or unlisted file")
                seen.add(info.filename)
                total += info.file_size
                if total > 256 * 1024 * 1024:
                    raise ReleaseError("Release exceeds size limit")
                payload = archive.read(info)
                if hashlib.sha256(payload).hexdigest() != manifest["files"][info.filename]:
                    raise ReleaseError("Release hash mismatch")
                yield info.filename, payload
    except (zipfile.BadZipFile, OSError, RuntimeError) as exc:
        raise ReleaseError("Unreadable release package") from exc
    if seen != set(manifest["files"]):
        raise ReleaseError("Missing release files")


def verify_release(package: Path, manifest: dict, signature: bytes, trusted_key: bytes) -> None:
    """Verify detached signature and every ZIP member without extracting anything."""
    verify_manifest(manifest, signature, trusted_key)
    for _ in _archive_contents(package, manifest):
        pass


def _no_symlinks(path: Path) -> None:
    for item in (path, *path.parents):
        if item.is_symlink():
            raise ReleaseError("Symlink in installation path")


def _verify_tree(root: Path, manifest: dict) -> None:
    existing = {
        p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() or p.is_symlink()
    }
    if existing != set(manifest["files"]):
        raise ReleaseError("Release directory contains missing or unrelated files")
    for name, digest in manifest["files"].items():
        target = root / _safe_path(name)
        _no_symlinks(target)
        if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise ReleaseError("Release directory hash mismatch")


def activate_release(
    package: Path,
    manifest: dict,
    signature: bytes,
    trusted_key: bytes,
    *,
    releases: Path,
    validate=None,
) -> Path:
    """Verify, stage and activate; validate(staged) must raise or return False on failure.

    No downgrade escape hatch. Same version with different contents is rejected.
    Previous versions survive errors and successful updates. No personal config is touched.
    """
    verify_release(package, manifest, signature, trusted_key)
    releases = Path(releases).absolute()
    _no_symlinks(releases)
    releases.mkdir(parents=True, exist_ok=True, mode=0o700)
    pointer = releases / "current.json"
    _no_symlinks(pointer)
    if pointer.exists():
        try:
            current = json.loads(pointer.read_text(encoding="utf-8"))
            if _version(manifest["version"]) < _version(current["version"]):
                raise ReleaseError("Downgrade rejected")
        except (OSError, KeyError, json.JSONDecodeError) as exc:
            raise ReleaseError("Invalid current release pointer") from exc
    destination = releases / manifest["version"]
    _no_symlinks(destination)
    staging = Path(tempfile.mkdtemp(prefix=".staging-", dir=releases))
    temporary_pointer = None
    try:
        for name, payload in _archive_contents(package, manifest):
            target = staging / _safe_path(name)
            target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            target.write_bytes(payload)
        if validate is not None and validate(staging) is False:
            raise ReleaseError("Staged release validation failed")
        _verify_tree(staging, manifest)
        if destination.exists():
            _verify_tree(destination, manifest)
        else:
            os.rename(staging, destination)
        with tempfile.NamedTemporaryFile(dir=releases, prefix=".current-", delete=False) as handle:
            temporary_pointer = Path(handle.name)
            handle.write(
                canonical_manifest(
                    {
                        "version": manifest["version"],
                        "manifest_sha256": hashlib.sha256(canonical_manifest(manifest)).hexdigest(),
                    }
                )
            )
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_pointer, pointer)
        return destination
    finally:
        if staging.exists():
            shutil.rmtree(staging)
        if temporary_pointer is not None:
            temporary_pointer.unlink(missing_ok=True)

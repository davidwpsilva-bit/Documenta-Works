"""Offline allowlisted source release builder. Does not sign or publish releases."""

from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile


def build_release(source: Path, output: Path, version: str, supported_targets=None):
    """Build deterministic code-only ZIP + unsigned manifest; corporate signing is external.

    Only .py and .ps1 code beneath src/documenta_works is allowed. Never copies
    pilot packages, user data, reports, caches or arbitrary public-looking JSON.
    """
    if not re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", version):
        raise ValueError("Invalid release version")
    source, output = Path(source), Path(output)
    code = source / "src/documenta_works"
    if code.is_symlink() or not code.is_dir():
        raise ValueError("Missing regular source directory")
    files = []
    for path in sorted(code.rglob("*")):
        if path.is_symlink():
            raise ValueError("Symlinks forbidden in source")
        relative = path.relative_to(code)
        if any(part.startswith(".") or part == "__pycache__" for part in relative.parts):
            continue
        if path.is_file() and path.suffix in {".py", ".ps1"}:
            files.append(("documenta_works/" + relative.as_posix(), path.read_bytes()))
    if not files:
        raise ValueError("No release code")
    output.mkdir(parents=True, exist_ok=True)
    package = output / ("documenta-works-" + version + ".zip")
    manifest = {
        "version": version,
        "supported_targets": supported_targets or [],
        "files": {name: hashlib.sha256(payload).hexdigest() for name, payload in files},
    }
    with zipfile.ZipFile(package, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, payload in files:
            info = zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            archive.writestr(info, payload)
    package.with_suffix(".manifest.json").write_text(
        json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
        encoding="utf-8",
    )
    return package, manifest


def stage_package(source: Path, destination: Path) -> Path:
    """Create an isolated PEP 517 project; never builds from the pilot root."""
    import tempfile
    import shutil

    source, destination = Path(source), Path(destination)
    if destination.exists() or destination.is_symlink():
        raise ValueError("Staging destination must be new")
    with tempfile.TemporaryDirectory() as temporary:
        package, _ = build_release(source, Path(temporary), "0.0.0")
        destination.mkdir(parents=True)
        shutil.copyfile(source / "packaging/agent/pyproject.toml", destination / "pyproject.toml")
        with zipfile.ZipFile(package) as archive:
            for info in archive.infolist():
                target = destination / "src" / info.filename
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(info))
    return destination


def build_wheel(source: Path, output: Path, *, python=None) -> Path:
    """Build from disposable allowlisted staging, offline, using preinstalled backend."""
    import subprocess
    import sys
    import tempfile

    output = Path(output).absolute()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="documenta-wheel-") as temporary:
        stage = stage_package(source, Path(temporary) / "project")
        subprocess.run(
            [
                str(python or sys.executable),
                "-m",
                "pip",
                "wheel",
                "--no-build-isolation",
                "--no-deps",
                "--no-index",
                "--wheel-dir",
                str(output),
                ".",
            ],
            cwd=stage,
            check=True,
        )
    wheels = sorted(output.glob("documenta_works-*.whl"))
    if len(wheels) != 1:
        raise ValueError("Expected exactly one Documenta Works wheel; use a clean output directory")
    return wheels[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument(
        "--wheel", action="store_true", help="Also build wheel offline from isolated staging"
    )
    parser.add_argument(
        "--stage", type=Path, help="Retain an isolated source project at this new path"
    )
    args = parser.parse_args()
    package, _ = build_release(args.source, args.output, args.version)
    print(package)
    if args.stage:
        print(stage_package(args.source, args.stage))
    if args.wheel:
        print(build_wheel(args.source, args.output))

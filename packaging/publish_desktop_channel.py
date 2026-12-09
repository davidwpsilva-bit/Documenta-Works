"""Publish the manifest for installers already in a shared update folder."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("version")
    parser.add_argument("installers", nargs="+", help="Installer filenames in the directory")
    args = parser.parse_args()
    if not re.fullmatch(r"(0|[1-9][0-9]{0,5})(\.(0|[1-9][0-9]{0,5})){2}", args.version):
        parser.error("Invalid version")
    by_platform = {}
    for name in args.installers:
        platform = {".exe": "win32-x64", ".deb": "linux-x64"}.get(Path(name).suffix)
        if (not platform or platform in by_platform
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,119}", name)
                or args.version not in name):
            parser.error(f"Invalid or duplicate installer: {name}")
        artifact = args.directory / name
        if artifact.is_symlink() or not artifact.is_file():
            parser.error(f"Installer not found: {name}")
        with artifact.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        by_platform[platform] = {"file": name, "sha256": digest}
    manifest = {"schemaVersion": 1, "version": args.version, "installers": by_platform}
    temp = None
    try:
        with NamedTemporaryFile("w", encoding="utf-8", dir=args.directory, delete=False) as stream:
            temp = Path(stream.name)
            json.dump(manifest, stream, indent=2)
            stream.write("\n")
        temp.chmod(0o644)
        os.replace(temp, args.directory / "latest.json")
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


if __name__ == "__main__":
    main()

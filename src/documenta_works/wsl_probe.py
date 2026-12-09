"""Bounded, diagnostic-only Codex discovery in installed WSL distributions."""

import re
import shutil
import subprocess

# Fixed script; distribution names are separate arguments, never shell source.
# No shell startup profiles, no auth files, no model session or package install.
SCRIPT = r"""PATH="$HOME/.local/bin:$HOME/.npm-global/bin:$PATH"
if ! command -v codex >/dev/null 2>&1; then
  for nodebin in "$HOME"/.nvm/versions/node/*/bin; do
    if [ -x "$nodebin/codex" ]; then PATH="$nodebin:$PATH"; break; fi
  done
fi
export PATH
command -v codex >/dev/null 2>&1 || exit 127
exec codex --version
"""


def decode(value):
    if isinstance(value, str):
        return value.replace("\x00", "").lstrip("\ufeff")
    value = value or b""
    encoding = "utf-16-le" if b"\x00" in value else "utf-8-sig"
    return value.decode(encoding, errors="replace").lstrip("\ufeff")


def codex_version(stdout):
    match = re.search(r"(?m)^codex(?:-cli)?\s+(\d+\.\d+\.\d+)(?:\s|$)", decode(stdout))
    return match[1] if match else None


def probe_codex(runner=subprocess.run, which=shutil.which):
    result = {"status": "unavailable", "installations": [], "attempts": [], "truncated": False}
    executable = which("wsl.exe")
    if not executable:
        return result
    options = dict(
        capture_output=True, timeout=5, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
    )
    try:
        listing = runner([executable, "--list", "--quiet"], **options)
        if listing.returncode:
            result["status"] = "unverified"
            return result
        names = [name.strip() for name in decode(listing.stdout).splitlines() if name.strip()]
        names = list(
            dict.fromkeys(
                name
                for name in names
                if len(name) <= 128
                and not name.startswith("-")
                and not any(ord(c) < 32 for c in name)
            )
        )
        names = [name for name in names if name not in {"docker-desktop", "docker-desktop-data"}]
        result["truncated"] = len(names) > 4
        result["status"] = "checked"
        for name in names[:4]:
            attempt = {"distribution": name, "status": "unverified"}
            try:
                checked = runner(
                    [executable, "--distribution", name, "--exec", "/bin/sh", "-c", SCRIPT],
                    **options,
                )
                version = codex_version(checked.stdout) if checked.returncode == 0 else None
                attempt.update(
                    status="available" if version else "not_found", exitCode=checked.returncode
                )
                if version:
                    result["installations"].append({"distribution": name, "version": version})
            except (OSError, subprocess.TimeoutExpired):
                pass
            result["attempts"].append(attempt)
    except (OSError, subprocess.TimeoutExpired):
        result["status"] = "unverified"
    return result

"""Reuse an existing Chrome profile, or delegate to the existing default browser.

Read only Local State profile identifiers and account labels. Never read cookies,
password databases or tokens, never create/copy/edit a browser profile. This file
is also allowlisted into the standalone installer (standard library only).
"""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import webbrowser


def choose_profile(root, expected_account=None):
    root = Path(root)
    try:
        source = root / "Local State"
        if source.is_symlink() or source.stat().st_size > 8 * 1024 * 1024:
            return None
        profile = json.loads(source.read_text(encoding="utf-8"))["profile"]
        cache = profile.get("info_cache", {})
        active = profile.get("last_active_profiles", [])
        active = active if isinstance(active, list) else []
        last = profile.get("last_used")
        expected = expected_account.casefold() if isinstance(expected_account, str) else ""
        candidates = []
        for name, info in cache.items():
            if not re.fullmatch(r"Default|Profile [0-9]+", name) or not isinstance(info, dict):
                continue
            directory = root / name
            if directory.is_symlink() or not directory.is_dir():
                continue
            email = info.get("user_name", "")
            email = email.casefold() if isinstance(email, str) else ""
            rank = (
                bool(expected and email == expected),
                email.endswith("@dati.com.br"),
                name in active,
                name == last,
            )
            if any(rank):
                candidates.append((rank, name))
        # Preserve cache order for equivalent candidates; it is not evidence of
        # a currently open window. last_active_profiles is only a recent hint.
        return max(candidates, key=lambda value: value[0])[1] if candidates else None
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        return None


def chrome_installations():
    home = Path.home()
    env = os.environ
    if sys.platform == "win32":
        local = Path(env.get("LOCALAPPDATA", home / "AppData/Local"))
        root = local / "Google/Chrome/User Data"
        executables = [local / "Google/Chrome/Application/chrome.exe"]
        for key in ("PROGRAMFILES", "PROGRAMFILES(X86)"):
            if env.get(key):
                executables.append(Path(env[key]) / "Google/Chrome/Application/chrome.exe")
        found = shutil.which("chrome.exe")
        if found:
            executables.append(Path(found))
        return [(str(exe), root) for exe in executables if exe.is_file() and root.is_dir()]
    if sys.platform == "darwin":
        root = home / "Library/Application Support/Google/Chrome"
        executables = [
            Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
            home / "Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        ]
        return [(str(exe), root) for exe in executables if exe.is_file() and root.is_dir()]
    config = Path(env.get("CHROME_CONFIG_HOME") or env.get("XDG_CONFIG_HOME") or home / ".config")
    for name, dirname in (
        ("google-chrome", "google-chrome"),
        ("google-chrome-stable", "google-chrome"),
        ("chromium", "chromium"),
        ("chromium-browser", "chromium"),
    ):
        exe, root = shutil.which(name), config / dirname
        if exe and root.is_dir():
            return [(exe, root)]
    return []


def open_browser(url, expected_account=None):
    for executable, root in chrome_installations():
        profile = choose_profile(root, expected_account)
        if profile:
            try:
                subprocess.Popen(
                    [executable, "--profile-directory=" + profile, "--new-tab", url],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                return True
            except OSError:
                continue
    return webbrowser.open(url, new=0, autoraise=True)

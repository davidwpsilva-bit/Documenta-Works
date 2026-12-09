"""Synthetic Chrome profile metadata only. Never inspect the real browser."""

import json

import pytest


def state(tmp_path, entries, active=(), last="Default"):
    root = tmp_path / "Chrome com acentuação" / "User Data"
    root.mkdir(parents=True)
    for name in entries:
        if name == "Default" or name.startswith("Profile "):
            (root / name).mkdir(exist_ok=True)
    (root / "Local State").write_text(
        json.dumps(
            {
                "profile": {
                    "info_cache": entries,
                    "last_active_profiles": list(active),
                    "last_used": last,
                }
            }
        )
    )
    return root


def test_corporate_profile_beats_last_personal_profile(tmp_path):
    from documenta_works.browser_launcher import choose_profile

    root = state(
        tmp_path,
        {
            "Default": {"user_name": "personal@example.invalid"},
            "Profile 2": {"user_name": "person@dati.com.br"},
        },
    )
    assert choose_profile(root) == "Profile 2"


def test_exact_email_beats_other_corporate_and_preserves_local_state(tmp_path):
    from documenta_works.browser_launcher import choose_profile

    root = state(
        tmp_path,
        {
            "Profile 2": {"user_name": "other@dati.com.br"},
            "Profile 3": {"user_name": "PERSON@DATI.COM.BR"},
        },
        active=["Profile 2"],
    )
    before = (root / "Local State").read_bytes()
    assert choose_profile(root, "person@dati.com.br") == "Profile 3"
    assert before == (root / "Local State").read_bytes()


def test_recent_active_profile_breaks_corporate_tie(tmp_path):
    from documenta_works.browser_launcher import choose_profile

    root = state(
        tmp_path,
        {
            "Profile 1": {"user_name": "one@dati.com.br"},
            "Profile 2": {"user_name": "two@dati.com.br"},
        },
        active=["Profile 2"],
    )
    assert choose_profile(root) == "Profile 2"


@pytest.mark.parametrize(
    "entries",
    [
        {"../outside": {"user_name": "x@dati.com.br"}},
        {"--incognito": {"user_name": "x@dati.com.br"}},
        {"Profile 9": {"user_name": "x@dati.com.br.evil.invalid"}},
    ],
)
def test_invalid_or_missing_profiles_not_used(tmp_path, entries):
    from documenta_works.browser_launcher import choose_profile

    root = state(tmp_path, entries)
    if (root / "Profile 9").exists():
        (root / "Profile 9").rmdir()
    assert choose_profile(root) is None


def test_reuses_existing_profile_without_temporary_directory_or_shell(tmp_path, monkeypatch):
    from documenta_works import browser_launcher as browser

    root = state(tmp_path, {"Profile 4": {"user_name": "x@dati.com.br"}})
    monkeypatch.setattr(browser, "chrome_installations", lambda: [("chrome", root)])
    calls = []
    monkeypatch.setattr(browser.subprocess, "Popen", lambda args, **kw: calls.append((args, kw)))
    assert browser.open_browser("https://accounts.google.com/test") is True
    args, kw = calls[0]
    assert args == [
        "chrome",
        "--profile-directory=Profile 4",
        "--new-tab",
        "https://accounts.google.com/test",
    ]
    assert not kw.get("shell")
    assert "user-data-dir" not in str(args)


def test_missing_chrome_uses_existing_default_browser(monkeypatch):
    from documenta_works import browser_launcher as browser

    monkeypatch.setattr(browser, "chrome_installations", lambda: [])
    calls = []
    monkeypatch.setattr(
        browser.webbrowser, "open", lambda url, **kw: calls.append((url, kw)) or True
    )
    assert browser.open_browser("http://127.0.0.1:1234/example/")
    assert calls[0][1]["new"] == 0


def test_corrupt_metadata_and_process_failure_fall_back(tmp_path, monkeypatch):
    from documenta_works import browser_launcher as browser

    root = state(tmp_path, {"Default": {"user_name": "x@dati.com.br"}})
    (root / "Local State").write_text("invalid")
    assert browser.choose_profile(root) is None
    (root / "Local State").write_text(
        json.dumps({"profile": {"info_cache": {"Default": {"user_name": "x@dati.com.br"}}}})
    )
    monkeypatch.setattr(browser, "chrome_installations", lambda: [("chrome", root)])

    def fail(*args, **kwargs):
        raise OSError("synthetic")

    monkeypatch.setattr(browser.subprocess, "Popen", fail)
    monkeypatch.setattr(browser.webbrowser, "open", lambda *a, **kw: True)
    assert browser.open_browser("https://accounts.google.com/test")


@pytest.mark.parametrize("platform", ["win32", "linux", "darwin"])
def test_platform_routes_only_use_existing_chrome_roots(tmp_path, monkeypatch, platform):
    from documenta_works import browser_launcher as browser

    monkeypatch.setattr(browser.sys, "platform", platform)
    monkeypatch.setattr(browser.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(
        browser.os,
        "environ",
        {"LOCALAPPDATA": str(tmp_path / "Local"), "PROGRAMFILES": str(tmp_path / "Programs")},
    )
    monkeypatch.setattr(
        browser.shutil,
        "which",
        lambda name: "/synthetic/chrome" if name == "google-chrome" else None,
    )
    if platform == "win32":
        root = tmp_path / "Local/Google/Chrome/User Data"
        executable = tmp_path / "Local/Google/Chrome/Application/chrome.exe"
    elif platform == "darwin":
        root = tmp_path / "Library/Application Support/Google/Chrome"
        executable = tmp_path / "Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    else:
        root = tmp_path / ".config/google-chrome"
        executable = None
    root.mkdir(parents=True)
    if executable:
        executable.parent.mkdir(parents=True, exist_ok=True)
        executable.touch()
    assert browser.chrome_installations()

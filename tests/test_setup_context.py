"""Agent hints are optional form defaults, never authorization or secrets."""

import json
import pytest


def context_file(tmp_path, data, name="documenta-works-setup.json"):
    path = tmp_path / name
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_context_prefills_without_google_or_changing_existing_config(tmp_path):
    from documenta_works.setup_context import load_context
    from documenta_works.browser_setup import SetupController
    from documenta_works.paths import resolve_paths

    path = context_file(
        tmp_path,
        {
            "schemaVersion": 1,
            "assistant": "codex",
            "expectedEmail": "person@example.invalid",
            "driveRoot": "https://drive.google.com/drive/folders/synthetic-root",
        },
    )
    defaults = load_context(path)
    controller = SetupController(
        resolve_paths(tmp_path / "Usuário com espaços á", "linux"), defaults=defaults
    )
    assert controller.status()["setupDefaults"] == defaults
    assert controller.api is None and not controller.busy
    assert not (controller.paths.config / "config.json").exists()


@pytest.mark.parametrize(
    "extra",
    [
        {"token": "PRIVATE_SENTINEL"},
        {"client_secret": "PRIVATE_SENTINEL"},
        {"command": "arbitrary"},
        {"assistant": "other"},
        {"expectedEmail": "bad\nmail"},
        {"driveRoot": "https://attacker.invalid/folders/id"},
        {"schemaVersion": True},
    ],
)
def test_invalid_or_secret_fields_fail_without_exposing_values(tmp_path, extra):
    from documenta_works.setup_context import load_context

    path = context_file(tmp_path, {"schemaVersion": 1, **extra})
    with pytest.raises(ValueError) as error:
        load_context(path, consume=True)
    assert "PRIVATE_SENTINEL" not in str(error.value)
    assert path.exists()


def test_successful_consumption_only_removes_recognized_regular_file(tmp_path):
    from documenta_works.setup_context import load_context

    path = context_file(tmp_path, {"schemaVersion": 1, "assistant": "claude-code"})
    assert load_context(path, consume=True) == {"assistant": "claude-code"}
    assert not path.exists()
    other = context_file(tmp_path, {"schemaVersion": 1}, "personal.json")
    with pytest.raises(ValueError):
        load_context(other, consume=True)
    assert other.exists()


def test_large_or_symlink_context_refused(tmp_path):
    from documenta_works.setup_context import load_context

    path = context_file(tmp_path, {"schemaVersion": 1, "expectedEmail": "x" * 9000})
    with pytest.raises(ValueError):
        load_context(path)
    path.unlink()
    target = context_file(tmp_path, {"schemaVersion": 1}, "original.json")
    path.symlink_to(target)
    with pytest.raises(ValueError):
        load_context(path, consume=True)
    assert target.exists()


def test_cli_passes_context_path_without_values(monkeypatch, tmp_path):
    from documenta_works.cli import main

    calls = []
    monkeypatch.setattr(
        "documenta_works.browser_setup.main", lambda args: calls.append(args) or 130
    )
    path = tmp_path / "contexto com acentuação.json"
    assert main(["setup-web", "--context", str(path)]) == 130
    assert calls == [["--context", str(path)]]

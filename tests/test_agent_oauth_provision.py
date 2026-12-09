import json
from pathlib import Path

import pytest

from documenta_works.oauth_provision import import_client, read_client, normalize_path
from documenta_works.paths import resolve_paths

CLIENT = {
    "installed": {
        "client_id": "synthetic-public-client",
        "client_secret": "SYNTHETIC_DESKTOP_CONFIG",
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
    }
}


def test_import_once_and_preserve_existing(tmp_path):
    source = tmp_path / "Configuração aprovada.json"
    source.write_text(json.dumps(CLIENT))
    paths = resolve_paths(tmp_path / "Usuário Teste", "linux")
    assert import_client(source, paths)["status"] == "imported"
    target = paths.config / "google-oauth-client.json"
    before = target.read_bytes()
    assert import_client(source, paths)["status"] == "already_configured"
    other = {"installed": dict(CLIENT["installed"], client_id="another-client")}
    source.write_text(json.dumps(other))
    assert import_client(source, paths)["status"] == "existing_preserved"
    assert target.read_bytes() == before


@pytest.mark.parametrize(
    "invalid",
    [
        {"token": "PRIVATE_SENTINEL"},
        {"type": "service_account", "private_key": "PRIVATE_SENTINEL"},
        {"web": CLIENT["installed"]},
        dict(CLIENT, refresh_token="PRIVATE_SENTINEL"),
        {"installed": dict(CLIENT["installed"], token_uri="https://invalid.test")},
        {"installed": dict(CLIENT["installed"], refresh_token="PRIVATE_SENTINEL")},
    ],
)
def test_no_user_tokens_or_wrong_client_accepted(tmp_path, invalid):
    file = tmp_path / "invalid.json"
    file.write_text(json.dumps(invalid))
    with pytest.raises(ValueError) as error:
        read_client(file)
    assert "PRIVATE_SENTINEL" not in str(error.value)


def test_symlink_refused(tmp_path):
    source = tmp_path / "source.json"
    source.write_text(json.dumps(CLIENT))
    link = tmp_path / "link.json"
    link.symlink_to(source)
    with pytest.raises(ValueError):
        read_client(link)


def test_quoted_path_and_environment_expansion(tmp_path, monkeypatch):
    monkeypatch.setenv("DW_CONFIG_TEST", str(tmp_path))
    assert normalize_path('"$DW_CONFIG_TEST/Configuração.json"') == tmp_path / "Configuração.json"


def test_bundle_company_configuration(tmp_path):
    import importlib.util

    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location(
        "builder", root / "tools/build_installer_bundle.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    wheel = tmp_path / "synthetic.whl"
    wheel.write_bytes(b"synthetic")
    source = tmp_path / "client.json"
    source.write_text(json.dumps(CLIENT))
    bundle = module.build_bundle(root, tmp_path / "bundle", wheel, oauth_client=source)
    checks = json.loads((bundle / "checksums.json").read_text())
    assert "oauth/google-oauth-client.json" in checks
    assert read_client(bundle / "oauth/google-oauth-client.json") == CLIENT


def test_company_packager_includes_only_manifest_files(tmp_path):
    import importlib.util
    import hashlib
    import zipfile

    root = Path(__file__).resolve().parents[1]

    def module(name, path):
        spec = importlib.util.spec_from_file_location(name, path)
        result = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(result)
        return result

    builder = module("bundle_company", root / "tools/build_installer_bundle.py")
    packager = module("packager", root / "scripts/prepare_company_package.py")
    wheel = tmp_path / "synthetic.whl"
    wheel.write_bytes(b"synthetic")
    bundle = builder.build_bundle(root, tmp_path / "bundle", wheel)
    (bundle / "DO-NOT-COPY.json").write_text("PRIVATE_SENTINEL")
    oauth = tmp_path / "approved.json"
    oauth.write_text(json.dumps(CLIENT))
    output = tmp_path / "company.zip"
    packager.prepare(oauth, output, bundle)
    with zipfile.ZipFile(output) as archive:
        assert "DO-NOT-COPY.json" not in archive.namelist()
        checks = json.loads(archive.read("checksums.json"))
        assert "oauth/google-oauth-client.json" in checks
        assert all(hashlib.sha256(archive.read(n)).hexdigest() == h for n, h in checks.items())
    before = output.read_bytes()
    with pytest.raises(FileExistsError):
        packager.prepare(oauth, output, bundle)
    assert output.read_bytes() == before
    (bundle / "bootstrap_install.py").write_text("tampered")
    with pytest.raises(ValueError):
        packager.prepare(oauth, tmp_path / "other.zip", bundle)


def test_auto_selects_only_compatible_cli(tmp_path, monkeypatch):
    from documenta_works.wizard import run_setup

    monkeypatch.setattr(
        "documenta_works.assistants.detect_assistants",
        lambda: {"kiro": True, "codex": False, "claude-code": True},
    )
    seen = []

    def inspect(**kw):
        seen.append(kw["assistant"])
        return {"blockers": ["incompatible"] if kw["assistant"] == "kiro" else []}

    monkeypatch.setattr("documenta_works.preflight.inspect_environment", inspect)
    prompts = []

    def answer(prompt):
        if prompts:
            raise EOFError()
        prompts.append(prompt)
        return ""

    assert run_setup(answer, lambda _: None, resolve_paths(tmp_path, "linux")) == 130
    assert seen[-1] == "claude-code"
    assert not any("Qual IA" in p for p in prompts)

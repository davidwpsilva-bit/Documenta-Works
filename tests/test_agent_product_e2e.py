import importlib.util
import json
import subprocess
from pathlib import Path
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from documenta_works import __version__
from documenta_works.paths import resolve_paths, context_key
from documenta_works.bootstrap import install_update, active_release, uninstall_owned
from documenta_works.release import canonical_manifest, ReleaseError
from documenta_works.wizard import run_setup
from documenta_works.profiles import install_profile

ROOT = Path(__file__).resolve().parents[1]


def test_update_rejects_concurrent_operation(tmp_path):
    paths = resolve_paths(tmp_path / "home", "linux")
    paths.releases.mkdir(parents=True)
    lock = paths.releases / ".update.lock"
    lock.write_text("busy")
    with pytest.raises(RuntimeError, match="operação"):
        install_update(Path("absent"), Path("absent"), Path("absent"), Path("absent"), paths)
    assert lock.read_text() == "busy"


def test_uninstall_preserves_launcher_owned_by_other_app(tmp_path):
    import hashlib

    paths = resolve_paths(tmp_path / "home", "linux")
    paths.launcher.parent.mkdir(parents=True)
    paths.launcher.write_text("personal launcher")
    paths.config.mkdir(parents=True)
    (paths.config / "install.json").write_text(
        json.dumps(
            {
                "owner": "other-app",
                "launcher_sha256": hashlib.sha256(paths.launcher.read_bytes()).hexdigest(),
            }
        )
    )
    uninstall_owned(paths)
    assert paths.launcher.read_text() == "personal launcher"


def test_both_entrypoints_select_updated_release_and_block_corruption(tmp_path):
    import os
    import sys
    import shutil

    source = tmp_path / "source"
    shutil.copytree(
        ROOT / "src/documenta_works",
        source / "src/documenta_works",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    code = source / "src/documenta_works"
    (code / "cli.py").write_text(
        'def main(argv=None):\n    print("UPDATED_SYNTHETIC_CLI")\n    return 0\n'
    )
    with (code / "mcp_server.py").open("a") as file:
        file.write('\ndef main():\n    print("UPDATED_SYNTHETIC_MCP")\n')
    spec = importlib.util.spec_from_file_location(
        "builder_dispatch", ROOT / "tools/build_agent_release.py"
    )
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    package, manifest = builder.build_release(source, tmp_path / "packages", __version__)
    private = Ed25519PrivateKey.generate()
    sig = tmp_path / "sig"
    sig.write_bytes(private.sign(canonical_manifest(manifest)))
    key = tmp_path / "key"
    key.write_bytes(private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))
    home = tmp_path / "home"
    paths = resolve_paths(home, "linux")
    directory = install_update(package, package.with_suffix(".manifest.json"), sig, key, paths)
    # Use source bootstrap for this test; installed-wheel -I E2E is recorded separately.
    env = dict(os.environ, HOME=str(home), PYTHONPATH=str(ROOT / "src"))
    for args, expected in (([], "UPDATED_SYNTHETIC_CLI"), (["mcp"], "UPDATED_SYNTHETIC_MCP")):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "documenta_works.bootstrap", *args],
            env=env,
            capture_output=True,
            text=True,
            timeout=20,
        )
        assert result.returncode == 0 and expected in result.stdout
    (directory / "documenta_works/cli.py").write_text("corrupted")
    for args in ([], ["mcp"]):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "documenta_works.bootstrap", *args],
            env=env,
            capture_output=True,
            text=True,
            timeout=20,
        )
        assert result.returncode == 1 and "bloqueada" in result.stderr


def test_signed_update_dispatch_and_failed_update_preserves_active(tmp_path):
    spec = importlib.util.spec_from_file_location("builder", ROOT / "tools/build_agent_release.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    package, manifest = builder.build_release(ROOT, tmp_path / "packages", __version__)
    private = Ed25519PrivateKey.generate()
    signature = tmp_path / "manifest.sig"
    signature.write_bytes(private.sign(canonical_manifest(manifest)))
    trusted = tmp_path / "trusted.pub"
    trusted.write_bytes(private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))
    paths = resolve_paths(tmp_path / "Usuário á", "linux")
    directory = install_update(
        package, package.with_suffix(".manifest.json"), signature, trusted, paths
    )
    assert active_release(paths) == directory
    previous = (paths.releases / "current.json").read_bytes()
    # Corruption is rejected before pointer activation, even with an unchanged signed manifest.
    package.write_bytes(b"corrupt")
    with pytest.raises(ReleaseError):
        install_update(package, package.with_suffix(".manifest.json"), signature, trusted, paths)
    assert (paths.releases / "current.json").read_bytes() == previous


def test_uninstall_keeps_personal_profile_and_data(tmp_path):
    paths = resolve_paths(tmp_path, "linux")
    target = paths.config / "workspace/.kiro/agents/documenta-works.json"
    install_profile(target, {"name": "documenta-works"})
    target.write_text('{"personal":true}')
    data = paths.data / "keep.txt"
    data.parent.mkdir(parents=True)
    data.write_text("my data")
    result = uninstall_owned(paths)
    assert result["preserved"] and target.exists() and data.exists()


def test_rejected_same_version_preserves_receipt(tmp_path):
    import hashlib
    import zipfile

    private = Ed25519PrivateKey.generate()
    trusted = tmp_path / "key"
    trusted.write_bytes(private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))
    paths = resolve_paths(tmp_path / "home", "linux")
    paths.releases.mkdir(parents=True)
    # Establish an existing valid receipt; conflicting signed content must never replace it.
    receipt = paths.releases / "receipts/0.2.1.json"
    receipt.parent.mkdir()
    receipt.write_text(
        json.dumps(
            {"manifest": {"version": "0.2.1", "files": {"documenta_works/__init__.py": "0" * 64}}}
        )
    )
    old = receipt.read_bytes()
    payload = b"__version__='0.2.1'"
    package = tmp_path / "pkg.zip"
    with zipfile.ZipFile(package, "w") as z:
        z.writestr("documenta_works/__init__.py", payload)
    manifest = {
        "version": "0.2.1",
        "files": {"documenta_works/__init__.py": hashlib.sha256(payload).hexdigest()},
    }
    mf = tmp_path / "manifest.json"
    mf.write_text(json.dumps(manifest))
    sig = tmp_path / "sig"
    sig.write_bytes(private.sign(canonical_manifest(manifest)))
    with pytest.raises(ReleaseError):
        install_update(package, mf, sig, trusted, paths)
    assert receipt.read_bytes() == old


def test_mcp_entry_dispatches_through_bootstrap(monkeypatch):
    from documenta_works import bootstrap

    calls = []
    monkeypatch.setattr(bootstrap, "main", lambda: calls.append(list(__import__("sys").argv)))
    monkeypatch.setattr("sys.argv", ["documenta-works-mcp", "--config", "example.json"])
    bootstrap.mcp_main()
    assert calls[0][1:] == ["mcp", "--config", "example.json"]


def test_nine_stage_wizard_with_synthetic_google(tmp_path, monkeypatch):
    from test_agent_sync_access import FakeDrive

    class Vault:
        def put(self, *args):
            pass

    paths = resolve_paths(tmp_path / "Usuário á", "linux")
    oauth = tmp_path / "OAuth desktop.json"
    from test_agent_oauth import CONFIG
    oauth.write_text(json.dumps(CONFIG))
    monkeypatch.setattr(
        "documenta_works.preflight.inspect_environment",
        lambda **kw: {"kiro_version": "2.20.1", "blockers": []},
    )
    monkeypatch.setattr("documenta_works.vault.SecureVault", Vault)
    monkeypatch.setattr(
        "documenta_works.oauth.authenticate",
        lambda *a, **k: {"account_id": "account-a", "credential_ref": "fake"},
    )
    monkeypatch.setattr("documenta_works.oauth.load_credentials", lambda *a: object())
    monkeypatch.setattr("documenta_works.drive.DriveClient", lambda *a, **kw: FakeDrive())
    monkeypatch.setattr("documenta_works.profiles.validate_profile", lambda *a, **k: True)
    monkeypatch.setattr("documenta_works.doctor.probe_mcp", lambda **k: {"ok": True})
    monkeypatch.setattr(
        "documenta_works.wizard.subprocess.run",
        lambda *a, **k: subprocess.CompletedProcess(a, 0, "", ""),
    )

    prompt_count = 0

    def answer(prompt):
        nonlocal prompt_count
        prompt_count += 1
        if prompt_count > 30:
            raise KeyboardInterrupt()
        if "Caminho" in prompt:
            return str(oauth)
        if "esperada" in prompt:
            return "user@example.test"
        if "Link ou" in prompt:
            return "root"
        return ""

    messages = []
    assert run_setup(answer, messages.append, paths) == 0
    assert len([x for x in messages if x.startswith("[")]) == 9
    config = json.loads((paths.config / "config.json").read_text())
    assert config["account_id"] == "account-a"
    assert (
        paths.data / "contexts" / context_key("account-a", "root") / "inventory_latest.json"
    ).exists()
    assert not (tmp_path / ".kiro").exists()

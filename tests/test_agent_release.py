import hashlib
import json
import zipfile
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from documenta_works.release import verify_release, activate_release, ReleaseError


def bundle(tmp_path, version="1.0.0", entries=None):
    entries = entries or [("documenta_works/main.py", b"safe")]
    package = tmp_path / (version + ".zip")
    with zipfile.ZipFile(package, "w") as z:
        for name, data in entries:
            z.writestr(name, data)
    manifest = {
        "version": version,
        "supported_targets": ["test"],
        "files": {name: hashlib.sha256(data).hexdigest() for name, data in entries},
    }
    key = Ed25519PrivateKey.generate()
    signature = key.sign(
        json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    )
    public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return package, manifest, signature, public


def test_verify_and_repeat_install(tmp_path):
    args = bundle(tmp_path)
    verify_release(*args)
    root = tmp_path / "install"
    first = activate_release(*args, releases=root)
    assert activate_release(*args, releases=root) == first
    assert (first / "documenta_works/main.py").read_bytes() == b"safe"


def test_signature_hash_and_unlisted_rejected(tmp_path):
    package, manifest, signature, public = bundle(tmp_path)
    with pytest.raises(ReleaseError):
        verify_release(package, manifest, b"x" * 64, public)
    with zipfile.ZipFile(package, "a") as z:
        z.writestr("extra", b"bad")
    with pytest.raises(ReleaseError):
        verify_release(package, manifest, signature, public)


@pytest.mark.parametrize("name", ["../escape", "/absolute", "C:/escape", "a\\b", "a/../b", "a//b"])
def test_malicious_paths(tmp_path, name):
    with pytest.raises(ReleaseError):
        verify_release(*bundle(tmp_path, entries=[(name, b"bad")]))


def test_symlink_and_duplicate(tmp_path):
    args = bundle(tmp_path)
    with zipfile.ZipFile(args[0], "a") as z:
        info = zipfile.ZipInfo("link")
        info.external_attr = 0o120777 << 16
        z.writestr(info, "outside")
    with pytest.raises(ReleaseError):
        verify_release(*args)
    args = bundle(tmp_path)
    with pytest.warns(UserWarning), zipfile.ZipFile(args[0], "a") as z:
        z.writestr("documenta_works/main.py", b"safe")
    with pytest.raises(ReleaseError):
        verify_release(*args)


def test_interrupted_update_and_downgrade(tmp_path):
    root = tmp_path / "releases"
    first = activate_release(*bundle(tmp_path), releases=root)
    old_pointer = (root / "current.json").read_bytes()

    def interrupted(path):
        raise InterruptedError("cancelled")

    with pytest.raises(InterruptedError):
        activate_release(*bundle(tmp_path, "2.0.0"), releases=root, validate=interrupted)
    assert (root / "current.json").read_bytes() == old_pointer
    assert first.exists()
    with pytest.raises(ReleaseError):
        activate_release(*bundle(tmp_path, "0.9.0"), releases=root)


def test_build_allowlist(tmp_path):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "builder", Path(__file__).parents[1] / "tools/build_agent_release.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    source = tmp_path / "source"
    (source / "src/documenta_works").mkdir(parents=True)
    (source / "src/documenta_works/__init__.py").write_text("")
    (source / "src/documenta_works/private.json").write_text("TOKEN_SENTINEL")
    (source / "src/smart_folder").mkdir()
    (source / "src/smart_folder/inventory.json").write_text("CLIENT_SENTINEL")
    package, manifest = module.build_release(source, tmp_path / "out", "1.0.0")
    with zipfile.ZipFile(package) as z:
        assert z.namelist() == ["documenta_works/__init__.py"]
    assert set(manifest["files"]) == {"documenta_works/__init__.py"}


def test_wrong_hash_signed_manifest_rejected(tmp_path):
    package, manifest, _, _ = bundle(tmp_path)
    manifest["files"]["documenta_works/main.py"] = "0" * 64
    key = Ed25519PrivateKey.generate()
    signature = key.sign(
        json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    )
    public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    with pytest.raises(ReleaseError, match="hash"):
        verify_release(package, manifest, signature, public)


def test_staging_for_packaging_has_own_metadata(tmp_path):
    import importlib.util

    source = Path(__file__).parents[1]
    spec = importlib.util.spec_from_file_location(
        "builder", source / "tools/build_agent_release.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    stage = module.stage_package(source, tmp_path / "package")
    import tomllib

    metadata = tomllib.loads((stage / "pyproject.toml").read_text())
    assert metadata["project"]["scripts"] == {
        "documenta-works": "documenta_works.bootstrap:main",
        "documenta-works-mcp": "documenta_works.bootstrap:mcp_main",
    }
    assert {p.name for p in (stage / "src").iterdir()} == {"documenta_works"}
    assert not list(stage.rglob("*.json"))


def test_installation_symlink_ancestor_rejected(tmp_path):
    args = bundle(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    link = tmp_path / "link"
    link.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ReleaseError):
        activate_release(*args, releases=link / "releases")
    assert not list(outside.iterdir())


@pytest.mark.parametrize(
    "name", ["file?.py", "file*.py", "file|pipe", "newline\n.py", "CON.txt", "a./file"]
)
def test_cross_platform_invalid_paths(tmp_path, name):
    with pytest.raises(ReleaseError):
        verify_release(*bundle(tmp_path, entries=[(name, b"bad")]))


def test_validation_cannot_activate_modified_staging(tmp_path):
    args = bundle(tmp_path)
    root = tmp_path / "releases"

    def changed(staged):
        (staged / "documenta_works/main.py").write_text("changed")

    with pytest.raises(ReleaseError):
        activate_release(*args, releases=root, validate=changed)
    assert not (root / "current.json").exists()


def test_build_wheel_command_is_offline_and_staged(tmp_path, monkeypatch):
    import importlib.util
    import subprocess

    source = Path(__file__).parents[1]
    spec = importlib.util.spec_from_file_location(
        "builder", source / "tools/build_agent_release.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    commands = []

    def fake_run(command, **kwargs):
        commands.append((command, kwargs))
        out = Path(command[command.index("--wheel-dir") + 1])
        out.mkdir(parents=True, exist_ok=True)
        (out / "documenta_works-0.1.0-py3-none-any.whl").write_bytes(b"wheel")

    monkeypatch.setattr(subprocess, "run", fake_run)
    wheel = module.build_wheel(source, tmp_path / "out")
    assert wheel.name.endswith(".whl")
    command, kwargs = commands[0]
    assert "--no-build-isolation" in command and "--no-deps" in command and "--no-index" in command
    assert Path(kwargs["cwd"]) != source

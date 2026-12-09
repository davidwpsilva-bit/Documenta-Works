import importlib.util
import json
from pathlib import Path
import pytest
import hashlib
from types import SimpleNamespace
from contextlib import nullcontext


@pytest.mark.parametrize("same_version", [False, True])
def test_panel_tracks_actual_installation_steps(installer, install_env, tmp_path, same_version):
    e = install_env
    e.existing(installer.VERSION if same_version else "0.1.0")
    stages, skipped = [], []
    panel = SimpleNamespace(
        enabled=False,
        step=lambda i, m=None: stages.append(i),
        skip=skipped.append,
        paused=nullcontext,
        warning=lambda i: None,
    )
    assert (
        installer.install(
            tmp_path, home=e.home, input_fn=lambda _: "s", output_fn=lambda _: None, progress=panel
        )
        == 0
    )
    assert stages == ([1, 4, 6] if same_version else [1, 2, 3, 4, 5, 6])
    assert 7 in skipped


@pytest.mark.parametrize("same_version", [False, True])
def test_corporate_oauth_is_imported_on_install_and_repeat(
    installer, install_env, tmp_path, same_version
):
    e = install_env
    e.existing(installer.VERSION if same_version else "0.1.0")
    source = tmp_path / "oauth/google-oauth-client.json"
    source.parent.mkdir()
    source.write_text("synthetic; subprocess mocked")
    assert (
        installer.install(tmp_path, home=e.home, input_fn=lambda _: "s", output_fn=lambda _: None)
        == 0
    )
    imported = [args for args in e.calls if "import-oauth" in args]
    assert len(imported) == 1 and imported[0][-1] == str(source)
    assert not any(args[-1] == "setup" for args in e.calls)


@pytest.fixture(params=["linux", "win32"])
def install_env(installer, tmp_path, monkeypatch, request):
    home = tmp_path / "Usuário teste"
    windows = request.param == "win32"
    monkeypatch.setattr(
        installer, "sys", SimpleNamespace(platform=request.param, version_info=(3, 12))
    )
    base = home / ("AppData/Local/DocumentaWorks" if windows else ".local/share/documenta-works")
    config = base / "config" if windows else home / ".config/documenta-works"
    launcher = base / "bin/documenta-works.cmd" if windows else home / ".local/bin/documenta-works"
    calls = []
    wheel = tmp_path / "package.whl"
    wheel.write_bytes(b"fixture")
    monkeypatch.setattr(installer, "verify_bundle", lambda _: wheel)

    def create(self, path):
        directory = path / ("Scripts" if windows else "bin")
        directory.mkdir()
        (directory / ("python.exe" if windows else "python")).write_text("synthetic python")

    monkeypatch.setattr(installer.venv.EnvBuilder, "create", create)

    def run(args, **kw):
        calls.append(args)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(
        installer, "subprocess", SimpleNamespace(run=run, call=lambda a: run(a).returncode)
    )

    def existing(version):
        config.mkdir(parents=True, exist_ok=True)
        runtime = base / "runtimes" / (version + "-old")
        runtime.mkdir(parents=True)
        (runtime / ".documenta-owned").write_text("documenta-works:" + version)
        directory = runtime / ("Scripts" if windows else "bin")
        directory.mkdir()
        (directory / ("python.exe" if windows else "python")).write_text("old python")
        launcher.parent.mkdir(parents=True)
        launcher.write_text("old launcher")
        (config / "install.json").write_text(
            json.dumps(
                {
                    "owner": "documenta-works",
                    "version": version,
                    "runtime": str(runtime),
                    "launcher_sha256": hashlib.sha256(launcher.read_bytes()).hexdigest(),
                }
            )
        )
        (config / "config.json").write_text("existing account configuration")
        return runtime

    return SimpleNamespace(
        home=home, config=config, launcher=launcher, calls=calls, existing=existing
    )


def test_update_preserves_context_and_does_not_setup(installer, install_env, tmp_path):
    e = install_env
    runtime = e.existing("0.1.0")
    assert (
        installer.install(tmp_path, home=e.home, input_fn=lambda _: "s", output_fn=lambda _: None)
        == 0
    )
    assert not any(a[-1] == "setup" for a in e.calls)
    assert any(a[-1] == "auto-install" for a in e.calls)
    assert (e.config / "config.json").read_text() == "existing account configuration"
    assert runtime.exists()
    assert json.loads((e.config / "install.json").read_text())["previous_runtime"] == str(runtime)


def test_same_version_skips_pip_and_setup(installer, install_env, tmp_path):
    e = install_env
    e.existing(installer.VERSION)
    before = (e.config / "install.json").read_bytes()
    assert (
        installer.install(tmp_path, home=e.home, input_fn=lambda _: "s", output_fn=lambda _: None)
        == 0
    )
    assert not any("pip" in a or a[-1] == "setup" for a in e.calls)
    assert (e.config / "install.json").read_bytes() == before
    assert e.launcher.read_text() == "old launcher"


def test_downgrade_rejected_before_mutation(installer, install_env, tmp_path):
    e = install_env
    e.existing("99.0.0")
    with pytest.raises(ValueError, match="antiga"):
        installer.install(tmp_path, home=e.home, input_fn=lambda _: "s", output_fn=lambda _: None)
    assert e.launcher.read_text() == "old launcher"
    assert not e.calls


def test_failed_update_keeps_launcher_and_receipt(installer, install_env, tmp_path):
    e = install_env
    e.existing("0.1.0")
    receipt = (e.config / "install.json").read_bytes()

    def failed(*a, **k):
        raise OSError("offline")

    installer.subprocess.run = failed
    with pytest.raises(OSError):
        installer.install(tmp_path, home=e.home, input_fn=lambda _: "s", output_fn=lambda _: None)
    assert e.launcher.read_text() == "old launcher"
    assert (e.config / "install.json").read_bytes() == receipt
    assert sorted(
        (
            e.home
            / (
                "AppData/Local/DocumentaWorks/runtimes"
                if installer.sys.platform == "win32"
                else ".local/share/documenta-works/runtimes"
            )
        ).iterdir()
    ) == [Path(json.loads(receipt)["runtime"])]


@pytest.mark.parametrize("failure", [OSError("offline"), KeyboardInterrupt()])
def test_prepare_failure_removes_only_new_runtime(
    installer, install_env, tmp_path, monkeypatch, failure
):
    e = install_env
    previous = e.existing("0.1.0")
    unrelated = previous.parent / "other-app"
    unrelated.mkdir()
    (unrelated / "personal.txt").write_text("preserve")

    def fail(self, path):
        (path / "partial").write_text("incomplete")
        raise failure

    monkeypatch.setattr(installer.venv.EnvBuilder, "create", fail)
    with pytest.raises(type(failure)):
        installer.install(tmp_path, home=e.home, input_fn=lambda _: "s", output_fn=lambda _: None)
    assert set(previous.parent.iterdir()) == {previous, unrelated}
    assert (unrelated / "personal.txt").read_text() == "preserve"
    assert e.launcher.read_text() == "old launcher"


@pytest.mark.parametrize("same_version", [False, True])
def test_pending_integration_has_distinct_exit_code(installer, install_env, tmp_path, same_version):
    e = install_env
    e.existing(installer.VERSION if same_version else "0.1.0")
    installer.subprocess.call = lambda args: 2
    messages = []
    assert (
        installer.install(tmp_path, home=e.home, input_fn=lambda _: "s", output_fn=messages.append)
        == 2
    )
    assert any("componentes prontos" in message.lower() for message in messages)
    assert not any(a[-1] == "setup" for a in e.calls)


def test_integration_crash_not_misreported_as_pending(installer, install_env, tmp_path):
    e = install_env
    e.existing(installer.VERSION)
    installer.subprocess.call = lambda args: 1
    messages = []
    assert (
        installer.install(tmp_path, home=e.home, input_fn=lambda _: "s", output_fn=messages.append)
        == 1
    )
    assert any("falha" in message.lower() for message in messages)


def test_first_setup_success_preserves_pending_integration_status(installer, install_env, tmp_path):
    e = install_env
    installer.subprocess.call = lambda args: 2 if args[-1] == "auto-install" else 0
    assert (
        installer.install(tmp_path, home=e.home, input_fn=lambda _: "s", output_fn=lambda _: None)
        == 2
    )


def test_smoke_failure_removes_new_runtime(installer, install_env, tmp_path):
    e = install_env
    previous = e.existing("0.1.0")

    def run(args, **kw):
        if "-B" in args:
            raise OSError("smoke failed")
        return SimpleNamespace(returncode=0)

    installer.subprocess.run = run
    with pytest.raises(OSError, match="smoke failed"):
        installer.install(tmp_path, home=e.home, input_fn=lambda _: "s", output_fn=lambda _: None)
    assert set(previous.parent.iterdir()) == {previous}
    assert e.launcher.read_text() == "old launcher"


def test_cleanup_failure_reports_path_without_hiding_original_error(
    installer, install_env, tmp_path, monkeypatch
):
    e = install_env
    previous = e.existing("0.1.0")

    def fail(*args, **kw):
        raise OSError("original preparation failure")

    def denied(*args, **kw):
        raise PermissionError("cleanup denied")

    installer.subprocess.run = fail
    monkeypatch.setattr(installer.shutil, "rmtree", denied)
    messages = []
    with pytest.raises(OSError, match="original preparation failure"):
        installer.install(tmp_path, home=e.home, input_fn=lambda _: "s", output_fn=messages.append)
    assert any("runtime incompleto" in message for message in messages)
    assert previous.exists() and e.launcher.read_text() == "old launcher"


def test_first_install_still_opens_setup(installer, install_env, tmp_path):
    e = install_env
    assert (
        installer.install(tmp_path, home=e.home, input_fn=lambda _: "s", output_fn=lambda _: None)
        == 0
    )
    assert e.calls[-1][-1] == "setup"


def test_receipt_failure_rolls_back_launcher(installer, install_env, tmp_path, monkeypatch):
    e = install_env
    e.existing("0.1.0")
    receipt = (e.config / "install.json").read_bytes()
    monkeypatch.setattr(
        installer, "write_receipt", lambda *a: (_ for _ in ()).throw(OSError("disk full"))
    )
    with pytest.raises(OSError):
        installer.install(tmp_path, home=e.home, input_fn=lambda _: "s", output_fn=lambda _: None)
    assert e.launcher.read_bytes() == b"old launcher"
    assert (e.config / "install.json").read_bytes() == receipt


def test_existing_context_without_receipt_not_overwritten(installer, install_env, tmp_path):
    e = install_env
    e.config.mkdir(parents=True)
    (e.config / "config.json").write_text("personal context")
    assert (
        installer.install(tmp_path, home=e.home, input_fn=lambda _: "s", output_fn=lambda _: None)
        == 0
    )
    assert not any(a[-1] == "setup" for a in e.calls)
    assert (e.config / "config.json").read_text() == "personal context"


def test_concurrent_installer_preserved(installer, install_env, tmp_path):
    e = install_env
    e.config.mkdir(parents=True)
    lock = e.config / ".install.lock"
    lock.write_text("busy")
    with pytest.raises(RuntimeError):
        installer.install(tmp_path, home=e.home, input_fn=lambda _: "s", output_fn=lambda _: None)
    assert lock.read_text() == "busy"
    assert not e.calls


def test_modified_launcher_never_updated(installer, install_env, tmp_path):
    e = install_env
    e.existing("0.1.0")
    e.launcher.write_text("personal")
    with pytest.raises(ValueError, match="preservado"):
        installer.install(tmp_path, home=e.home, input_fn=lambda _: "s", output_fn=lambda _: None)
    assert e.launcher.read_text() == "personal"
    assert not e.calls


def test_update_without_google_context_does_not_start_oauth(installer, install_env, tmp_path):
    e = install_env
    e.existing("0.1.0")
    (e.config / "config.json").unlink()
    messages = []
    assert (
        installer.install(tmp_path, home=e.home, input_fn=lambda _: "s", output_fn=messages.append)
        == 0
    )
    assert not any(a[-1] == "setup" for a in e.calls)
    assert any("ainda não concluída" in message for message in messages)


def test_cancel_update_retains_launcher_receipt_and_context(installer, install_env, tmp_path):
    e = install_env
    e.existing("0.1.0")
    snapshot = {
        p: p.read_bytes() for p in (e.launcher, e.config / "install.json", e.config / "config.json")
    }
    assert (
        installer.install(tmp_path, home=e.home, input_fn=lambda _: "n", output_fn=lambda _: None)
        == 130
    )
    assert not e.calls
    assert all(p.read_bytes() == data for p, data in snapshot.items())


def test_signed_release_requires_signed_update(installer, install_env, tmp_path):
    e = install_env
    runtime = e.existing("0.1.0")
    pointer = runtime.parent.parent / "releases/current.json"
    pointer.parent.mkdir()
    pointer.write_text("{}")
    with pytest.raises(ValueError, match="assinada"):
        installer.install(tmp_path, home=e.home, input_fn=lambda _: "s", output_fn=lambda _: None)
    assert not e.calls


@pytest.fixture
def installer():
    source = Path(__file__).resolve().parents[1] / "scripts/bootstrap_install.py"
    spec = importlib.util.spec_from_file_location("dw_install", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_installer_cancellation_no_side_effects(installer, tmp_path):
    assert (
        installer.install(
            tmp_path / "bundle",
            home=tmp_path / "Usuário",
            input_fn=lambda _: "n",
            output_fn=lambda _: None,
        )
        == 130
    )
    assert not (tmp_path / "Usuário").exists()


def test_installer_rejects_existing_unowned_runtime(installer, tmp_path):
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    (runtime / "personal.txt").write_text("safe")
    with pytest.raises(ValueError):
        installer.assert_owned_runtime(runtime)
    assert (runtime / "personal.txt").read_text() == "safe"


def test_installer_owned_runtime_repeat_and_symlink(installer, tmp_path):
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    (runtime / ".documenta-owned").write_text(f"documenta-works:{installer.VERSION}")
    installer.assert_owned_runtime(runtime)
    symlink = tmp_path / "link"
    symlink.symlink_to(runtime)
    with pytest.raises(ValueError):
        installer.assert_owned_runtime(symlink)


def test_installer_package_tamper(installer, tmp_path):
    (tmp_path / "a.whl").write_bytes(b"altered")
    (tmp_path / "checksums.json").write_text(json.dumps({"a.whl": "0" * 64}))
    with pytest.raises(ValueError):
        installer.verify_bundle(tmp_path)


def test_predictable_temporary_launcher_never_overwritten(installer, tmp_path):
    sentinel = tmp_path / "personal.txt"
    sentinel.write_text("preserve")
    launcher = tmp_path / "documenta-works"
    launcher.with_suffix(".tmp").symlink_to(sentinel)
    installer.write_launcher(launcher, "safe launcher", windows=False)
    assert sentinel.read_text() == "preserve"
    assert launcher.read_text() == "safe launcher"


def test_interrupted_reinstall_preserves_working_runtime(installer, tmp_path, monkeypatch):
    home = tmp_path / "home"
    runtime = home / f".local/share/documenta-works/runtimes/{installer.VERSION}"
    runtime.mkdir(parents=True)
    (runtime / ".documenta-owned").write_text(f"documenta-works:{installer.VERSION}")
    (runtime / "dependency").write_text("old valid")
    wheel = tmp_path / "package.whl"
    wheel.write_bytes(b"fixture")
    monkeypatch.setattr(installer, "verify_bundle", lambda _: wheel)

    def create(self, path):
        (path / "dependency").write_text("partial")
        raise OSError("interrupted")

    monkeypatch.setattr(installer.venv.EnvBuilder, "create", create)
    with pytest.raises(OSError):
        installer.install(tmp_path, home=home, input_fn=lambda _: "s", output_fn=lambda _: None)
    assert (runtime / "dependency").read_text() == "old valid"


@pytest.mark.parametrize("previous_version", ["0.3.0", "0.3.1", "0.3.2", "0.3.3", "0.3.4", "0.3.5"])
def test_upgrade_preserves_data_and_previous_runtime(
    installer, install_env, tmp_path, previous_version
):
    assert installer.VERSION == "0.6.17"
    e = install_env
    previous_runtime = e.existing(previous_version)
    assert (
        installer.install(tmp_path, home=e.home, input_fn=lambda _: "s", output_fn=lambda _: None)
        == 0
    )
    receipt = json.loads((e.config / "install.json").read_text())
    assert receipt["version"] == "0.6.17"
    assert receipt["previous_version"] == previous_version
    assert receipt["previous_runtime"] == str(previous_runtime)
    assert previous_runtime.exists()
    assert (e.config / "config.json").read_text() == "existing account configuration"
    assert not any(a[-1] == "setup" for a in e.calls)

import io
import threading
from types import SimpleNamespace

import pytest

from test_agent_installer import installer as installer, install_env as install_env


def test_visual_install_opens_web_setup(installer, install_env, tmp_path):  # noqa: F811
    env = install_env
    assert (
        installer.install(
            tmp_path, home=env.home, input_fn=lambda _: "s", output_fn=lambda _: None, web=True
        )
        == 0
    )
    assert "setup-web" in env.calls[-1] and "--resume" in env.calls[-1]


@pytest.mark.parametrize(
    "url,valid",
    [("http://127.0.0.1:12345/synthetic-session/", True), ("https://attacker.invalid/", False)],
)
def test_native_gui_only_opens_local_setup_link(installer, monkeypatch, url, valid):  # noqa: F811
    opened, delivered = [], []
    process = SimpleNamespace(
        stdout=io.StringIO("Configuração local: " + url + "\n"), poll=lambda: 0, returncode=0
    )
    fake = SimpleNamespace(Popen=lambda *a, **kw: process, PIPE=-1, DEVNULL=-3)
    monkeypatch.setattr(installer, "subprocess", fake)
    monkeypatch.setattr(installer.webbrowser, "open", opened.append)
    progress = SimpleNamespace(on_url=delivered.append, cancelled=threading.Event())
    if valid:
        assert installer.launch_web("python", progress) == 0
        assert opened == [url] and delivered == [url]
    else:
        with pytest.raises(installer.InstallerError):
            installer.launch_web("python", progress)
        assert not opened and not delivered


def test_bootstrap_passes_context_path_without_payload(installer, monkeypatch, tmp_path):  # noqa: F811
    calls = []
    monkeypatch.setattr(installer.subprocess, "call", lambda args: calls.append(args) or 130)
    context = tmp_path / "documenta-works-setup.json"
    assert installer.launch_web("python", context=context) == 130
    assert calls[0][-3:] == ["--context", str(context), "--consume-context"]


def test_installer_arguments_cross_real_product_parser(installer, monkeypatch):  # noqa: F811
    from documenta_works.cli import main

    forwarded = []
    monkeypatch.setattr(
        "documenta_works.browser_setup.main", lambda args: forwarded.append(args) or 130
    )
    monkeypatch.setattr(
        installer.subprocess, "call", lambda args: main(args[args.index("setup-web") :])
    )
    assert installer.launch_web("python") == 130
    assert forwarded == [["--resume"]]

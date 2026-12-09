import importlib.util
import io
from pathlib import Path

import pytest


@pytest.fixture
def ui(monkeypatch):
    monkeypatch.setenv("TERM", "xterm-256color")
    path = Path(__file__).resolve().parents[1] / "scripts/installer_ui.py"
    spec = importlib.util.spec_from_file_location("installer_ui", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Terminal(io.StringIO):
    def isatty(self):
        return True


def test_plain_output_has_no_escape_sequences(ui):
    stream = io.StringIO()
    with ui.TerminalPanel("0.2.5", stream=stream) as panel:
        panel.step(1, "Verificar pacote")
        panel.step(2, "Preparar ambiente")
        panel.finish(2)
    assert "Documenta Works" in stream.getvalue()
    assert "pendente" in stream.getvalue().lower()
    assert "\x1b" not in stream.getvalue()


def test_terminal_renders_steps_and_restores_cursor(ui):
    stream = Terminal()
    with ui.TerminalPanel("0.2.5", stream=stream, size=lambda: (90, 30)) as panel:
        panel.step(1, "Verificando")
        panel.step(2, "Preparando")
        panel.finish(0)
    text = stream.getvalue()
    assert "Verificar pacote" in text
    assert "Instalar dependências" in text
    assert "[ OK ]" in text
    assert text.endswith("\x1b[?25h")


def test_small_terminal_falls_back_to_plain(ui):
    stream = Terminal()
    with ui.TerminalPanel("0.2.5", stream=stream, size=lambda: (35, 8)) as panel:
        panel.step(1)
        panel.finish(0)
    assert "\x1b" not in stream.getvalue()


def test_pause_restores_input_and_keeps_state(ui):
    stream = Terminal()
    with ui.TerminalPanel("0.2.5", stream=stream, size=lambda: (90, 30)) as panel:
        panel.step(3)
        with panel.paused():
            assert "\x1b[?25h" in stream.getvalue()
            stream.write("Pergunta externa\n")
        assert panel.current == 3
        panel.finish(130)
    assert "cancelad" in stream.getvalue().lower()


def test_escape_in_message_cannot_control_terminal(ui):
    stream = Terminal()
    with ui.TerminalPanel("0.2.5", stream=stream, size=lambda: (90, 30)) as panel:
        panel.message("texto\x1b[2J\x1b]0;injected\x07")
        panel.finish(1)
    assert "\x1b[2J" not in stream.getvalue()
    assert "\x1b]" not in stream.getvalue()


def test_explicit_plain_option(ui):
    stream = Terminal()
    with ui.TerminalPanel("0.2.5", stream=stream, enabled=False) as panel:
        panel.finish(0)
    assert "\x1b" not in stream.getvalue()


def test_exception_restores_cursor(ui):
    stream = Terminal()
    with pytest.raises(RuntimeError):
        with ui.TerminalPanel("0.2.5", stream=stream, size=lambda: (90, 30)):
            raise RuntimeError("synthetic")
    assert stream.getvalue().endswith("\x1b[?25h")


def test_demo_does_not_install(monkeypatch, capsys):
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    monkeypatch.syspath_prepend(str(scripts))
    import bootstrap_install

    monkeypatch.setattr(
        bootstrap_install, "install", lambda *a, **k: pytest.fail("Demo must not install")
    )
    monkeypatch.setattr("time.sleep", lambda _: None)
    assert bootstrap_install.main(["--demo", "--no-ui"]) == 0
    text = capsys.readouterr().out
    assert "DEMONSTRAÇÃO" in text and "\x1b" not in text
    assert "nada foi instalado" in text

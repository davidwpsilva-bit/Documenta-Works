"""Dependency-free terminal progress. Does not run installation or access credentials."""

from contextlib import contextmanager
import os
import re
import shutil
import sys
import threading
import time


STEPS = (
    "Verificar pacote e instalação",
    "Preparar ambiente Python",
    "Instalar dependências",
    "Validar MCP",
    "Ativar versão",
    "Configurar Kiro / Codex / Claude",
    "Conectar Google Drive / orientar uso",
)


def clean(value):
    text = re.sub(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07]*(?:\x07|\x1b\\))", "", str(value))
    return " ".join("".join(c for c in text if c >= " " and c != "\x7f").split())


class TerminalPanel:
    def __init__(self, version, stream=None, enabled=None, size=None):
        self.stream = stream or sys.stdout
        self.size = size or (lambda: shutil.get_terminal_size((80, 24)))
        width, height = self.size()
        capable = self.stream.isatty() and os.environ.get("TERM") != "dumb"
        self.enabled = capable and enabled is not False and width >= 60 and height >= 17
        self.version = version
        self.current = 0
        self.states = ["    "] * len(STEPS)
        self.detail = "Aguardando autorização do usuário"
        self.started = time.monotonic()
        self.finished = False
        self._paused = False
        self._height = 0
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread = None
        self._history = []
        self._restore_console = None
        if self.enabled and os.name == "nt":
            self.enabled = self._enable_windows_console()

    def _enable_windows_console(self):
        try:
            import ctypes
            import msvcrt

            handle = msvcrt.get_osfhandle(self.stream.fileno())
            mode = ctypes.c_uint()
            kernel = ctypes.windll.kernel32
            if not kernel.GetConsoleMode(ctypes.c_void_p(handle), ctypes.byref(mode)):
                return False
            if not kernel.SetConsoleMode(ctypes.c_void_p(handle), mode.value | 0x0004):
                return False
            self._restore_console = lambda: kernel.SetConsoleMode(
                ctypes.c_void_p(handle), mode.value
            )
            return True
        except (AttributeError, OSError, ValueError):
            return False

    def _write(self, text):
        encoding = self.stream.encoding or "utf-8"
        self.stream.write(text.encode(encoding, errors="replace").decode(encoding))
        self.stream.flush()

    def __enter__(self):
        if self.enabled:
            self._write("\x1b[?25l")
            self._render()
            self._start()
        else:
            self._write(f"Documenta Works {self.version} | instalação / atualização\n")
        return self

    def _start(self):
        if not self.enabled or self.finished:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._animate, daemon=True)
        self._thread.start()

    def _animate(self):
        while not self._stop.wait(0.25):
            self._render()

    def _halt(self):
        self._stop.set()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=1)
        self._thread = None

    def _render(self):
        with self._lock:
            if not self.enabled or self._paused:
                return
            width = max(40, min(self.size()[0] - 1, 94))
            elapsed = max(0, int(time.monotonic() - self.started))
            spinner = "|/-\\"[int(time.monotonic() * 4) % 4]
            rows = [f"Documenta Works {self.version}", "Instalação / atualização", ""]
            for index, (title, state) in enumerate(zip(STEPS, self.states), start=1):
                label = spinner if state == " .. " and not self.finished else state.strip()
                rows.append(f"[{label:^4}] {index}. {title}")
            rows.extend(
                [
                    "",
                    f"Etapa {self.current}/{len(STEPS)} | Tempo {elapsed // 60:02}:{elapsed % 60:02}",
                    self.detail,
                    "Ctrl+C cancela | progresso por etapas, sem percentual estimado",
                ]
            )
            lines = ["+" + "-" * (width - 2) + "+"]
            lines.extend("|" + clean(row)[: width - 2].ljust(width - 2) + "|" for row in rows)
            lines.append("+" + "-" * (width - 2) + "+")
            prefix = f"\x1b[{self._height}F" if self._height else ""
            self._write(prefix + "".join("\x1b[2K" + line + "\n" for line in lines))
            self._height = len(lines)

    def step(self, index, detail=None):
        if not 1 <= index <= len(STEPS):
            raise ValueError("Etapa inválida.")
        with self._lock:
            if self.current and self.states[self.current - 1] == " .. ":
                self.states[self.current - 1] = " OK "
            self.current = index
            self.states[index - 1] = " .. "
            self.detail = clean(detail or STEPS[index - 1])
            if not self.enabled:
                self._write(f"[{index}/{len(STEPS)}] {self.detail}\n")
            self._render()

    def skip(self, index, detail=None):
        with self._lock:
            self.states[index - 1] = " -- "
            if detail:
                self.message(detail)
            self._render()

    def message(self, text):
        with self._lock:
            self.detail = clean(text)
            if self.enabled:
                self._history.append(str(text))
                self._render()
            else:
                self._write("\n".join(clean(line) for line in str(text).splitlines()) + "\n")

    def warning(self, index):
        with self._lock:
            self.states[index - 1] = " !! "
            self._render()

    def complete(self, index):
        with self._lock:
            self.states[index - 1] = " OK "
            self._render()

    @contextmanager
    def paused(self):
        self._halt()
        self._paused = True
        if self.enabled:
            self._write("\x1b[?25h")
        try:
            yield
        finally:
            self._paused = False
            self._height = 0
            if self.enabled:
                self._write("\x1b[?25l")
                self._render()
                self._start()

    def ask(self, prompt):
        with self.paused():
            if self.enabled:
                for message in self._history:
                    self._write(clean(message) + "\n")
                self._history.clear()
            return input(prompt)

    def finish(self, code):
        self._halt()
        with self._lock:
            self.finished = True
            if self.current and self.states[self.current - 1] == " .. ":
                self.states[self.current - 1] = {0: " OK ", 2: " !! ", 130: "CANC"}.get(
                    code, "ERRO"
                )
            self.detail = {
                0: "Concluído. Confira os próximos passos e aprove o MCP na sua IA.",
                2: "Componentes prontos; integração pendente. Revise os avisos.",
                130: "Cancelado. Componentes já instalados podem ter sido preservados.",
            }.get(code, "Falha. Confira a mensagem de diagnóstico abaixo.")
            if self.enabled:
                self._render()
            else:
                self._write(self.detail + "\n")

    def __exit__(self, kind, value, traceback):
        try:
            if not self.finished:
                self.finish(130 if kind in (KeyboardInterrupt, EOFError) else 1)
        finally:
            self._halt()
            if self.enabled:
                self._write("\x1b[?25h")
            if self._restore_console:
                self._restore_console()

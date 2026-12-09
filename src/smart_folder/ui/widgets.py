from __future__ import annotations

from textual.app import ComposeResult
from textual.message import Message
from textual.reactive import reactive
from textual.widgets import Button, Static

from .labels import STATE_LABELS
from .state import ViewState


class AppHeader(Static):
    state: reactive[ViewState] = reactive(ViewState.READY)
    mode: reactive[str] = reactive("smart")
    session: reactive[str] = reactive("--")

    def render(self) -> str:
        mark = "○" if self.state in {ViewState.ERROR, ViewState.CANCELLED} else "●"
        kiro = f"KIRO {mark}" if self.mode == "smart" else "KIRO ○"
        acp = f"ACP {mark}" if self.mode == "smart" else "ACP ○"
        return f"  SMART FOLDER                                      {kiro}   {acp}   {STATE_LABELS[self.state]}  "


class Sidebar(Static):
    active: reactive[str] = reactive("home")
    ITEMS = (
        ("home", "Início", "I"),
        ("organize", "Organizar", "O"),
        ("history", "Histórico", "H"),
        ("activity", "Atividade", "A"),
        ("diagnostics", "Diagnóstico", "D"),
    )

    class Navigate(Message):
        def __init__(self, page: str) -> None:
            self.page = page
            super().__init__()

    def compose(self) -> ComposeResult:
        for page, label, short in self.ITEMS:
            yield Button(label, id=f"nav-{page}", classes=f"nav-item nav-{short}", flat=True)

    def on_mount(self) -> None:
        self._sync()

    def watch_active(self) -> None:
        if self.is_mounted:
            self._sync()

    def _sync(self) -> None:
        compact = self.screen.has_class("compact")
        for page, label, short in self.ITEMS:
            button = self.query_one(f"#nav-{page}", Button)
            button.set_class(page == self.active, "active")
            button.label = (
                short if compact else (f"▸ {label}" if page == self.active else f"  {label}")
            )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id and event.button.id.startswith("nav-"):
            self.post_message(self.Navigate(event.button.id[4:]))


class StatusStrip(Static):
    def set_status(self, state: ViewState, message: str) -> None:
        symbol = (
            "×"
            if state is ViewState.ERROR
            else "!"
            if state in {ViewState.CANCELLED, ViewState.WAITING_PERMISSION}
            else "●"
            if state
            in {
                ViewState.CONNECTING,
                ViewState.ACP_INITIALIZING,
                ViewState.ANALYZING,
                ViewState.APPLYING,
            }
            else "✓"
        )
        self.update(f" {symbol} {message}")

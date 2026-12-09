from __future__ import annotations

import os
from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.reactive import reactive
from textual.widgets import Static

from .state import ViewState

PET_ROOT = Path.home() / ".codex" / "pets" / "uu-usagi"
SPRITESHEET = PET_ROOT / "spritesheet.webp"

ASCII_STATES = {
    ViewState.READY: (" (\\_/)\n (o.o)\n (> <)", "PRONTO"),
    ViewState.CONNECTING: (" (\\_/)\n (O.o)\n (> <)", "ATENTO"),
    ViewState.ACP_INITIALIZING: (" (\\_/)\n (O.o)\n /| |\\", "CONECTANDO"),
    ViewState.ANALYZING: (" (\\_/)\n (._.)\n /| |\\", "ANALISANDO"),
    ViewState.WAITING_PERMISSION: (" (\\_/)\n (O_O)\n (> <)", "BLOQUEADO"),
    ViewState.PLAN_READY: (" (\\_/)\n (^.^)\n (> <)", "PLANO PRONTO"),
    ViewState.REVIEW: (" (\\_/)\n (o_o)\n /| |\\", "REVISANDO"),
    ViewState.APPLYING: (" (\\_/)\n (•_•)\n /| |\\", "TRABALHANDO"),
    ViewState.SUCCESS: (" (\\_/)\n (^_^)\n /> <\\", "CONCLUÍDO"),
    ViewState.ERROR: (" (\\_/)\n (x_x)\n (> <)", "FALHA"),
    ViewState.CANCELLED: (" (\\_/)\n (-_-)\n (> <)", "CANCELADO"),
}


def terminal_graphics_likely() -> bool:
    if os.environ.get("SMART_FOLDER_USAGI_GRAPHICS") == "0":
        return False
    if os.environ.get("SMART_FOLDER_USAGI_GRAPHICS") == "1":
        return True
    term = os.environ.get("TERM", "").lower()
    program = os.environ.get("TERM_PROGRAM", "").lower()
    return "kitty" in term or program in {"wezterm", "iterm.app"}


class UsagiWidget(Vertical):
    """Indicador visual puro; não conhece ACP nem filesystem."""

    state: reactive[ViewState] = reactive(ViewState.READY)

    def compose(self) -> ComposeResult:
        yield Static("Usagi", id="usagi-title")
        if terminal_graphics_likely() and SPRITESHEET.exists():
            try:
                from PIL import Image as PILImage
                from textual_image.widget import Image

                sheet = PILImage.open(SPRITESHEET)
                frame = sheet.crop((0, 0, sheet.width // 8, sheet.height // 8))
                yield Image(frame, id="usagi-graphic")
            except (ImportError, OSError):
                yield Static(id="usagi-ascii", markup=False)
        else:
            yield Static(id="usagi-ascii", markup=False)
        yield Static(id="usagi-message", markup=False)

    def on_mount(self) -> None:
        self._render_state()

    def watch_state(self) -> None:
        if self.is_mounted:
            self._render_state()

    def _render_state(self) -> None:
        art, message = ASCII_STATES[self.state]
        ascii_widget = self.query("#usagi-ascii")
        if ascii_widget:
            ascii_widget.first().update(art)
        self.query_one("#usagi-message", Static).update(f"Usagi · {message.lower()}")

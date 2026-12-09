from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, ClassVar

from textual import events, on, work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.message import Message
from textual.screen import ModalScreen
from textual.widgets import (
    Button,
    DataTable,
    DirectoryTree,
    Footer,
    Input,
    Label,
    LoadingIndicator,
    Log,
    RadioButton,
    RadioSet,
    Static,
    TabbedContent,
    TabPane,
    Tree,
)

from .controller import FolderOrganizerController
from .history import append_history
from .models import OrganizationPlan, ReviewState, ScanResult
from .scanner import scan_folder
from .ui.labels import event_line
from .ui.state import ViewState
from .ui.usagi import UsagiWidget
from .ui.widgets import AppHeader, Sidebar, StatusStrip


class ConfirmScreen(ModalScreen[bool]):
    BINDINGS: ClassVar = [
        ("enter", "approve", "Aplicar"),
        ("escape", "cancel", "Cancelar"),
        ("n", "cancel", "Cancelar"),
    ]

    def __init__(self, *, root: Path, moves: int, directories: int) -> None:
        super().__init__()
        self.root, self.moves, self.directories = root, moves, directories

    def compose(self) -> ComposeResult:
        with Vertical(id="confirm-box"):
            yield Static("Organizar arquivos agora?", id="confirm-title")
            yield Static(
                f"{self.moves} arquivo(s) serão movidos\n{self.directories} pasta(s) poderão ser criadas\n\nNenhum arquivo será excluído ou sobrescrito.\nRaiz permitida: {self.root}",
                id="confirm-text",
            )
            yield Static("Enter confirmar  ·  Esc cancelar", id="confirm-hint")
            with Horizontal(classes="actions"):
                yield Button("Cancelar", id="confirm-no")
                yield Button("Aplicar", id="confirm-yes", variant="primary")

    def on_mount(self) -> None:
        self.query_one("#confirm-yes", Button).focus()

    @on(Button.Pressed, "#confirm-yes")
    def approve_button(self) -> None:
        self.dismiss(True)

    @on(Button.Pressed, "#confirm-no")
    def cancel_button(self) -> None:
        self.dismiss(False)

    def action_approve(self) -> None:
        self.dismiss(True)

    def action_cancel(self) -> None:
        self.dismiss(False)


class PlanApprovalScreen(ModalScreen[bool]):
    """Primeira decisão humana: confirma quais operações podem prosseguir."""

    BINDINGS: ClassVar = [
        ("enter", "approve", "Confirmar"),
        ("escape", "cancel", "Voltar"),
    ]

    def __init__(self, *, selected: int, review: int, blocked: int) -> None:
        super().__init__()
        self.selected, self.review, self.blocked = selected, review, blocked

    def compose(self) -> ComposeResult:
        with Vertical(id="plan-approval-box"):
            yield Static("Confirmar arquivos selecionados?", id="plan-approval-title")
            yield Static(
                f"{self.selected} arquivo(s) poderão ser movidos\n"
                f"{self.review} decisão(ões) exigem atenção\n"
                f"{self.blocked} operação(ões) estão bloqueadas\n\n"
                "Esta etapa apenas aprova o plano. Nenhum arquivo será movido ainda.",
                id="plan-approval-text",
            )
            yield Static("Enter confirmar  ·  Esc voltar", id="plan-approval-hint")
            with Horizontal(classes="actions"):
                yield Button("Voltar à revisão", id="plan-approval-cancel")
                yield Button("Confirmar arquivos", id="plan-approval-confirm", variant="primary")

    def on_mount(self) -> None:
        self.query_one("#plan-approval-confirm", Button).focus()

    @on(Button.Pressed, "#plan-approval-confirm")
    def confirm_button(self) -> None:
        self.dismiss(True)

    @on(Button.Pressed, "#plan-approval-cancel")
    def cancel_button(self) -> None:
        self.dismiss(False)

    def action_approve(self) -> None:
        self.dismiss(True)

    def action_cancel(self) -> None:
        self.dismiss(False)


class FolderPickerScreen(ModalScreen[Path | None]):
    """Seletor visual de diretório; apenas devolve a intenção do usuário."""

    BINDINGS: ClassVar = [("escape", "cancel", "Cancelar")]

    def __init__(self, current: Path) -> None:
        super().__init__()
        self.selected = current.expanduser().resolve(strict=False)

    def compose(self) -> ComposeResult:
        with Vertical(id="picker-box"):
            yield Static("Escolher pasta", id="picker-title")
            yield Static(
                "Navegue pela árvore ou informe um caminho. Nenhum arquivo será alterado.",
                id="picker-help",
            )
            yield Input(str(self.selected), id="picker-path", placeholder="/caminho/da/pasta")
            yield DirectoryTree(Path("/"), id="folder-tree")
            with Horizontal(classes="actions picker-actions"):
                yield Button("Pasta pessoal", id="picker-home")
                yield Button("Cancelar", id="picker-cancel")
                yield Button("Selecionar pasta", id="picker-select", variant="primary")

    def on_mount(self) -> None:
        self.query_one("#picker-path", Input).focus()

    @on(DirectoryTree.DirectorySelected, "#folder-tree")
    def select_directory(self, event: DirectoryTree.DirectorySelected) -> None:
        self.selected = Path(event.path).resolve(strict=False)
        self.query_one("#picker-path", Input).value = str(self.selected)

    @on(Button.Pressed, "#picker-home")
    def select_home(self) -> None:
        self.selected = Path.home().resolve()
        self.query_one("#picker-path", Input).value = str(self.selected)

    @on(Button.Pressed, "#picker-select")
    def confirm_selection(self) -> None:
        candidate = Path(self.query_one("#picker-path", Input).value).expanduser()
        if not candidate.is_dir():
            self.query_one("#picker-help", Static).update(
                "A pasta informada não existe ou não está acessível. Escolha outra pasta."
            )
            self.query_one("#picker-path", Input).add_class("invalid")
            return
        self.dismiss(candidate.resolve())

    @on(Button.Pressed, "#picker-cancel")
    def cancel_button(self) -> None:
        self.dismiss(None)

    def action_cancel(self) -> None:
        self.dismiss(None)


class LoadingScreen(ModalScreen[None]):
    """Feedback visual enquanto trabalho real ocorre fora da thread da interface."""

    def __init__(self, title: str, detail: str) -> None:
        super().__init__()
        self.loading_title = title
        self.detail = detail

    def compose(self) -> ComposeResult:
        with Vertical(id="loading-box"):
            yield LoadingIndicator(id="loading-spinner")
            yield Static(self.loading_title, id="loading-title")
            yield Static(self.detail, id="loading-detail")


class PlanTabs(TabbedContent):
    class Changed(Message):
        def __init__(self, active: str) -> None:
            self.active = active
            super().__init__()

    def watch_active(self, active: str) -> None:
        if self.is_mounted:
            self.post_message(self.Changed(active))


class SmartFolderApp(App[None]):
    TITLE = "Smart Folder"
    CSS_PATH = "ui/theme.tcss"
    BINDINGS: ClassVar = [
        ("ctrl+c", "cancel", "Cancelar"),
        ("ctrl+enter", "apply_plan", "Aplicar plano"),
        ("f5", "analyze", "Analisar"),
        ("escape", "home", "Voltar"),
        ("q", "quit", "Sair"),
    ]

    def __init__(
        self, *, debug_acp: bool = False, initial_path: Path | None = None, agent: str | None = None
    ) -> None:
        super().__init__()
        self.controller = FolderOrganizerController(debug_acp=debug_acp, agent=agent)
        self.debug_acp = debug_acp
        self.initial_path = initial_path or Path.cwd()
        self.mode = "smart"
        self.plan: OrganizationPlan | None = None
        self.scan: ScanResult | None = None
        self.view_state = ViewState.READY
        self.active_page = "home"
        self.activity: list[tuple[str, str, str]] = []
        self.plan_approved = False

    def compose(self) -> ComposeResult:
        yield AppHeader(id="app-header")
        with Horizontal(id="app-shell"):
            yield Sidebar(id="sidebar")
            with Vertical(id="content"):
                with Vertical(id="home-page", classes="page"):
                    yield Label("Organização inteligente", classes="page-title")
                    yield Static(
                        "Selecione uma pasta e escolha como organizar.", classes="page-copy"
                    )
                    yield Label("Pasta", classes="field-label")
                    with Horizontal(id="path-row"):
                        yield Input(
                            str(self.initial_path), id="path", placeholder="/pasta/permitida"
                        )
                        yield Button("Escolher pasta", id="choose-folder")
                        yield Button("Atualizar", id="refresh")
                    yield Static("", id="folder-summary")
                    yield Label("Modo", classes="section-title")
                    with RadioSet(id="mode"):
                        yield RadioButton(
                            "Inteligente  ·  Kiro analisa contexto via ACP", id="smart", value=True
                        )
                        yield RadioButton("Por tipo  ·  regras locais por extensão", id="simple")
                    with Horizontal(classes="actions"):
                        yield Button("Analisar pasta", id="analyze", variant="primary")
                        yield Button("Cancelar", id="cancel", disabled=True)
                    yield UsagiWidget(id="usagi")
                with Vertical(id="organize-page", classes="page hidden"):
                    yield Label("Organizar", classes="page-title")
                    yield Static("", id="organize-summary", classes="page-copy")
                    with Horizontal(id="organize-grid"):
                        with Vertical(classes="pane"):
                            yield Label("Estrutura atual", classes="section-title")
                            yield Tree("Raiz", id="tree")
                        with Vertical(classes="pane pane-right mode-pane"):
                            yield Label("Organização", classes="section-title")
                            yield Static(id="mode-summary")
                            yield Button("Analisar", id="analyze-organize", variant="primary")
                with Vertical(id="analysis-page", classes="page hidden"):
                    yield Label("Analisando", id="analysis-title", classes="page-title")
                    yield Static("⠋ Kiro está trabalhando", id="analysis-lead")
                    with Horizontal(id="analysis-grid"):
                        with Vertical(classes="pane pane-right"):
                            yield Label("Estrutura da pasta", classes="section-title")
                            yield Tree("Raiz", id="analysis-tree")
                        with Vertical(classes="pane"):
                            yield Label("Atividade", classes="section-title")
                            yield Log(id="events", highlight=False)
                    yield Static("", id="last-activity", classes="muted")
                with Vertical(id="results", classes="page hidden"):
                    with Horizontal(classes="title-row"):
                        yield Label("Plano de organização", classes="page-title")
                        yield Static("", id="plan-count")
                    with PlanTabs(id="plan-tabs"):
                        with TabPane("Estrutura", id="structure-tab"):
                            yield Static(id="comparison")
                        with TabPane("Alterações", id="changes-tab"):
                            yield DataTable(id="table", cursor_type="row")
                        with TabPane("Atividade", id="plan-activity-tab"):
                            yield Log(id="plan-events", highlight=False)
                    yield Static("", id="confidence-summary")
                    with Horizontal(classes="actions end-actions"):
                        yield Button("Rejeitar", id="reject")
                        yield Button("Confirmar arquivos", id="execute", variant="primary")
                with Vertical(id="activity-page", classes="page hidden"):
                    yield Label("Atividade", classes="page-title")
                    yield Static(
                        "Eventos reais do cliente, ACP, Kiro e arquivos.", classes="page-copy"
                    )
                    yield DataTable(id="activity-table", cursor_type="row")
                with Vertical(id="history-page", classes="page hidden"):
                    yield Label("Histórico", classes="page-title")
                    yield DataTable(id="history-table", cursor_type="row")
                with Vertical(id="diagnostics-page", classes="page hidden"):
                    yield Label("Diagnóstico", classes="page-title")
                    yield Static(
                        "Execute “smart-folder doctor” para validar o transporte ACP sem alterar arquivos.",
                        classes="page-copy",
                    )
                    yield DataTable(id="diagnostics-table", cursor_type="none")
        yield StatusStrip(id="status-line")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#table", DataTable).add_columns(
            "", "Ação", "Arquivo", "Destino", "Confiança"
        )
        self.query_one("#activity-table", DataTable).add_columns("Horário", "Origem", "Evento")
        self.query_one("#history-table", DataTable).add_columns(
            "Data/hora", "Pasta", "Modo", "Alterações", "Resultado"
        )
        self.query_one("#diagnostics-table", DataTable).add_columns(
            "Componente", "Estado", "Detalhe"
        )
        self._set_state(ViewState.READY, "Pronto para analisar")
        self._fill_diagnostics()
        self._fill_history()
        self.load_folder_worker()
        self._adapt(self.size.width)

    def on_resize(self, event: events.Resize) -> None:
        self._adapt(event.size.width)

    def _adapt(self, width: int) -> None:
        self.screen.set_class(width < 96, "compact")
        self.screen.set_class(96 <= width < 120, "medium")
        sidebar = self.query("#sidebar")
        if sidebar:
            for page, label, short in Sidebar.ITEMS:
                button = self.query_one(f"#nav-{page}", Button)
                button.label = (
                    short
                    if width < 96
                    else (f"▸ {label}" if page == self.active_page else f"  {label}")
                )

    def _show_page(self, name: str) -> None:
        self.active_page = name
        target_id = "results" if name == "results" else f"{name}-page"
        for page in self.query(".page"):
            page.set_class(page.id != target_id, "hidden")
        self.query_one("#sidebar", Sidebar).active = name

    def _set_state(self, state: ViewState, message: str | None = None) -> None:
        self.view_state = state
        header = self.query_one("#app-header", AppHeader)
        header.state, header.mode = state, self.mode
        self.query_one("#usagi", UsagiWidget).state = state
        if message:
            self.query_one("#status-line", StatusStrip).set_status(state, message)

    @on(Sidebar.Navigate)
    def navigate(self, event: Sidebar.Navigate) -> None:
        if event.page == "organize":
            self._sync_organize()
        if event.page == "history":
            self._fill_history()
        self._show_page(event.page)

    @on(RadioSet.Changed, "#mode")
    def select_mode(self, event: RadioSet.Changed) -> None:
        self.mode = event.pressed.id if event.pressed else "smart"
        self._set_state(
            ViewState.READY,
            "Modo inteligente via ACP"
            if self.mode == "smart"
            else "Modo local por extensão; ACP desativado",
        )

    @on(Button.Pressed, "#refresh")
    def refresh_tree(self) -> None:
        self.load_folder_worker()

    @work(exclusive=True, group="folder-scan")
    async def load_folder_worker(self) -> None:
        root = Path(self.query_one("#path", Input).value)
        self.push_screen(
            LoadingScreen(
                "Lendo estrutura da pasta",
                "Mapeando arquivos soltos e categorias existentes. Conteúdos de subpastas serão ignorados.",
            )
        )
        self._set_state(ViewState.ANALYZING, "Lendo estrutura da pasta")
        try:
            self.scan = await asyncio.to_thread(scan_folder, root)
            self._populate_tree(self.query_one("#tree", Tree))
            self._populate_tree(self.query_one("#analysis-tree", Tree))
            size = sum(file.size for file in self.scan.files)
            summary = f"{len(self.scan.files)} arquivos  ·  {len(self.scan.directories)} pastas  ·  {self._human_size(size)}"
            self.query_one("#folder-summary", Static).update(summary)
            self.query_one("#organize-summary", Static).update(f"{self.scan.root}\n{summary}")
            self._set_state(ViewState.READY, f"{len(self.scan.files)} arquivos encontrados")
        except (OSError, ValueError) as exc:
            self._set_state(ViewState.ERROR, f"Diretório indisponível: {exc}")
        finally:
            if isinstance(self.screen, LoadingScreen):
                self.screen.dismiss(None)

    @on(Button.Pressed, "#choose-folder")
    def choose_folder(self) -> None:
        current = Path(self.query_one("#path", Input).value)
        self.push_screen(FolderPickerScreen(current), self._folder_chosen)

    def _folder_chosen(self, selected: Path | None) -> None:
        if selected is None:
            self._set_state(ViewState.READY, "Seleção de pasta cancelada")
            return
        self.query_one("#path", Input).value = str(selected)
        self.scan = None
        self.query_one("#folder-summary", Static).update(
            "Pasta selecionada · pressione Atualizar para ler a estrutura"
        )
        self.query_one("#organize-summary", Static).update(str(selected))
        self._set_state(
            ViewState.READY,
            f"Pasta selecionada · {selected.name or selected} · leitura pendente",
        )

    def _populate_tree(self, tree: Tree) -> None:
        if not self.scan:
            return
        tree.clear()
        tree.root.set_label(self.scan.root.name)
        nodes: dict[str, Any] = {"": tree.root}
        for directory in self.scan.directories:
            parent, _, name = directory.rpartition("/")
            nodes[directory] = nodes[parent].add(name)
        for file in self.scan.files:
            parent, _, name = file.path.rpartition("/")
            nodes[parent].add_leaf(name)
        tree.root.expand()

    @staticmethod
    def _human_size(size: int) -> str:
        if size < 1024:
            return f"{size} B"
        if size < 1024**2:
            return f"{size / 1024:.1f} KB"
        return f"{size / 1024**2:.1f} MB"

    def _sync_organize(self) -> None:
        self.query_one("#mode-summary", Static).update(
            "● Inteligente\n  Kiro + ACP\n\n○ Por tipo\n  regras locais"
            if self.mode == "smart"
            else "○ Inteligente\n  Kiro + ACP\n\n● Por tipo\n  regras locais"
        )

    @on(Button.Pressed, "#analyze, #analyze-organize")
    def start_analysis(self) -> None:
        self.analyze_worker()

    def action_analyze(self) -> None:
        self.analyze_worker()

    @work(exclusive=True)
    async def analyze_worker(self) -> None:
        self._show_page("analysis")
        self.query_one("#cancel", Button).disabled = self.mode == "simple"
        self.query_one("#events", Log).clear()
        try:
            root = Path(self.query_one("#path", Input).value)
            self._set_state(
                ViewState.ANALYZING if self.mode == "simple" else ViewState.CONNECTING,
                "Aplicando regras locais" if self.mode == "simple" else "Conectando ao Kiro",
            )
            await asyncio.sleep(0)
            self.plan = await self.controller.analyze(root, self.mode, self._on_acp_event)
            self.scan = self.controller.scan
            self.plan_approved = False
            self.render_plan(self.plan)
            self._set_state(
                ViewState.PLAN_READY, f"Plano pronto · {len(self.plan.operations)} alterações"
            )
            append_history(
                Path.home() / ".smart-folder" / "history.jsonl",
                root=root.resolve(),
                mode=self.mode,
                files=len(self.scan.files) if self.scan else 0,
                operations=len(self.plan.operations),
                result="proposed",
            )
        except Exception as exc:  # noqa: BLE001
            self._record("Sistema", f"Falha: {type(exc).__name__}: {exc}")
            self._set_state(ViewState.ERROR, f"Análise interrompida: {exc}")
        finally:
            self.query_one("#cancel", Button).disabled = True

    async def _on_acp_event(self, name: str, payload: dict[str, Any]) -> None:
        line = event_line(name, payload, debug=self.debug_acp)
        self.query_one("#events", Log).write_line(line)
        self._record("ACP" if name.startswith(("request/", "response/", "turn/")) else "Kiro", line)
        self.query_one("#last-activity", Static).update(f"Última atividade · {line}")
        if name == "request/initialize":
            self._set_state(ViewState.ACP_INITIALIZING, "Inicializando ACP")
        elif name == "response/initialize":
            self._set_state(ViewState.CONNECTING, "ACP conectado · criando sessão")
        elif name == "response/session/new":
            self.query_one("#app-header", AppHeader).session = str(payload.get("sessionId", "--"))
            self._set_state(ViewState.CONNECTING, "Sessão criada")
        elif name == "request/session/prompt":
            self._set_state(ViewState.ANALYZING, "Contexto enviado · Kiro analisando")
        elif name == "permission/denied":
            self._set_state(ViewState.WAITING_PERMISSION, "Permissão negada pela política segura")
        elif name == "turn/end":
            self._set_state(ViewState.ANALYZING, "Turno concluído · validando plano")

    def _record(self, source: str, message: str) -> None:
        stamp = datetime.now(UTC).astimezone().strftime("%H:%M:%S")
        self.activity.append((stamp, source, message))
        self.query_one("#activity-table", DataTable).add_row(stamp, source, message)
        self.query_one("#plan-events", Log).write_line(f"{stamp}  {source:<8} {message}")

    def render_plan(self, plan: OrganizationPlan) -> None:
        table = self.query_one("#table", DataTable)
        table.clear()
        high = review = conflict = 0
        for op in plan.operations:
            if op.state in {ReviewState.CONFLICT, ReviewState.INVALID}:
                conflict += 1
            elif op.confidence < 0.75 or op.state is ReviewState.NEEDS_REVIEW:
                review += 1
            else:
                high += 1
            table.add_row(
                "✓" if op.approved else "!",
                "MOVER",
                op.source,
                str(Path(op.destination).parent),
                f"{op.confidence:.0%}" + ("  !" if op.confidence < 0.75 else ""),
            )
        self.query_one("#comparison", Static).update(self._comparison_text(plan))
        self.query_one("#plan-count", Static).update(f"{len(plan.operations)} alterações")
        self.query_one("#confidence-summary", Static).update(
            f"{high} alta confiança  ·  {review} revisar  ·  {conflict} conflito"
        )
        if not self.plan_approved:
            self.query_one("#execute", Button).label = "Confirmar arquivos"
            self.query_one("#execute", Button).disabled = True
        self._show_page("results")

    @on(TabbedContent.TabActivated)
    def plan_tab_changed(self, event: TabbedContent.TabActivated) -> None:
        if event.tabbed_content.id != "plan-tabs" or self.plan_approved:
            return
        execute = self.query_one("#execute", Button)
        execute.disabled = event.tab.id not in {"changes-tab", "tab-changes-tab"}
        if not execute.disabled:
            self.call_after_refresh(execute.focus)

    @on(PlanTabs.Changed)
    def plan_tab_changed_direct(self, event: PlanTabs.Changed) -> None:
        if self.plan_approved:
            return
        execute = self.query_one("#execute", Button)
        execute.disabled = event.active != "changes-tab"
        if not execute.disabled:
            self.call_after_refresh(execute.focus)

    def _comparison_text(self, plan: OrganizationPlan) -> str:
        before = [f"{self.scan.root.name if self.scan else 'raiz'}/"] + [
            f"├ {op.source}" for op in plan.operations
        ]
        grouped: dict[str, list[str]] = {}
        for op in plan.operations:
            grouped.setdefault(op.destination.split("/", 1)[0], []).append(
                Path(op.destination).name
            )
        after = [f"{self.scan.root.name if self.scan else 'raiz'}/"]
        for category, names in grouped.items():
            after.append(f"├ {category}/")
            after.extend(f"│  ├ {name}" for name in names)
        width = max(22, min(46, (self.size.width - (18 if self.size.width >= 96 else 2)) // 2 - 3))
        rows = max(len(before), len(after))
        before += [""] * (rows - len(before))
        after += [""] * (rows - len(after))
        return (
            f"{'ATUAL':<{width}}  │  PROPOSTO\n"
            + "─" * (width * 2 + 5)
            + "\n"
            + "\n".join(f"{a[:width]:<{width}}  │  {b}" for a, b in zip(before, after, strict=True))
        )

    @on(DataTable.RowSelected, "#table")
    def toggle_operation(self, event: DataTable.RowSelected) -> None:
        if not self.plan or event.cursor_row >= len(self.plan.operations):
            return
        op = self.plan.operations[event.cursor_row]
        if op.state in {ReviewState.CONFLICT, ReviewState.INVALID}:
            self._set_state(ViewState.REVIEW, "Operação bloqueada pela validação de segurança")
            return
        op.approved = not op.approved
        self.plan_approved = False
        self.render_plan(self.plan)
        self.query_one("#plan-tabs", TabbedContent).active = "changes-tab"
        self._set_state(
            ViewState.REVIEW, "Operação incluída" if op.approved else "Operação removida"
        )

    @on(Button.Pressed, "#cancel")
    async def cancel_analysis(self) -> None:
        self._set_state(ViewState.CANCELLED, "Cancelando sessão")
        await self.controller.cancel()
        self.workers.cancel_all()
        self._set_state(ViewState.CANCELLED, "Sessão cancelada · nenhum arquivo alterado")

    def action_cancel(self) -> None:
        self.run_worker(self.cancel_analysis())

    def action_home(self) -> None:
        self._show_page("home")
        self._set_state(ViewState.READY, "Pronto para analisar")

    @on(Button.Pressed, "#reject")
    def reject_plan(self) -> None:
        self.plan = None
        self.plan_approved = False
        self._show_page("organize")
        self._set_state(ViewState.CANCELLED, "Plano rejeitado · nenhum arquivo alterado")

    @on(Button.Pressed, "#execute")
    def request_execution(self) -> None:
        if not self.plan or not self.scan:
            return
        if not self.plan_approved:
            selected = sum(op.approved for op in self.plan.operations)
            review = sum(
                op.approved and (op.confidence < 0.75 or op.state is ReviewState.NEEDS_REVIEW)
                for op in self.plan.operations
            )
            blocked = sum(
                op.state in {ReviewState.CONFLICT, ReviewState.INVALID}
                for op in self.plan.operations
            )
            self.push_screen(
                PlanApprovalScreen(selected=selected, review=review, blocked=blocked),
                self._after_plan_approval,
            )
            return
        moves = sum(op.approved for op in self.plan.operations)
        dirs = len(
            {Path(op.destination).parent.as_posix() for op in self.plan.operations if op.approved}
        )
        self.push_screen(
            ConfirmScreen(root=self.scan.root, moves=moves, directories=dirs),
            self._after_confirmation,
        )

    def _after_plan_approval(self, approved: bool | None) -> None:
        if not approved:
            self._set_state(ViewState.REVIEW, "Revise os arquivos antes de confirmar")
            return
        self.plan_approved = True
        execute = self.query_one("#execute", Button)
        execute.label = "Organizar arquivos"
        execute.disabled = False
        self._set_state(
            ViewState.PLAN_READY,
            "Arquivos confirmados · nenhuma movimentação executada · pronto para organizar",
        )
        self.call_after_refresh(execute.focus)

    def action_apply_plan(self) -> None:
        if self.active_page == "results":
            self.request_execution()

    def _after_confirmation(self, approved: bool | None) -> None:
        if approved:
            self.execute_plan()
        else:
            self._set_state(ViewState.REVIEW, "Aplicação cancelada · revise o plano")

    @work(exclusive=True, group="plan-execution")
    async def execute_plan(self) -> None:
        if not self.plan:
            return
        self._set_state(ViewState.APPLYING, "Aplicando operações validadas")
        self.push_screen(
            LoadingScreen(
                "Aplicando organização",
                "Movendo somente os arquivos aprovados dentro da raiz permitida.",
            )
        )
        result = await asyncio.to_thread(self.controller.execute)
        if isinstance(self.screen, LoadingScreen):
            self.screen.dismiss(None)
        self._set_state(
            ViewState.SUCCESS if not result.errors else ViewState.ERROR,
            f"{result.moved} movidos · {result.skipped} ignorados · {result.conflicts} conflitos",
        )
        self.query_one("#execute", Button).disabled = True

    def _fill_history(self) -> None:
        table = self.query_one("#history-table", DataTable)
        table.clear()
        path = Path.home() / ".smart-folder" / "history.jsonl"
        if not path.exists():
            return
        for line in path.read_text(encoding="utf-8").splitlines()[-50:][::-1]:
            try:
                item = json.loads(line)
                date = (
                    datetime.fromisoformat(item["timestamp"]).astimezone().strftime("%d/%m %H:%M")
                )
                table.add_row(
                    date,
                    Path(item["root"]).name,
                    "Inteligente" if item["mode"] == "smart" else "Por tipo",
                    str(item["operations"]),
                    "✓" if item["result"].startswith(("proposed", "executed")) else "!",
                )
            except (ValueError, KeyError, json.JSONDecodeError):
                continue

    def _fill_diagnostics(self) -> None:
        import platform

        self.query_one("#diagnostics-table", DataTable).add_rows(
            [
                ("Python", "✓ disponível", platform.python_version()),
                ("Textual", "✓ disponível", "interface carregada"),
                ("Kiro CLI", "○ não verificado", "use smart-folder doctor"),
                ("ACP", "○ não verificado", "initialize + sessão no doctor"),
                ("Diretório", "✓ leitura", str(self.initial_path)),
            ]
        )

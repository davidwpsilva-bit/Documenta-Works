from pathlib import Path
from time import sleep

import pytest
from textual.widgets import Button, DataTable, Input, Static, Tree

import smart_folder.app as app_module
from smart_folder.app import (
    ConfirmScreen,
    FolderPickerScreen,
    LoadingScreen,
    PlanApprovalScreen,
    SmartFolderApp,
)
from smart_folder.ui.state import ViewState


async def test_tui_mounts_and_shows_demo() -> None:
    app = SmartFolderApp(initial_path=Path("demo"))
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        assert "arquivos" in str(app.query_one("#folder-summary", Static).render())
        assert app.query_one("#tree", Tree).root.children
        assert len(app.query_one("#table", DataTable).columns) == 5


@pytest.mark.parametrize(
    ("size", "screen_class"),
    [
        ((80, 24), "compact"),
        ((100, 30), "medium"),
        ((120, 35), None),
    ],
)
async def test_responsive_console(size, screen_class) -> None:
    app = SmartFolderApp(initial_path=Path("demo"))
    async with app.run_test(size=size) as pilot:
        await pilot.pause()
        assert "SMART FOLDER" in str(app.query_one("#app-header", Static).render())
        if screen_class:
            assert app.screen.has_class(screen_class)
        assert app.query_one("#analyze").display
        assert app.query_one("#status-line").display


async def test_local_analysis_and_cancel_confirmation(tmp_path: Path) -> None:
    (tmp_path / "relatorio.pdf").write_text("demo")
    app = SmartFolderApp(initial_path=tmp_path)
    async with app.run_test(size=(120, 35)) as pilot:
        await pilot.click("#simple")
        await pilot.press("f5")
        await pilot.pause()
        await app.workers.wait_for_complete()
        assert app.view_state is ViewState.PLAN_READY
        assert not app.query_one("#results").has_class("hidden")
        assert (tmp_path / "relatorio.pdf").exists()
        assert app.query_one("#execute", Button).disabled
        app.query_one("#plan-tabs").active = "changes-tab"
        await pilot.pause()
        assert not app.query_one("#execute", Button).disabled
        await pilot.click("#execute")
        await pilot.pause()
        assert isinstance(app.screen, PlanApprovalScreen)
        await pilot.press("enter")
        await pilot.pause()
        assert app.plan_approved
        assert str(app.query_one("#execute", Button).label) == "Organizar arquivos"
        await pilot.click("#execute")
        await pilot.pause()
        assert isinstance(app.screen, ConfirmScreen)
        await pilot.press("escape")
        await pilot.pause()
        assert (tmp_path / "relatorio.pdf").exists()
        assert app.view_state is ViewState.REVIEW


async def test_ctrl_enter_opens_plan_confirmation(tmp_path: Path) -> None:
    (tmp_path / "relatorio.pdf").write_text("demo")
    app = SmartFolderApp(initial_path=tmp_path)
    async with app.run_test(size=(120, 35)) as pilot:
        await app.workers.wait_for_complete()
        await pilot.click("#simple")
        await pilot.press("f5")
        await app.workers.wait_for_complete()
        app.query_one("#plan-tabs").active = "changes-tab"
        await pilot.pause()
        await pilot.press("ctrl+enter")
        await pilot.pause()
        assert isinstance(app.screen, PlanApprovalScreen)
        await pilot.press("escape")


async def test_folder_picker_selects_accessible_directory(tmp_path: Path) -> None:
    app = SmartFolderApp(initial_path=Path("demo"))
    async with app.run_test(size=(120, 35)) as pilot:
        await app.workers.wait_for_complete()
        await pilot.click("#choose-folder")
        await pilot.pause()
        assert isinstance(app.screen, FolderPickerScreen)
        picker = app.screen
        picker.query_one("#picker-path", Input).value = str(tmp_path)
        await pilot.click("#picker-select")
        await pilot.pause()
        assert app.query_one("#path", Input).value == str(tmp_path.resolve())
        assert app.scan is None
        assert "pressione Atualizar" in str(app.query_one("#folder-summary", Static).render())


async def test_refresh_shows_loading_without_blocking_ui(monkeypatch) -> None:
    app = SmartFolderApp(initial_path=Path("demo"))
    async with app.run_test(size=(120, 35)) as pilot:
        await app.workers.wait_for_complete()
        original_scan = app_module.scan_folder

        def slow_scan(root: Path):
            sleep(1.0)
            return original_scan(root)

        monkeypatch.setattr(app_module, "scan_folder", slow_scan)
        await pilot.click("#refresh")
        await pilot.pause()
        assert isinstance(app.screen, LoadingScreen)
        await app.workers.wait_for_complete()
        assert not isinstance(app.screen, LoadingScreen)

import copy

import pytest
from test_drive_organizer import Drive

from smart_folder.drive_discovery import execute_discovery, scan_loose_files
from smart_folder.drive_organizer import FOLDER


class ScanDrive(Drive):
    def __init__(self):
        super().__init__()
        self.items["root"] = {"id": "root", "name": "Documentação", "mimeType": FOLDER, "parents": [], "version": "1"}
        self.items["nested"] = {"id": "nested", "name": "Antigos", "mimeType": FOLDER, "parents": ["client"], "version": "1"}
        self.items["nested-file"] = {**copy.deepcopy(self.items["file"]), "id": "nested-file", "name": "Notas.txt", "parents": ["nested"]}
        self.items["loose"] = {**copy.deepcopy(self.items["file"]), "id": "loose", "name": "Empresa antiga orçamento.pdf", "parents": ["root"]}
        for identity, name, parent in [("pdfs", "PDFs", "client"), ("year", "2026", "pdfs"), ("month", "10", "year")]:
            self.items[identity] = {"id": identity, "name": name, "mimeType": FOLDER, "parents": [parent], "version": "1"}
        self.items["organized"] = {**copy.deepcopy(self.items["file"]), "id": "organized", "parents": ["month"]}


def test_scan_discovers_root_and_nested_files_but_preserves_organized_subtrees():
    api = ScanDrive()
    plan = scan_loose_files(api)
    assert api.writes == []
    assert {m["id"] for m in plan["moves"]} == {"file", "nested-file", "loose"}
    root_file = next(m for m in plan["moves"] if m["id"] == "loose")
    assert root_file["targetBaseId"] == "client"
    assert root_file["needsReview"]
    assert plan["stats"]["preservedFolders"] == 1


def test_only_selected_suggestions_are_executed():
    api = ScanDrive()
    plan = scan_loose_files(api)
    result = execute_discovery(api, plan, ["nested-file"])
    assert result["status"] == "completed"
    assert [item["id"] for item in result["moved"]] == ["nested-file"]
    assert api.items["file"]["parents"] == ["client"]
    assert api.items["loose"]["parents"] == ["root"]
    assert api.items["organized"]["parents"] == ["month"]


def test_scope_change_and_unselected_unknown_id_fail_before_writes():
    api = ScanDrive()
    plan = scan_loose_files(api)
    with pytest.raises(ValueError):
        execute_discovery(api, plan, ["unknown"])
    api.items["client"]["parents"] = ["outside"]
    with pytest.raises(ValueError):
        execute_discovery(api, plan, ["nested-file"])
    assert api.writes == []


def test_partial_scan_allows_selected_files_after_live_validation():
    api = ScanDrive()
    plan = scan_loose_files(api, max_folders=1)
    assert not plan["complete"]
    assert plan["warnings"]
    result = execute_discovery(api, plan, ["loose"])
    assert result["status"] == "completed"
    assert [item["id"] for item in result["moved"]] == ["loose"]
    assert api.items["file"]["parents"] == ["client"]


def test_partial_scan_checks_destination_collisions_before_any_write():
    api = ScanDrive()
    plan = scan_loose_files(api, max_folders=1)
    api.items["existing-target"] = {**copy.deepcopy(api.items["loose"]), "id": "existing-target", "parents": ["month"]}
    with pytest.raises(ValueError):
        execute_discovery(api, plan, ["loose"])
    assert api.writes == []


def test_partial_scan_checks_changed_file_before_any_write():
    api = ScanDrive()
    plan = scan_loose_files(api, max_folders=1)
    api.items["loose"]["version"] = "2"
    with pytest.raises(ValueError):
        execute_discovery(api, plan, ["loose"])
    assert api.writes == []


def test_duplicate_names_are_blocked_instead_of_overwriting():
    api = ScanDrive()
    api.items["duplicate"] = {**copy.deepcopy(api.items["file"]), "id": "duplicate"}
    plan = scan_loose_files(api)
    assert all(m["blocked"] for m in plan["moves"] if m["id"] in {"file", "duplicate"})


def test_cancelled_scan_and_shortcuts_never_write():
    api = ScanDrive()
    api.items["shortcut"] = {"id": "shortcut", "name": "Atalho", "mimeType": "application/vnd.google-apps.shortcut", "parents": ["root"]}
    cancelled = scan_loose_files(api, cancelled=lambda: True)
    assert not cancelled["complete"]
    complete = scan_loose_files(api)
    assert complete["stats"]["shortcuts"] == 1
    assert "shortcut" not in {m["id"] for m in complete["moves"]}
    assert api.writes == []

import copy

import pytest

from smart_folder.drive_organizer import build_plan, execute_plan


class Drive:
    root = "root"

    def __init__(self):
        self.items = {
            "client": {"id": "client", "name": "Empresa antiga", "mimeType": "application/vnd.google-apps.folder", "parents": ["root"], "version": "1"},
            "file": {"id": "file", "name": "Relatório.pdf", "mimeType": "application/pdf", "createdTime": "2026-10-15T12:00:00Z", "parents": ["client"], "version": "1"},
            "existing": {"id": "existing", "name": "Preservar", "mimeType": "application/vnd.google-apps.folder", "parents": ["client"], "version": "1"},
        }
        self.writes = []

    def get(self, identity):
        return copy.deepcopy(self.items[identity])

    def children(self, parent):
        return [copy.deepcopy(i) for i in self.items.values() if parent in i.get("parents", [])]

    def create_folder(self, name, parent):
        identity = f"new{len(self.items)}"
        self.items[identity] = {"id": identity, "name": name, "mimeType": "application/vnd.google-apps.folder", "parents": [parent], "version": "1"}
        self.writes.append(("create", identity))
        return self.get(identity)

    def move(self, identity, origin, target):
        self.items[identity]["parents"] = [target]
        self.writes.append(("move", identity))

    def rename(self, identity, name):
        self.items[identity]["name"] = name
        self.writes.append(("rename", identity))


def test_preview_is_read_only_and_execute_moves_only_direct_files():
    api = Drive()
    plan = build_plan(api, "client", "Empresa")
    assert api.writes == []
    assert len(plan["moves"]) == 1
    assert plan["moves"][0]["path"] == ["PDFs", "2026", "10"]
    result = execute_plan(api, plan)
    assert result["status"] == "completed"
    assert api.items["client"]["name"] == "Empresa"
    assert api.items["existing"]["parents"] == ["client"]
    assert api.items["file"]["parents"] != ["client"]


def test_changed_file_aborts_before_any_write():
    api = Drive()
    plan = build_plan(api, "client", "Empresa")
    api.items["file"]["version"] = "2"
    with pytest.raises(ValueError):
        execute_plan(api, plan)
    assert api.writes == []


def test_scope_escape_is_blocked():
    api = Drive()
    api.items["client"]["parents"] = ["other"]
    with pytest.raises(ValueError):
        build_plan(api, "client", "Empresa")


def test_duplicate_target_names_block_preview():
    api = Drive()
    for identity in ("a", "b"):
        api.items[identity] = {"id": identity, "name": "PDFs", "mimeType": "application/vnd.google-apps.folder", "parents": ["client"]}
    with pytest.raises(ValueError):
        build_plan(api, "client", "Empresa")


def test_write_failure_reports_partial_results_without_retry():
    api = Drive()
    plan = build_plan(api, "client", "Empresa")
    api.move = lambda *args: (_ for _ in ()).throw(ValueError("failure"))
    result = execute_plan(api, plan)
    assert result["status"] == "partial"
    assert result["moved"] == []
    assert result["created"]

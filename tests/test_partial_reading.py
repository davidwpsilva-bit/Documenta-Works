import json

import pytest

from documenta_works.search import AuthorizedSearch
from documenta_works.sync import sync_inventory
from documenta_works.paths import atomic_json, context_key, resolve_paths
from documenta_works.browser_setup import SetupController
from test_agent_sync_access import context
from test_sync_resume import two_folders


def test_partial_inventory_is_searchable_and_reports_incomplete_coverage(tmp_path):
    api = two_folders()
    api.denied.add("second")
    sync_inventory(api, context(), tmp_path)
    service = AuthorizedSearch(api, context(), tmp_path)
    result = service.search("", "kickoff")
    assert [item["fileId"] for item in result["results"]] == ["f1"]
    assert result["inventory"]["completeInAccessibleScope"] is False
    assert result["inventory"]["pendingFolders"] == 1
    assert "incompleta" in result["warning"].lower()
    assert service.status()["complete"] is False
    assert service.clients()["total"] == 2  # Folders remain visible despite partial document collection.
    missing = service.search("cliente ausente")
    assert missing["status"] == "client_not_found"
    assert "incompleta" in missing["warning"].lower()
    api.denied.clear()
    sync_inventory(api, context(), tmp_path)
    assert service.status()["complete"] is True
    assert len(service.search()["results"]) == 2


@pytest.mark.parametrize("failure", ["f1", "client", "root", "account"])
def test_partial_inventory_still_checks_live_authorization(tmp_path, failure):
    api = two_folders()
    api.denied.add("second")
    sync_inventory(api, context(), tmp_path)
    assert AuthorizedSearch(api, context(), tmp_path).search()["results"]
    if failure == "account":
        api.identity = lambda: "other"
    else:
        api.denied.add(failure)
    service = AuthorizedSearch(api, context(), tmp_path)
    output = json.dumps([service.search("", "kickoff"), service.clients()])
    assert "Kickoff secreto" not in output
    assert "Empresa Árvore" not in output


def test_complete_inventory_is_preferred_over_partial_candidate(tmp_path):
    api = two_folders()
    sync_inventory(api, context(), tmp_path)
    before = (tmp_path / "inventory_latest.json").read_bytes()
    api.denied.add("second")
    sync_inventory(api, context(), tmp_path)
    assert AuthorizedSearch(api, context(), tmp_path).status()["complete"] is True
    assert (tmp_path / "inventory_latest.json").read_bytes() == before


def test_partial_candidate_with_wrong_scope_is_blocked(tmp_path):
    api = two_folders()
    api.denied.add("second")
    sync_inventory(api, context(), tmp_path)
    candidate = json.loads((tmp_path / "candidate.json").read_text())
    candidate["rootId"] = "different"
    atomic_json(tmp_path / "candidate.json", candidate)
    assert AuthorizedSearch(api, context(), tmp_path).search()["status"] == "access_unverified"


def test_partial_setup_is_ready_and_can_resume_to_complete(tmp_path, monkeypatch):
    api = two_folders()
    paths = resolve_paths(tmp_path, "linux")
    controller = SetupController(paths)
    controller.api, controller.auth = api, context()
    monkeypatch.setattr(SetupController, "check_assistant", lambda *a: {})
    monkeypatch.setattr("documenta_works.assistants.prepare_integration", lambda *a, **kw: {})
    monkeypatch.setattr("documenta_works.global_integration.registered_mcp",
                        lambda *a: {"command": "python", "args": []})
    monkeypatch.setattr("documenta_works.doctor.probe_mcp", lambda **kw: {"ok": True})
    api.denied.add("second")
    controller.sync("root", "codex")
    assert controller.status()["ready"] is True
    assert controller.status()["pendingSync"] is True
    assert controller.status()["lastCollection"]["complete"] is False
    assert "incompleta" in controller.status()["message"].lower()
    saved = json.loads((paths.config / "config.json").read_text())
    directory = paths.data / "contexts" / context_key(saved["account_id"], saved["root_id"])
    assert AuthorizedSearch(api, saved, directory).search()["results"]
    monkeypatch.setattr("documenta_works.config.load_service",
                        lambda _: AuthorizedSearch(api, saved, directory))
    monkeypatch.setattr("documenta_works.vault.SecureVault", lambda: object())
    api.denied.clear()
    reopened = SetupController(paths)
    monkeypatch.setattr(reopened, "prepare_semantic_index", lambda **kw: None)
    reopened.restore()
    assert reopened.status()["ready"] is True
    assert reopened.status()["pendingSync"] is False
    assert reopened.status()["lastCollection"]["complete"] is True

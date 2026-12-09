import json

import pytest

from documenta_works.drive import DriveError, FOLDER
from documenta_works.sync import sync_inventory
from test_agent_sync_access import FakeDrive, context


def test_runtime_reports_missing_checkpoint_backend(monkeypatch):
    import importlib
    from documenta_works.preflight import runtime_check

    original = importlib.import_module

    def import_module(name, *args, **kwargs):
        if name == "sqlite3":
            raise ImportError()
        return original(name, *args, **kwargs)

    monkeypatch.setattr(importlib, "import_module", import_module)
    result = runtime_check()
    assert result["ok"] is False and "sqlite3" in result["message"]


def two_folders():
    api = FakeDrive()
    api.items["second"] = dict(id="second", name="Segunda", mimeType=FOLDER, parents=["root"])
    api.items["f2"] = dict(api.items["f1"], id="f2", parents=["second"])
    return api


def test_retry_reads_only_failed_folder_and_keeps_successful_files(tmp_path):
    api = two_folders()
    api.denied.add("second")
    result = sync_inventory(api, context(), tmp_path)
    assert result["status"] == "partial"
    assert result["files"] == 1
    api.denied.clear()
    original = api.children
    listed = []

    def children(fid):
        listed.append(fid)
        return original(fid)

    api.children = children
    result = sync_inventory(api, context(), tmp_path)
    assert result["status"] == "complete"
    assert result["resumed"] is True
    assert listed == ["second"]
    assert len(json.loads((tmp_path / "inventory_latest.json").read_text())["files"]) == 2


def test_bad_item_does_not_stop_next_file_and_remains_pending(tmp_path):
    api = two_folders()
    original = api.children

    def children(fid):
        if fid == "client":
            yield {"parents": ["client"], "mimeType": "application/pdf"}
        yield from original(fid)

    api.children = children
    result = sync_inventory(api, context(), tmp_path)
    assert result["status"] == "partial"
    assert result["files"] == 2
    assert result["pending_folders"] == 1
    api.children = original
    assert sync_inventory(api, context(), tmp_path)["status"] == "complete"


def test_interrupted_folder_saves_metadata_and_replays_without_duplicates(tmp_path):
    api = two_folders()
    original = api.children

    def children(fid):
        yield from original(fid)
        if fid == "client":
            raise DriveError("network_unavailable")

    api.children = children
    assert sync_inventory(api, context(), tmp_path)["files"] == 2
    api.children = original
    result = sync_inventory(api, context(), tmp_path)
    assert result["status"] == "complete"
    files = json.loads((tmp_path / "inventory_latest.json").read_text())["files"]
    assert len(files) == len({f["id"] for f in files}) == 2


def test_process_interruption_resumes_completed_folders(tmp_path):
    api = two_folders()

    def progress(value):
        if value["files"] == 1:
            raise SystemExit()

    with pytest.raises(SystemExit):
        sync_inventory(api, context(), tmp_path, progress=progress)
    original = api.children
    listed = []
    api.children = lambda fid: listed.append(fid) or original(fid)
    result = sync_inventory(api, context(), tmp_path)
    assert result["status"] == "complete"
    assert "client" not in listed and "root" not in listed


def test_complete_collection_starts_fresh_next_time(tmp_path):
    api = two_folders()
    assert sync_inventory(api, context(), tmp_path)["status"] == "complete"
    api.items["new"] = dict(api.items["f1"], id="new")
    result = sync_inventory(api, context(), tmp_path)
    assert result["status"] == "complete" and result["files"] == 3
    assert result["resumed"] is False


def test_resume_rejects_changed_scope_and_wrong_account(tmp_path):
    api = two_folders()
    api.denied.add("second")
    assert sync_inventory(api, context(), tmp_path)["status"] == "partial"
    api.denied.clear()
    api.identity = lambda: "wrong-account"
    assert sync_inventory(api, context(), tmp_path)["status"] == "failed"
    api.identity = lambda: "account-a"
    other = dict(context(), root_id="client")
    result = sync_inventory(api, other, tmp_path)
    assert result["status"] == "failed"
    assert "resumed" not in result or not result["resumed"]


def test_partial_initial_setup_can_resume_after_reopening_without_oauth(tmp_path, monkeypatch):
    from documenta_works.browser_setup import SetupController
    from documenta_works.paths import resolve_paths, context_key
    from documenta_works.search import AuthorizedSearch

    paths = resolve_paths(tmp_path, "linux")
    api = two_folders()

    class Vault:
        def put(self, *args):
            pass

    monkeypatch.setattr(SetupController, "check_assistant", lambda *a: {})
    monkeypatch.setattr("documenta_works.assistants.prepare_integration", lambda *a, **kw: {})
    monkeypatch.setattr(
        "documenta_works.global_integration.registered_mcp",
        lambda *a: {"command": "python", "args": []},
    )
    monkeypatch.setattr("documenta_works.doctor.probe_mcp", lambda **kw: {"ok": True})
    monkeypatch.setattr("documenta_works.vault.SecureVault", Vault)
    controller = SetupController(paths)
    controller.api, controller.auth, controller.vault = api, context(), Vault()
    api.denied.add("second")
    controller.sync("root", "codex")
    assert controller.status()["ready"]
    assert (paths.config / "config.json").exists()
    pending_path = paths.config / "pending-sync.json"
    pending = json.loads(pending_path.read_text())
    assert pending["assistant"] == "codex"
    reopened = SetupController(paths)
    assert reopened.status()["pendingSync"] is True
    monkeypatch.setattr(
        "documenta_works.config.load_service",
        lambda _: AuthorizedSearch(
            api,
            pending,
            paths.data / "contexts" / context_key(pending["account_id"], pending["root_id"]),
        ),
    )
    api.denied.clear()
    original = api.children
    listed = []
    api.children = lambda fid: listed.append(fid) or original(fid)
    monkeypatch.setattr(reopened, "prepare_semantic_index", lambda **kw: None)
    reopened.restore()
    assert reopened.status()["ready"]
    assert listed == ["second"]
    assert (paths.config / "config.json").exists()
    assert not pending_path.exists()


def test_partial_refresh_preserves_scope_and_complete_inventory(tmp_path, monkeypatch):
    from documenta_works.browser_setup import SetupController
    from documenta_works.paths import resolve_paths, atomic_json, context_key

    paths = resolve_paths(tmp_path, "linux")
    api = two_folders()
    old = dict(context(), schemaVersion=1, assistant="codex")
    atomic_json(paths.config / "config.json", old)
    directory = paths.data / "contexts" / context_key(old["account_id"], old["root_id"])
    assert sync_inventory(api, old, directory)["status"] == "complete"
    before = (directory / "inventory_latest.json").read_bytes()
    controller = SetupController(paths)
    controller.api, controller.auth = api, old
    monkeypatch.setattr(controller, "check_assistant", lambda _: {})
    monkeypatch.setattr("documenta_works.assistants.prepare_integration", lambda *a, **kw: {})
    monkeypatch.setattr("documenta_works.global_integration.registered_mcp",
                        lambda *a: {"command": "python", "args": []})
    monkeypatch.setattr("documenta_works.doctor.probe_mcp", lambda **kw: {"ok": True})
    api.denied.add("second")
    controller.sync("root", "codex")
    saved = json.loads((paths.config / "config.json").read_text())
    assert all(saved[key] == value for key, value in old.items())
    assert controller.status()["ready"]
    assert controller.status()["pendingSync"]
    assert (directory / "inventory_latest.json").read_bytes() == before


def test_retry_after_mcp_failure_keeps_completed_collection(tmp_path, monkeypatch):
    from pathlib import Path
    original_read = Path.read_text
    def windows_read(path, *args, **kwargs):
        if path.name == "inventory_latest.json":
            assert kwargs.get("encoding") == "utf-8"
        return original_read(path, *args, **kwargs)
    monkeypatch.setattr(Path, "read_text", windows_read)
    from documenta_works.browser_setup import SetupController, SetupUIError
    from documenta_works.paths import resolve_paths

    paths = resolve_paths(tmp_path, "linux")
    api = two_folders()
    controller = SetupController(paths)
    controller.api, controller.auth = api, context()
    monkeypatch.setattr(controller, "check_assistant", lambda _: {})
    monkeypatch.setattr("documenta_works.assistants.prepare_integration", lambda *a, **kw: {})
    monkeypatch.setattr(
        "documenta_works.global_integration.registered_mcp",
        lambda *a: {"command": "python", "args": []},
    )
    monkeypatch.setattr("documenta_works.doctor.probe_mcp", lambda **kw: {"ok": False})
    with pytest.raises(SetupUIError, match="não respondeu"):
        controller.sync("root", "codex")

    def forbidden(_):
        pytest.fail("A completed collection must not be read again to retry MCP preparation")

    api.children = forbidden
    monkeypatch.setattr("documenta_works.doctor.probe_mcp", lambda **kw: {"ok": True})
    prepared = []
    monkeypatch.setattr(controller, "prepare_semantic_index", lambda **kw: prepared.append(kw))
    controller.sync("", "codex")
    assert prepared == [{"automatic": True}]
    assert controller.status()["ready"]
    assert not (paths.config / "pending-sync.json").exists()


def test_killed_process_unlocks_and_reuses_durable_work(tmp_path):
    import os
    from pathlib import Path
    import subprocess
    import sys

    project = Path(__file__).resolve().parents[1]
    code = """
import sys,time
from test_sync_resume import two_folders
from test_agent_sync_access import context
from documenta_works.sync import sync_inventory
def progress(value):
    if value['files'] == 1:
        print('saved',flush=True)
        time.sleep(30)
sync_inventory(two_folders(),context(),sys.argv[1],progress=progress)
"""
    child = subprocess.Popen(
        [sys.executable, "-c", code, str(tmp_path)],
        env=dict(
            os.environ, PYTHONPATH=os.pathsep.join([str(project / "src"), str(project / "tests")])
        ),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert child.stdout.readline().strip() == "saved"
        assert sync_inventory(two_folders(), context(), tmp_path)["status"] == "failed"
        child.kill()
        child.wait(timeout=10)
        api = two_folders()
        original, listed = api.children, []
        api.children = lambda fid: listed.append(fid) or original(fid)
        result = sync_inventory(api, context(), tmp_path)
        assert result["status"] == "complete"
        assert listed == ["second"]
    finally:
        if child.poll() is None:
            child.kill()
            child.wait(timeout=10)


def test_missing_parent_metadata_uses_fresh_parent_listing(tmp_path):
    api = two_folders()
    original_get = api.get
    original_children = api.children
    def get(fid):
        item = original_get(fid)
        if fid == "second":
            item.pop("parents", None)
        return item
    api.get = get
    api.children = original_children
    result = sync_inventory(api, context(), tmp_path)
    assert result["status"] == "complete"
    assert result["files"] == 2


def test_stale_checkpoint_cannot_prove_missing_parent_scope(tmp_path):
    api = two_folders()
    api.denied.add("second")
    assert sync_inventory(api, context(), tmp_path)["status"] == "partial"
    api.denied.clear()
    api.items["second"].pop("parents")
    result = sync_inventory(api, context(), tmp_path)
    assert result["status"] == "partial"
    assert result["pending_folders"] == 1


def test_resume_rediscovers_key_before_retrying_metadata(tmp_path):
    api = two_folders()
    api.denied.add("second")
    assert sync_inventory(api, context(), tmp_path)["status"] == "partial"
    api.denied.clear()
    old_get, old_children = api.get, api.children
    keys = set()
    def get(fid):
        if fid == "second" and fid not in keys:
            raise DriveError("not_found")
        return old_get(fid)
    def children(fid):
        result = old_children(fid)
        if fid == "root":
            keys.add("second")
        return result
    api.get, api.children = get, children
    assert sync_inventory(api, context(), tmp_path)["status"] == "complete"
    assert "second" in keys


def test_drive_remembers_descendant_resource_key_without_exposing_it():
    from documenta_works.drive import DriveClient
    api = DriveClient(None)
    def request(endpoint, params):
        assert "resourceKey" in params["fields"]
        return {"files": [{"id": "child", "mimeType": FOLDER, "resourceKey": "test-key", "parents": ["root"]}]}
    api._request = request
    items = list(api.children("root"))
    assert api.resource_keys["child"] == "test-key"
    assert "resourceKey" not in items[0]


def test_automatic_resume_after_deadline_keeps_completed_folders(tmp_path, monkeypatch):
    from types import SimpleNamespace

    import documenta_works.sync as sync

    api = two_folders()
    clock = 0

    def progress(_):
        nonlocal clock
        clock += 1

    monkeypatch.setattr(sync, "time", SimpleNamespace(monotonic=lambda: clock))
    result = sync_inventory(
        api, dict(context(), root_id="all_drive"), tmp_path,
        progress=progress, deadline_seconds=1, auto_resume=True,
    )

    assert result["status"] == "complete"
    assert result["resumed"] is True
    assert result["folders"] == 3
    assert result["files"] == 2


def test_automatic_resume_stops_when_deadline_passes_without_progress(tmp_path, monkeypatch):
    from types import SimpleNamespace

    import documenta_works.sync as sync

    ticks = iter((0, 0, 1))
    monkeypatch.setattr(sync, "time", SimpleNamespace(monotonic=lambda: next(ticks)))
    result = sync_inventory(
        two_folders(), dict(context(), root_id="all_drive"), tmp_path,
        deadline_seconds=1, auto_resume=True,
    )

    assert result["status"] == "partial"
    assert result["folders"] == 0

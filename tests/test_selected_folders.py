import json

import pytest

from documenta_works import folder_scope
from documenta_works.drive import DriveError, FOLDER
from documenta_works.search import AuthorizedSearch
from documenta_works.sync import sync_inventory
from test_agent_sync_access import FakeDrive


def drive():
    api = FakeDrive()
    api.items["second"] = dict(id="second", name="Outra pasta", mimeType=FOLDER)
    api.items["f2"] = dict(api.items["f1"], id="f2", name="Kickoff outro", parents=["second"])
    return api


def test_selection_is_canonical_bounded_and_never_expands_scope():
    roots, keys = folder_scope.parse_selection(["client", "second", "client"])
    assert roots == ["client", "second"] and keys == {}
    assert folder_scope.selection_id(roots) == folder_scope.selection_id(list(reversed(roots)))
    for invalid in ([], ["all_drive", "client"], ["root", "client"], ["a"] * 101):
        with pytest.raises((DriveError, ValueError)):
            folder_scope.parse_selection(invalid)


def test_multiple_roots_sync_and_live_scope_revocation(tmp_path):
    api = drive()
    roots = ["client", "second"]
    ctx = dict(account_id="account-a", root_id=folder_scope.selection_id(roots), root_ids=roots)
    scoped = folder_scope.SelectedFolders(api, ctx)
    assert sync_inventory(scoped, ctx, tmp_path)["status"] == "complete"
    service = AuthorizedSearch(scoped, ctx, tmp_path)
    assert len(service.search(topic="kickoff")["results"]) == 2
    api.items["f1"]["parents"] = ["outside"]
    assert len(service.search(topic="kickoff")["results"]) == 1
    api.denied.add("second")
    output = json.dumps(service.search(topic="kickoff"))
    assert "Kickoff" not in output and "access_unverified" in output


def test_overlapping_roots_deduplicate_and_failed_refresh_preserves_snapshot(tmp_path):
    api = drive()
    roots = ["root-real", "client"]
    api.items["root-real"] = dict(api.items["root"], id="root-real")
    api.items["client"]["parents"] = ["root-real"]
    ctx = dict(account_id="account-a", root_id=folder_scope.selection_id(roots), root_ids=roots)
    scoped = folder_scope.SelectedFolders(api, ctx)
    assert sync_inventory(scoped, ctx, tmp_path)["status"] == "complete"
    old = (tmp_path / "inventory_latest.json").read_bytes()
    assert len(json.loads(old)["files"]) == 1
    api.denied.add("client")
    assert sync_inventory(scoped, ctx, tmp_path)["status"] == "failed"
    assert (tmp_path / "inventory_latest.json").read_bytes() == old


def test_resource_keys_are_not_returned_in_selection_ids():
    roots, keys = folder_scope.parse_selection(
        ["https://drive.google.com/drive/folders/client?resourcekey=test-key", "second"]
    )
    assert keys == {"client": "test-key"}
    assert "test-key" not in folder_scope.selection_id(roots)


def test_browse_folders_is_paged_and_filters_at_api(monkeypatch):
    from documenta_works.drive import DriveClient

    api = DriveClient(object())
    captured = []
    monkeypatch.setattr(
        api,
        "_request",
        lambda endpoint, params: (
            captured.append(params)
            or {"files": [dict(id="client", name="Pasta")], "nextPageToken": "next"}
        ),
    )
    page = api.browse_folders(parent="root", page_token="previous")
    assert page["nextPageToken"] == "next" and page["folders"][0]["id"] == "client"
    assert "mimeType = 'application/vnd.google-apps.folder'" in captured[0]["q"]
    assert "'root' in parents" in captured[0]["q"]
    assert captured[0]["pageToken"] == "previous"
    assert "trashed = false" in captured[0]["q"]


def test_controller_browsing_does_not_change_authorized_selection(tmp_path):
    from documenta_works.browser_setup import SetupController, SetupUIError
    from documenta_works.paths import resolve_paths

    controller = SetupController(resolve_paths(tmp_path, "linux"))
    with pytest.raises(SetupUIError):
        controller.browse("root", "mine", None)
    api = drive()
    api.browse_folders = lambda **kw: {
        "folders": [{"id": "client", "name": "Pasta"}],
        "nextPageToken": "next",
    }
    controller.api = api
    controller.auth = {"account_id": "account-a", "credential_ref": "private"}
    controller.browse("root", "mine", None)
    assert controller.status()["folderBrowser"]["folders"][0]["id"] == "client"
    assert "root_id" not in controller.auth


def test_controller_multiple_roots_persist_without_key_material(tmp_path, monkeypatch):
    from documenta_works.browser_setup import SetupController
    from documenta_works.paths import resolve_paths

    paths = resolve_paths(tmp_path, "linux")
    controller = SetupController(paths)
    controller.api = drive()
    controller.auth = {"account_id": "account-a", "credential_ref": "private"}
    saved = {}

    class Vault:
        def put(self, ref, value):
            saved[ref] = value

    controller.vault = Vault()
    monkeypatch.setattr(controller, "check_assistant", lambda _: {})
    monkeypatch.setattr("documenta_works.assistants.prepare_integration", lambda *a, **kw: {})
    monkeypatch.setattr(
        "documenta_works.global_integration.registered_mcp",
        lambda *a: {"command": "python", "args": []},
    )
    monkeypatch.setattr("documenta_works.doctor.probe_mcp", lambda **kw: {"ok": True})
    monkeypatch.setattr(controller, "prepare_semantic_index", lambda **kw: None)
    controller.sync(
        ["https://drive.google.com/drive/folders/client?resourcekey=key-material", "second"],
        "codex",
    )
    raw = (paths.config / "config.json").read_text()
    config = json.loads(raw)
    assert config["root_ids"] == ["client", "second"]
    assert "key-material" not in raw
    assert list(saved.values()) == [b"key-material"]
    assert controller.status()["ready"]
    assert controller.status()["selectedFolders"][0]["id"] == "client"


def test_config_reload_restores_selection_and_vault_keys(tmp_path, monkeypatch):
    from documenta_works.config import load_service
    from documenta_works.paths import resolve_paths, atomic_json

    paths = resolve_paths(tmp_path, "linux")
    roots = ["client", "second"]
    config = dict(
        schemaVersion=1,
        account_id="account-a",
        credential_ref="private",
        root_id=folder_scope.selection_id(roots),
        root_ids=roots,
        resource_key_refs={"client": "key-reference"},
    )
    atomic_json(paths.config / "config.json", config)

    class Vault:
        def get(self, ref):
            assert ref == "key-reference"
            return b"key-material"

    monkeypatch.setattr("documenta_works.vault.SecureVault", Vault)
    monkeypatch.setattr("documenta_works.oauth.load_credentials", lambda *a: object())
    monkeypatch.setattr("documenta_works.drive.DriveClient", lambda *a, **kw: drive())
    monkeypatch.setattr("documenta_works.config.resolve_paths", lambda: paths)
    service = load_service(paths.config / "config.json")
    assert isinstance(service.api, folder_scope.SelectedFolders)
    assert service.api.resource_keys["client"] == "key-material"

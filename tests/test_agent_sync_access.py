import json
import pytest
from documenta_works.sync import sync_inventory
from documenta_works.search import AuthorizedSearch
from documenta_works.drive import DriveError

FOLDER = "application/vnd.google-apps.folder"


class FakeDrive:
    def __init__(self):
        self.items = {
            "root": {"id": "root", "name": "Documentação", "mimeType": FOLDER},
            "client": {
                "id": "client",
                "name": "Empresa Árvore",
                "mimeType": FOLDER,
                "parents": ["root"],
            },
            "f1": {
                "id": "f1",
                "name": "Kickoff secreto",
                "mimeType": "application/pdf",
                "parents": ["client"],
                "version": "1",
                "webViewLink": "https://drive.google.com/file/d/f1/view",
            },
            "link": {
                "id": "link",
                "name": "External",
                "mimeType": "application/vnd.google-apps.shortcut",
                "parents": ["root"],
            },
        }
        self.denied = set()
        self.calls = []

    def identity(self):
        return "account-a"

    def get(self, fid):
        self.calls.append(fid)
        if fid in self.denied:
            raise DriveError("access_denied")
        if fid in {"all_shared", "all_drive"}:
            return {"id": fid, "name": fid, "mimeType": FOLDER, "trashed": False}
        return dict(self.items[fid])

    def children(self, fid):
        self.get(fid)
        if fid == "all_drive":
            return [dict(x) for x in self.items.values() if "root" in x.get("parents", [])]
        if fid == "all_shared":
            return [dict(self.items["client"], parents=["all_shared"])]
        return [dict(x) for x in self.items.values() if fid in x.get("parents", [])]


def context():
    return {"account_id": "account-a", "root_id": "root", "credential_ref": "test"}


def test_sync_rejects_concurrent_operation(tmp_path):
    lock = tmp_path / ".sync.lock"
    lock.write_text("busy")
    api = FakeDrive()
    assert sync_inventory(api, context(), tmp_path)["status"] == "failed"
    assert not api.calls


def test_sync_scope_shortcuts_metadata_and_atomic_failure(tmp_path):
    api = FakeDrive()
    result = sync_inventory(api, context(), tmp_path)
    assert result["status"] == "complete"
    active = (tmp_path / "inventory_latest.json").read_bytes()
    data = json.loads(active)
    assert len(data["files"]) == 1 and data["shortcuts"] == 1
    assert data["files"][0]["path"] == ["Empresa Árvore"]
    assert "link" not in api.calls
    api.denied.add("client")
    assert sync_inventory(api, context(), tmp_path)["status"] == "partial"
    assert (tmp_path / "inventory_latest.json").read_bytes() == active


@pytest.mark.parametrize("failure", ["f1", "client", "root"])
def test_revoked_file_or_ancestor_never_leaks(tmp_path, failure):
    api = FakeDrive()
    sync_inventory(api, context(), tmp_path)
    api.denied.add(failure)
    service = AuthorizedSearch(api, context(), tmp_path)
    output = json.dumps([service.search("", "kickoff"), service.clients(), service.status()])
    assert "Kickoff secreto" not in output
    assert "Empresa Árvore" not in output
    assert "https://drive.google.com" not in output


def test_fresh_name_and_parent_moved_outside_root(tmp_path):
    api = FakeDrive()
    sync_inventory(api, context(), tmp_path)
    api.items["f1"]["parents"] = ["outside"]
    assert AuthorizedSearch(api, context(), tmp_path).search("", "kickoff")["results"] == []


def test_wrong_account_blocks_sync_and_search(tmp_path):
    api = FakeDrive()
    sync_inventory(api, context(), tmp_path)
    api.identity = lambda: "wrong"
    assert sync_inventory(api, context(), tmp_path)["status"] == "failed"
    result = AuthorizedSearch(api, context(), tmp_path).search("", "kickoff")
    assert result["status"] == "access_unverified" and result["results"] == []


def test_current_metadata_replaces_stale_inventory_names(tmp_path):
    api = FakeDrive()
    sync_inventory(api, context(), tmp_path)
    api.items["client"]["name"] = "Nome novo"
    api.items["f1"]["name"] = "Kickoff novo"
    result = AuthorizedSearch(api, context(), tmp_path).search("", "kickoff")
    assert result["results"][0]["name"] == "Kickoff novo"
    assert result["results"][0]["path"] == ["Nome novo"]
    assert result["inventory"]["liveDriveAccessChecked"]


def test_inventory_limit_preserves_previous(tmp_path):
    api = FakeDrive()
    sync_inventory(api, context(), tmp_path)
    old = (tmp_path / "inventory_latest.json").read_bytes()
    assert sync_inventory(api, context(), tmp_path, max_folders=1)["status"] == "partial"
    assert (tmp_path / "inventory_latest.json").read_bytes() == old


def test_search_checks_candidates_not_entire_catalog(tmp_path):
    api = FakeDrive()
    for i in range(100):
        api.items[f"other{i}"] = dict(api.items["f1"], id=f"other{i}", name=f"Backup {i}")
    sync_inventory(api, context(), tmp_path)
    api.calls.clear()
    result = AuthorizedSearch(api, context(), tmp_path).search("", "kickoff")
    assert result["total"] == 1
    assert len(api.calls) < 10


def test_do_not_traverse_folder_now_outside_root(tmp_path):
    api = FakeDrive()
    old_children = api.children

    def children(fid):
        if fid == "root":
            items = old_children(fid)
            api.items["client"]["parents"] = ["outside"]
            return items
        pytest.fail("Must not traverse moved folder")

    api.children = children
    assert sync_inventory(api, context(), tmp_path)["status"] == "partial"


def test_deep_hierarchy_caches_verified_ancestors_without_repeated_gets(tmp_path):
    api = FakeDrive()
    # Build a 6-level deep folder chain: root -> f0 -> f1 -> f2 -> f3 -> f4 -> f5
    parent = "root"
    for level in range(6):
        fid = f"folder_{level}"
        api.items[fid] = {"id": fid, "name": f"Nível {level}", "mimeType": FOLDER, "parents": [parent]}
        parent = fid
    api.items["deep_doc"] = {
        "id": "deep_doc",
        "name": "Documento profundo",
        "mimeType": "application/pdf",
        "parents": [parent],
    }
    api.calls.clear()
    result = sync_inventory(api, context(), tmp_path)
    assert result["status"] == "complete"
    # Each folder is queried at most twice (1 get + 1 children), never O(depth^2) ancestor gets
    for level in range(6):
        assert api.calls.count(f"folder_{level}") <= 2
    assert api.calls.count("root") <= 2


@pytest.mark.parametrize("virtual_root", ["all_shared", "all_drive"])
def test_virtual_roots_allow_sync_and_live_authorized_search(tmp_path, virtual_root):
    api = FakeDrive()
    ctx = {"account_id": "account-a", "root_id": virtual_root, "credential_ref": "test"}
    result = sync_inventory(api, ctx, tmp_path)
    assert result["status"] == "complete"
    service = AuthorizedSearch(api, ctx, tmp_path)
    search_res = service.search("Empresa Árvore", "kickoff")
    assert search_res["status"] == "ok"
    assert search_res["results"][0]["name"] == "Kickoff secreto"
    assert service.status()["status"] == "ok"

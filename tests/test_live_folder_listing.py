from documenta_works.search import AuthorizedSearch
from documenta_works.drive import FOLDER, DriveError


class API:
    def identity(self):
        return "account"

    def get(self, fid):
        return {"id": fid, "mimeType": FOLDER}

    def children(self, root):
        for i in range(25):
            yield {"id": str(i), "name": f"Folder {i:02}", "mimeType": FOLDER, "parents": [root]}


def test_empty_folders_without_inventory_and_pagination(tmp_path):
    service = AuthorizedSearch(API(), {"account_id": "account", "root_id": "root"}, tmp_path)
    first = service.clients()
    assert first["total"] == 25
    assert first["nextOffset"] == 10
    assert len(first["folders"]) == 10
    last = service.clients(offset=20)
    assert len(last["folders"]) == 5
    assert last["nextOffset"] is None
    assert service.clients(query="24")["matches"] == ["Folder 24"]


def test_failed_page_does_not_claim_complete_listing(tmp_path):
    class Broken(API):
        def children(self, root):
            yield from super().children(root)
            raise DriveError("network_unavailable")
    result = AuthorizedSearch(Broken(), {"account_id": "account", "root_id": "root"}, tmp_path).clients()
    assert result["status"] == "access_unverified"
    assert result["matches"] == []


def test_wrong_account_blocks_listing(tmp_path):
    result = AuthorizedSearch(API(), {"account_id": "other", "root_id": "root"}, tmp_path).clients()
    assert result["status"] == "access_unverified"


def test_trashed_nonfolders_and_outside_scope_are_excluded(tmp_path):
    class Mixed(API):
        def children(self, root):
            yield {"id": "empty", "name": "Empty", "mimeType": FOLDER, "parents": [root]}
            yield {"id": "deleted", "name": "Deleted", "mimeType": FOLDER, "parents": [root], "trashed": True}
            yield {"id": "outside", "name": "Outside", "mimeType": FOLDER, "parents": ["other"]}
            yield {"id": "file", "name": "File", "mimeType": "application/pdf", "parents": [root]}
    result = AuthorizedSearch(Mixed(), {"account_id": "account", "root_id": "root"}, tmp_path).clients()
    assert result["matches"] == ["Empty"]


def test_selected_container_navigation_and_recursive_tree(tmp_path):
    from test_agent_sync_access import FakeDrive, context
    from documenta_works.folder_scope import SelectedFolders, selection_id
    from documenta_works.drive import FOLDER
    api = FakeDrive()
    api.items["nested"] = {"id": "nested", "name": "Grupo SAGA", "mimeType": FOLDER, "parents": ["client"]}
    api.items["container"] = dict(api.items.pop("root"), id="container")
    api.items["client"]["parents"] = ["container"]
    ctx = dict(context(), root_ids=["container"], root_id=selection_id(["container"]))
    service = AuthorizedSearch(SelectedFolders(api, ctx), ctx, tmp_path)
    assert service.clients()["matches"] == ["Empresa Árvore"]
    assert service.clients(folder_id="client")["matches"] == ["Grupo SAGA"]
    assert service.clients(recursive=True)["total"] == 2
    assert service.clients(folder_id="outside")["status"] == "access_unverified"


def test_document_search_by_nested_client_path(tmp_path):
    from test_agent_sync_access import FakeDrive, context
    from documenta_works.sync import sync_inventory
    api = FakeDrive()
    api.items["saga"] = {"id": "saga", "name": "Grupo SAGA", "mimeType": FOLDER, "parents": ["client"]}
    api.items["f1"]["parents"] = ["saga"]
    sync_inventory(api, context(), tmp_path)
    service = AuthorizedSearch(api, context(), tmp_path)
    assert service.search("Grupo SAGA")["results"][0]["fileId"] == "f1"
    result = service.search("Saga")
    assert result["status"] == "ok"
    assert result["resolvedClient"] == {"query": "Saga", "name": "Grupo SAGA"}
    assert result["results"][0]["fileId"] == "f1"
    missing = service.search("Cliente Inexistente")
    assert missing["status"] == "client_not_found"
    assert missing["results"] == []

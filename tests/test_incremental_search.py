from documenta_works.sync import sync_inventory
from documenta_works.search import AuthorizedSearch
from test_incremental_sync import ChangesDrive


def test_my_drive_canonical_root_remains_searchable(tmp_path):
    api = ChangesDrive()
    context = {"account_id": "account", "root_id": "root"}
    assert sync_inventory(api, context, tmp_path)["status"] == "complete"
    result = AuthorizedSearch(api, context, tmp_path).search()
    assert {r["fileId"] for r in result["results"]} == {"one", "two"}

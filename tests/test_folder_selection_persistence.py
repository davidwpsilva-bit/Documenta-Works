import json

import pytest

from documenta_works.browser_setup import SetupController, SetupUIError
from documenta_works.paths import resolve_paths
from test_agent_sync_access import FakeDrive, context


class Vault:
    def __init__(self):
        self.values = {}

    def put(self, ref, value):
        self.values[ref] = value

    def get(self, ref):
        return self.values[ref]


def connected(paths, account="account-a"):
    c = SetupController(paths)
    c.auth = dict(context(), account_id=account)
    c.api, c.vault = FakeDrive(), Vault()
    c.restore_folder_selection(account)
    return c


def test_selection_survives_reopening_before_first_collection(tmp_path):
    paths = resolve_paths(tmp_path, "linux")
    c = connected(paths)
    c.save_folder_selection(
        [{"value": "https://drive.google.com/drive/folders/client", "name": "Minha pasta"}]
    )
    assert not (paths.config / "config.json").exists()
    assert not (paths.config / "pending-sync.json").exists()
    reopened = SetupController(paths)
    assert reopened.status()["selectedFolders"] == [
        {"id": "client", "name": "Minha pasta", "value": "client"}
    ]


def test_deduplication_clear_and_account_isolation(tmp_path):
    paths = resolve_paths(tmp_path, "linux")
    a = connected(paths)
    a.save_folder_selection(
        [{"value": "client", "name": "Pasta A"}, {"value": "client", "name": "Pasta A"}]
    )
    assert len(a.status()["selectedFolders"]) == 1
    b = connected(paths, "account-b")
    assert b.status()["selectedFolders"] == []
    b.save_folder_selection([{"value": "second", "name": "Pasta B"}])
    a.restore_folder_selection("account-a")
    assert a.status()["selectedFolders"][0]["id"] == "client"
    a.save_folder_selection([])
    assert connected(paths).status()["selectedFolders"] == []
    assert connected(paths, "account-b").status()["selectedFolders"][0]["id"] == "second"


def test_resource_key_is_kept_only_in_vault_and_retained_on_edit(tmp_path):
    paths = resolve_paths(tmp_path, "linux")
    c = connected(paths)
    c.save_folder_selection(
        [
            {
                "value": "https://drive.google.com/drive/folders/client?resourcekey=PRIVATE_SENTINEL",
                "name": "Pasta",
            }
        ]
    )
    assert b"PRIVATE_SENTINEL" in c.vault.values.values()
    c.save_folder_selection([{"value": "client", "name": "Renomeada"}])
    text = "".join(p.read_text() for p in paths.config.rglob("*.json"))
    assert "PRIVATE_SENTINEL" not in text
    assert "PRIVATE_SENTINEL" not in json.dumps(c.status())
    from documenta_works.folder_selection import resource_keys

    assert resource_keys(paths, "account-a", ["client"], c.vault) == {"client": "PRIVATE_SENTINEL"}


@pytest.mark.parametrize(
    "items",
    [
        None,
        ["client"],
        [{"value": "all_drive"}],
        [{"value": "https://attacker.invalid/folders/client"}],
    ],
)
def test_invalid_selection_does_not_replace_saved_list(tmp_path, items):
    paths = resolve_paths(tmp_path, "linux")
    c = connected(paths)
    c.save_folder_selection([{"value": "client", "name": "Original"}])
    with pytest.raises((SetupUIError, ValueError)):
        c.save_folder_selection(items)
    assert connected(paths).status()["selectedFolders"][0]["name"] == "Original"


def test_saving_requires_connected_account_and_preserves_ready_state(tmp_path):
    paths = resolve_paths(tmp_path, "linux")
    c = SetupController(paths)
    with pytest.raises(SetupUIError):
        c.save_folder_selection([])
    c = connected(paths)
    c.ready = True
    c.save_folder_selection([{"value": "client"}])
    assert c.ready is True


def test_stale_account_or_busy_action_cannot_overwrite_selection(tmp_path):
    c = connected(resolve_paths(tmp_path, "linux"))
    c.save_folder_selection([{"value": "client", "name": "Original"}])
    with pytest.raises(SetupUIError):
        c.save_folder_selection([], owner="wrong-account")
    c.busy = True
    with pytest.raises(SetupUIError):
        c.save_folder_selection([])
    c.busy = False
    assert c.status()["selectedFolders"][0]["id"] == "client"


def test_last_draft_restores_without_changing_previous_active_account(tmp_path):
    from documenta_works.paths import atomic_json

    paths = resolve_paths(tmp_path, "linux")
    active = dict(context(), schemaVersion=1)
    atomic_json(paths.config / "config.json", active)
    c = connected(paths, "account-b")
    c.save_folder_selection([{"value": "second", "name": "Conta B"}])
    assert SetupController(paths).status()["selectedFolders"][0]["id"] == "second"
    assert json.loads((paths.config / "config.json").read_text()) == active
    reopened = SetupController(paths)
    reopened.restore_folder_selection("account-a", keep_existing=True)
    assert reopened.status()["selectedFolders"] == []


def test_failed_write_keeps_previous_selection_and_is_not_acknowledged(tmp_path, monkeypatch):
    paths = resolve_paths(tmp_path, "linux")
    c = connected(paths)
    c.save_folder_selection([{"value": "client", "name": "Original"}])

    def disk_full(*args):
        raise OSError("disk full")

    monkeypatch.setattr("documenta_works.folder_selection.atomic_json", disk_full)
    with pytest.raises(OSError):
        c.save_folder_selection([])
    assert connected(paths).status()["selectedFolders"][0]["id"] == "client"


def test_invalid_draft_json_does_not_crash_startup_or_get_overwritten(tmp_path):
    paths = resolve_paths(tmp_path, "linux")
    c = connected(paths)
    c.save_folder_selection([{"value": "client"}])
    draft = next((paths.config / "folder-selections").glob("*.json"))
    draft.write_text("[]")
    reopened = SetupController(paths)
    assert reopened.status()["selectedFolders"] == []
    assert "pastas escolhidas" in reopened.status()["message"]
    assert draft.read_text() == "[]"


def test_reopened_selection_resource_key_is_used_for_explicit_sync(tmp_path, monkeypatch):
    paths = resolve_paths(tmp_path, "linux")
    c = connected(paths)
    c.save_folder_selection(
        [{"value": "https://drive.google.com/drive/folders/client?resourcekey=key-test"}]
    )
    reopened = connected(paths)
    reopened.vault = c.vault
    monkeypatch.setattr(reopened, "check_assistant", lambda *a: {})
    monkeypatch.setattr("documenta_works.assistants.prepare_integration", lambda *a, **kw: {})
    monkeypatch.setattr(
        "documenta_works.global_integration.registered_mcp",
        lambda *a: {"command": "python", "args": []},
    )
    monkeypatch.setattr("documenta_works.doctor.probe_mcp", lambda **kw: {"ok": True})
    monkeypatch.setattr(reopened, "prepare_semantic_index", lambda **kw: None)
    reopened.sync(["client"], "codex")
    assert reopened.api.resource_keys["client"] == "key-test"
    assert reopened.status()["ready"]

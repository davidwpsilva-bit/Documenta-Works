from datetime import datetime, timedelta, timezone
import json
from uuid import uuid4

import pytest

from documenta_works.request_audit import RequestJournal


def record(directory, finished, state="completed", **changes):
    value = {
        "schemaVersion": 1,
        "requestId": str(uuid4()),
        "packageVersion": "0.2.6",
        "source": "mcp",
        "selfReported": False,
        "operation": "inventory_status",
        "state": state,
        "startedAt": (finished - timedelta(seconds=1)).isoformat(),
        "finishedAt": finished.isoformat(),
        "durationMs": 1,
        "outcome": "ok",
    }
    value.update(changes)
    path = (
        directory
        / (finished - timedelta(seconds=1)).strftime("%Y-%m-%d")
        / (value["requestId"] + ".json")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))
    return path


def test_deletes_only_completed_older_than_30_days(tmp_path):
    now = datetime(2026, 11, 9, 12, tzinfo=timezone.utc)
    expired = record(tmp_path, now - timedelta(days=30, seconds=1))
    boundary = record(tmp_path, now - timedelta(days=30))
    recent = record(tmp_path, now - timedelta(days=29))
    running = record(tmp_path, now - timedelta(days=40), state="started")
    result = RequestJournal(tmp_path).prune(now)
    assert result["deleted"] == 1
    assert not expired.exists()
    assert all(p.exists() for p in (boundary, recent, running))


def test_begin_automatically_prunes(tmp_path):
    expired = record(tmp_path, datetime.now(timezone.utc) - timedelta(days=31))
    ticket = RequestJournal(tmp_path).begin("inventory_status", "mcp")
    assert not expired.exists()
    assert ticket["path"].exists()


@pytest.mark.parametrize(
    "changes",
    [
        {"schemaVersion": 2},
        {"source": "other-app"},
        {"extra": "unknown"},
        {"finishedAt": "invalid"},
        {"finishedAt": "2020-01-01T00:00:00"},
        {"selfReported": True},
        {"operation": "other-app"},
    ],
)
def test_unknown_or_invalid_records_are_preserved(tmp_path, changes):
    now = datetime(2026, 11, 9, tzinfo=timezone.utc)
    path = record(tmp_path, now - timedelta(days=40), **changes)
    RequestJournal(tmp_path).prune(now)
    assert path.exists()


def test_invalid_json_and_symlinks_preserved(tmp_path):
    root = tmp_path / "requests"
    old = datetime(2026, 1, 1, tzinfo=timezone.utc)
    external = record(tmp_path / "outside", old)
    folder = root / "2026-01-01"
    folder.mkdir(parents=True)
    invalid = folder / (str(uuid4()) + ".json")
    invalid.write_text("broken")
    link = folder / external.name
    link.symlink_to(external)
    (root / "2025-01-01").symlink_to(external.parent)
    RequestJournal(root).prune(datetime(2026, 11, 9, tzinfo=timezone.utc))
    assert external.exists() and invalid.exists() and link.is_symlink()


def test_cleanup_error_does_not_block_new_record(tmp_path, monkeypatch):
    from pathlib import Path

    expired = record(tmp_path, datetime.now(timezone.utc) - timedelta(days=40))
    unlink = Path.unlink

    def denied(path, *a, **k):
        if path == expired:
            raise PermissionError("denied")
        return unlink(path, *a, **k)

    monkeypatch.setattr(Path, "unlink", denied)
    ticket = RequestJournal(tmp_path).begin("inventory_status", "mcp")
    assert expired.exists() and ticket["path"].exists()


def test_cli_prune_does_not_require_google(tmp_path, monkeypatch):
    from documenta_works.cli import main

    monkeypatch.setenv("HOME", str(tmp_path))
    root = tmp_path / ".local/state/documenta-works/requests"
    expired = record(root, datetime.now(timezone.utc) - timedelta(days=31))
    assert main(["prune-records"]) == 0
    assert not expired.exists()


def test_concurrent_cleanup_keeps_new_requests(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    old = datetime.now(timezone.utc) - timedelta(days=40)
    expired = [record(tmp_path, old) for _ in range(20)]
    journal = RequestJournal(tmp_path)

    def call(_):
        ticket = journal.begin("inventory_status", "mcp")
        journal.finish(ticket, "ok")

    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(call, range(15)))
    assert not any(p.exists() for p in expired)
    assert len(list(tmp_path.rglob("*.json"))) == 15

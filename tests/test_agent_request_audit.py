import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from documenta_works.request_audit import RequestJournal
from documenta_works.mcp_server import create_server


def test_one_json_per_call_and_no_sensitive_payload(tmp_path):
    journal = RequestJournal(tmp_path)
    ticket = journal.begin("find_documents", "mcp")
    journal.finish(ticket, "ok")
    files = list(tmp_path.rglob("*.json"))
    assert len(files) == 1
    record = json.loads(files[0].read_text())
    assert record["requestId"] == ticket["record"]["requestId"]
    assert record["state"] == "completed" and record["outcome"] == "ok"
    assert record["durationMs"] >= 0
    assert set(record) == {
        "schemaVersion",
        "requestId",
        "packageVersion",
        "source",
        "selfReported",
        "operation",
        "state",
        "startedAt",
        "finishedAt",
        "durationMs",
        "outcome",
    }


def test_parallel_requests_have_separate_records(tmp_path):
    journal = RequestJournal(tmp_path)

    def write(_):
        ticket = journal.begin("inventory_status", "mcp")
        journal.finish(ticket, "ok")

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(write, range(24)))
    assert len(list(tmp_path.rglob("*.json"))) == 24


def test_symlink_directory_refused(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (tmp_path / "link").symlink_to(outside)
    with pytest.raises(ValueError):
        RequestJournal(tmp_path / "link").begin("inventory_status", "mcp")
    assert not list(outside.iterdir())


@pytest.mark.asyncio
async def test_mcp_logs_failure_without_raw_exception_or_arguments(tmp_path):
    def fail():
        raise RuntimeError("SECRET_SENTINEL")

    server = create_server(fail, journal_factory=lambda: RequestJournal(tmp_path))
    result = await server.call_tool("find_documents", {"client": "PRIVATE_CLIENT_SENTINEL"})
    assert "access_unverified" in str(result)
    records = list(tmp_path.rglob("*.json"))
    assert len(records) == 1
    text = records[0].read_text()
    assert "SECRET_SENTINEL" not in text and "PRIVATE_CLIENT_SENTINEL" not in text
    assert json.loads(text)["outcome"] == "access_unverified"


@pytest.mark.asyncio
async def test_audit_failure_blocks_service_execution():
    def forbidden():
        pytest.fail("No service call without audit")

    def unavailable():
        raise OSError("private error")

    server = create_server(forbidden, journal_factory=unavailable)
    result = await server.call_tool("inventory_status", {})
    assert "audit_unavailable" in str(result) and "private error" not in str(result)


def test_self_reported_cli_record(tmp_path, monkeypatch):
    from documenta_works.cli import main

    monkeypatch.setenv("HOME", str(tmp_path))
    assert main(["record-request", "--operation", "install", "--outcome", "pending"]) == 0
    records = list((tmp_path / ".local/state/documenta-works/requests").rglob("*.json"))
    assert len(records) == 1
    assert json.loads(records[0].read_text())["selfReported"] is True


@pytest.mark.asyncio
async def test_finish_failure_withholds_results(tmp_path):
    class Journal(RequestJournal):
        def finish(self, *args):
            raise OSError("SECRET_SENTINEL")

    class Service:
        def status(self):
            return {"status": "ok", "private": "PRIVATE_SENTINEL"}

    server = create_server(Service, journal_factory=lambda: Journal(tmp_path))
    result = str(await server.call_tool("inventory_status", {}))
    assert "audit_unavailable" in result
    assert "PRIVATE_SENTINEL" not in result and "SECRET_SENTINEL" not in result
    assert json.loads(next(tmp_path.rglob("*.json")).read_text())["state"] == "started"


def test_bundle_always_contains_agent_instructions(tmp_path):
    import importlib.util
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location(
        "bundle", root / "tools/build_installer_bundle.py"
    )
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    wheel = tmp_path / "synthetic.whl"
    wheel.write_bytes(b"synthetic")
    output = builder.build_bundle(root, tmp_path / "bundle", wheel)
    checks = json.loads((output / "checksums.json").read_text())
    assert {"AGENTS.md", "CLAUDE.md"}.issubset(checks)
    assert "Um JSON para cada solicitação" in (output / "AGENTS.md").read_text()
    help_file = output / "AJUDA-PARA-IA.md"
    assert help_file.read_bytes() == (root / "docs/AJUDA-PARA-IA.md").read_bytes()
    import hashlib

    assert checks[help_file.name] == hashlib.sha256(help_file.read_bytes()).hexdigest()
    for name in ("AGENTS.md", "CLAUDE.md", "INSTRUCOES-PARA-IA.md"):
        assert "AJUDA-PARA-IA.md" in (output / name).read_text()

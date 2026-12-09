import json

from test_drive_organizer import Drive

from smart_folder.dashboard import DashboardState
from smart_folder.link_decisions import DecisionStore


def ready_state(tmp_path):
    api = Drive()
    data = {
        "triskelion": [{"id": "t", "name": "Empresa", "cnpj": "12345678000190"}],
        "tiflux": [{"id": "f", "name": "Empresa", "cnpj": "12345678000190"}],
        "gdrive": [{"id": "client", "name": "Empresa", "cnpj": "",
                    "link": "https://drive.google.com/drive/folders/client"}],
    }
    state = DashboardState(loader=lambda s: data[s], cooldown=0,
                           decision_store=DecisionStore(tmp_path / "decisions.json"),
                           drive_factory=lambda: api)
    state.refresh()
    return state, api


def test_history_is_empty_without_runs(tmp_path):
    state, _ = ready_state(tmp_path)
    snapshot = state.snapshot()
    assert snapshot["driveHistory"] == []
    assert snapshot["driveHistoryError"] is None


def test_history_summarizes_persisted_run(tmp_path):
    state, _api = ready_state(tmp_path)
    link = state.snapshot()["links"][0]
    state.decide(link["id"], "accepted")
    plan = state.preview_drive(state.snapshot()["rows"][0]["id"], "client")
    state.execute_drive(plan["id"], True)
    state.drive_worker.join(3)

    history = state.snapshot()["driveHistory"]
    assert len(history) == 1
    entry = history[0]
    assert entry["id"] == plan["id"]
    assert entry["clientName"] == "Empresa"
    assert entry["status"] == "completed"
    assert entry["moved"] == 1
    assert entry["created"] >= 1
    assert entry["createdAt"]


def test_history_reports_unreadable_run(tmp_path):
    state, _ = ready_state(tmp_path)
    directory = tmp_path / "drive-runs"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    (directory / "broken.json").write_text("{ not json")
    snapshot = state.snapshot()
    assert snapshot["driveHistory"] == []
    assert "não puderam ser lidos" in snapshot["driveHistoryError"]


def test_history_sorted_newest_first(tmp_path):
    state, _ = ready_state(tmp_path)
    directory = tmp_path / "drive-runs"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    (directory / "a.json").write_text(
        '{"id": "a", "createdAt": "2026-01-01T00:00:00+00:00", "result": {}}')
    (directory / "b.json").write_text(
        '{"id": "b", "createdAt": "2026-02-01T00:00:00+00:00", "result": {}}')
    history = state.snapshot()["driveHistory"]
    assert [entry["id"] for entry in history] == ["b", "a"]


def test_history_includes_standalone_organizer_runs(tmp_path):
    state, _ = ready_state(tmp_path)
    directory = tmp_path / "organizer-runs"
    directory.mkdir()
    (directory / "standalone.json").write_text(json.dumps({
        "id": "standalone", "status": "completed", "createdAt": "2026-10-29T16:38:56+00:00",
        "folderName": "Documentação", "kind": "discovery", "moves": [{}] * 20,
        "result": {"moved": [{}] * 9, "created": [{}] * 11, "renamed": []},
    }))
    history = state.snapshot()["driveHistory"]
    assert len(history) == 1
    assert history[0]["moved"] == 9
    assert history[0]["created"] == 11
    assert history[0]["origin"] == "Organizador independente"


def test_history_deduplicates_same_run_id_across_directories(tmp_path):
    state, _ = ready_state(tmp_path)
    for name in ("drive-runs", "organizer-runs"):
        directory = tmp_path / name
        directory.mkdir()
        (directory / "same.json").write_text(json.dumps({"id": "same", "status": "completed", "result": {}}))
    assert len(state.snapshot()["driveHistory"]) == 1


def test_history_rejects_invalid_result_without_hiding_valid_runs(tmp_path):
    state, _ = ready_state(tmp_path)
    directory = tmp_path / "organizer-runs"
    directory.mkdir()
    (directory / "bad.json").write_text('{"id":"bad","result":"invalid"}')
    (directory / "good.json").write_text('{"id":"good","status":"completed","result":{}}')
    snapshot = state.snapshot()
    assert [r["id"] for r in snapshot["driveHistory"]] == ["good"]
    assert snapshot["driveHistoryError"]


def test_history_endpoint_reads_new_runs_without_refreshing_remote_apis(tmp_path):
    import threading
    from http.client import HTTPConnection
    from http.server import ThreadingHTTPServer

    from smart_folder.dashboard import make_handler

    state, _ = ready_state(tmp_path)
    state.loader = lambda source: (_ for _ in ()).throw(AssertionError("API must not be called"))
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    connection = HTTPConnection("127.0.0.1", server.server_port)
    try:
        connection.request("GET", "/api/drive/history")
        response = connection.getresponse()
        assert response.status == 200
        assert json.loads(response.read())["runs"] == []
        directory = tmp_path / "organizer-runs"
        directory.mkdir()
        (directory / "new.json").write_text(json.dumps({"id": "new", "status": "completed",
                                                        "result": {"moved": [{}] * 9, "created": [{}] * 11}}))
        connection.request("GET", "/api/drive/history")
        response = connection.getresponse()
        result = json.loads(response.read())
        assert result["runs"][0]["moved"] == 9
        assert result["runs"][0]["created"] == 11
        assert all(s["status"] == "ok" for s in state.sources.values())
    finally:
        connection.close()
        server.shutdown()
        server.server_close()

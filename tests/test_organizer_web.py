import pytest
from test_drive_organizer import Drive

from smart_folder.organizer_web import OrganizerState


def test_standalone_http_rejects_foreign_origin_and_registry_routes(tmp_path):
    import threading
    from http.client import HTTPConnection
    from http.server import ThreadingHTTPServer

    from smart_folder.organizer_web import make_handler

    state, api = setup_state(tmp_path)
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    connection = HTTPConnection("127.0.0.1", server.server_port)
    try:
        connection.request("POST", "/api/execute", body="{}", headers={"Origin": "https://external.test"})
        response = connection.getresponse()
        assert response.status == 403
        response.read()
        connection.request("POST", "/api/decision", body="{}", headers={"Origin": f"http://127.0.0.1:{server.server_port}"})
        response = connection.getresponse()
        assert response.status == 404
        response.read()
        assert api.writes == []
    finally:
        connection.close()
        server.shutdown()
        server.server_close()


def setup_state(tmp_path):
    drive = Drive()
    return OrganizerState(drive_factory=lambda: drive, runs_dir=tmp_path), drive


def test_folder_listing_and_preview_need_only_drive(tmp_path):
    state, api = setup_state(tmp_path)
    assert state.list_folders()[0]["id"] == "client"
    plan = state.analyze("client", "")
    assert plan["rename"] is None
    assert api.writes == []
    state.execute(plan["id"], True)
    state.worker.join(3)
    assert state.snapshot()["plan"]["status"] == "completed"
    assert api.items["existing"]["parents"] == ["client"]
    assert list(tmp_path.glob("*.json"))


def test_rejection_prevents_execution(tmp_path):
    state, api = setup_state(tmp_path)
    plan = state.analyze("client", "Empresa")
    state.reject(plan["id"])
    with pytest.raises(ValueError):
        state.execute(plan["id"], True)
    assert api.writes == []


def test_confirmation_is_mandatory(tmp_path):
    state, api = setup_state(tmp_path)
    plan = state.analyze("client", "")
    with pytest.raises(ValueError):
        state.execute(plan["id"], False)
    assert api.writes == []


def test_history_survives_restart(tmp_path):
    state, api = setup_state(tmp_path)
    plan = state.analyze("client", "")
    state.execute(plan["id"], True)
    state.worker.join(3)
    restored = OrganizerState(drive_factory=lambda: api, runs_dir=tmp_path)
    assert restored.snapshot()["history"][0]["status"] == "completed"


def test_unrecognized_folder_and_expired_plan_are_blocked(tmp_path):
    state, api = setup_state(tmp_path)
    with pytest.raises(ValueError):
        state.analyze("existing", "")
    plan = state.analyze("client", "")
    state.plan["createdAt"] = "2020-01-01T00:00:00+00:00"
    with pytest.raises(ValueError):
        state.execute(plan["id"], True)
    assert api.writes == []


def test_discovery_requires_selection_and_moves_only_approved_ids(tmp_path):
    from test_drive_discovery import ScanDrive

    api = ScanDrive()
    state = OrganizerState(drive_factory=lambda: api, runs_dir=tmp_path)
    state.start_scan()
    state.worker.join(3)
    plan = state.snapshot()["plan"]
    assert plan["kind"] == "discovery"
    assert api.writes == []
    with pytest.raises(ValueError):
        state.execute(plan["id"], True, [])
    state.execute(plan["id"], True, ["nested-file"])
    state.worker.join(3)
    result = state.snapshot()["plan"]["result"]
    assert [item["id"] for item in result["moved"]] == ["nested-file"]
    assert api.items["loose"]["parents"] == ["root"]


def test_partial_older_discovery_can_approve_selected_without_rescan(tmp_path):
    from test_drive_discovery import ScanDrive

    from smart_folder.drive_discovery import scan_loose_files

    api = ScanDrive()
    state = OrganizerState(drive_factory=lambda: api, runs_dir=tmp_path)
    state.plan = scan_loose_files(api, max_folders=1)
    state.plan.update(id="a" * 32, createdAt="2020-01-01T00:00:00+00:00", status="review", result=None)
    state.execute(state.plan["id"], True, ["loose"])
    state.worker.join(3)
    assert state.snapshot()["plan"]["status"] == "completed"
    assert state.snapshot()["plan"]["result"]["moved"][0]["id"] == "loose"


def test_can_review_remaining_suggestions_without_new_scan(tmp_path):
    from test_drive_discovery import ScanDrive

    api = ScanDrive()
    state = OrganizerState(drive_factory=lambda: api, runs_dir=tmp_path)
    state.start_scan()
    state.worker.join(3)
    previous_id = state.plan["id"]
    state.execute(previous_id, True, ["nested-file"])
    state.worker.join(3)
    writes_before = list(api.writes)
    state.continue_review(previous_id)
    assert state.plan["id"] != previous_id
    assert state.plan["status"] == "review"
    assert "nested-file" not in {m["id"] for m in state.plan["moves"]}
    assert "loose" in {m["id"] for m in state.plan["moves"]}
    assert api.writes == writes_before

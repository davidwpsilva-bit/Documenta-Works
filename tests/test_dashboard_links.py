import pytest
from test_drive_organizer import Drive

from smart_folder.dashboard import DashboardState
from smart_folder.link_decisions import DecisionStore


def ready_state(tmp_path):
    api = Drive()
    data = {
        "triskelion": [{"id": "t", "name": "Empresa", "cnpj": "12345678000190"}],
        "tiflux": [{"id": "f", "name": "Empresa", "cnpj": "12345678000190"}],
        "gdrive": [{"id": "client", "name": "Empresa", "cnpj": "", "link": "https://drive.google.com/drive/folders/client"}],
    }
    state = DashboardState(loader=lambda s: data[s], cooldown=0,
                           decision_store=DecisionStore(tmp_path / "decisions.json"),
                           drive_factory=lambda: api)
    state.refresh()
    return state, api


def test_approval_is_required_and_plan_is_single_use(tmp_path):
    state, api = ready_state(tmp_path)
    link = state.snapshot()["links"][0]
    state.decide(link["id"], "accepted")
    row = state.snapshot()["rows"][0]
    plan = state.preview_drive(row["id"], "client")
    assert api.writes == []
    with pytest.raises(ValueError):
        state.execute_drive(plan["id"], False)
    assert api.writes == []
    state.execute_drive(plan["id"], True)
    state.drive_worker.join(3)
    assert state.plans[plan["id"]]["status"] == "completed"
    assert list((tmp_path / "drive-runs").glob("*.json"))
    with pytest.raises(ValueError):
        state.execute_drive(plan["id"], True)


def test_revoking_link_invalidates_prior_plan(tmp_path):
    state, api = ready_state(tmp_path)
    link = state.snapshot()["links"][0]
    state.decide(link["id"], "accepted")
    plan = state.preview_drive(state.snapshot()["rows"][0]["id"], "client")
    state.decide(link["id"], "rejected")
    with pytest.raises(ValueError):
        state.execute_drive(plan["id"], True)
    assert api.writes == []


def test_partial_api_data_cannot_authorize_link_or_drive(tmp_path):
    state, api = ready_state(tmp_path)
    state.sources["tiflux"]["status"] = "stale"
    with pytest.raises(ValueError):
        state.decide(state.snapshot()["links"][0]["id"], "accepted")
    with pytest.raises(ValueError):
        state.preview_drive("triskelion:t", "client")
    assert api.writes == []

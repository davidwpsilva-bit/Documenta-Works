import threading
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer

from smart_folder.client_sources import SourceError
from smart_folder.dashboard import DashboardState, make_handler


def test_partial_failure_preserves_last_success_and_timestamp():
    failing = set()

    def load(source):
        if source in failing:
            raise SourceError("Acesso negado à API.")
        return [{"id": source, "name": source, "cnpj": ""}]

    state = DashboardState(loader=load, cooldown=0)
    state.refresh()
    first = state.snapshot()
    failing.add("tiflux")
    state.refresh()
    result = state.snapshot()
    assert result["sources"]["tiflux"]["records"] == first["sources"]["tiflux"]["records"]
    assert result["sources"]["tiflux"]["updatedAt"] == first["sources"]["tiflux"]["updatedAt"]
    assert result["sources"]["tiflux"]["status"] == "stale"
    assert result["sources"]["triskelion"]["status"] == "ok"


def test_double_refresh_and_cooldown_do_not_issue_extra_calls():
    entered, release = threading.Event(), threading.Event()
    calls = []

    def load(source):
        calls.append(source)
        entered.set()
        release.wait(2)
        return []

    state = DashboardState(loader=load)
    assert state.start_refresh()[1] == 202
    assert entered.wait(1)
    assert state.start_refresh()[1] == 409
    release.set()
    state.worker.join(3)
    assert state.start_refresh()[1] == 429
    assert len(calls) == 3


def test_empty_source_is_not_reported_as_failure():
    state = DashboardState(loader=lambda source: [], cooldown=0)
    state.refresh()
    assert all(s["status"] == "ok" for s in state.snapshot()["sources"].values())


def test_snapshot_keeps_each_api_in_its_own_source():
    state = DashboardState(loader=lambda source: [{"id": source, "name": source, "cnpj": ""}])
    state.refresh()
    for source in ("triskelion", "gdrive", "tiflux"):
        row = next(r for r in state.snapshot()["rows"] if r["name"] == source)
        assert row[source][0]["id"] == source
        assert all(not row[s] for s in ("triskelion", "gdrive", "tiflux") if s != source)


def test_http_local_origin_and_path_guards():
    state = DashboardState(loader=lambda source: [], cooldown=0)
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    conn = HTTPConnection("127.0.0.1", server.server_port)
    try:
        conn.request("POST", "/api/refresh", body="{}", headers={"Origin": "https://evil.test"})
        response = conn.getresponse()
        assert response.status == 403
        response.read()
        conn.request("GET", "/api/state")
        response = conn.getresponse()
        assert response.status == 200
        assert response.getheader("Cache-Control") == "no-store"
        response.read()
        conn.request("GET", "/../../pyproject.toml")
        response = conn.getresponse()
        assert response.status == 404
        response.read()
        conn.request("POST", "/api/refresh", body="{}",
                     headers={"Origin": f"http://127.0.0.1:{server.server_port}"})
        response = conn.getresponse()
        assert response.status == 202
        response.read()
    finally:
        conn.close()
        server.shutdown()
        server.server_close()


def test_presentation_reads_inventory_and_search_without_refreshing_apis():
    calls = []
    state = DashboardState(loader=lambda source: calls.append(source) or [], cooldown=0)
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    conn = HTTPConnection("127.0.0.1", server.server_port)
    try:
        import json
        conn.request("GET", "/api/presentation")
        response = conn.getresponse()
        assert response.status == 200
        info = json.loads(response.read())
        assert info["inventory"]["contentIndexed"] is False
        assert info["metadataCoverage"]["urls"] <= info["inventory"]["files"]
        conn.request("GET", "/api/documents/search?client=Cliente%20Exemplo&topic=kickoff")
        response = conn.getresponse()
        assert response.status == 200
        result = json.loads(response.read())
        assert result["status"] == "client_not_found"
        assert result["results"] == []
        assert calls == []
        conn.request("GET", "/api/documents/search?client=" + "x" * 301)
        response = conn.getresponse()
        assert response.status == 400
        response.read()
        conn.request("GET", "/presentation.js")
        response = conn.getresponse()
        assert response.status == 200
        response.read()
        conn.request("GET", "/../../config/kiro/documenta-works.json")
        response = conn.getresponse()
        assert response.status == 404
        response.read()
    finally:
        conn.close()
        server.shutdown()
        server.server_close()

import json
import threading
from urllib.request import Request, build_opener, ProxyHandler
from urllib.error import HTTPError

import pytest

from documenta_works.browser_setup import SetupController, make_server
from documenta_works.paths import resolve_paths

urlopen = build_opener(ProxyHandler({})).open


@pytest.fixture
def server(tmp_path):
    controller = SetupController(resolve_paths(tmp_path, "linux"))
    http = make_server(controller)
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    yield http, controller
    http.shutdown()
    http.server_close()
    thread.join(2)


def test_binds_only_loopback_and_requires_session(server):
    http, _ = server
    assert http.server_address[0] == "127.0.0.1"
    base = f"http://127.0.0.1:{http.server_port}"
    with pytest.raises(HTTPError) as error:
        urlopen(base + "/")
    assert error.value.code == 404
    response = urlopen(base + "/" + http.session + "/")
    assert "Conecte seu Google Drive" in response.read().decode()
    assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]


def test_foreign_origin_cannot_trigger_action(server):
    http, _ = server
    base = f"http://127.0.0.1:{http.server_port}"
    req = Request(
        base + "/" + http.session + "/connect",
        data=b"{}",
        headers={
            "Content-Type": "application/json",
            "Origin": "https://attacker.invalid",
            "X-Documenta-Session": http.session,
        },
    )
    with pytest.raises(HTTPError) as error:
        urlopen(req)
    assert error.value.code == 403


def test_selection_http_persists_before_collecting_and_acknowledges_write(server):
    from test_agent_sync_access import FakeDrive, context

    http, controller = server
    controller.api, controller.auth = FakeDrive(), context()
    controller.restore_folder_selection("account-a")
    base = f"http://127.0.0.1:{http.server_port}"
    req = Request(
        base + "/" + http.session + "/selection",
        data=json.dumps({"folders": [{"value": "client", "name": "Minha pasta"}],
                         "owner": controller.selection_owner}).encode(),
        headers={"Content-Type": "application/json", "Origin": base,
                 "X-Documenta-Session": http.session},
    )
    assert json.loads(urlopen(req).read())["saved"] is True
    assert SetupController(controller.paths).status()["selectedFolders"][0]["id"] == "client"
    assert not (controller.paths.config / "config.json").exists()
    req.data = json.dumps({"folders": [], "owner": "wrong-account"}).encode()
    with pytest.raises(HTTPError) as error:
        urlopen(req)
    assert error.value.code == 409
    assert SetupController(controller.paths).status()["selectedFolders"]


def test_rebinding_host_refused(server):
    http, _ = server
    req = Request(
        f"http://127.0.0.1:{http.server_port}/{http.session}/status",
        headers={"Host": "attacker.invalid"},
    )
    with pytest.raises(HTTPError) as error:
        urlopen(req)
    assert error.value.code == 403


def test_status_never_contains_config_values(server):
    http, controller = server
    controller.auth = {"credential_ref": "PRIVATE_SENTINEL", "account_id": "PRIVATE_ACCOUNT"}
    response = urlopen(f"http://127.0.0.1:{http.server_port}/{http.session}/status")
    text = response.read().decode()
    assert "PRIVATE" not in text
    assert json.loads(text)["busy"] is False


def test_failed_task_is_sanitized_and_logged(tmp_path):
    controller = SetupController(resolve_paths(tmp_path, "linux"))

    def fail():
        raise RuntimeError("PRIVATE_SENTINEL")

    assert controller.start(fail)
    controller.worker.join(3)
    assert "PRIVATE_SENTINEL" not in json.dumps(controller.status())
    records = list((resolve_paths(tmp_path, "linux").logs / "requests").rglob("*.json"))
    assert len(records) == 1
    record = json.loads(records[0].read_text())
    assert record["source"] == "setup-ui" and record["outcome"] == "failed"


def test_complete_flow_with_synthetic_google(tmp_path, monkeypatch):
    from test_agent_oauth import CONFIG
    from test_agent_sync_access import FakeDrive

    class Vault:
        def put(self, *args):
            pass

    paths = resolve_paths(tmp_path / "Usuário com espaços", "linux")
    controller = SetupController(paths)
    controller.configure_client(CONFIG)
    monkeypatch.setattr(
        "documenta_works.preflight.inspect_environment", lambda **kw: {"blockers": []}
    )
    monkeypatch.setattr("documenta_works.vault.SecureVault", Vault)
    monkeypatch.setattr(
        "documenta_works.oauth.authenticate",
        lambda *a, **kw: {"account_id": "account-a", "credential_ref": "PRIVATE_SENTINEL"},
    )
    monkeypatch.setattr("documenta_works.oauth.load_credentials", lambda *a: object())
    monkeypatch.setattr("documenta_works.drive.DriveClient", lambda *a, **kw: FakeDrive())
    monkeypatch.setattr("documenta_works.doctor.probe_mcp", lambda **kw: {"ok": True})
    from types import SimpleNamespace
    prepared = []
    def prepare(n, progress=None):
        # Configuration must be committed before preparing its local index.
        assert (paths.config / "config.json").is_file()
        prepared.append(n)
        return {"status": "complete", "processed": 2, "indexedDocuments": 2}
    monkeypatch.setattr("documenta_works.config.load_service", lambda _: SimpleNamespace(prepare_context_index=prepare))
    controller.connect("example@example.test", "claude-code")
    controller.sync("root", "claude-code")
    assert prepared == [100]
    assert controller.status()["semanticProgress"]["phase"] == "complete"
    status = controller.status()
    assert status["ready"] and "claude" in status["command"]
    assert "PRIVATE_SENTINEL" not in json.dumps(status)
    config = json.loads((paths.config / "config.json").read_text())
    assert config["assistant"] == "claude-code" and config["root_id"] == "root"

    def unavailable(*args, **kwargs):
        raise RuntimeError("PRIVATE_PROVIDER_ERROR")
    monkeypatch.setattr(controller, "prepare_semantic_index", unavailable)
    assert controller.start(lambda: controller.sync("root", "claude-code"), action_name="sync")
    controller.worker.join(5)
    assert not controller.busy and controller.error
    assert "PRIVATE_PROVIDER_ERROR" not in controller.message
    records = [json.loads(p.read_text()) for p in (paths.logs / "requests").rglob("*.json")]
    assert records[-1]["outcome"] == "failed"


def test_concurrent_action_is_rejected(tmp_path):
    controller = SetupController(resolve_paths(tmp_path, "linux"))
    unblock = threading.Event()
    assert controller.start(lambda: unblock.wait(2))
    assert not controller.start(lambda: None)
    unblock.set()
    controller.worker.join(3)


def test_bad_body_rejected_before_action(server):
    http, _ = server
    base = f"http://127.0.0.1:{http.server_port}"
    req = Request(
        base + "/" + http.session + "/configure",
        data=b"[]",
        headers={
            "Content-Type": "application/json",
            "Origin": base,
            "X-Documenta-Session": http.session,
        },
    )
    with pytest.raises(HTTPError) as error:
        urlopen(req)
    assert error.value.code == 400


def test_codex_error_does_not_mention_kiro(tmp_path, monkeypatch):
    from documenta_works.browser_setup import SetupUIError

    monkeypatch.setattr(
        "documenta_works.preflight.inspect_environment",
        lambda **kw: {"blockers": ["Codex não detectado. Abra novamente o instalador."]},
    )
    controller = SetupController(resolve_paths(tmp_path, "linux"))
    with pytest.raises(SetupUIError, match="Codex não detectado") as error:
        controller.check_assistant("codex")
    assert "Kiro" not in str(error.value)


def test_login_link_uses_current_browser_and_clears_after_callback(tmp_path, monkeypatch):
    from test_agent_oauth import CONFIG

    controller = SetupController(resolve_paths(tmp_path, "linux"))
    controller.configure_client(CONFIG)
    monkeypatch.setattr(controller, "check_assistant", lambda _: {})
    monkeypatch.setattr("documenta_works.vault.SecureVault", lambda: object())
    monkeypatch.setattr("documenta_works.oauth.load_credentials", lambda *a: object())
    monkeypatch.setattr("documenta_works.drive.DriveClient", lambda *a: object())

    def authenticate(*args, **kwargs):
        url = "https://accounts.google.com/o/oauth2/auth?state=SYNTHETIC"
        assert kwargs["browser"](url)
        assert controller.status()["oauthUrl"] == url
        return {"account_id": "account-a", "credential_ref": "PRIVATE_SENTINEL"}

    monkeypatch.setattr("documenta_works.oauth.authenticate", authenticate)
    controller.connect("synthetic@example.invalid", "codex")
    assert controller.status()["oauthUrl"] == ""


def test_login_link_rejects_non_google_destination(tmp_path):
    from documenta_works.browser_setup import SetupUIError

    controller = SetupController(resolve_paths(tmp_path, "linux"))
    with pytest.raises(SetupUIError):
        controller.show_google_login("https://attacker.invalid/oauth")
    assert controller.status()["oauthUrl"] == ""


def test_close_subprocess_returns_full_response_before_exit(tmp_path):
    import os
    from pathlib import Path
    import subprocess
    import sys
    from urllib.parse import urlsplit

    env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))
    child = subprocess.Popen(
        [sys.executable, "-m", "documenta_works.browser_setup", "--no-browser"],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        url = child.stdout.readline().strip().split(" ", 2)[-1]
        parsed = urlsplit(url)
        req = Request(
            url + "close",
            data=b"{}",
            headers={
                "Content-Type": "application/json",
                "Origin": f"http://127.0.0.1:{parsed.port}",
                "X-Documenta-Session": parsed.path.strip("/"),
            },
        )
        assert json.loads(urlopen(req, timeout=10).read()) == {"accepted": True}
        assert child.wait(timeout=10) == 130
    finally:
        if child.poll() is None:
            child.terminate()
            child.wait(timeout=10)


def test_connect_and_shared_endpoint_populate_shared_folders(tmp_path, monkeypatch):
    from test_agent_oauth import CONFIG
    from test_agent_sync_access import FakeDrive

    class FakeDriveWithShared(FakeDrive):
        def shared_folders(self, limit=50):
            return [
                {
                    "id": "shared-root",
                    "name": "Clientes - Documentação Técnica",
                    "webViewLink": "https://drive.google.com/drive/folders/shared-root",
                }
            ]

    controller = SetupController(resolve_paths(tmp_path, "linux"))
    controller.configure_client(CONFIG)
    monkeypatch.setattr(controller, "check_assistant", lambda _: {})
    monkeypatch.setattr("documenta_works.vault.SecureVault", lambda: object())
    monkeypatch.setattr("documenta_works.oauth.load_credentials", lambda *a: object())
    monkeypatch.setattr(
        "documenta_works.oauth.authenticate",
        lambda *a, **kw: {"account_id": "account-a", "credential_ref": "PRIVATE_SENTINEL"},
    )
    monkeypatch.setattr("documenta_works.drive.DriveClient", lambda *a, **kw: FakeDriveWithShared())
    controller.connect("user@example.test", "codex")
    status = controller.status()
    assert len(status["sharedFolders"]) == 1
    assert status["sharedFolders"][0]["name"] == "Clientes - Documentação Técnica"
    controller.shared_folders = []
    controller.list_shared()
    assert len(controller.status()["sharedFolders"]) == 1


def test_sync_tracks_live_per_folder_loading_progress(tmp_path, monkeypatch):
    from test_agent_oauth import CONFIG
    from test_agent_sync_access import FakeDrive

    class Vault:
        def put(self, *args):
            pass

    controller = SetupController(resolve_paths(tmp_path, "linux"))
    controller.configure_client(CONFIG)
    monkeypatch.setattr(controller, "check_assistant", lambda _: {})
    monkeypatch.setattr("documenta_works.vault.SecureVault", Vault)
    monkeypatch.setattr("documenta_works.oauth.load_credentials", lambda *a: object())
    monkeypatch.setattr(
        "documenta_works.oauth.authenticate",
        lambda *a, **kw: {"account_id": "account-a", "credential_ref": "PRIVATE_SENTINEL"},
    )
    monkeypatch.setattr("documenta_works.drive.DriveClient", lambda *a, **kw: FakeDrive())
    monkeypatch.setattr("documenta_works.doctor.probe_mcp", lambda **kw: {"ok": True})
    controller.connect("user@example.test", "codex")
    observed_active = []
    from documenta_works import sync as sync_mod

    orig_sync = sync_mod.sync_inventory

    def wrapped_sync(api, context, data_dir, progress=lambda _: None, **kw):
        def capture(p):
            progress(p)
            observed_active.append(dict(controller.status()["syncProgress"]))

        return orig_sync(api, context, data_dir, progress=capture, **kw)

    monkeypatch.setattr("documenta_works.sync.sync_inventory", wrapped_sync)
    monkeypatch.setattr(controller, "prepare_semantic_index", lambda **kw: None)
    controller.sync("root", "codex")
    assert len(observed_active) >= 2
    assert any(p["active"] and p["currentFolder"] == "Empresa Árvore" for p in observed_active)
    assert controller.status()["syncProgress"]["active"] is False


def test_semantic_progress_finishes_and_preserves_counts(tmp_path, monkeypatch):
    from types import SimpleNamespace
    c = SetupController(resolve_paths(tmp_path, 'linux'))
    def prepare(n, progress=None):
        progress({'phase':'embedding','total':8,'processed':2,'chunksTotal':20,'chunksDone':16})
        assert c.status()['semanticProgress']['active']
        return {'status':'partial','processed':3,'indexedDocuments':3}
    monkeypatch.setattr('documenta_works.config.load_service', lambda _: SimpleNamespace(prepare_context_index=prepare))
    c.prepare_semantic_index()
    p = c.status()['semanticProgress']
    assert not p['active'] and p['phase'] == 'partial'
    assert p['processed'] == 3 and p['total'] == 8
    assert p['elapsedSeconds'] >= 0


def test_semantic_progress_failure_does_not_spin_forever(tmp_path, monkeypatch):
    c = SetupController(resolve_paths(tmp_path, 'linux'))
    def fail(_):
        raise RuntimeError('secret details')
    monkeypatch.setattr('documenta_works.config.load_service', fail)
    with pytest.raises(Exception):
        c.prepare_semantic_index()
    p = c.status()['semanticProgress']
    assert not p['active'] and p['phase'] == 'error'
    assert 'secret' not in json.dumps(p)


def test_automatic_semantic_preparation_continues_successful_batches(tmp_path, monkeypatch):
    from types import SimpleNamespace
    controller = SetupController(resolve_paths(tmp_path, 'linux'))
    batches = iter([{'status':'partial','processed':100}, {'status':'complete','processed':2}])
    calls = []
    def prepare(n, progress=None):
        calls.append(n)
        return next(batches)
    monkeypatch.setattr('documenta_works.config.load_service', lambda _: SimpleNamespace(prepare_context_index=prepare))
    controller.prepare_semantic_index(automatic=True)
    assert calls == [100, 100]
    assert controller.status()['semanticProgress']['phase'] == 'complete'


def test_automatic_semantic_preparation_continues_when_some_documents_fail(tmp_path, monkeypatch):
    from types import SimpleNamespace
    controller = SetupController(resolve_paths(tmp_path, 'linux'))
    batches = iter([
        {'status': 'partial', 'processed': 17, 'failures': 2, 'indexedDocuments': 15, 'pendingDocuments': 200},
        {'status': 'complete', 'processed': 200, 'failures': 0, 'indexedDocuments': 215, 'pendingDocuments': 0},
    ])
    calls = []
    def prepare(n, progress=None):
        calls.append(n)
        return next(batches)
    monkeypatch.setattr('documenta_works.config.load_service', lambda _: SimpleNamespace(prepare_context_index=prepare))
    controller.prepare_semantic_index(automatic=True)
    assert calls == [100, 100]
    progress = controller.status()['semanticProgress']
    assert progress['phase'] == 'complete' and progress['indexedDocuments'] == 215
    assert progress['pendingDocuments'] == 0


def test_automatic_semantic_preparation_stops_on_failed_batch(tmp_path, monkeypatch):
    from types import SimpleNamespace
    controller = SetupController(resolve_paths(tmp_path, 'linux'))
    calls = []
    def prepare(n, progress=None):
        calls.append(n)
        return {'status':'partial','processed':1,'failures':1}
    monkeypatch.setattr('documenta_works.config.load_service', lambda _: SimpleNamespace(prepare_context_index=prepare))
    controller.prepare_semantic_index(automatic=True)
    assert calls == [100]


def test_index_button_starts_automatic_preparation(server, monkeypatch):
    http, controller = server
    received = []
    monkeypatch.setattr(controller, 'prepare_semantic_index', lambda automatic=False: received.append(automatic))
    base = f'http://127.0.0.1:{http.server_port}'
    req = Request(base + '/' + http.session + '/index', data=b'{}', headers={
        'Content-Type': 'application/json', 'Origin': base, 'X-Documenta-Session': http.session})
    assert urlopen(req).status == 202
    controller.worker.join(2)
    assert received == [True]


def test_automatic_semantic_preparation_stops_without_progress(tmp_path, monkeypatch):
    from types import SimpleNamespace
    controller = SetupController(resolve_paths(tmp_path, 'linux'))
    calls = []
    def prepare(n, progress=None):
        calls.append(n)
        return {'status':'partial','processed':0}
    monkeypatch.setattr('documenta_works.config.load_service', lambda _: SimpleNamespace(prepare_context_index=prepare))
    controller.prepare_semantic_index(automatic=True)
    assert calls == [100]
    assert controller.status()['semanticProgress']['phase'] == 'partial'


@pytest.mark.parametrize('status,msg', [
    ('semantic_index_limit', 'O índice excederia 20.000 trechos. Selecione um escopo menor.'),
    ('sheets_api_disabled', 'A Google Sheets API está desativada.'),
    ('slides_api_disabled', 'A Google Slides API está desativada.'),
])
def test_prepare_semantic_index_surfaces_specific_block_reason(tmp_path, monkeypatch, status, msg):
    from types import SimpleNamespace
    from documenta_works.browser_setup import SetupUIError
    controller = SetupController(resolve_paths(tmp_path, 'linux'))
    monkeypatch.setattr(
        'documenta_works.config.load_service',
        lambda _: SimpleNamespace(prepare_context_index=lambda n, progress=None: {'status': status, 'message': msg}),
    )
    with pytest.raises(SetupUIError) as caught:
        controller.prepare_semantic_index(automatic=True)
    assert msg in str(caught.value)


def test_serve_until_idle_waits_for_preparation_then_stops():
    import threading
    from types import SimpleNamespace
    from documenta_works.browser_setup import serve_until_idle

    now = [0.0]
    controller = SimpleNamespace(semantic_progress={"active": True}, sync_progress={})

    class FakeServer:
        closed_by_user = threading.Event()

        def handle_request(self):
            now[0] += 600  # each request "takes" 10 minutes of simulated time
            if now[0] >= 7200:  # preparation finishes after 2 h, well past the 1800 s limit
                controller.semantic_progress = {"active": False}

    serve_until_idle(FakeServer(), controller, 1800, clock=lambda: now[0])
    assert 7200 <= now[0] <= 7200 + 1800 + 600


def test_sync_full_option_passes_baseline_true(tmp_path, monkeypatch):
    from documenta_works.drive import FOLDER
    controller = SetupController(resolve_paths(tmp_path, 'linux'))
    controller.auth = {'account_id': 'acc', 'credential_ref': 'ref', 'root_id': 'root'}
    controller.api = type('Api', (), {
        'identity': lambda self: 'acc',
        'get': lambda self, fid: {'id': fid, 'name': 'Pasta', 'mimeType': FOLDER, 'trashed': False},
    })()
    monkeypatch.setattr(controller, 'check_assistant', lambda _: {'kiro_version': '2.20.1'})
    monkeypatch.setattr(controller, 'prepare_semantic_index', lambda **kw: None)
    monkeypatch.setattr('documenta_works.assistants.prepare_integration', lambda *a, **kw: {})
    monkeypatch.setattr('documenta_works.global_integration.registered_mcp', lambda *a: {'command': 'py', 'args': []})
    monkeypatch.setattr('documenta_works.doctor.probe_mcp', lambda **kw: {'ok': True})

    seen_kwargs = []

    def fake_sync(api, ctx, directory, **kwargs):
        seen_kwargs.append(kwargs)
        return {'status': 'complete', 'files': 1, 'folders': 1}

    monkeypatch.setattr('documenta_works.sync.sync_inventory', fake_sync)
    controller.sync('root', 'codex', full=True)
    assert seen_kwargs and seen_kwargs[0].get('baseline') is True
    assert seen_kwargs[0].get('auto_resume') is True



def test_semantic_preparation_refreshes_stale_inventory_once(tmp_path, monkeypatch):
    from types import SimpleNamespace

    controller = SetupController(resolve_paths(tmp_path, 'linux'))
    results = iter([
        {'status': 'partial', 'processed': 1, 'failures': 1,
         'failureReasons': {'stale_inventory': 1}, 'pendingDocuments': 1},
        {'status': 'complete', 'processed': 1, 'pendingDocuments': 0},
    ])
    refreshes = []
    monkeypatch.setattr(
        'documenta_works.config.load_service',
        lambda _: SimpleNamespace(prepare_context_index=lambda n, progress: next(results)),
    )
    monkeypatch.setattr(controller, '_refresh_semantic_inventory',
                        lambda service, progress: refreshes.append(service) or True,
                        raising=False)
    controller.prepare_semantic_index(automatic=True)
    assert len(refreshes) == 1
    assert controller.status()['semanticProgress']['phase'] == 'complete'


def test_semantic_preparation_does_not_loop_on_persistent_drive_404(tmp_path, monkeypatch):
    from types import SimpleNamespace

    controller = SetupController(resolve_paths(tmp_path, 'linux'))
    calls = []

    def prepare(n, progress):
        calls.append(n)
        return {'status': 'partial', 'processed': 1, 'failures': 1,
                'failureReasons': {'not_found': 1}, 'pendingDocuments': 1}

    monkeypatch.setattr('documenta_works.config.load_service',
                        lambda _: SimpleNamespace(prepare_context_index=prepare))
    refreshes = []
    monkeypatch.setattr(controller, '_refresh_semantic_inventory',
                        lambda service, progress: refreshes.append(service) or True)
    controller.prepare_semantic_index(automatic=True)
    assert len(refreshes) == 1
    assert calls == [100, 100]
    assert controller.status()['semanticProgress']['failureReasons'] == {'not_found': 1}

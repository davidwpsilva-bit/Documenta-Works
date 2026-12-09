"""Comprehensive regression tests for Documenta Works 0.6.48+ fixes.

Covers:
- Vault compatibility across 0.6.44 (parts:), 0.6.45-0.6.48 (dwv2:), and atomic dwv3:
- OAuth error sanitization and OAuthPhase / reason diagnostics
- Auto-restore on open (complete, partial semantic, desktop-only without MCP, revoked, pending sync)
- Overview manual actions: Atualizar documentos (incremental), Revarrer pastas (true full reset),
  Retomar coleta (same scope, different scope, initial interrupted setup)
- Preservation of saved readiness/semantic docs during/after failed refresh
- Non-blocking GET /status when resolving placeholder folder names
- Live folder search fallback when no local inventory exists
- Real JavaScript UI state rendering against actual HTTP /status payloads via Node
"""

import base64
import hashlib
import json
import subprocess
import threading
import time
from types import SimpleNamespace
from urllib.request import ProxyHandler, Request, build_opener

import pytest

from documenta_works.browser_setup import SetupController, SetupUIError, make_server
from documenta_works.document_content import DOC_MIME
from documenta_works.drive import FOLDER, DriveError
from documenta_works.incremental_sync import incremental_inventory
from documenta_works.oauth import AuthError, OAuthPhase
from documenta_works.paths import atomic_json, context_key, resolve_paths
from documenta_works.search import AuthorizedSearch
from documenta_works.semantic_context import SemanticContext
from documenta_works.setup_page import PAGE as SETUP_PAGE
from documenta_works.sync import sync_inventory
from documenta_works.vault import SecureVault, VaultError

urlopen = build_opener(ProxyHandler({})).open


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class MemoryBackend:
    def __init__(self):
        self.entries = {}

    def set_password(self, service, ref, value):
        self.entries[service, ref] = value

    def get_password(self, service, ref):
        return self.entries.get((service, ref))

    def delete_password(self, service, ref):
        self.entries.pop((service, ref), None)


class FakeChangeDrive:
    """Minimal Drive client supporting changes API for incremental & baseline tests."""

    def __init__(self, account="acc-1"):
        self.account = account
        self.resource_keys = {}
        self.token = "tok-1"
        self.items = {
            "root": {"id": "root", "name": "Raiz", "mimeType": FOLDER, "trashed": False},
            "fA": {"id": "fA", "name": "Pasta A", "mimeType": FOLDER, "parents": ["root"], "trashed": False},
            "fB": {"id": "fB", "name": "Pasta B", "mimeType": FOLDER, "parents": ["root"], "trashed": False},
            "d1": {
                "id": "d1",
                "name": "Doc 1",
                "mimeType": DOC_MIME,
                "parents": ["fA"],
                "trashed": False,
                "modifiedTime": "2026-11-20T10:00:00Z",
                "version": "v1",
                "webViewLink": "https://docs.google.com/document/d/d1/edit",
            },
            "d2": {
                "id": "d2",
                "name": "Doc 2",
                "mimeType": DOC_MIME,
                "parents": ["fB"],
                "trashed": False,
                "modifiedTime": "2026-11-20T10:00:00Z",
                "version": "v1",
                "webViewLink": "https://docs.google.com/document/d/d2/edit",
            },
        }
        self.pending_changes = []
        self.children_calls = []

    def identity(self):
        return self.account

    def get(self, fid):
        if fid not in self.items:
            raise DriveError("not_found")
        return dict(self.items[fid])

    def children(self, parent):
        self.children_calls.append(parent)
        for item in list(self.items.values()):
            if parent in item.get("parents", []):
                yield dict(item)

    def start_page_token(self, drive_id=None):
        return self.token

    def changes(self, page_token, drive_id=None):
        items = list(self.pending_changes)
        self.pending_changes.clear()
        next_tok = f"tok-{int(self.token.split('-')[1]) + 1}"
        self.token = next_tok
        return {"changes": items, "newStartPageToken": next_tok}


def _eval_setup_ui_state(status_payload: dict) -> dict:
    """Execute the real JS renderWorkspace + refresh logic from setup_page.py in Node."""
    start = SETUP_PAGE.index("function renderWorkspace(s){")
    end = SETUP_PAGE.index("function showTab(", start)
    render_fn = SETUP_PAGE[start:end]

    script = f"""
const elements = new Map();
function makeEl(id) {{
  if (!elements.has(id)) {{
    elements.set(id, {{
      id, hidden: false, disabled: false, textContent: '', dataset: {{}},
      attributes: {{}},
      setAttribute(k, v) {{ this.attributes[k] = String(v); }},
      removeAttribute(k) {{ delete this.attributes[k]; }},
      focus() {{}},
      append() {{}},
      parentElement: null,
    }});
  }}
  return elements.get(id);
}}
const $ = id => makeEl(id);
const document = {{ body: {{ dataset: {{}} }} }};
function fmtN(n) {{ return Number(n || 0).toLocaleString('en-US'); }}
let view = null;
let state = {json.dumps(status_payload)};
function showView(next) {{
  const current = next || (state.configured || state.ready || state.pendingSync || state.semanticProgress?.phase ? 'home' : 'settings');
  $('workspace').hidden = current !== 'home';
  $('settings-view').hidden = current !== 'settings';
  $('nav-home').hidden = !(state.configured || state.ready || state.pendingSync || state.semanticProgress?.phase);
  document.body.dataset.view = current;
}}
{render_fn}
renderWorkspace(state);
// Also check nav-chat badge and ready visibility logic from refresh()
const s = state;
$('ready').hidden = !s.ready;
$('nav-chat').dataset.ready = String(Boolean(s.ready || s.localReady || s.savedSemanticDocuments > 0));
$('nav-badge').textContent = (s.ready || s.localReady || s.savedSemanticDocuments > 0) ? '' : 'Prepare a busca';
const out = {{}};
for (const [id, el] of elements.entries()) {{
  out[id] = {{ hidden: el.hidden, disabled: el.disabled, text: el.textContent, dataset: el.dataset }};
}}
out._view = document.body.dataset.view;
console.log(JSON.stringify(out));
"""
    proc = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(proc.stdout)


def _write_saved_context(tmp_path, *, account="acc-1", root_id="root", with_pending=False,
                         pending_root=None, complete=True, with_cursor=False):
    paths = resolve_paths(tmp_path, "linux")
    ctx = {
        "schemaVersion": 1,
        "account_id": account,
        "root_id": root_id,
        "credential_ref": "cred-ref",
        "assistant": "codex",
        "assistant_mode": "cli",
        "integration_scope": "user",
    }
    atomic_json(paths.config / "config.json", ctx)
    if with_pending:
        pctx = dict(ctx, root_id=pending_root or root_id, sync_stage="collection")
        atomic_json(paths.config / "pending-sync.json", pctx)
    data_dir = paths.data / "contexts" / context_key(account, root_id)
    inv = {
        "schemaVersion": 1,
        "accountId": account,
        "rootId": root_id,
        "collectedAt": "2026-11-26T10:00:00Z",
        "complete": complete,
        "folders": 2,
        "files": [
            {"id": "d1", "name": "Doc 1", "mimeType": DOC_MIME, "version": "v1", "path": ["Pasta A"]},
            {"id": "d2", "name": "Doc 2", "mimeType": DOC_MIME, "version": "v1", "path": ["Pasta B"]},
            {"id": "d3", "name": "Doc 3", "mimeType": DOC_MIME, "version": "v1", "path": ["Pasta B"]},
        ],
    }
    if with_cursor:
        inv["driveChanges"] = {
            "version": 1,
            "roots": [root_id],
            "corpora": {root_id: "user"},
            "tokens": {"user": "tok-1"},
            "nodes": {},
        }
    atomic_json(data_dir / "inventory_latest.json", inv)
    return paths, ctx, data_dir


# ---------------------------------------------------------------------------
# 1. Vault backward compatibility (0.6.44 parts:, 0.6.45-0.6.48 dwv2:, dwv3:)
# ---------------------------------------------------------------------------

def test_vault_reads_0644_legacy_parts_and_migrates_cleanly(monkeypatch):
    import documenta_works.vault as vault_mod

    backend = MemoryBackend()
    monkeypatch.setattr(vault_mod, "_secure_backend_types", lambda: (MemoryBackend,))
    vault = SecureVault(backend=backend)

    # Simulate a credential stored by 0.6.44 WinVault chunking
    secret = b'{"refresh_token":"legacy-0644","payload":"' + (b"x" * 2500) + b'"}'
    encoded = base64.b64encode(secret).decode("ascii")
    token = "a" * 32
    chunks = [encoded[i:i + 1280] for i in range(0, len(encoded), 1280)]
    for idx, part in enumerate(chunks):
        backend.entries[f"{SecureVault.SERVICE}-part-{token}-{idx}", "cred-ref"] = part
    backend.entries[SecureVault.SERVICE, "cred-ref"] = f"parts:{token}:{len(chunks)}"

    # 0.6.48+ must read 0.6.44 credentials seamlessly
    assert vault.get("cred-ref") == secret
    assert vault.get_optional("cred-ref") == secret

    # Updating migrates to dwv3 and removes legacy 0.6.44 parts
    updated = b'{"refresh_token":"migrated","payload":"' + (b"y" * 2600) + b'"}'
    vault.put("cred-ref", updated)
    assert vault.get("cred-ref") == updated
    assert not any(f"-part-{token}-" in svc for svc, _ in backend.entries)

    # Deleting removes everything
    vault.delete("cred-ref")
    assert backend.entries == {}


def test_vault_reads_0648_dwv2_and_cleans_up_on_replace_or_delete(monkeypatch):
    import documenta_works.vault as vault_mod

    backend = MemoryBackend()
    monkeypatch.setattr(vault_mod, "_secure_backend_types", lambda: (MemoryBackend,))
    vault = SecureVault(backend=backend)

    secret = b"z" * 2400
    encoded = base64.b64encode(secret).decode("ascii")
    chunks = [encoded[i:i + 800] for i in range(0, len(encoded), 800)]
    for idx, part in enumerate(chunks, start=1):
        backend.entries[SecureVault.SERVICE, f"cred-ref.part{idx}"] = part
    digest = hashlib.sha256(secret).hexdigest()
    backend.entries[SecureVault.SERVICE, "cred-ref"] = f"dwv2:{len(chunks)}:{digest}"

    assert vault.get("cred-ref") == secret
    vault.put("cred-ref", b"small-secret")
    assert vault.get("cred-ref") == b"small-secret"
    assert list(backend.entries.keys()) == [(SecureVault.SERVICE, "cred-ref")]


def test_vault_atomic_replace_failure_preserves_previous_large_secret(monkeypatch):
    import documenta_works.vault as vault_mod

    backend = MemoryBackend()
    monkeypatch.setattr(vault_mod, "_secure_backend_types", lambda: (MemoryBackend,))
    vault = SecureVault(backend=backend)

    previous = b"p" * 3000
    vault.put("ref", previous)
    snapshot = dict(backend.entries)

    orig_set = backend.set_password

    def fail_commit(service, ref, value):
        if service == SecureVault.SERVICE:
            raise OSError("commit failed")
        orig_set(service, ref, value)

    backend.set_password = fail_commit
    with pytest.raises(VaultError):
        vault.put("ref", b"n" * 4000)

    assert vault.get("ref") == previous
    assert backend.entries == snapshot


# ---------------------------------------------------------------------------
# 2. OAuth sanitization & phase/reason diagnostics
# ---------------------------------------------------------------------------

def test_oauth_error_never_leaks_exception_message_in_ui(tmp_path):
    controller = SetupController(resolve_paths(tmp_path, "linux"))

    def fail():
        raise AuthError("TOP_SECRET_TOKEN https://private.invalid", "scope_mismatch", phase=OAuthPhase.TOKEN_VALIDATION)

    assert controller.start(fail, action_name="connect")
    controller.worker.join(5)
    assert controller.error is True
    assert "TOP_SECRET_TOKEN" not in controller.message
    assert "private.invalid" not in controller.message
    assert "token_validation" in controller.message
    assert "caixinhas de permissão" in controller.message
    record = json.loads(next((controller.paths.logs / "requests").rglob("*.json")).read_text())
    assert record["diagnostic"] == {
        "action": "connect",
        "errorCode": "oauth",
        "reason": "scope_mismatch",
        "oauthPhase": "token_validation",
    }


# ---------------------------------------------------------------------------
# 3. Auto-restore on open & Overview UI states (ALL scenarios)
# ---------------------------------------------------------------------------

def test_scenario_complete_saved_search_desktop_and_external_ai(tmp_path, monkeypatch):
    paths, _, _ = _write_saved_context(tmp_path)
    monkeypatch.setattr("documenta_works.global_integration.registered_mcp", lambda *a: {"command": "py", "args": []})
    monkeypatch.setattr("documenta_works.doctor.probe_mcp", lambda **kw: {"ok": True})
    monkeypatch.setattr("documenta_works.vault.SecureVault", lambda: object())
    monkeypatch.setattr(
        "documenta_works.config.load_service",
        lambda *a: SimpleNamespace(
            api=object(),
            status=lambda: {
                "status": "ok",
                "collectedAt": "2026-11-26T10:00:00Z",
                "complete": True,
                "semanticIndex": {
                    "ready": True,
                    "documents": 3,
                    "eligibleDocuments": 3,
                    "pendingDocuments": 0,
                    "complete": True,
                },
            },
        ),
    )

    controller = SetupController(paths, resume=True)
    controller.restore_saved_on_open()
    controller.worker.join(5)

    st = controller.status()
    assert st["ready"] is True
    assert st["localReady"] is True
    assert st["manualInventoryAvailable"] is True
    assert st["savedSemanticDocuments"] == 3
    assert st["savedSemanticPending"] == 0

    ui = _eval_setup_ui_state(st)
    assert ui["_view"] == "home"
    assert ui["restore"]["hidden"] is True
    assert ui["prepare-semantic"]["hidden"] is True
    assert ui["refresh-inventory"]["hidden"] is False
    assert ui["rescan-inventory"]["hidden"] is False
    assert ui["workspace-chat"]["hidden"] is False
    assert ui["nav-badge"]["text"] == ""
    assert "3 documentos preparados" in ui["search-summary"]["text"]


def test_scenario_desktop_only_without_external_mcp_does_not_loop_restore(tmp_path, monkeypatch):
    paths, _, _ = _write_saved_context(tmp_path)
    monkeypatch.setattr("documenta_works.global_integration.registered_mcp", lambda *a: None)
    monkeypatch.setattr("documenta_works.doctor.probe_mcp", lambda **kw: {"ok": False})
    monkeypatch.setattr("documenta_works.vault.SecureVault", lambda: object())
    monkeypatch.setattr(
        "documenta_works.config.load_service",
        lambda *a: SimpleNamespace(
            api=object(),
            status=lambda: {
                "status": "ok",
                "collectedAt": "2026-11-26T10:00:00Z",
                "complete": True,
                "semanticIndex": {
                    "ready": True,
                    "documents": 10,
                    "eligibleDocuments": 10,
                    "pendingDocuments": 0,
                    "complete": True,
                },
            },
        ),
    )

    controller = SetupController(paths, resume=True)
    controller.restore_saved_on_open()
    controller.worker.join(5)

    st = controller.status()
    assert st["ready"] is False  # external CLI not configured
    assert st["localReady"] is True  # local Drive access verified
    assert st["manualInventoryAvailable"] is True

    ui = _eval_setup_ui_state(st)
    assert ui["restore"]["hidden"] is True  # NO infinite "Conferir acesso" loop!
    assert ui["refresh-inventory"]["hidden"] is False
    assert ui["rescan-inventory"]["hidden"] is False
    assert ui["workspace-chat"]["hidden"] is False
    assert ui["nav-badge"]["text"] == ""
    assert ui["ready"]["hidden"] is True  # "Usar em outra IA" remains hidden


def test_scenario_partial_semantic_index_keeps_retomar_preparo_visible(tmp_path, monkeypatch):
    paths, _, _ = _write_saved_context(tmp_path)
    monkeypatch.setattr("documenta_works.global_integration.registered_mcp", lambda *a: None)
    monkeypatch.setattr("documenta_works.vault.SecureVault", lambda: object())
    monkeypatch.setattr(
        "documenta_works.config.load_service",
        lambda *a: SimpleNamespace(
            api=object(),
            status=lambda: {
                "status": "ok",
                "collectedAt": "2026-11-26T10:00:00Z",
                "complete": True,
                "semanticIndex": {
                    "ready": True,
                    "documents": 2,
                    "eligibleDocuments": 5,
                    "pendingDocuments": 3,
                    "complete": False,
                },
            },
        ),
    )

    controller = SetupController(paths, resume=True)
    controller.restore_saved_on_open()
    controller.worker.join(5)

    st = controller.status()
    assert st["savedSemanticDocuments"] == 2
    assert st["savedSemanticPending"] == 3
    assert st["savedSemanticEligible"] == 5

    ui = _eval_setup_ui_state(st)
    assert ui["prepare-semantic"]["hidden"] is False
    assert ui["prepare-semantic"]["text"] == "Retomar preparo"
    assert ui["prepare-semantic"]["disabled"] is False
    assert "2 de 5 documentos preparados" in ui["search-summary"]["text"]
    assert ui["workspace-chat"]["hidden"] is False


def test_semantic_context_status_reports_pending_documents_accurately(tmp_path):
    paths, ctx, data_dir = _write_saved_context(tmp_path)

    class FakeStore:
        def load(self):
            return {
                "model": "m",
                "dimension": 4,
                "documents": {"d1": {"version": "v1", "chunks": [{"v": [1, 0, 0, 0]}]}},
            }

    api = FakeChangeDrive()
    service = AuthorizedSearch(api, ctx, data_dir)
    sem = SemanticContext(service, FakeStore(), lambda: None)
    status = sem.status()
    assert status["ready"] is True
    assert status["documents"] == 1
    assert status["eligibleDocuments"] == 3
    assert status["indexedDocuments"] == 1
    assert status["pendingDocuments"] == 2
    assert status["complete"] is False


def test_scenario_pending_sync_same_scope_shows_retomar_and_hides_atualizar(tmp_path, monkeypatch):
    paths, _, _ = _write_saved_context(tmp_path, with_pending=True)
    monkeypatch.setattr("documenta_works.global_integration.registered_mcp", lambda *a: {"command": "py", "args": []})
    monkeypatch.setattr("documenta_works.doctor.probe_mcp", lambda **kw: {"ok": True})
    monkeypatch.setattr("documenta_works.vault.SecureVault", lambda: object())
    monkeypatch.setattr(
        "documenta_works.config.load_service",
        lambda *a: SimpleNamespace(
            api=object(),
            status=lambda: {
                "status": "ok",
                "collectedAt": "2026-11-26T10:00:00Z",
                "complete": False,
                "semanticIndex": {"ready": True, "documents": 2, "eligibleDocuments": 3, "pendingDocuments": 1},
            },
        ),
    )

    controller = SetupController(paths, resume=True)
    # Initial saved state message must NOT be overwritten by generic config message
    assert "Retomar coleta" in controller.message

    controller.restore_saved_on_open()
    controller.worker.join(5)
    assert "Retomar coleta" in controller.message

    st = controller.status()
    assert st["pendingSync"] is True
    assert st["manualInventoryAvailable"] is True

    ui = _eval_setup_ui_state(st)
    assert ui["search-summary"]["text"] == "Coleta pendente"
    assert ui["restore"]["hidden"] is False
    assert ui["restore"]["text"] == "Retomar coleta"
    assert ui["refresh-inventory"]["hidden"] is True  # No incremental refresh while pending!
    assert ui["rescan-inventory"]["hidden"] is False  # Full rescan escape hatch available
    assert ui["prepare-semantic"]["hidden"] is True
    assert ui["workspace-chat"]["hidden"] is False


def test_scenario_pending_sync_different_scope_blocks_manual_update(tmp_path, monkeypatch):
    paths, _, _ = _write_saved_context(tmp_path, with_pending=True, pending_root="other-folder")
    monkeypatch.setattr("documenta_works.global_integration.registered_mcp", lambda *a: {"command": "py", "args": []})
    monkeypatch.setattr("documenta_works.doctor.probe_mcp", lambda **kw: {"ok": True})
    monkeypatch.setattr("documenta_works.vault.SecureVault", lambda: object())
    monkeypatch.setattr(
        "documenta_works.config.load_service",
        lambda *a: SimpleNamespace(
            api=object(),
            status=lambda: {"status": "ok", "collectedAt": "2026-11-26T10:00:00Z", "complete": True},
        ),
    )

    controller = SetupController(paths, resume=True)
    controller.restore_saved_on_open()
    controller.worker.join(5)

    st = controller.status()
    assert st["pendingSync"] is True
    assert st["manualInventoryAvailable"] is False
    ui = _eval_setup_ui_state(st)
    assert ui["restore"]["hidden"] is False
    assert ui["restore"]["text"] == "Retomar coleta"
    assert ui["refresh-inventory"]["hidden"] is True
    assert ui["rescan-inventory"]["hidden"] is True

    with pytest.raises(SetupUIError, match="Retomar coleta"):
        controller.sync("", "codex")


# ---------------------------------------------------------------------------
# 4. Manual Overview actions: Atualizar documentos & Revarrer pastas
# ---------------------------------------------------------------------------

def test_revarrer_pastas_resets_stale_incremental_baseline(tmp_path):
    api = FakeChangeDrive()
    ctx = {"account_id": "acc-1", "root_id": "root", "credential_ref": "c", "schemaVersion": 1}

    # Seed a stale incremental-baseline.json claiming fA was already done and missing d1
    atomic_json(
        tmp_path / "incremental-baseline.json",
        {
            "accountId": "acc-1",
            "rootId": "root",
            "roots": ["root"],
            "corpora": {"root": "user"},
            "tokens": {"user": "tok-1"},
            "nodes": {
                "root": {"id": "root", "name": "Raiz", "mimeType": FOLDER, "parents": [], "trashed": False},
                "fA": {"id": "fA", "name": "Pasta A", "mimeType": FOLDER, "parents": ["root"], "trashed": False},
            },
            "pending": ["fB"],
            "done": ["root", "fA"],
        },
    )

    # Without reset_baseline, incremental_inventory resumes stale baseline (fA NOT re-read)
    # With reset_baseline=True (Revarrer pastas), it MUST discard stale baseline and scan root, fA, fB
    result = incremental_inventory(api, ctx, tmp_path, baseline=True, reset_baseline=True)
    assert result["status"] == "complete"
    assert result["resumed"] is False
    assert result["files"] == 2
    assert "root" in api.children_calls and "fA" in api.children_calls and "fB" in api.children_calls


def test_revarrer_pastas_on_non_incremental_scope_resets_sqlite_checkpoint(tmp_path):
    from test_agent_sync_access import FakeDrive, context

    api = FakeDrive()
    api.items["second"] = {"id": "second", "name": "Segunda", "mimeType": FOLDER, "parents": ["root"]}
    api.items["f2"] = dict(api.items["f1"], id="f2", parents=["second"])
    api.denied.add("second")
    partial = sync_inventory(api, context(), tmp_path)
    assert partial["status"] == "partial"
    assert (tmp_path / "sync-progress.sqlite3").exists()

    api.denied.clear()
    listed = []
    orig_children = api.children
    api.children = lambda fid: listed.append(fid) or orig_children(fid)

    # Revarrer pastas passes reset_baseline=True -> starts completely fresh
    result = sync_inventory(api, context(), tmp_path, baseline=True, reset_baseline=True)
    assert result["status"] == "complete"
    assert result["resumed"] is False
    assert "root" in listed and "client" in listed and "second" in listed


def test_atualizar_documentos_preserves_ready_and_saved_docs_on_failure(tmp_path, monkeypatch):
    paths, ctx, _ = _write_saved_context(tmp_path)
    controller = SetupController(paths, resume=True)
    api = FakeChangeDrive()
    controller.auth = ctx
    controller.api = api
    controller.vault = SimpleNamespace(put=lambda *a: None)
    controller.reuse_root = True
    controller.ready = True
    controller.last_collection = {"collectedAt": "2026-11-26T10:00:00Z", "complete": True, "accessChecked": True}
    controller.saved_semantic_documents = 42

    monkeypatch.setattr(controller, "check_assistant", lambda _: {"blockers": []})
    monkeypatch.setattr(
        "documenta_works.sync.sync_inventory",
        lambda *a, **kw: {"status": "failed", "files": 0, "folders": 0},
    )

    http = make_server(controller)
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{http.server_port}"
        req = Request(
            f"{base}/{http.session}/sync",
            data=json.dumps({"root": "", "assistant": "codex"}).encode(),
            headers={"Content-Type": "application/json", "Origin": base, "X-Documenta-Session": http.session},
        )
        assert urlopen(req).status == 202
        controller.worker.join(5)
        st = controller.status()
        assert st["error"] is True
        assert st["ready"] is True  # preserved!
        assert st["savedSemanticDocuments"] == 42  # preserved!
        assert "Retomar coleta" in st["message"]
        ui = _eval_setup_ui_state(st)
        assert ui["workspace-chat"]["hidden"] is False
    finally:
        http.shutdown()
        http.server_close()
        thread.join(2)


def test_atualizar_documentos_works_in_desktop_only_mode_without_external_cli(tmp_path, monkeypatch):
    paths, ctx, data_dir = _write_saved_context(tmp_path)
    controller = SetupController(paths, resume=True)
    api = FakeChangeDrive()
    controller.auth = ctx
    controller.api = api
    controller.vault = SimpleNamespace(put=lambda *a: None)
    controller.reuse_root = True
    controller.last_collection = {"collectedAt": "2026-11-26T10:00:00Z", "complete": True, "accessChecked": True}

    def missing_cli(_):
        raise SetupUIError("Codex não detectado.")

    monkeypatch.setattr(controller, "check_assistant", missing_cli)
    monkeypatch.setattr(
        "documenta_works.config.load_service",
        lambda *a: SimpleNamespace(
            prepare_context_index=lambda n, progress=None: {
                "status": "complete",
                "processed": 2,
                "indexedDocuments": 2,
                "pendingDocuments": 0,
            }
        ),
    )

    controller.sync("", "codex", full=True)
    st = controller.status()
    assert st["localReady"] is True
    assert st["savedSemanticDocuments"] == 2
    assert st["savedSemanticPending"] == 0
    assert st["semanticProgress"]["phase"] == "complete"
    assert (data_dir / "inventory_latest.json").exists()


# ---------------------------------------------------------------------------
# 5. Non-blocking GET /status during placeholder folder name resolution
# ---------------------------------------------------------------------------

def test_status_never_blocks_on_placeholder_folder_name_lookup(tmp_path, monkeypatch):
    controller = SetupController(resolve_paths(tmp_path, "linux"))
    controller.selected_folders = [{"id": "fld-1", "name": "Pasta por link · fld-1", "value": "fld-1"}]
    called = threading.Event()
    release = threading.Event()

    def slow_name_api(ids):
        called.set()
        release.wait(2)
        return None

    monkeypatch.setattr(controller, "_name_api", slow_name_api)
    t0 = time.monotonic()
    st = controller.status()
    elapsed = time.monotonic() - t0
    assert elapsed < 0.3, f"GET /status blocked for {elapsed:.2f}s"
    assert st["selectedFolders"][0]["id"] == "fld-1"
    assert called.wait(1)
    release.set()


# ---------------------------------------------------------------------------
# 6. Live folder listing fallback without local inventory
# ---------------------------------------------------------------------------

def test_clients_query_and_recursive_fallback_without_inventory(tmp_path):
    api = FakeChangeDrive()
    ctx = {"account_id": "acc-1", "root_id": "root"}
    service = AuthorizedSearch(api, ctx, tmp_path)
    # No inventory_latest.json exists in tmp_path
    q = service.clients(query="Pasta B")
    assert q["status"] == "ok"
    assert q["matches"] == ["Pasta B"]
    rec = service.clients(recursive=True)
    assert rec["status"] == "ok"
    assert rec["total"] == 2


# ---------------------------------------------------------------------------
# 7. Additional E2E scenarios: incremental update, resume via HTTP, revoked
# ---------------------------------------------------------------------------

def test_atualizar_documentos_uses_incremental_changes_without_full_rescan(tmp_path, monkeypatch):
    paths = resolve_paths(tmp_path, "linux")
    api = FakeChangeDrive()
    controller = SetupController(paths)
    controller.auth = {"account_id": "acc-1", "credential_ref": "cred-ref"}
    controller.api = api
    controller.vault = SimpleNamespace(put=lambda *a: None)

    monkeypatch.setattr(controller, "check_assistant", lambda _: {"blockers": []})
    monkeypatch.setattr("documenta_works.assistants.prepare_integration", lambda *a, **kw: {})
    monkeypatch.setattr("documenta_works.global_integration.registered_mcp", lambda *a: {"command": "py", "args": []})
    monkeypatch.setattr("documenta_works.doctor.probe_mcp", lambda **kw: {"ok": True})
    prepared = []
    monkeypatch.setattr(
        "documenta_works.config.load_service",
        lambda *a: SimpleNamespace(
            prepare_context_index=lambda n, progress=None: (
                prepared.append(n) or {"status": "complete", "processed": 1, "indexedDocuments": 3, "pendingDocuments": 0}
            )
        ),
    )

    # First collection establishes incremental cursor
    controller.sync("root", "codex")
    assert len(api.children_calls) >= 3
    api.children_calls.clear()

    # Add a new document via Drive Changes feed
    d3 = {
        "id": "d3",
        "name": "Doc 3 Novo",
        "mimeType": DOC_MIME,
        "parents": ["fA"],
        "trashed": False,
        "modifiedTime": "2026-11-26T12:00:00Z",
        "version": "v1",
        "webViewLink": "https://docs.google.com/document/d/d3/edit",
    }
    api.items["d3"] = d3
    api.pending_changes.append({"fileId": "d3", "removed": False, "file": dict(d3)})

    # Trigger "Atualizar documentos" (root="", full=False)
    controller.sync("", "codex", full=False)
    assert api.children_calls == []  # Did NOT rescan folders!
    inv_path = paths.data / "contexts" / context_key("acc-1", "root") / "inventory_latest.json"
    inv = json.loads(inv_path.read_text(encoding="utf-8"))
    assert {f["id"] for f in inv["files"]} == {"d1", "d2", "d3"}
    assert len(prepared) == 2


def test_retomar_coleta_initial_interrupted_setup_without_config_json(tmp_path, monkeypatch):
    from test_agent_sync_access import FakeDrive, context

    paths = resolve_paths(tmp_path, "linux")
    api = FakeDrive()
    api.items["second"] = {"id": "second", "name": "Segunda", "mimeType": FOLDER, "parents": ["root"]}
    api.items["f2"] = dict(api.items["f1"], id="f2", parents=["second"])

    # Simulate interrupted first-time collection (pending-sync.json exists, config.json does NOT)
    pctx = dict(context(), schemaVersion=1, assistant="codex", sync_stage="collection")
    atomic_json(paths.config / "pending-sync.json", pctx)
    data_dir = paths.data / "contexts" / context_key(pctx["account_id"], pctx["root_id"])
    api.denied.add("second")
    assert sync_inventory(api, pctx, data_dir)["status"] == "partial"
    api.denied.clear()

    listed = []
    orig_children = api.children
    api.children = lambda fid: listed.append(fid) or orig_children(fid)

    monkeypatch.setattr("documenta_works.config.load_service", lambda *a: SimpleNamespace(api=api))
    monkeypatch.setattr("documenta_works.vault.SecureVault", lambda: SimpleNamespace(put=lambda *a: None))
    monkeypatch.setattr("documenta_works.assistants.prepare_integration", lambda *a, **kw: {})
    monkeypatch.setattr("documenta_works.global_integration.registered_mcp", lambda *a: {"command": "py", "args": []})
    monkeypatch.setattr("documenta_works.doctor.probe_mcp", lambda **kw: {"ok": True})

    controller = SetupController(paths, resume=True)
    monkeypatch.setattr(controller, "check_assistant", lambda _: {"blockers": []})
    monkeypatch.setattr(controller, "prepare_semantic_index", lambda **kw: None)

    # Opening without config.json must NOT auto-start restore
    controller.restore_saved_on_open()
    assert controller.worker is None
    st_before = controller.status()
    assert st_before["pendingSync"] is True and st_before["configured"] is False
    ui_before = _eval_setup_ui_state(st_before)
    assert ui_before["restore"]["hidden"] is False
    assert ui_before["restore"]["text"] == "Retomar coleta"
    assert ui_before["refresh-inventory"]["hidden"] is True

    # Clicking "Retomar coleta" via HTTP resumes ONLY the failed folder ("second")
    http = make_server(controller)
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{http.server_port}"
        req = Request(
            f"{base}/{http.session}/restore",
            data=b"{}",
            headers={"Content-Type": "application/json", "Origin": base, "X-Documenta-Session": http.session},
        )
        assert urlopen(req).status == 202
        controller.worker.join(5)
        assert listed == ["second"]  # completed folders were NOT re-read
        assert (paths.config / "config.json").is_file()
        assert not (paths.config / "pending-sync.json").exists()
        assert controller.status()["ready"] is True
    finally:
        http.shutdown()
        http.server_close()
        thread.join(2)


def test_revoked_access_on_open_shows_conferir_acesso_and_hides_manual_actions(tmp_path, monkeypatch):
    paths, _, _ = _write_saved_context(tmp_path)
    monkeypatch.setattr(
        "documenta_works.config.load_service",
        lambda *a: SimpleNamespace(status=lambda: {"status": "access_unverified"}),
    )

    controller = SetupController(paths, resume=True)
    controller.restore_saved_on_open()
    controller.worker.join(5)

    st = controller.status()
    assert st["error"] is True
    assert st["connected"] is False
    assert st["ready"] is False
    assert st["localReady"] is False
    assert st["manualInventoryAvailable"] is False

    ui = _eval_setup_ui_state(st)
    assert ui["restore"]["hidden"] is False
    assert ui["restore"]["text"] == "Conferir acesso"
    assert ui["refresh-inventory"]["hidden"] is True
    assert ui["rescan-inventory"]["hidden"] is True
    assert ui["prepare-semantic"]["hidden"] is True


# ---------------------------------------------------------------------------
# 8. 0.6.50 features: higher ceiling, direct chat open, keep-alive, scope, cache
# ---------------------------------------------------------------------------

def test_semantic_ceiling_increased_above_2000_docs():
    from documenta_works.semantic_store import MAX_BYTES, MAX_CHUNKS, MAX_DOCUMENTS

    assert MAX_DOCUMENTS == 10000
    assert MAX_CHUNKS == 200000
    assert MAX_BYTES == 1024 * 1024 * 1024


def test_ready_for_direct_chat_requires_complete_inventory_and_semantic_index(tmp_path):
    paths, ctx, data_dir = _write_saved_context(tmp_path, complete=True)
    controller = SetupController(paths, resume=True)
    # Without semantic-index.enc -> NOT ready for direct chat
    assert controller.ready_for_direct_chat() is False
    assert controller.status()["readyForChat"] is False

    # Add non-empty semantic-index.enc -> ready for direct chat!
    (data_dir / "semantic-index.enc").write_bytes(b"DWS2" + b"0" * 32)
    assert controller.ready_for_direct_chat() is True
    assert controller.status()["readyForChat"] is True

    # With pending-sync.json -> NOT ready for direct chat (must show Retomar coleta)
    atomic_json(paths.config / "pending-sync.json", dict(ctx, sync_stage="collection"))
    assert controller.ready_for_direct_chat() is False
    (paths.config / "pending-sync.json").unlink()

    # With incomplete inventory -> NOT ready for direct chat
    inv = json.loads((data_dir / "inventory_latest.json").read_text(encoding="utf-8"))
    inv["complete"] = False
    atomic_json(data_dir / "inventory_latest.json", inv)
    assert controller.ready_for_direct_chat() is False


def test_serve_until_idle_stays_alive_in_desktop_mode_and_resets_on_activity():
    from documenta_works.browser_setup import serve_until_idle

    # 1) Desktop mode (idle_seconds=None): stays open until closed_by_user
    calls = [0]

    class DesktopServer:
        closed_by_user = threading.Event()

        def handle_request(self):
            calls[0] += 1
            if calls[0] >= 5:
                self.closed_by_user.set()

    ctrl = SimpleNamespace(semantic_progress={}, sync_progress={})
    serve_until_idle(DesktopServer(), ctrl, None)
    assert calls[0] == 5

    # 2) Timed mode: HTTP activity resets deadline so active users are never kicked out
    now = [0.0]

    class ActiveServer:
        closed_by_user = threading.Event()
        last_activity = 0.0

        def handle_request(self):
            now[0] += 1000.0
            if now[0] <= 5000.0:
                self.last_activity = now[0]  # simulate user activity every 1000s

    serve_until_idle(ActiveServer(), ctrl, 1800, clock=lambda: now[0])
    assert now[0] >= 6800.0  # survived past 5000s + 1800s idle window


def test_saved_scope_preserved_for_all_drive_shared_and_root_and_chat_label(tmp_path):
    from documenta_works.chat_page import PAGE as CHAT_PAGE

    start = CHAT_PAGE.index("function scopeName(")
    end = CHAT_PAGE.index("async function refreshScope()", start)
    scope_js = CHAT_PAGE[start:end]

    for root_id, expected_scope, expected_label in [
        ("all_drive", "all", "Procurando em: Todo o Google Drive"),
        ("all_shared", "shared", "Procurando em: Compartilhados comigo"),
        ("root", "root", "Procurando em: Meu Drive"),
    ]:
        sub = tmp_path / root_id
        paths, _, _ = _write_saved_context(sub, root_id=root_id)
        st = SetupController(paths, resume=True).status()
        assert st["savedScope"] == expected_scope
        script = f"const SCOPE_NAMES = 3;\n{scope_js}\nconsole.log(scopeText({json.dumps(st)}));"
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout.strip()
        assert out == expected_label


def test_chat_controller_invalidates_cached_service_on_inventory_update_without_clearing_messages(tmp_path):
    from documenta_works.chat_controller import ChatController

    paths, _, data_dir = _write_saved_context(tmp_path)
    chat = ChatController(
        paths=paths,
        provider_factory=lambda: SimpleNamespace(readiness=lambda: {"id": "codex", "label": "Codex", "available": True}),
    )
    sentinel_service = object()
    chat._cached_service = sentinel_service
    chat.messages = [{"id": "m1", "role": "user", "text": "olá", "status": "complete", "sources": []}]

    # Updating inventory_latest.json (same config.json!) invalidates _cached_service but keeps history
    inv_path = data_dir / "inventory_latest.json"
    inv = json.loads(inv_path.read_text(encoding="utf-8"))
    inv["collectedAt"] = "2026-11-26T13:20:00Z"
    inv["files"].append({"id": "d4", "name": "Doc 4", "mimeType": DOC_MIME, "version": "v1", "path": ["Pasta A"]})
    atomic_json(inv_path, inv)

    chat._check_config()
    assert chat._cached_service is None
    assert len(chat.messages) == 1


# ---------------------------------------------------------------------------
# 9. 0.6.51 fixes: resilient AssistantCLI parsing, feature gating, error codes
# ---------------------------------------------------------------------------

def test_codex_parser_ignores_non_json_lines_and_handles_content_blocks():
    from documenta_works.chat_providers import _parse_codex_events

    raw = (
        b"\xef\xbb\xbfWarning: updating cache\n"
        b'{"type":"thread.started","thread_id":"t1"}\n'
        b"2026-11-26 ERROR noisy log line\n"
        b'{"type":"item.completed","item":{"type":"agent_message","content":[{"type":"output_text","text":"Decis\\u00e3o confirmada [1]."}]}}\n'
    )
    text, errors = _parse_codex_events(raw)
    assert text == "Decisão confirmada [1]."
    assert errors == []


def test_codex_reply_falls_back_to_output_last_message_file_and_filters_features(monkeypatch):
    import asyncio
    import sys
    from documenta_works import chat_providers

    cli = chat_providers.AssistantCLI("codex")
    monkeypatch.setattr(cli, "_binary", lambda: "/fake/codex")
    monkeypatch.setattr(
        chat_providers,
        "_codex_supported_disable_features",
        lambda _: ("shell_tool", "hooks"),  # simulates older Codex CLI without plugins/apps
    )
    seen_args = []
    spawn = asyncio.create_subprocess_exec
    helper = (
        "import pathlib, sys; "
        "data = sys.stdin.read(); assert len(data) > 35000; "
        "idx = sys.argv.index('-o') + 1; "
        "pathlib.Path(sys.argv[idx]).write_text('Resumo final [1].', encoding='utf-8'); "
        "print('banner non-json')"
    )

    async def fake_spawn(cmd, *args, **kwargs):
        seen_args.extend(args)
        return await spawn(sys.executable, "-c", helper, *args, **kwargs)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_spawn)
    chunks = []
    big_prompt = "x" * 40000
    answer = asyncio.run(cli.reply(big_prompt, chunks.append, threading.Event()))
    assert answer == "Resumo final [1]."
    assert chunks == ["Resumo final [1]."]
    assert "plugins" not in seen_args and "apps" not in seen_args
    assert "shell_tool" in seen_args and "hooks" in seen_args


@pytest.mark.parametrize("stderr_msg,event_err,expected_code", [
    (b"401 Unauthorized: please log in", [], "authentication_required"),
    (b"", ["Usage limit reached (429)"], "assistant_rate_limited"),
    (b"", ['{"code":"model_not_found","subreason":"model_not_in_accessible_catalog"}'], "assistant_model_unsupported"),
    (b"Error: Unknown feature flag: plugins", [], "assistant_incompatible"),
    (b"failed to lookup address information: DNS network error", [], "assistant_network"),
    (b"internal crash SECRET_DATA", [], "assistant_failed"),
])
def test_cli_failure_classification_is_specific_and_sanitized(stderr_msg, event_err, expected_code):
    from documenta_works.chat_controller import ERRORS
    from documenta_works.chat_providers import _classify_cli_failure

    code = _classify_cli_failure(stderr_msg, event_err)
    assert code == expected_code
    assert code in ERRORS
    assert "SECRET_DATA" not in ERRORS[code]


def test_codex_passes_configured_model_from_config_toml_and_prefers_newer_desktop_binary(tmp_path, monkeypatch):
    import asyncio
    import sys
    from documenta_works import assistants, chat_providers

    # 1) Reads ONLY valid model from $CODEX_HOME/config.toml (ignores MCPs/secrets)
    codex_home = tmp_path / ".codex"
    codex_home.mkdir()
    (codex_home / "config.toml").write_text('model = "gpt-6.2-sol"\n[mcp_servers.x]\ncommand = "evil"\n', encoding="utf-8")
    monkeypatch.setenv("CODEX_HOME", str(codex_home))
    assert chat_providers._codex_configured_model() == "gpt-6.2-sol"

    # 2) Prefers newer Codex Desktop exe over outdated npm codex.cmd on Windows
    monkeypatch.setattr(chat_providers.os, "name", "nt")
    monkeypatch.setattr(assistants, "resolve_binary", lambda _: r"C:\npm\codex.cmd")
    monkeypatch.setattr(assistants, "codex_desktop", lambda: {"cliPath": r"C:\App\codex.exe"})
    monkeypatch.setattr(
        chat_providers,
        "_cli_version_tuple",
        lambda path: (0, 172, 0) if path.endswith("codex.exe") else (0, 142, 5),
    )
    cli = chat_providers.AssistantCLI("codex")
    assert cli._binary() == r"C:\App\codex.exe"

    # 3) Passes -m gpt-6.2-sol alongside --ignore-user-config during reply
    monkeypatch.setattr(chat_providers.os, "name", "posix")
    monkeypatch.setattr(cli, "_binary", lambda: "/fake/codex")
    monkeypatch.setattr(chat_providers, "_codex_supported_disable_features", lambda _: ("shell_tool",))
    seen_args = []
    spawn = asyncio.create_subprocess_exec
    helper = (
        'import json, sys; sys.stdin.read(); '
        'print(json.dumps({"type":"item.completed","item":{"type":"agent_message","text":"OK [1]"}}))'
    )

    async def fake_spawn(cmd, *args, **kwargs):
        seen_args.extend(args)
        return await spawn(sys.executable, "-c", helper, **kwargs)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_spawn)
    assert asyncio.run(cli.reply("oi", lambda _: None, threading.Event())) == "OK [1]"
    assert "--ignore-user-config" in seen_args
    assert "-m" in seen_args and seen_args[seen_args.index("-m") + 1] == "gpt-6.2-sol"


# ---------------------------------------------------------------------------
# 10. 0.6.53 fixes: specific, sanitized Google Drive error diagnostics
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("status_code,body,expected_code,expected_attempts", [
    (
        403,
        json.dumps({"error": {"code": 403, "message": "Google Drive API has not been used in project SECRET_PROJECT", "errors": [{"reason": "accessNotConfigured"}]}}).encode(),
        "drive_api_disabled",
        1,
    ),
    (
        403,
        json.dumps({"error": {"code": 403, "message": "User Rate Limit Exceeded SECRET_USER", "errors": [{"reason": "userRateLimitExceeded"}]}}).encode(),
        "rate_limited",
        3,
    ),
    (
        403,
        json.dumps({"error": {"code": 403, "message": "Domain policy SECRET_DOMAIN", "errors": [{"reason": "domainPolicy"}]}}).encode(),
        "domain_policy_blocked",
        1,
    ),
    (
        403,
        json.dumps({"error": {"code": 403, "message": "Shared drive SECRET_DRIVE", "errors": [{"reason": "teamDriveMembershipRequired"}]}}).encode(),
        "shared_drive_access_denied",
        1,
    ),
    (
        403,
        json.dumps({"error": {"code": 403, "message": "Cannot download SECRET_FILE", "errors": [{"reason": "cannotDownloadFile"}]}}).encode(),
        "insufficient_permissions",
        1,
    ),
    (
        403,
        b"SECRET_RAW_FORBIDDEN_BODY",
        "access_denied",
        1,
    ),
    (
        401,
        json.dumps({"error": {"code": 401, "message": "invalid_grant: token has been revoked SECRET_TOKEN"}}).encode(),
        "token_revoked",
        1,
    ),
    (
        401,
        json.dumps({"error": {"code": 401, "message": "Invalid Credentials SECRET_TOKEN"}}).encode(),
        "authentication_required",
        1,
    ),
    (
        404,
        json.dumps({"error": {"code": 404, "message": "File not found: SECRET_DOC_ID"}}).encode(),
        "not_found",
        1,
    ),
    (
        410,
        json.dumps({"error": {"code": 410, "message": "Start page token expired SECRET_CURSOR"}}).encode(),
        "changes_baseline_required",
        1,
    ),
    (
        503,
        json.dumps({"error": {"code": 503, "message": "Backend Error SECRET_TRACE"}}).encode(),
        "google_server_error",
        3,
    ),
])
def test_drive_http_errors_classify_specifically_and_never_leak_secrets(
    status_code, body, expected_code, expected_attempts
):
    import io
    from urllib.error import HTTPError
    from documenta_works.drive import DriveClient, DriveError

    creds = SimpleNamespace(before_request=lambda req, method, url, headers: headers.update(Authorization="Bearer tok"))
    attempts = 0

    def fail_open(req, timeout=20):
        nonlocal attempts
        attempts += 1
        raise HTTPError(req.full_url, status_code, "Err", {}, io.BytesIO(body))

    client = DriveClient(creds, opener=fail_open, sleep=lambda _: None)
    with pytest.raises(DriveError) as exc:
        client.get("fld-1")
    assert str(exc.value) == expected_code
    assert attempts == expected_attempts
    assert "SECRET_" not in str(exc.value)


def test_drive_transport_and_auth_refresh_errors_classify_specifically():
    import ssl
    from urllib.error import URLError
    from documenta_works.drive import DriveClient, DriveError

    creds = SimpleNamespace(before_request=lambda req, method, url, headers: headers.update(Authorization="Bearer tok"))

    timeout_client = DriveClient(
        creds,
        opener=lambda req, timeout=20: (_ for _ in ()).throw(TimeoutError("SECRET_HOST")),
        sleep=lambda _: None,
    )
    with pytest.raises(DriveError, match="^drive_timeout$"):
        timeout_client.get("fld-1")

    tls_client = DriveClient(
        creds,
        opener=lambda req, timeout=20: (_ for _ in ()).throw(URLError(ssl.SSLError("CERTIFICATE_VERIFY_FAILED SECRET_CERT"))),
        sleep=lambda _: None,
    )
    with pytest.raises(DriveError, match="^drive_tls_error$"):
        tls_client.get("fld-1")

    class RevokedCreds:
        def before_request(self, req, method, url, headers):
            raise RuntimeError("invalid_grant: Token has been expired or revoked SECRET_EMAIL")

    with pytest.raises(DriveError, match="^token_revoked$"):
        DriveClient(RevokedCreds(), opener=lambda req, timeout=20: None, sleep=lambda _: None).get("fld-1")

    class TimeoutCreds:
        def before_request(self, req, method, url, headers):
            raise TimeoutError("timed out talking to oauth2.googleapis.com")

    with pytest.raises(DriveError, match="^drive_timeout$"):
        DriveClient(TimeoutCreds(), opener=lambda req, timeout=20: None, sleep=lambda _: None).get("fld-1")


def test_drive_requests_session_path_preserves_google_error_body():
    import requests
    from documenta_works.drive import DriveClient, DriveError

    creds = SimpleNamespace(before_request=lambda req, method, url, headers: headers.update(Authorization="Bearer tok"))
    client = DriveClient(creds, sleep=lambda _: None)

    class FakeResp:
        def __init__(self, url):
            self.url = url
        status_code = 403
        headers = {}
        content = json.dumps({
            "error": {"code": 403, "message": "Google Drive API disabled SECRET_PROJ", "errors": [{"reason": "accessNotConfigured"}]}
        }).encode()
        def __enter__(self): return self
        def __exit__(self, *a): return False

    class FakeSession:
        def get(self, url, *a, **kw): return FakeResp(url)

    client._local.session = FakeSession()
    with pytest.raises(DriveError, match="^drive_api_disabled$"):
        client.get("fld-1")

    class FakeTLSSession:
        def get(self, url, *a, **kw): raise requests.exceptions.SSLError("bad corporate proxy cert SECRET_CA")

    client._local.session = FakeTLSSession()
    with pytest.raises(DriveError, match="^drive_tls_error$"):
        client.get("fld-1")


def test_request_audit_validates_drive_reason_allowlist():
    from documenta_works.request_audit import valid_diagnostic

    assert valid_diagnostic({"action": "sync", "errorCode": "drive", "driveReason": "drive_api_disabled"})
    assert valid_diagnostic({"action": "browse", "errorCode": "drive", "driveReason": "drive_tls_error"})
    assert not valid_diagnostic({"action": "sync", "errorCode": "drive", "driveReason": "SECRET_RAW_REASON"})
    assert not valid_diagnostic({"action": "sync", "errorCode": "oauth", "driveReason": "drive_api_disabled"})


def test_setup_controller_and_audit_surface_specific_drive_diagnostics(tmp_path, monkeypatch):
    from documenta_works.drive import DriveError

    paths = resolve_paths(tmp_path, "linux")
    controller = SetupController(paths)

    # 1) Uncaught DriveError inside start() -> errorCode="drive", driveReason in RequestJournal, clear guidance in UI
    assert controller.start(lambda: (_ for _ in ()).throw(DriveError("drive_api_disabled")), "sync")
    controller.worker.join(5)
    assert controller.error is True
    assert "drive_api_disabled" in controller.message
    assert "Google Drive API está desativada" in controller.message
    records = [json.loads(p.read_text(encoding="utf-8")) for p in (paths.logs / "requests").rglob("*.json")]
    assert records and records[-1]["diagnostic"]["errorCode"] == "drive"
    assert records[-1]["diagnostic"]["driveReason"] == "drive_api_disabled"

    # 2) browse() catches DriveError with specific guidance
    controller.auth = {"account_id": "acc-1", "credential_ref": "cred"}
    controller.api = SimpleNamespace(
        identity=lambda: "acc-1",
        browse_folders=lambda **kw: (_ for _ in ()).throw(DriveError("drive_tls_error")),
    )
    with pytest.raises(SetupUIError) as exc:
        controller.browse()
    assert "drive_tls_error" in str(exc.value)
    assert "SSL/TLS" in str(exc.value)

    # 3) restore() propagates driveReason from service.status()
    paths2, _, _ = _write_saved_context(tmp_path / "r2")
    c2 = SetupController(paths2, resume=True)
    monkeypatch.setattr(
        "documenta_works.config.load_service",
        lambda *a: SimpleNamespace(status=lambda: {"status": "access_unverified", "driveReason": "token_revoked"}),
    )
    with pytest.raises(SetupUIError) as exc2:
        c2.restore(resume_pending=False)
    assert "token_revoked" in str(exc2.value)
    assert "Reconecte" in str(exc2.value)

    # 4) sync() includes specific Drive guidance when sync_inventory fails with a DriveError reason
    paths3, ctx3, _ = _write_saved_context(tmp_path / "r3")
    c3 = SetupController(paths3, resume=True)
    c3.auth = ctx3
    c3.api = FakeChangeDrive()
    c3.vault = SimpleNamespace(put=lambda *a: None)
    c3.reuse_root = True
    monkeypatch.setattr(c3, "check_assistant", lambda _: {"blockers": []})
    monkeypatch.setattr(
        "documenta_works.sync.sync_inventory",
        lambda *a, **kw: {"status": "failed", "files": 0, "folders": 0, "reason": "domain_policy_blocked"},
    )
    with pytest.raises(SetupUIError) as exc3:
        c3.sync("", "codex")
    assert "domain_policy_blocked" in str(exc3.value)
    assert "Google Workspace" in str(exc3.value)


def test_search_doctor_and_chat_controller_propagate_specific_drive_reason(tmp_path, monkeypatch):
    from documenta_works.chat_controller import ChatController
    from documenta_works.doctor import run_doctor
    from documenta_works.drive import DriveError

    # 1) AuthorizedSearch.status() and clients() attach driveReason
    paths, ctx, data_dir = _write_saved_context(tmp_path / "doc")
    failing_api = SimpleNamespace(
        identity=lambda: (_ for _ in ()).throw(DriveError("token_revoked")),
        get=lambda fid: (_ for _ in ()).throw(DriveError("token_revoked")),
    )
    svc = AuthorizedSearch(failing_api, ctx, data_dir)
    st = svc.status()
    assert st["status"] == "access_unverified"
    assert st["driveReason"] == "token_revoked"
    cl = svc.clients()
    assert cl["status"] == "access_unverified"
    assert cl["driveReason"] == "token_revoked"

    # 2) doctor.run_doctor(online=True) surfaces driveReason in check & blocker
    monkeypatch.setattr("documenta_works.doctor.load_service", lambda *a: svc)
    monkeypatch.setattr("documenta_works.doctor.inspect_environment", lambda assistant=None: {"assistant": assistant, "blockers": []})
    monkeypatch.setattr("documenta_works.doctor.runtime_check", lambda: {"ok": True, "message": "ok"})
    monkeypatch.setattr("documenta_works.global_integration.global_status", lambda *a: {"configured": True})
    monkeypatch.setattr(
        "documenta_works.vault.diagnose_vault",
        lambda probe=False: {"ok": True, "code": "ok", "message": "ok"},
    )
    monkeypatch.setattr(
        "documenta_works.doctor._integration_findings",
        lambda *a: ([], []),
    )
    report = run_doctor(paths, online=True)
    drive_checks = [c for c in report["checks"] if c["name"] == "acesso_drive"]
    assert drive_checks and drive_checks[0]["driveReason"] == "token_revoked"
    assert any("token_revoked" in b for b in report["blockers"])

    # 3) ChatController surfaces specific drive_<reason> message instead of generic access_unverified
    chat_paths, _, _ = _write_saved_context(tmp_path / "chat")
    chat = ChatController(
        paths=chat_paths,
        service_factory=lambda: SimpleNamespace(
            context={"account_id": "acc-1", "root_id": "root"},
            search_context=lambda q, **kw: {"status": "access_unverified", "driveReason": "drive_tls_error", "results": []},
        ),
        provider_factory=lambda: SimpleNamespace(readiness=lambda: {"id": "codex", "label": "Codex", "available": True}),
    )
    chat.send("Quais são os prazos?")
    chat._thread.join(5)
    ans = chat.status()["messages"][-1]
    assert ans["status"] == "error"
    assert "drive_tls_error" in ans["text"]
    assert "SSL/TLS" in ans["text"]


def test_windows_installer_closes_all_install_dir_processes_and_retries_rename():
    from pathlib import Path

    nsi = Path(__file__).resolve().parents[1] / "packaging/windows/installer.nsi"
    text = nsi.read_text(encoding="utf-8")
    assert "DOCUMENTA_WORKS_INSTALL_DIR" in text
    assert 'w "$INSTDIR\\"' in text
    assert "CloseMainWindow()" in text
    assert "Stop-Process" in text
    assert "retry_rename:" in text
    assert "busy_close:" in text and "busy_rename:" in text


# ---------------------------------------------------------------------------
# 11. 0.6.54 fixes: specific configuration / IntegrationPreserved diagnostics
# ---------------------------------------------------------------------------

def test_sync_and_repair_surface_integration_preserved_reason_instead_of_opaque_configuration(tmp_path, monkeypatch):
    from documenta_works.assistants import IntegrationPreserved
    from documenta_works.global_integration import install_global

    paths = resolve_paths(tmp_path, "linux")
    # 1) Malformed ~/.codex/config.toml raises IntegrationPreserved (not raw TOMLDecodeError)
    codex_cfg = paths.home / ".codex" / "config.toml"
    codex_cfg.parent.mkdir(parents=True, exist_ok=True)
    codex_cfg.write_text("[broken = toml\n", encoding="utf-8")
    with pytest.raises(IntegrationPreserved, match="inválido ou ilegível"):
        install_global("codex", paths, env={})

    # 2) sync() surfaces the exact safe IntegrationPreserved reason instead of "Diagnóstico: configuration"
    controller = SetupController(paths)
    controller.auth = {"account_id": "acc-1", "credential_ref": "cred-ref"}
    controller.api = FakeChangeDrive()
    controller.vault = SimpleNamespace(put=lambda *a: None)
    monkeypatch.setattr(controller, "check_assistant", lambda _: {"blockers": [], "assistant_mode": "cli"})
    monkeypatch.setattr(
        "documenta_works.assistants.prepare_integration",
        lambda *a, **kw: (_ for _ in ()).throw(
            IntegrationPreserved("entrada documenta_works existente sem recibo de instalação")
        ),
    )
    assert controller.start(lambda: controller.sync("root", "codex"), "sync")
    controller.worker.join(5)
    assert controller.error is True
    assert "entrada documenta_works existente sem recibo de instalação" in controller.message
    assert "Diagnóstico: configuration" not in controller.message

    # 3) Invalid folder link raises clear SetupUIError instead of opaque configuration error
    with pytest.raises(SetupUIError, match="Link ou ID de pasta"):
        controller.sync("https://example.invalid/not-drive", "codex")


def test_claim_orphan_codex_reclaims_desktop_install_block_without_receipt(tmp_path):
    from documenta_works.global_integration import BEGIN, END, install_global

    paths = resolve_paths(tmp_path, "linux")
    codex_cfg = paths.home / ".codex" / "config.toml"
    codex_cfg.parent.mkdir(parents=True, exist_ok=True)
    desktop_py = "/opt/documenta-works/resources/python/python3.12"
    cfg_arg = str(paths.config / "config.json")
    orphan = (
        f"{BEGIN}\n"
        "[mcp_servers.documenta_works]\n"
        f"command = {json.dumps(desktop_py)}\n"
        f'args = ["-I", "-m", "documenta_works.bootstrap", "mcp", "--config", {json.dumps(cfg_arg)}]\n'
        "enabled = true\n"
        f"{END}\n"
    )
    codex_cfg.write_text(orphan, encoding="utf-8")
    # No global-integrations.json receipt exists yet; Desktop block with our markers is reclaimed cleanly
    res = install_global("codex", paths, python=desktop_py, env={})
    assert res["status"] == "prepared"
    assert (paths.config / "global-integrations.json").is_file()


# ---------------------------------------------------------------------------
# 12. 0.6.55 fixes: automatic local embedding model download on first prepare
# ---------------------------------------------------------------------------

def test_prepare_semantic_index_auto_downloads_missing_local_model_and_retries(tmp_path, monkeypatch):
    from documenta_works.local_embeddings import EmbeddingError

    paths, _, _ = _write_saved_context(tmp_path)
    controller = SetupController(paths, resume=True)
    downloaded = []
    attempts = 0

    def fake_prepare_local_model(model_dir):
        downloaded.append(str(model_dir))
        return model_dir

    def fake_prepare_context_index(n, progress=None):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return {"status": "model_missing", "results": [], "message": "modelo ausente"}
        return {"status": "complete", "processed": 5, "indexedDocuments": 5, "pendingDocuments": 0}

    monkeypatch.setattr("documenta_works.local_embeddings.model_ready", lambda d: False)
    monkeypatch.setattr("documenta_works.local_embeddings.prepare_local_model", fake_prepare_local_model)
    monkeypatch.setattr(
        "documenta_works.config.load_service",
        lambda *a: SimpleNamespace(prepare_context_index=fake_prepare_context_index),
    )

    controller.prepare_semantic_index(automatic=True)
    assert len(downloaded) == 1
    assert attempts == 2
    assert controller.saved_semantic_documents == 5
    assert controller.semantic_progress["phase"] == "complete"

    # When download fails with SSL/TLS error, user gets clear actionable guidance (no silent model_missing loop)
    monkeypatch.setattr(
        "documenta_works.local_embeddings.prepare_local_model",
        lambda d: (_ for _ in ()).throw(EmbeddingError("model_tls_error")),
    )
    attempts = 0
    with pytest.raises(SetupUIError, match="SSL/TLS.*huggingface\\.co"):
        controller.prepare_semantic_index(automatic=True)
    assert attempts == 1


# ---------------------------------------------------------------------------
# 13. 0.6.56 fixes: DriveClient.read_csv_page delegation
# ---------------------------------------------------------------------------

def test_drive_client_read_csv_page_delegates_to_fetch_csv_page(monkeypatch):
    from documenta_works import document_content
    from documenta_works.drive import DriveClient

    called = []
    monkeypatch.setattr(
        document_content,
        "fetch_csv_page",
        lambda api, fid, offset, limit, size: called.append((fid, offset, limit, size)) or ("a,b\n1,2\n", 8),
    )
    client = DriveClient(SimpleNamespace())
    assert client.read_csv_page("csv-1", 0, 100, 8) == ("a,b\n1,2\n", 8)
    assert called == [("csv-1", 0, 100, 8)]


# ---------------------------------------------------------------------------
# 14. 0.6.57 fixes: specific credential load / refresh / locked-vault diagnostics
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("exc_factory,expected_code", [
    (lambda: ConnectionError("Failed to establish a new connection SECRET_HOST"), "refresh_network_unavailable"),
    (lambda: TimeoutError("timed out talking to oauth2.googleapis.com SECRET_HOST"), "refresh_timeout"),
    (lambda: RuntimeError("SSL: CERTIFICATE_VERIFY_FAILED SECRET_PROXY"), "refresh_tls_error"),
    (lambda: RuntimeError("invalid_grant: Token has been expired or revoked SECRET_USER"), "token_revoked"),
    (lambda: RuntimeError("unknown provider crash SECRET_RAW"), "provider_failure"),
])
def test_load_credentials_classifies_refresh_failures_sanitized_and_preserves_vault(
    monkeypatch, exc_factory, expected_code
):
    from documenta_works import oauth

    stored = json.dumps({"scopes": [oauth.SCOPE], "token": "OLD"}).encode("utf-8")

    class FakeVault:
        def __init__(self):
            self.data = {"ref-1": stored}

        def get(self, ref):
            return self.data[ref]

        def put(self, ref, secret):
            self.data[ref] = secret

    vault = FakeVault()
    monkeypatch.setattr(oauth, "_restore_credentials", lambda info: SimpleNamespace(expired=True))
    monkeypatch.setattr(oauth, "_refresh_credentials", lambda creds: (_ for _ in ()).throw(exc_factory()))

    with pytest.raises(AuthError) as caught:
        oauth.load_credentials(vault, "ref-1")
    assert caught.value.code == expected_code
    assert caught.value.phase == OAuthPhase.CREDENTIAL_LOAD
    assert "SECRET_" not in str(caught.value)
    assert vault.data["ref-1"] == stored


def test_load_credentials_distinguishes_locked_vault_and_surfaces_in_setup_and_chat(tmp_path, monkeypatch):
    from documenta_works import oauth
    from documenta_works.chat_controller import ChatController
    from documenta_works.request_audit import valid_diagnostic

    # 1) Locked vault raises vault_locked (never falsely tells user token is invalid)
    class LockedVault:
        def get(self, ref):
            raise VaultError("secretservice locked", code="locked")

    with pytest.raises(AuthError) as caught:
        oauth.load_credentials(LockedVault(), "ref-1")
    assert caught.value.code == "vault_locked"
    assert caught.value.phase == OAuthPhase.CREDENTIAL_LOAD
    assert "preservada" in str(caught.value)

    # 2) SetupController.restore_saved_on_open surfaces clear offline refresh guidance & logs valid audit
    paths, _, _ = _write_saved_context(tmp_path / "setup")
    monkeypatch.setattr(
        "documenta_works.config.load_service",
        lambda *a: (_ for _ in ()).throw(
            AuthError("offline", "refresh_network_unavailable", phase=OAuthPhase.CREDENTIAL_LOAD)
        ),
    )
    controller = SetupController(paths, resume=True)
    controller.restore_saved_on_open()
    controller.worker.join(5)
    assert controller.error is True
    assert "Sem conexão com o Google" in controller.message
    assert "preservada" in controller.message
    record = json.loads(next((paths.logs / "requests").rglob("*.json")).read_text(encoding="utf-8"))
    assert record["diagnostic"] == {
        "action": "restore",
        "errorCode": "oauth",
        "reason": "refresh_network_unavailable",
    }
    assert valid_diagnostic(record["diagnostic"])

    # 3) ChatController surfaces specific vault/network guidance instead of blaming the AI assistant
    chat_paths, _, _ = _write_saved_context(tmp_path / "chat")
    chat = ChatController(
        paths=chat_paths,
        service_factory=lambda: (_ for _ in ()).throw(
            AuthError("locked", "vault_locked", phase=OAuthPhase.CREDENTIAL_LOAD)
        ),
        provider_factory=lambda: SimpleNamespace(readiness=lambda: {"id": "codex", "label": "Codex", "available": True}),
    )
    chat.send("Quais são os prazos?")
    chat._thread.join(5)
    ans = chat.status()["messages"][-1]
    assert ans["status"] == "error"
    assert ans["text"].startswith("O cofre seguro do sistema está bloqueado")


# ---------------------------------------------------------------------------
# 15. 0.6.58 fixes: batched semantic checkpoints & permanent skip per version
# ---------------------------------------------------------------------------

def test_semantic_prepare_batches_store_saves_instead_of_rewriting_every_doc(tmp_path):
    from test_semantic_context import Embeddings, MemoryStore
    from test_agent_sync_access import FakeDrive, context

    api = FakeDrive()
    api.items["f1"]["mimeType"] = DOC_MIME
    texts = {"f1": "Texto do documento 1."}
    for idx in range(2, 26):
        fid = f"f{idx}"
        api.items[fid] = dict(api.items["f1"], id=fid, name=f"Doc {idx}", version="1")
        texts[fid] = f"Conteúdo de teste do documento {idx}."
    api.read_document = lambda fid: {"documentId": fid, "body": {"content": [
        {"paragraph": {"elements": [{"textRun": {"content": texts[fid]}}]}}
    ]}}
    sync_inventory(api, context(), tmp_path)
    service = AuthorizedSearch(api, context(), tmp_path)
    store = MemoryStore()
    saves = []
    orig_save = store.save

    def counted_save(state):
        saves.append(len(state["documents"]))
        return orig_save(state)

    store.save = counted_save
    semantic = SemanticContext(service, store, lambda: Embeddings())
    result = semantic.prepare(100)
    assert result["status"] == "complete"
    assert result["indexedDocuments"] == 25
    assert result["pendingDocuments"] == 0
    # 25 docs -> checkpoint at 20 + final save at 25 = 2 saves (not 25!)
    assert len(saves) == 2
    assert saves == [20, 25]


def test_permanent_unreadable_doc_skipped_until_version_changes(tmp_path, monkeypatch):
    from test_semantic_context import Embeddings, MemoryStore
    from test_agent_sync_access import FakeDrive, context

    api = FakeDrive()
    api.items["f1"]["mimeType"] = DOC_MIME
    api.items["f2"] = dict(api.items["f1"], id="f2", name="Scanned.pdf", version="v1")
    texts = {"f1": "Documento legível principal."}
    api.read_document = lambda fid: {"documentId": fid, "body": {"content": [
        {"paragraph": {"elements": [{"textRun": {"content": texts[fid]}}]}}
    ]}}
    sync_inventory(api, context(), tmp_path)
    service = AuthorizedSearch(api, context(), tmp_path)
    store = MemoryStore()
    semantic = SemanticContext(service, store, lambda: Embeddings())

    from documenta_works import semantic_context as sc_mod

    orig_read = sc_mod.read_authorized
    read_calls = []

    def fake_read(svc, fid, **kw):
        read_calls.append(fid)
        if fid == "f2" and api.items["f2"]["version"] == "v1":
            return {"status": "pdf_text_unavailable", "message": "sem texto"}
        return orig_read(svc, fid, **kw)

    monkeypatch.setattr(sc_mod, "read_authorized", fake_read)

    # First prepare: f1 indexed, f2 permanently skipped for version v1 -> complete!
    res1 = semantic.prepare(100)
    assert res1["status"] == "complete"
    assert res1["pendingDocuments"] == 0
    assert res1["skippedDocuments"] == 1
    assert res1["failureReasons"] == {"pdf_text_unavailable": 1}

    st = semantic.status()
    assert st["ready"] is True
    assert st["documents"] == 1
    assert st["skippedDocuments"] == 1
    assert st["pendingDocuments"] == 0
    assert st["complete"] is True

    # Second prepare without changes: f2 is NOT retried!
    read_calls.clear()
    res2 = semantic.prepare(100)
    assert res2["status"] == "complete"
    assert res2["processed"] == 0
    assert read_calls == []

    # When f2 gets a new version v2 in Drive with readable text, it is automatically retried and indexed!
    api.items["f2"]["version"] = "v2"
    texts["f2"] = "Agora o PDF tem texto pesquisável."
    sync_inventory(api, context(), tmp_path)
    res3 = semantic.prepare(100)
    assert res3["status"] == "complete"
    assert read_calls == ["f2"]
    st3 = semantic.status()
    assert st3["documents"] == 2
    assert st3["skippedDocuments"] == 0
    assert st3["pendingDocuments"] == 0


# ---------------------------------------------------------------------------
# 16. 0.6.60 features: @ document mention autocomplete & direct chat read
# ---------------------------------------------------------------------------

def test_chat_document_mentions_autocomplete_and_direct_read_end_to_end(tmp_path):
    from documenta_works.chat_controller import ChatController

    paths, ctx, data_dir = _write_saved_context(tmp_path)
    inv_path = data_dir / "inventory_latest.json"
    inv = json.loads(inv_path.read_text(encoding="utf-8"))
    inv["files"].extend([
        {
            "id": "algum_pdf",
            "name": "algumdocumento.pdf",
            "mimeType": "application/pdf",
            "version": "v7",
            "modifiedTime": "2026-11-26T14:00:00Z",
            "path": ["Stellantis"],
        },
        {
            "id": "noise_1",
            "name": "thumbs.db",
            "mimeType": "application/octet-stream",
            "version": "v1",
            "path": ["Stellantis"],
        },
    ])
    atomic_json(inv_path, inv)

    api = FakeChangeDrive()
    api.items["d1"]["name"] = "Ata de Reunião Arquitetura"
    api.items["d1"]["parents"] = ["fA"]
    api.read_document = lambda fid: {
        "documentId": fid,
        "body": {"content": [{"paragraph": {"elements": [{"textRun": {"content": "Resumo exclusivo do documento mencionado diretamente."}}]}}]},
    }
    service = AuthorizedSearch(api, ctx, data_dir)

    prompts = []

    class FakeProvider:
        def readiness(self):
            return {"id": "codex", "label": "Codex", "available": True}

        async def reply(self, prompt, on_chunk, cancel):
            prompts.append(prompt)
            on_chunk("Resumo pronto [1].")
            return "Resumo pronto [1]."

    chat = ChatController(
        paths=paths,
        service_factory=lambda: service,
        provider_factory=lambda: FakeProvider(),
    )

    # 1) Local @ autocomplete finds documents starting with "a" (excludes noise, zero Drive calls)
    suggestions = chat.suggest_documents("a")["items"]
    names = [item["name"] for item in suggestions]
    assert "algumdocumento.pdf" in names
    assert "thumbs.db" not in names

    # 2) Direct read via AuthorizedSearch.read_documents_for_chat works WITHOUT semantic index!
    direct = service.read_documents_for_chat(["d1"])
    assert direct["status"] == "ok"
    assert direct["basis"] == "direct_mention"
    assert len(direct["results"]) == 1
    assert "Resumo exclusivo" in direct["results"][0]["text"]

    # 3) HTTP GET /chat/documents and POST /chat/send with fileIds work end-to-end
    controller = SetupController(paths, resume=True)
    http = make_server(controller, chat_controller=chat)
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{http.server_port}"
        resp = json.loads(urlopen(f"{base}/{http.session}/chat/documents?q=algum").read().decode("utf-8"))
        assert resp["items"] and resp["items"][0]["id"] == "algum_pdf"

        send_req = Request(
            f"{base}/{http.session}/chat/send",
            data=json.dumps({"message": "@Doc 1 — faça um resumo", "fileIds": ["d1"]}).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": base, "X-Documenta-Session": http.session},
        )
        assert urlopen(send_req).status == 202
        chat._thread.join(5)
        ans = chat.status()["messages"][-1]
        assert ans["status"] == "complete"
        assert "Resumo pronto" in ans["text"]
        assert ans["sources"] and ans["sources"][0]["url"] == "https://docs.google.com/document/d/d1/edit"
        assert "Resumo exclusivo do documento mencionado diretamente." in prompts[-1]

        # 4) Rejects invalid fileIds cleanly (422)
        from urllib.error import HTTPError

        bad_req = Request(
            f"{base}/{http.session}/chat/send",
            data=json.dumps({"message": "oi", "fileIds": ["bad/id"]}).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": base, "X-Documenta-Session": http.session},
        )
        with pytest.raises(HTTPError) as err:
            urlopen(bad_req)
        assert err.value.code == 422
    finally:
        http.shutdown()
        http.server_close()
        thread.join(2)


# ---------------------------------------------------------------------------
# 17. 0.6.61 fixes: plain-text filename + extension interpretation in chat & search
# ---------------------------------------------------------------------------

def test_plain_text_filename_with_extension_reads_target_even_across_clients(tmp_path):
    from documenta_works.chat_controller import ChatController

    paths, ctx, data_dir = _write_saved_context(tmp_path)
    api = FakeChangeDrive()
    api.items["d1"]["name"] = "Relatorio_Migracao_Alfa.docx"
    api.items["d2"]["name"] = "Outros_Assuntos.docx"
    api.read_document = lambda fid: {
        "documentId": fid,
        "body": {
            "content": [
                {
                    "paragraph": {
                        "elements": [
                            {
                                "textRun": {
                                    "content": (
                                        "Migração Alfa concluída em 15/11/2026 com corte zero."
                                        if fid == "d1"
                                        else "Documento totalmente não relacionado."
                                    )
                                }
                            }
                        ]
                    }
                }
            ]
        },
    }
    sync_inventory(api, ctx, data_dir)
    service = AuthorizedSearch(api, ctx, data_dir)

    # 1) Plain-text filename with extension resolves directly without needing @
    assert service.resolve_filename_mentions("Faça um resumo de Relatorio_Migracao_Alfa.docx") == ["d1"]
    # Short generic word without extension does NOT hijack normal queries
    assert service.resolve_filename_mentions("O que tem na Pasta A?") == []

    # 2) Even if previous turn locked _active_client to Pasta B, typing filename from Pasta A works!
    prompts = []

    class FakeProvider:
        def readiness(self):
            return {"id": "codex", "label": "Codex", "available": True}

        async def reply(self, prompt, on_chunk, cancel):
            prompts.append(prompt)
            on_chunk("Resumo da Migração Alfa [1].")
            return "Resumo da Migração Alfa [1]."

    chat = ChatController(
        paths=paths,
        service_factory=lambda: service,
        provider_factory=lambda: FakeProvider(),
    )
    chat._active_client = "Pasta B"
    chat.send("Me faça um resumo do arquivo Relatorio_Migracao_Alfa.docx")
    chat._thread.join(5)
    ans = chat.status()["messages"][-1]
    assert ans["status"] == "complete"
    assert ans["sources"] and ans["sources"][0]["name"] == "Relatorio_Migracao_Alfa.docx"
    assert "Migração Alfa concluída em 15/11/2026" in prompts[-1]


def test_semantic_global_search_promotes_exact_filename_even_if_unindexed_or_low_vector(tmp_path):
    from test_semantic_context import Embeddings, MemoryStore
    from test_agent_sync_access import FakeDrive, context

    api = FakeDrive()
    api.items["f1"]["mimeType"] = DOC_MIME
    api.items["f1"]["name"] = "Guia_Generico.pdf"
    api.items["target"] = dict(
        api.items["f1"],
        id="target",
        name="Arquitetura_Aurora_2026.pdf",
        webViewLink="https://docs.google.com/document/d/target/edit",
    )
    texts = {
        "f1": "Restauração de backup e guia geral.",
        "target": "Topologia privada de banco Aurora com replicação multi-AZ.",
    }
    api.read_document = lambda fid: {
        "documentId": fid,
        "body": {"content": [{"paragraph": {"elements": [{"textRun": {"content": texts[fid]}}]}}]},
    }
    sync_inventory(api, context(), tmp_path)

    # Leave "target" unindexed during prepare (only f1 is indexed)
    orig_read = api.read_document
    api.read_document = lambda fid: (_ for _ in ()).throw(RuntimeError("transient")) if fid == "target" else orig_read(fid)
    service = AuthorizedSearch(api, context(), tmp_path)
    semantic = SemanticContext(service, MemoryStore(), lambda: Embeddings())
    assert semantic.prepare(100)["status"] == "partial"
    api.read_document = orig_read

    # Global search mentioning filename+extension must put target FIRST and not get drowned by unrelated .pdf
    res = semantic.search("Faça um resumo de Arquitetura_Aurora_2026.pdf", limit=1)
    assert res["results"]
    assert res["results"][0]["source"]["fileId"] == "target"
    assert "Aurora" in res["results"][0]["text"]


def test_direct_mention_of_long_document_above_4000_chars_is_not_dropped(tmp_path):
    from documenta_works.chat_controller import ChatController

    paths, ctx, data_dir = _write_saved_context(tmp_path)
    api = FakeChangeDrive()
    api.items["d1"]["name"] = "[Grupo Saga] Estrutura de contas - Control Tower - Estimativa | Escopo-Técnico"
    long_body = ("Escopo técnico Control Tower com contas Shared Services, Log Archive e Audit. " * 140)
    assert len(long_body) > 9000
    api.read_document = lambda fid: {
        "documentId": fid,
        "body": {"content": [{"paragraph": {"elements": [{"textRun": {"content": long_body}}]}}]},
    }
    sync_inventory(api, ctx, data_dir)
    service = AuthorizedSearch(api, ctx, data_dir)

    prompts = []

    class FakeProvider:
        def readiness(self):
            return {"id": "codex", "label": "Codex", "available": True}

        async def reply(self, prompt, on_chunk, cancel):
            prompts.append(prompt)
            on_chunk("Resumo completo do Control Tower [1].")
            return "Resumo completo do Control Tower [1]."

    chat = ChatController(
        paths=paths,
        service_factory=lambda: service,
        provider_factory=lambda: FakeProvider(),
    )
    chat.send("@[Grupo Saga] Estrutura de contas - Control Tower — resuma sobre esse documento", file_ids=["d1"])
    chat._thread.join(5)
    ans = chat.status()["messages"][-1]
    assert ans["status"] == "complete"
    assert "Resumo completo do Control Tower" in ans["text"]
    assert ans["sources"] and ans["sources"][0]["name"] == api.items["d1"]["name"]
    assert "Escopo técnico Control Tower" in prompts[-1]


def test_user_mentions_structured_and_optional_saved_chats_flow(tmp_path):
    from documenta_works.chat_controller import ChatController

    paths, ctx, data_dir = _write_saved_context(tmp_path)
    api = FakeChangeDrive()
    api.items["d1"]["name"] = "Adequação e Estabilização do PRD BRC/CREMESP na AWS - DATAINFO- Julho.2026 #66717"
    sync_inventory(api, ctx, data_dir)
    service = AuthorizedSearch(api, ctx, data_dir)

    class FakeProvider:
        def readiness(self):
            return {"id": "codex", "label": "Codex", "available": True}

        async def reply(self, prompt, on_chunk, cancel):
            on_chunk("Resumo estruturado do PRD [1].")
            return "Resumo estruturado do PRD [1]."

    chat = ChatController(
        paths=paths,
        service_factory=lambda: service,
        provider_factory=lambda: FakeProvider(),
    )
    assert chat.close_check() == {"hasUnsavedChanges": False, "busy": False}
    assert not (paths.data / "saved_chats").exists()

    # Send with structured mentions (spoofed ID not in file_ids must be dropped)
    chat.send(
        "resuma sobre",
        file_ids=["d1"],
        mentions=[
            {"id": "d1", "name": api.items["d1"]["name"], "kind": "doc", "formatLabel": "Google Docs"},
            {"id": "spoofed", "name": "Outro", "kind": "pdf"},
        ],
    )
    chat._thread.join(5)
    st = chat.status()
    assert st["hasUnsavedChanges"] is True
    assert chat.close_check() == {"hasUnsavedChanges": True, "busy": False}
    # Nothing saved to disk until the user opts in
    assert not (paths.data / "saved_chats").exists()

    user_msg = st["messages"][0]
    assert user_msg["text"] == "resuma sobre"
    assert user_msg["mentions"] == [
        {"id": "d1", "name": api.items["d1"]["name"], "kind": "doc", "entryType": "file", "formatLabel": "Google Docs"}
    ]

    # Opt-in save via HTTP server endpoints (close-check -> save -> clear -> load -> delete)
    controller = SetupController(paths, resume=True)
    http = make_server(controller, chat_controller=chat)
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{http.server_port}"
        headers = {"Content-Type": "application/json", "Origin": base, "X-Documenta-Session": http.session}

        cc = json.loads(urlopen(f"{base}/{http.session}/chat/close-check").read().decode("utf-8"))
        assert cc == {"hasUnsavedChanges": True, "busy": False}

        save_resp = json.loads(
            urlopen(Request(f"{base}/{http.session}/chat/save", data=b"{}", headers=headers)).read().decode("utf-8")
        )
        assert save_resp["saved"] is True
        saved_id = save_resp["chat"]["id"]
        assert "Adequação e Estabilização" in save_resp["chat"]["title"]

        cc_after = json.loads(urlopen(f"{base}/{http.session}/chat/close-check").read().decode("utf-8"))
        assert cc_after == {"hasUnsavedChanges": False, "busy": False}

        # Clear conversation and reload saved chat
        urlopen(Request(f"{base}/{http.session}/chat/clear", data=b"{}", headers=headers))
        assert chat.status()["messages"] == []
        assert len(chat.status()["savedChats"]) == 1

        urlopen(
            Request(
                f"{base}/{http.session}/chat/load",
                data=json.dumps({"chatId": saved_id}).encode("utf-8"),
                headers=headers,
            )
        )
        reloaded = chat.status()
        assert len(reloaded["messages"]) == 2
        assert reloaded["messages"][0]["mentions"][0]["id"] == "d1"
        assert reloaded["activeSavedId"] == saved_id
        assert reloaded["hasUnsavedChanges"] is False

        # Delete saved chat
        urlopen(
            Request(
                f"{base}/{http.session}/chat/delete",
                data=json.dumps({"chatId": saved_id}).encode("utf-8"),
                headers=headers,
            )
        )
        assert chat.status()["savedChats"] == []
    finally:
        http.shutdown()
        http.server_close()
        thread.join(2)


def test_folder_mention_autocomplete_and_scoped_search(tmp_path):
    from documenta_works.chat_controller import ChatController
    from documenta_works.semantic_context import SemanticContext
    from test_semantic_context import Embeddings, MemoryStore

    paths, ctx, data_dir = _write_saved_context(tmp_path)
    api = FakeChangeDrive()
    # Two distinct client folders with distinct documents
    api.items["folder_b"] = {
        "id": "folder_b",
        "name": "Projeto Control Tower",
        "mimeType": "application/vnd.google-apps.folder",
        "parents": ["root"],
    }
    api.items["d2"] = {
        "id": "d2",
        "name": "Estimativa Control Tower",
        "mimeType": "application/vnd.google-apps.document",
        "parents": ["folder_b"],
        "version": "1",
        "modifiedTime": "2026-11-27T10:00:00Z",
        "webViewLink": "https://docs.google.com/document/d/d2/edit",
    }
    doc_bodies = {
        "d1": "Conteúdo exclusivo do cliente A sobre arquitetura antiga.",
        "d2": "Conteúdo exclusivo da pasta Projeto Control Tower sobre contas AWS e guardrails.",
    }
    api.read_document = lambda fid: {
        "documentId": fid,
        "body": {"content": [{"paragraph": {"elements": [{"textRun": {"content": doc_bodies[fid]}}]}}]},
    }
    sync_inventory(api, ctx, data_dir)

    service = AuthorizedSearch(api, ctx, data_dir)
    service.semantic = SemanticContext(service, MemoryStore(), lambda: Embeddings())
    assert service.semantic.prepare(100)["status"] == "complete"

    prompts = []

    class FakeProvider:
        def readiness(self):
            return {"id": "codex", "label": "Codex", "available": True}

        async def reply(self, prompt, on_chunk, cancel):
            prompts.append(prompt)
            on_chunk("Resumo da pasta Projeto Control Tower [1].")
            return "Resumo da pasta Projeto Control Tower [1]."

    chat = ChatController(
        paths=paths,
        service_factory=lambda: service,
        provider_factory=lambda: FakeProvider(),
    )

    # Autocomplete returns the folder with entryType='folder' and kind='folder'
    sug = chat.suggest_documents("Control Tower")
    folder_hits = [item for item in sug["items"] if item.get("entryType") == "folder"]
    assert any(item["id"] == "folder_b" and item["kind"] == "folder" and item["formatLabel"] == "Pasta" for item in folder_hits)

    # Querying with '@pasta' prioritizes folders
    pasta_sug = chat.suggest_documents("pasta")
    assert pasta_sug["items"] and pasta_sug["items"][0]["entryType"] == "folder"

    # Mentioning folder_b restricts search STRICTLY to documents inside folder_b (never leaks d1)
    chat.send(
        "Resuma os documentos relacionados nesta pasta.",
        folder_ids=["folder_b"],
        mentions=[{"id": "folder_b", "name": "Projeto Control Tower", "kind": "folder", "entryType": "folder", "formatLabel": "Pasta"}],
    )
    chat._thread.join(5)
    st = chat.status()
    assert st["messages"][0]["mentions"] == [
        {"id": "folder_b", "name": "Projeto Control Tower", "kind": "folder", "entryType": "folder", "formatLabel": "Pasta"}
    ]
    ans = st["messages"][-1]
    assert ans["status"] == "complete"
    assert [s["name"] for s in ans["sources"]] == ["Estimativa Control Tower"]
    assert "guardrails" in prompts[-1]
    assert "arquitetura antiga" not in prompts[-1]


def test_subfolder_mention_without_drive_changes_nodes_like_grupo_saga(tmp_path):
    from documenta_works.chat_controller import ChatController
    from documenta_works.semantic_context import SemanticContext
    from test_agent_sync_access import FakeDrive, context
    from test_semantic_context import Embeddings, MemoryStore

    paths = resolve_paths(tmp_path, "linux")
    ctx = context()
    paths.config.mkdir(parents=True, exist_ok=True)
    atomic_json(paths.config / "config.json", dict(schemaVersion=1, assistant="codex", **ctx))
    data_dir = paths.data / "contexts" / context_key(ctx["account_id"], ctx["root_id"])

    # FakeDrive uses full sync (NO driveChanges.nodes!), matching virtual roots / multi-folder sync.
    api = FakeDrive()
    api.items = {
        "root": {"id": "root", "name": "Raiz", "mimeType": FOLDER, "parents": []},
        "clientes_doc": {"id": "clientes_doc", "name": "Clientes - Documentação Técnica", "mimeType": FOLDER, "parents": ["root"]},
        "grupo_saga": {"id": "grupo_saga", "name": "Grupo Saga", "mimeType": FOLDER, "parents": ["clientes_doc"]},
        "outro_cli": {"id": "outro_cli", "name": "Outro Cliente", "mimeType": FOLDER, "parents": ["clientes_doc"]},
        "saga_doc": {
            "id": "saga_doc",
            "name": "Escopo Control Tower Saga",
            "mimeType": DOC_MIME,
            "parents": ["grupo_saga"],
            "version": "1",
            "modifiedTime": "2026-11-27T11:00:00Z",
            "webViewLink": "https://docs.google.com/document/d/saga_doc/edit",
        },
        "outro_doc": {
            "id": "outro_doc",
            "name": "Documento Outro Cliente",
            "mimeType": DOC_MIME,
            "parents": ["outro_cli"],
            "version": "1",
            "modifiedTime": "2026-11-27T11:00:00Z",
            "webViewLink": "https://docs.google.com/document/d/outro_doc/edit",
        },
    }
    bodies = {
        "saga_doc": "Arquitetura multi-conta AWS do Grupo Saga com Control Tower.",
        "outro_doc": "Conteúdo sigiloso exclusivo do Outro Cliente.",
    }
    api.read_document = lambda fid: {
        "documentId": fid,
        "body": {"content": [{"paragraph": {"elements": [{"textRun": {"content": bodies[fid]}}]}}]},
    }
    sync_inventory(api, ctx, data_dir)

    inv = json.loads((data_dir / "inventory_latest.json").read_text(encoding="utf-8"))
    assert "driveChanges" not in inv  # confirms full-sync inventory without nodes

    service = AuthorizedSearch(api, ctx, data_dir)
    service.semantic = SemanticContext(service, MemoryStore(), lambda: Embeddings())
    assert service.semantic.prepare(100)["status"] == "complete"

    prompts = []

    class FakeProvider:
        def readiness(self):
            return {"id": "codex", "label": "Codex", "available": True}

        async def reply(self, prompt, on_chunk, cancel):
            prompts.append(prompt)
            on_chunk("Resumo da subpasta Grupo Saga [1].")
            return "Resumo da subpasta Grupo Saga [1]."

    chat = ChatController(
        paths=paths,
        service_factory=lambda: service,
        provider_factory=lambda: FakeProvider(),
    )

    # Multi-word query with space ("grupo saga") finds the subfolder under "Clientes - Documentação Técnica"
    sug = chat.suggest_documents("grupo saga")
    saga_folders = [
        item for item in sug["items"]
        if item.get("entryType") == "folder" and item.get("name") == "Grupo Saga"
    ]
    assert len(saga_folders) == 1
    saga_folder = saga_folders[0]
    assert "Clientes - Documentação Técnica" in saga_folder["folder"]
    assert saga_folder["kind"] == "folder"

    # Mentioning the subfolder searches ONLY inside Grupo Saga (and live-verifies path prefix)
    chat.send(
        "Resuma os documentos relacionados nesta pasta.",
        folder_ids=[saga_folder["id"]],
        mentions=[{
            "id": saga_folder["id"],
            "name": "Grupo Saga",
            "kind": "folder",
            "entryType": "folder",
            "formatLabel": "Pasta",
        }],
    )
    chat._thread.join(5)
    ans = chat.status()["messages"][-1]
    assert ans["status"] == "complete"
    assert [s["name"] for s in ans["sources"]] == ["Escopo Control Tower Saga"]
    assert "Grupo Saga com Control Tower" in prompts[-1]
    assert "Outro Cliente" not in prompts[-1]


def test_switch_assistant_without_email_or_google_reauth(tmp_path):
    from urllib.error import HTTPError
    from documenta_works.setup_page import PAGE as SETUP_PAGE

    paths, ctx, _ = _write_saved_context(tmp_path)
    controller = SetupController(paths, resume=True)
    assert controller.status()["savedAssistant"] == "codex"

    http = make_server(controller)
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{http.server_port}"
        headers = {"Content-Type": "application/json", "Origin": base, "X-Documenta-Session": http.session}

        # Switch from codex to claude-code via HTTP without providing email or running OAuth
        resp = json.loads(
            urlopen(
                Request(
                    f"{base}/{http.session}/assistant",
                    data=json.dumps({"assistant": "claude-code"}).encode("utf-8"),
                    headers=headers,
                )
            ).read().decode("utf-8")
        )
        assert resp["saved"] is True
        assert resp["assistant"] == "claude-code"
        assert controller.status()["savedAssistant"] == "claude-code"

        saved_cfg = json.loads((paths.config / "config.json").read_text(encoding="utf-8"))
        assert saved_cfg["assistant"] == "claude-code"
        assert saved_cfg["account_id"] == ctx["account_id"]
        assert saved_cfg["root_id"] == ctx["root_id"]
        assert saved_cfg["credential_ref"] == ctx["credential_ref"]

        # Reject invalid assistant ID
        with pytest.raises(HTTPError) as err:
            urlopen(
                Request(
                    f"{base}/{http.session}/assistant",
                    data=json.dumps({"assistant": "invalid-ai"}).encode("utf-8"),
                    headers=headers,
                )
            )
        assert err.value.code == 409
    finally:
        http.shutdown()
        http.server_close()
        thread.join(2)

    # Static UI checks for the redesigned Overview, Settings, AI switch, and Drive folders
    for marker in (
        'id="overview-cards"',
        'id="overview-ai-pills"',
        'id="overview-change-folders"',
        'id="save-assistant"',
        'id="connected-account-box"',
        "Recarregar lista",
        "Aplicar e atualizar busca",
        "crumb-sep",
    ):
        assert marker in SETUP_PAGE













"""Local monolith for read-only customer registry integration."""
from __future__ import annotations
from .analytics_panel import build_analytics

import argparse
import copy
import json
import mimetypes
import os
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from .document_search import DocumentIndex

from .client_registry import reconcile_clients
from .client_sources import SourceError, load_source
from .drive_organizer import DriveClient, build_plan, execute_plan
from .link_decisions import DecisionStore, apply_decisions

STATIC = Path(__file__).with_name("dashboard_static")
SOURCES = ("triskelion", "gdrive", "tiflux")


def now():
    return datetime.now(UTC).isoformat()


class DashboardState:
    def __init__(self, loader=load_source, cooldown=60, decision_store=None, drive_factory=DriveClient):
        self.loader = loader
        self.cooldown = cooldown
        self.lock = threading.RLock()
        self.document_index = DocumentIndex()
        self.running = False
        self.last_start = None
        self.worker = None
        self.decisions = decision_store or DecisionStore()
        self.drive_factory = drive_factory
        self.plans = {}
        self.organizing = False
        self.drive_worker = None
        self.sources = {s: {"records": [], "status": "idle", "updatedAt": None,
                            "attemptedAt": None, "error": None} for s in SOURCES}

    def snapshot(self):
        with self.lock:
            sources = copy.deepcopy(self.sources)
            remaining = max(0, self.cooldown - (time.monotonic() - self.last_start)) \
                if self.last_start is not None else 0
            base = reconcile_clients(triskelion=sources["triskelion"]["records"],
                                     tiflux=sources["tiflux"]["records"],
                                     gdrive=sources["gdrive"]["records"])
            decision_error = None
            try:
                rows, links = apply_decisions(base, self.decisions.read())
            except ValueError as exc:
                rows, links = base, []
                decision_error = str(exc)
            history, history_error = self.drive_history()
            return {"sources": sources, "running": self.running,
                    "retryAfter": int(remaining) + (1 if remaining % 1 else 0),
                    "rows": rows, "links": links, "decisionError": decision_error,
                    "plans": copy.deepcopy(list(self.plans.values())), "organizing": self.organizing,
                    "analytics": build_analytics(sources), "driveHistory": history, "driveHistoryError": history_error,
                    "complete": all(sources[s]["status"] == "ok" for s in SOURCES)}

    def drive_history(self):
        """Read-only audit of persisted Drive runs; never exposes raw API errors."""
        entries, versions, unreadable = {}, {}, 0
        sources = (("drive-runs", "Dashboard de clientes"),
                   ("organizer-runs", "Organizador independente"))
        for name, origin in sources:
            directory = self.decisions.path.parent / name
            try:
                files = sorted(directory.glob("*.json"))
            except OSError:
                unreadable += 1
                continue
            for file in files:
                try:
                    modified = file.stat().st_mtime_ns
                    plan = json.loads(file.read_text())
                    if not isinstance(plan, dict) or not isinstance(plan.get("id"), str):
                        raise ValueError("Histórico inválido")  # noqa: TRY004
                    result = plan.get("result") or {}
                    if not isinstance(result, dict) or any(
                        not isinstance(result.get(key) or [], list)
                        for key in ("moved", "created", "renamed")
                    ) or not isinstance(plan.get("moves") or [], list):
                        raise ValueError("Resultado de histórico inválido")
                    identity = plan["id"]
                    if identity in versions and versions[identity] > modified:
                        continue
                    versions[identity] = modified
                    entries[identity] = {
                        "id": identity, "createdAt": plan.get("createdAt"),
                        "clientName": plan.get("clientName"), "folderName": plan.get("folderName"),
                        "folderId": plan.get("folderId"), "status": plan.get("status"),
                        "moved": len(result.get("moved") or []),
                        "created": len(result.get("created") or []),
                        "renamed": len(result.get("renamed") or []),
                        "plannedMoves": len(plan.get("moves") or []),
                        "error": result.get("error"), "auditError": plan.get("auditError"),
                        "origin": origin,
                    }
                except (OSError, ValueError):
                    unreadable += 1
        history = sorted(entries.values(), key=lambda item: item.get("createdAt") or "", reverse=True)
        error = (f"{unreadable} registro(s) de execução não puderam ser lidos; "
                 "confira o Drive manualmente.") if unreadable else None
        return history, error

    def decide(self, identity, status):
        with self.lock:
            view = self.snapshot()
            if self.running or self.organizing:
                raise ValueError("Aguarde a atualização ou execução em andamento.")
            link = next((link for link in view["links"] if link["id"] == identity), None)
            if not link or not link["available"]:
                raise ValueError("Vínculo indisponível. Atualize as APIs antes de decidir.")
            if status not in {"accepted", "review", "rejected"}:
                raise ValueError("Decisão inválida.")
            if status == "accepted":
                if not view["complete"]:
                    raise ValueError("Atualize todas as fontes antes de aceitar um vínculo.")
                decisions = [d for d in self.decisions.read() if d["id"] != identity]
                decisions.append({"id": identity, "leftRef": link["leftRef"],
                                  "rightRef": link["rightRef"], "status": "accepted"})
                base = reconcile_clients(self.sources["triskelion"]["records"],
                                         self.sources["tiflux"]["records"],
                                         self.sources["gdrive"]["records"])
                _, proposed = apply_decisions(base, decisions)
                if next(item for item in proposed if item["id"] == identity)["blocked"]:
                    raise ValueError("Cadastro ausente ou vínculo recusado em conflito. Revise as decisões anteriores.")
            self.decisions.save(link["leftRef"], link["rightRef"], status)

    def accepted_folder(self, row_id, folder_id):
        view = self.snapshot()
        if not view["complete"] or self.running or view["decisionError"]:
            raise ValueError("Atualize as três APIs e resolva as pendências antes de organizar.")
        row = next((r for r in view["rows"] if r["id"] == row_id), None)
        if not row or not row.get("manualAccepted") or not any(g["id"] == folder_id for g in row["gdrive"]):
            raise ValueError("A pasta precisa ter vínculo aceito com o cliente no consolidado.")
        return row

    def preview_drive(self, row_id, folder_id):
        with self.lock:
            if self.organizing:
                raise ValueError("Há uma organização em andamento.")
            row = self.accepted_folder(row_id, folder_id)
            # Serialize previews/decisions with the lock; mutations run in a background worker.
            plan = build_plan(self.drive_factory(), folder_id, row["name"])
            plan.update(id=uuid.uuid4().hex, createdAt=now(), rowId=row_id, status="review", result=None)
            self.plans = {key: value for key, value in self.plans.items() if value["status"] != "review"}
            self.plans[plan["id"]] = plan
            return copy.deepcopy(plan)

    def execute_drive(self, plan_id, confirmed):
        with self.lock:
            plan = self.plans.get(plan_id)
            if confirmed is not True or not plan or plan["status"] != "review":
                raise ValueError("Revise o plano e confirme explicitamente a execução.")
            if self.organizing:
                raise ValueError("Há uma organização em andamento.")
            if (datetime.now(UTC) - datetime.fromisoformat(plan["createdAt"])).total_seconds() > 900:
                raise ValueError("Plano expirado. Gere um novo plano.")
            self.accepted_folder(plan["rowId"], plan["folderId"])
            self.organizing = True
            plan["status"] = "executing"
            self.drive_worker = threading.Thread(target=self._execute_drive, args=(plan,), daemon=True)
            self.drive_worker.start()

    def _execute_drive(self, plan):
        try:
            self._write_run(plan)

            def progress(result):
                with self.lock:
                    plan["result"] = copy.deepcopy(result)
                    self._write_run(plan)

            result = execute_plan(self.drive_factory(), plan, on_progress=progress)
            with self.lock:
                plan.update(status=result["status"], result=result)
                # The file ID is stable; keep the folder label consistent without another API crawl.
                if result["renamed"]:
                    for folder in self.sources["gdrive"]["records"]:
                        if folder["id"] == plan["folderId"]:
                            folder["name"] = plan["clientName"]
        except (SourceError, ValueError) as exc:
            with self.lock:
                plan.update(status="error", result={"error": str(exc)})
        except Exception:  # noqa: BLE001 - never expose raw API errors
            with self.lock:
                plan.update(status="error", result={"error": "Falha na organização. Confira o Drive antes de gerar outro plano."})
        finally:
            with self.lock:
                self.organizing = False
                try:
                    self._write_run(plan)
                except OSError:
                    plan["auditError"] = "Não foi possível gravar o histórico final. Confira o Drive e preserve os resultados desta tela."

    def _write_run(self, plan):
        directory = self.decisions.path.parent / "drive-runs"
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".run-", dir=directory)
        try:
            with os.fdopen(fd, "w") as output:
                json.dump(plan, output, ensure_ascii=False)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, directory / (plan["id"] + ".json"))
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def start_refresh(self):
        with self.lock:
            if self.running or self.organizing:
                return {"error": "Uma atualização já está em andamento."}, 409
            if self.last_start is not None and time.monotonic() - self.last_start < self.cooldown:
                return {"error": "Aguarde o intervalo de 60 segundos entre consultas."}, 429
            self.running = True
            self.last_start = time.monotonic()
            self.worker = threading.Thread(target=self._collect, daemon=True)
            self.worker.start()
        return {"message": "Atualização iniciada."}, 202

    def refresh(self):
        """Synchronous entry for diagnostics/tests; UI uses start_refresh."""
        with self.lock:
            self.running = True
            self.last_start = time.monotonic()
        self._collect()

    def _collect(self):
        attempted = now()
        try:
            with ThreadPoolExecutor(max_workers=3) as pool:
                futures = {pool.submit(self.loader, s): s for s in SOURCES}
                for future in as_completed(futures):
                    source = futures[future]
                    try:
                        records = future.result()
                        with self.lock:
                            self.sources[source] = {"records": records, "status": "ok",
                                                    "updatedAt": now(), "attemptedAt": attempted,
                                                    "error": None}
                    except Exception as exc:  # noqa: BLE001 - isolate API failures; never expose raw data
                        message = str(exc) if isinstance(exc, SourceError) else (
                            "Não foi possível concluir esta coleta. Confira a configuração e tente novamente.")
                        with self.lock:
                            item = self.sources[source]
                            item.update(status="stale" if item["updatedAt"] else "error",
                                        attemptedAt=attempted, error=message)
        finally:
            with self.lock:
                self.running = False


def make_handler(state):
    class Handler(BaseHTTPRequestHandler):
        server_version = "DocumentaWorks/1.0"

        def log_message(self, *args):
            pass

        def send_headers(self, status, content_type, length):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(length))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; "
                             "style-src 'self'; connect-src 'self'; img-src 'self' data:; "
                             "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
            self.end_headers()

        def send_json(self, data, status=200):
            body = json.dumps(data, ensure_ascii=False).encode()
            self.send_headers(status, "application/json; charset=utf-8", len(body))
            self.wfile.write(body)

        def valid_host(self):
            # Local browsers only; reject cross-site requests and forwarded traffic.
            if self.client_address[0] != "127.0.0.1":
                return False
            if self.headers.get("Sec-Fetch-Site") == "cross-site":
                return False
            if any(self.headers.get(h) for h in ("Forwarded", "X-Forwarded-For", "X-Forwarded-Host")):
                return False
            port = self.server.server_port
            return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

        def do_GET(self):
            if not self.valid_host():
                return self.send_json({"error": "Host não permitido."}, 403)
            path = self.path.split("?", 1)[0]
            if path == "/api/state":
                return self.send_json(state.snapshot())
            if path in {"/api/presentation", "/api/documents/search"}:
                try:
                    with state.lock:
                        index = state.document_index
                        if path == "/api/presentation":
                            inventory = index.status()
                            files = index.inventory.get("files", [])
                            example = index.search("Softplan", "kickoff", limit=1).get("results", [])
                            data = {"inventory": inventory, "metadataCoverage": {
                                "created": sum(bool(f.get("createdTime")) for f in files),
                                "modified": sum(bool(f.get("modifiedTime")) for f in files),
                                "urls": sum(bool(f.get("webViewLink")) for f in files)},
                                "example": example[0] if example else None}
                        else:
                            params = parse_qs(urlsplit(self.path).query)
                            client, topic = params.get("client", [""])[0], params.get("topic", [""])[0]
                            if not client.strip() or len(client) > 300 or len(topic) > 300:
                                return self.send_json({"error": "Informe cliente e tema de até 300 caracteres."}, 400)
                            data = index.search(client, topic, limit=5)
                    return self.send_json(data)
                except (OSError, ValueError, KeyError, TypeError):
                    return self.send_json({"error": "Inventário local indisponível. Confira a última coleta."}, 503)
            if path == "/api/drive/history":
                with state.lock:
                    runs, error = state.drive_history()
                return self.send_json({"runs": runs, "error": error})
            allowed = {"/": "index.html", "/app.js": "app.js", "/styles.css": "styles.css",
                       "/presentation.js": "presentation.js", "/presentation.css": "presentation.css"}
            if path not in allowed:
                return self.send_json({"error": "Página não encontrada."}, 404)
            file = STATIC / allowed[path]
            body = file.read_bytes()
            mime = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
            self.send_headers(200, mime + "; charset=utf-8", len(body))
            self.wfile.write(body)

        def do_POST(self):
            port = self.server.server_port
            origins = {f"http://localhost:{port}", f"http://127.0.0.1:{port}"}
            if not self.valid_host() or self.headers.get("Origin") not in origins:
                return self.send_json({"error": "Origem não permitida."}, 403)
            if self.path not in {"/api/refresh", "/api/decision", "/api/drive/preview",
                                 "/api/drive/execute", "/api/drive/cancel"}:
                return self.send_json({"error": "Endpoint não encontrado."}, 404)
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return self.send_json({"error": "Requisição inválida."}, 400)
            if not 0 <= length <= 4096:
                return self.send_json({"error": "Requisição muito grande."}, 413)
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(data, dict):
                    raise ValueError("Requisição inválida.")  # noqa: TRY004 - user-facing HTTP validation
                if self.path == "/api/decision":
                    state.decide(data.get("id"), data.get("status"))
                    return self.send_json({"message": "Decisão salva."})
                if self.path == "/api/drive/preview":
                    return self.send_json(state.preview_drive(data.get("rowId"), data.get("folderId")))
                if self.path == "/api/drive/execute":
                    state.execute_drive(data.get("planId"), data.get("confirmed"))
                    return self.send_json({"message": "Execução iniciada."}, 202)
                if self.path == "/api/drive/cancel":
                    with state.lock:
                        plan = state.plans.get(data.get("planId"))
                        if not plan or plan["status"] != "review":
                            raise ValueError("O plano não está disponível para cancelamento.")
                        plan["status"] = "cancelled"
                    return self.send_json({"message": "Plano cancelado, sem alterações no Drive."})
            except (ValueError, SourceError) as exc:
                return self.send_json({"error": str(exc)}, 409)
            except OSError:
                return self.send_json({"error": "Não foi possível salvar a decisão local."}, 500)
            result, status = state.start_refresh()
            return self.send_json(result, status)

    return Handler


def main():
    parser = argparse.ArgumentParser(description="Documenta Works — dashboard local de clientes")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(DashboardState()))
    print(f"Documenta Works: http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

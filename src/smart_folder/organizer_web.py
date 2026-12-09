"""Standalone Drive organizer: select, preview, approve. No client registry required."""
from __future__ import annotations

import argparse
import copy
import json
import mimetypes
import os
import re
import tempfile
import threading
import uuid
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .client_sources import SourceError
from .drive_discovery import execute_discovery, scan_loose_files
from .drive_organizer import FOLDER, DriveClient, build_plan, execute_plan

STATIC = Path(__file__).with_name("organizer_static")


def now():
    return datetime.now(UTC).isoformat()


class OrganizerState:
    def __init__(self, drive_factory=DriveClient, runs_dir=None):
        self.drive_factory = drive_factory
        self.runs_dir = Path(runs_dir or Path.home() / ".local/share/smart-folder/organizer-runs")
        self.lock = threading.RLock()
        self.folders = []
        self.loaded_at = None
        self.plan = None
        self.running = False
        self.worker = None
        self.scanning = False
        self.scan_progress = {}
        self.scan_error = None
        self.scan_cancel = threading.Event()

    def start_scan(self):
        with self.lock:
            if self.running or self.scanning:
                raise ValueError("Aguarde a varredura ou execução em andamento.")
            self.plan = None
            self.scanning = True
            self.scan_progress = {}
            self.scan_error = None
            self.scan_cancel.clear()
            self.worker = threading.Thread(target=self._scan, daemon=True)
            self.worker.start()

    def _scan(self):
        try:
            def progress(stats):
                with self.lock:
                    self.scan_progress = stats

            plan = scan_loose_files(self.drive_factory(), progress, self.scan_cancel.is_set)
            plan.update(id=uuid.uuid4().hex, createdAt=now(), status="review", result=None)
            with self.lock:
                self.plan = plan
                self.loaded_at = now()
                self.scan_progress = plan["stats"]
        except Exception as exc:  # noqa: BLE001 - never leak OAuth or remote response contents
            with self.lock:
                self.scan_error = str(exc) if isinstance(exc, (ValueError, SourceError)) else (
                    "Não foi possível concluir a varredura. Confira o acesso ao Drive e tente novamente.")
        finally:
            with self.lock:
                self.scanning = False

    def list_folders(self):
        with self.lock:
            if self.running or self.scanning:
                raise ValueError("Aguarde a execução em andamento.")
            api = self.drive_factory()
            self.folders = sorted([
                {"id": item["id"], "name": item["name"]}
                for item in api.children(api.root) if item["mimeType"] == FOLDER
            ], key=lambda item: (item["name"].casefold(), item["id"]))
            self.loaded_at = now()
            return copy.deepcopy(self.folders)

    def analyze(self, folder_id, name):
        with self.lock:
            if self.running or self.scanning:
                raise ValueError("Aguarde a execução em andamento.")
            if not isinstance(folder_id, str) or not re.fullmatch(r"[\w-]{1,200}", folder_id):
                raise ValueError("Escolha uma pasta válida.")
            if not isinstance(name, str) or len(name) > 200 or any(ord(c) < 32 for c in name):
                raise ValueError("O novo nome deve ter até 200 caracteres, sem caracteres de controle.")
            api = self.drive_factory()
            if folder_id not in {item["id"] for item in api.children(api.root) if item["mimeType"] == FOLDER}:
                raise ValueError("A pasta não pertence à raiz configurada.")
            folder = api.get(folder_id)
            plan = build_plan(api, folder_id, name.strip() or folder["name"])
            plan.update(id=uuid.uuid4().hex, createdAt=now(), status="review", result=None)
            self.plan = plan
            return copy.deepcopy(plan)

    def reject(self, plan_id):
        with self.lock:
            self._review_plan(plan_id)
            self.plan["status"] = "rejected"

    def continue_review(self, plan_id):
        with self.lock:
            if self.running or self.scanning or not self.plan or self.plan["id"] != plan_id \
                    or self.plan.get("kind") != "discovery" \
                    or self.plan["status"] not in {"completed", "partial", "error"}:
                raise ValueError("Aguarde o resultado antes de revisar as sugestões restantes.")
            moved = {m["id"] for m in (self.plan.get("result") or {}).get("moved", [])}
            remaining = [m for m in self.plan["moves"] if m["id"] not in moved]
            if not remaining:
                raise ValueError("Não há sugestões restantes neste plano.")
            next_plan = copy.deepcopy(self.plan)
            next_plan.update(id=uuid.uuid4().hex, createdAt=now(), status="review", result=None,
                             moves=remaining, previousPlanId=plan_id)
            next_plan.pop("selectedIds", None)
            next_plan.pop("auditError", None)
            next_plan["stats"]["suggestions"] = len(remaining)
            self.plan = next_plan

    def _review_plan(self, plan_id):
        if self.running or self.scanning or not self.plan or self.plan["id"] != plan_id or self.plan["status"] != "review":
            raise ValueError("O plano não está disponível. Faça uma nova análise.")

    def execute(self, plan_id, confirmed, selected_ids=None):
        with self.lock:
            self._review_plan(plan_id)
            if confirmed is not True:
                raise ValueError("É necessário confirmar a aprovação do plano.")
            if self.plan.get("kind") != "discovery" and \
                    (datetime.now(UTC) - datetime.fromisoformat(self.plan["createdAt"])).total_seconds() > 900:
                raise ValueError("O plano expirou. Analise a pasta novamente.")
            if self.plan.get("kind") == "discovery":
                known = {m["id"] for m in self.plan["moves"] if not m["blocked"]}
                if not isinstance(selected_ids, list) or not selected_ids \
                        or not all(isinstance(i, str) for i in selected_ids) \
                        or len(set(selected_ids)) != len(selected_ids) or not set(selected_ids).issubset(known):
                    raise ValueError("Selecione sugestões válidas para revalidar e aprovar.")
                self.plan["selectedIds"] = selected_ids
            self.plan["status"] = "executing"
            self.running = True
            self.worker = threading.Thread(target=self._execute, daemon=True)
            self.worker.start()

    def _save(self):
        self.runs_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, temporary = tempfile.mkstemp(prefix=".run-", dir=self.runs_dir)
        try:
            with os.fdopen(fd, "w") as output:
                json.dump(self.plan, output, ensure_ascii=False)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, self.runs_dir / (self.plan["id"] + ".json"))
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def _execute(self):
        try:
            with self.lock:
                self._save()  # Must succeed before any remote writes.

            def progress(result):
                with self.lock:
                    self.plan["result"] = copy.deepcopy(result)
                    self._save()

            if self.plan.get("kind") == "discovery":
                result = execute_discovery(self.drive_factory(), self.plan,
                                           self.plan["selectedIds"], on_progress=progress)
            else:
                result = execute_plan(self.drive_factory(), self.plan, on_progress=progress)
            with self.lock:
                self.plan.update(status=result["status"], result=result)
                if result["renamed"]:
                    for folder in self.folders:
                        if folder["id"] == self.plan["folderId"]:
                            folder["name"] = self.plan["clientName"]
        except Exception as exc:  # noqa: BLE001 - isolate and sanitize remote failures
            with self.lock:
                message = str(exc) if isinstance(exc, (ValueError, SourceError)) else (
                    "Execução interrompida. Confira o Drive e o histórico antes de tentar novamente.")
                previous = self.plan.get("result") or {}
                self.plan.update(status="error", result={**previous, "error": message})
        finally:
            with self.lock:
                self.running = False
                try:
                    self._save()
                except OSError:
                    self.plan["auditError"] = "Não foi possível salvar o histórico. Baixe o resultado desta tela."

    def snapshot(self):
        with self.lock:
            history, warnings = [], []
            for file in self.runs_dir.glob("*.json"):
                try:
                    item = json.loads(file.read_text())
                    if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                        raise ValueError("Histórico inválido")  # noqa: TRY004 - invalid persisted record
                    if item.get("status") == "executing" and not (
                        self.running and self.plan and self.plan["id"] == item["id"]
                    ):
                        item["status"] = "interrupted"
                    history.append(item)
                except (OSError, ValueError):
                    warnings.append("Um registro de execução não pôde ser lido; confira os arquivos locais.")
            history.sort(key=lambda item: item.get("createdAt", ""), reverse=True)
            return {"folders": copy.deepcopy(self.folders), "loadedAt": self.loaded_at,
                    "plan": copy.deepcopy(self.plan), "running": self.running,
                    "scanning": self.scanning, "scanProgress": copy.deepcopy(self.scan_progress),
                    "scanError": self.scan_error,
                    "history": history[:50], "warnings": warnings[:1]}


def make_handler(state):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, value, status=200, mime="application/json; charset=utf-8"):
            payload = value if isinstance(value, bytes) else json.dumps(value, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; "
                             "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
            self.end_headers()
            self.wfile.write(payload)

        def valid_host(self):
            # Local browsers only; reject cross-site requests and forwarded traffic.
            if self.client_address[0] != "127.0.0.1":
                return False
            if self.headers.get("Sec-Fetch-Site") == "cross-site":
                return False
            if any(self.headers.get(h) for h in ("Forwarded", "X-Forwarded-For", "X-Forwarded-Host")):
                return False
            return self.headers.get("Host") in {
                f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}

        def do_GET(self):
            if not self.valid_host():
                return self.send({"error": "Host não permitido."}, 403)
            if self.path == "/api/state":
                return self.send(state.snapshot())
            assets = {"/": "index.html", "/styles.css": "styles.css", "/app.js": "app.js"}
            if self.path not in assets:
                return self.send({"error": "Página não encontrada."}, 404)
            path = STATIC / assets[self.path]
            return self.send(path.read_bytes(), mime=(mimetypes.guess_type(path.name)[0] or "text/plain") + "; charset=utf-8")

        def do_POST(self):
            origins = {f"http://127.0.0.1:{self.server.server_port}", f"http://localhost:{self.server.server_port}"}
            if not self.valid_host() or self.headers.get("Origin") not in origins:
                return self.send({"error": "Origem não permitida."}, 403)
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 <= length <= 4096:
                    raise ValueError("Requisição muito grande.")
                data = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(data, dict):
                    return self.send({"error": "Requisição inválida."}, 400)
                if self.path == "/api/scan":
                    state.start_scan()
                elif self.path == "/api/scan/cancel":
                    state.scan_cancel.set()
                elif self.path == "/api/folders":
                    state.list_folders()
                elif self.path == "/api/analyze":
                    state.analyze(data.get("folderId"), data.get("name", ""))
                elif self.path == "/api/reject":
                    state.reject(data.get("planId"))
                elif self.path == "/api/continue":
                    state.continue_review(data.get("planId"))
                elif self.path == "/api/execute":
                    state.execute(data.get("planId"), data.get("confirmed"), data.get("selectedIds"))
                else:
                    return self.send({"error": "Operação não encontrada."}, 404)
                return self.send(state.snapshot())
            except (ValueError, SourceError) as exc:
                return self.send({"error": str(exc)}, 409)
            except Exception:  # noqa: BLE001 - never return credential paths or raw API errors
                return self.send({"error": "Não foi possível concluir. Confira a conexão e a configuração local."}, 500)

    return Handler


def main():
    parser = argparse.ArgumentParser(description="Smart Folder — organizar e aprovar no Google Drive")
    parser.add_argument("--port", type=int, default=8768)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(OrganizerState()))
    print(f"Organizador Google Drive: http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

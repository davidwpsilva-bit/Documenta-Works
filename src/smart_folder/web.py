from __future__ import annotations

import argparse
import asyncio
import json
import mimetypes
import threading
import traceback
import uuid
import webbrowser
from dataclasses import asdict
from datetime import UTC, datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from .controller import FolderOrganizerController
from .history import append_history
from .scanner import scan_folder

STATIC_ROOT = Path(__file__).with_name("web_static")
HISTORY_FILE = Path.home() / ".smart-folder" / "history.jsonl"
TASKS: dict[str, dict] = {}
LOCK = threading.Lock()


def now() -> str:
    return datetime.now(UTC).isoformat()


def event(task: dict, source: str, level: str, message: str, detail: object | None = None) -> None:
    item = {"timestamp": now(), "source": source, "level": level, "message": message}
    if detail is not None:
        item["detail"] = detail
    with LOCK:
        task["events"].append(item)
        task["updatedAt"] = item["timestamp"]


def public_task(task: dict) -> dict:
    with LOCK:
        return {
            key: value
            for key, value in task.items()
            if key not in {"controller", "planObject", "loop"}
        }


def analyze_worker(task: dict, root: Path, mode: str, debug: bool, agent: str | None) -> None:
    controller = FolderOrganizerController(debug_acp=debug, agent=agent)
    task["controller"] = controller

    async def emit(name: str, payload: dict) -> None:
        summary = {
            "process/start": "Kiro CLI iniciado",
            "request/initialize": "Inicializando protocolo ACP",
            "response/initialize": "Protocolo ACP inicializado",
            "request/session/new": "Criando sessão de análise",
            "response/session/new": "Sessão ACP criada",
            "request/session/prompt": "Metadados enviados para análise",
            "session/update": "Kiro enviou uma atualização",
            "turn/end": "Análise do agente concluída",
            "process/stop": "Processo ACP encerrado",
            "stderr": "Diagnóstico do processo ACP",
        }.get(name, name)
        event(task, "ACP", "warning" if name == "stderr" else "info", summary, payload)

    try:
        task["status"] = "running"
        event(task, "Sistema", "info", "Validando pasta selecionada", str(root))
        scan = scan_folder(root)
        task["scan"] = {
            "root": str(scan.root),
            "files": [asdict(item) for item in scan.files],
            "directories": scan.directories,
        }
        event(task, "Scanner", "success", f"{len(scan.files)} arquivo(s) e {len(scan.directories)} pasta(s) encontrados")
        if task.get("cancelRequested"):
            task["status"] = "cancelled"
            return
        event(task, "Organizador", "info", "Criando plano inteligente via ACP" if mode == "smart" else "Criando plano local por extensão")
        loop = asyncio.new_event_loop()
        task["loop"] = loop
        try:
            plan = loop.run_until_complete(controller.analyze(root, mode, emit))
        finally:
            loop.close()
            task["loop"] = None
        if task.get("cancelRequested"):
            task["status"] = "cancelled"
            return
        task["planObject"] = plan
        task["plan"] = asdict(plan)
        counts = {}
        for operation in plan.operations:
            counts[operation.state.value] = counts.get(operation.state.value, 0) + 1
        task["summary"] = {"operations": len(plan.operations), "categories": len(plan.categories), "states": counts}
        task["status"] = "review"
        event(task, "Validador", "success", f"Plano pronto para revisão: {len(plan.operations)} operação(ões)", counts)
    except Exception as exc:  # noqa: BLE001 - UI boundary exposes every task failure
        task["status"] = "error"
        task["error"] = {"message": str(exc), "type": type(exc).__name__, "recovery": "Revise o caminho, as permissões locais e o diagnóstico do Kiro CLI; depois tente novamente."}
        event(task, "Sistema", "error", "Não foi possível concluir a análise", str(exc))
        if debug:
            task["error"]["traceback"] = traceback.format_exc(limit=8)


def execute_worker(task: dict) -> None:
    try:
        task["status"] = "executing"
        event(task, "Executor", "warning", "Confirmação recebida; iniciando movimentações validadas")
        result = task["controller"].execute()
        task["result"] = asdict(result)
        task["status"] = "completed" if not result.errors else "completed_with_errors"
        level = "success" if not result.errors else "warning"
        event(task, "Executor", level, f"Execução finalizada: {result.moved} movido(s), {result.skipped} ignorado(s), {result.conflicts} conflito(s)", list(result.errors))
        append_history(HISTORY_FILE, root=Path(task["root"]), mode=task["mode"], files=len(task.get("scan", {}).get("files", [])), operations=len(task.get("plan", {}).get("operations", [])), result=task["status"])
    except Exception as exc:  # noqa: BLE001 - execution boundary must persist all errors
        task["status"] = "error"
        task["error"] = {"message": str(exc), "type": type(exc).__name__, "recovery": "Nenhum overwrite é permitido. Revise os conflitos e execute uma nova análise antes de tentar novamente."}
        event(task, "Executor", "error", "A execução foi interrompida", str(exc))


class Handler(BaseHTTPRequestHandler):
    server_version = "SmartFolderWeb/0.1"

    def log_message(self, format: str, *args: object) -> None:
        return

    def send_json(self, value: object, status: int = 200) -> None:
        payload = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(payload)

    def body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length > 20_000:
            raise ValueError("Requisição muito grande")
        return json.loads(self.rfile.read(length) or b"{}")

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/health":
            return self.send_json({"ok": True, "time": now()})
        if parsed.path == "/api/directories":
            query = parse_qs(parsed.query)
            requested = query.get("path", [str(Path.home())])[0]
            current = Path(requested).expanduser().resolve(strict=True)
            if not current.is_dir():
                return self.send_json({"error": "O caminho informado não é uma pasta"}, 400)
            show_hidden = query.get("hidden", ["0"])[0] == "1"
            directories = []
            try:
                entries = sorted(current.iterdir(), key=lambda item: item.name.casefold())
            except PermissionError:
                return self.send_json(
                    {"error": "Sem permissão para listar esta pasta", "path": str(current)},
                    403,
                )
            for item in entries:
                if (not show_hidden and item.name.startswith(".")) or item.is_symlink():
                    continue
                try:
                    if item.is_dir():
                        directories.append({"name": item.name, "path": str(item.resolve())})
                except (OSError, PermissionError):
                    continue
            parent = str(current.parent) if current.parent != current else None
            return self.send_json(
                {
                    "path": str(current),
                    "parent": parent,
                    "home": str(Path.home().resolve()),
                    "directories": directories,
                    "showHidden": show_hidden,
                }
            )
        if parsed.path == "/api/tasks":
            return self.send_json([public_task(item) for item in reversed(list(TASKS.values()))])
        if parsed.path.startswith("/api/tasks/"):
            task = TASKS.get(parsed.path.rsplit("/", 1)[-1])
            return self.send_json(public_task(task) if task else {"error": "Tarefa não encontrada"}, 200 if task else 404)
        if parsed.path == "/api/history":
            records = []
            if HISTORY_FILE.exists():
                for line in HISTORY_FILE.read_text(encoding="utf-8").splitlines()[-50:]:
                    try:
                        records.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
            return self.send_json(list(reversed(records)))
        name = "index.html" if parsed.path == "/" else unquote(parsed.path.lstrip("/"))
        path = (STATIC_ROOT / name).resolve()
        if STATIC_ROOT.resolve() not in path.parents and path != STATIC_ROOT.resolve():
            return self.send_error(HTTPStatus.FORBIDDEN)
        if not path.is_file():
            path = STATIC_ROOT / "index.html"
        content = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(path.name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self) -> None:
        try:
            data = self.body()
            if self.path == "/api/analyze":
                root = Path(str(data.get("path", ""))).expanduser().resolve(strict=True)
                if not root.is_dir():
                    raise ValueError("O caminho informado não é uma pasta")
                mode = data.get("mode", "smart")
                if mode not in {"smart", "simple"}:
                    raise ValueError("Modo inválido")
                task_id = uuid.uuid4().hex
                task = {"id": task_id, "kind": "analysis", "status": "queued", "mode": mode, "root": str(root), "createdAt": now(), "updatedAt": now(), "events": [], "error": None, "plan": None, "result": None, "cancelRequested": False}
                TASKS[task_id] = task
                threading.Thread(target=analyze_worker, args=(task, root, mode, bool(data.get("debug")), data.get("agent")), daemon=True).start()
                return self.send_json(public_task(task), 202)
            if self.path.startswith("/api/tasks/") and self.path.endswith("/execute"):
                task_id = self.path.split("/")[3]
                task = TASKS.get(task_id)
                if not task:
                    return self.send_json({"error": "Tarefa não encontrada"}, 404)
                if task["status"] != "review" or not data.get("confirmed"):
                    return self.send_json({"error": "O plano precisa estar pronto e a confirmação explícita é obrigatória"}, 409)
                selected = data.get("selectedSources")
                if not isinstance(selected, list) or not all(
                    isinstance(source, str) for source in selected
                ):
                    return self.send_json(
                        {"error": "A seleção de arquivos é obrigatória e está inválida"}, 400
                    )
                known = {operation.source for operation in task["planObject"].operations}
                selected_set = set(selected)
                if not selected_set.issubset(known):
                    return self.send_json(
                        {"error": "A seleção contém arquivo que não pertence ao plano validado"},
                        400,
                    )
                for operation in task["planObject"].operations:
                    operation.approved = operation.source in selected_set and operation.state.value in {
                        "READY",
                        "NEEDS_REVIEW",
                    }
                task["selectedSources"] = sorted(selected_set)
                event(
                    task,
                    "Operador",
                    "info",
                    f"{len(selected_set)} arquivo(s) selecionado(s) para movimentação",
                )
                threading.Thread(target=execute_worker, args=(task,), daemon=True).start()
                return self.send_json(public_task(task), 202)
            if self.path.startswith("/api/tasks/") and self.path.endswith("/cancel"):
                task_id = self.path.split("/")[3]
                task = TASKS.get(task_id)
                if not task:
                    return self.send_json({"error": "Tarefa não encontrada"}, 404)
                task["cancelRequested"] = True
                loop = task.get("loop")
                if loop and loop.is_running():
                    future = asyncio.run_coroutine_threadsafe(task["controller"].cancel(), loop)
                    future.result(timeout=5)
                task["status"] = "cancelled"
                event(task, "Sistema", "warning", "Cancelamento solicitado pelo operador")
                return self.send_json(public_task(task))
            return self.send_json({"error": "Endpoint não encontrado"}, 404)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            return self.send_json({"error": str(exc), "recovery": "Confira o caminho informado e tente novamente."}, 400)


def main() -> None:
    parser = argparse.ArgumentParser(description="Smart Folder ACP — interface web local")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-open", action="store_true")
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}"
    print(f"SMART FOLDER // ACP WEB em {url}")
    if not args.no_open:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

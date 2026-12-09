from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import asdict
from pathlib import Path

from .app import SmartFolderApp
from .controller import FolderOrganizerController
from .doctor import run_doctor


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        prog="smart-folder", description="Organizador seguro e cliente ACP do Kiro CLI"
    )
    result.add_argument(
        "--debug-acp", action="store_true", help="exibe eventos ACP e stderr sanitizados"
    )
    result.add_argument("--agent", help="agente opcional passado a kiro-cli acp --agent")
    result.add_argument("--path", type=Path, default=Path.cwd(), help="pasta inicial")
    sub = result.add_subparsers(dest="command")
    doctor = sub.add_parser(
        "doctor", help="valida dependências e handshake ACP sem alterar arquivos"
    )
    doctor.add_argument("path", nargs="?", type=Path, default=Path.cwd())
    analyze = sub.add_parser("analyze", help="gera e imprime uma proposta; nunca move arquivos")
    analyze.add_argument("path", type=Path)
    analyze.add_argument("--mode", choices=("simple", "smart"), default="smart")
    return result


async def _analyze(args: argparse.Namespace) -> None:
    async def emit(name: str, payload: dict) -> None:
        if args.debug_acp:
            print(json.dumps({"event": name, "payload": payload}, ensure_ascii=False))

    controller = FolderOrganizerController(debug_acp=args.debug_acp, agent=args.agent)
    plan = await controller.analyze(args.path, args.mode, emit)
    print(json.dumps(asdict(plan), ensure_ascii=False, indent=2))


def main() -> None:
    args = parser().parse_args()
    if args.command == "doctor":
        checks = asyncio.run(run_doctor(args.path))
        for check in checks:
            print(f"{'✓' if check.ok else '×'} {check.name}: {check.detail}")
        raise SystemExit(0 if all(check.ok for check in checks) else 1)
    if args.command == "analyze":
        asyncio.run(_analyze(args))
        return
    SmartFolderApp(debug_acp=args.debug_acp, initial_path=args.path, agent=args.agent).run()


if __name__ == "__main__":
    main()

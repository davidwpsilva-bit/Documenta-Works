from __future__ import annotations

from datetime import datetime
from typing import Any

from .state import ViewState

STATE_LABELS = {
    ViewState.READY: "PRONTO",
    ViewState.CONNECTING: "CONECTANDO",
    ViewState.ACP_INITIALIZING: "INICIALIZANDO ACP",
    ViewState.ANALYZING: "ANALISANDO",
    ViewState.WAITING_PERMISSION: "PERMISSÃO BLOQUEADA",
    ViewState.PLAN_READY: "PLANO PRONTO",
    ViewState.REVIEW: "EM REVISÃO",
    ViewState.APPLYING: "APLICANDO",
    ViewState.SUCCESS: "CONCLUÍDO",
    ViewState.ERROR: "FALHA",
    ViewState.CANCELLED: "CANCELADO",
}

EVENT_LABELS = {
    "process/start": "iniciando processo kiro-cli",
    "request/initialize": "inicializando canal ACP",
    "response/initialize": "canal ACP estabelecido",
    "request/session/new": "criando sessão do agente",
    "response/session/new": "sessão criada",
    "request/session/prompt": "enviando metadados ao agente",
    "session/update": "atualização recebida do agente",
    "turn/end": "turno do agente concluído",
    "session/cancel": "sessão cancelada",
    "permission/denied": "permissão do agente negada pelo cliente",
    "elicitation/declined": "solicitação adicional recusada",
    "process/stop": "processo ACP encerrado",
    "stderr": "diagnóstico do processo recebido",
    "extension/ignored": "extensão ACP opcional ignorada",
}


def event_line(name: str, payload: dict[str, Any], *, debug: bool) -> str:
    timestamp = datetime.now().astimezone().strftime("%H:%M:%S")
    label = name if debug else EVENT_LABELS.get(name, "evento do agente recebido")
    marker = "!!" if name in {"permission/denied", "stderr"} else "OK"
    if debug:
        detail = str(payload)
        if len(detail) > 180:
            detail = detail[:180] + "…"
        return f"{timestamp}  [{marker}] {label}  {detail}"
    return f"{timestamp}  [{marker}] {label}"

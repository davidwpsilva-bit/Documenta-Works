from __future__ import annotations

import asyncio
import contextlib
import re
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, Self

from acp import PROTOCOL_VERSION, Client, RequestError, connect_to_agent, text_block
from acp.schema import (
    AgentMessageChunk,
    ClientCapabilities,
    CreateElicitationResponse,
    CreateTerminalResponse,
    DeclineElicitationResponse,
    DeniedOutcome,
    ElicitationMode,
    Implementation,
    KillTerminalResponse,
    PermissionOption,
    ReadTextFileResponse,
    ReleaseTerminalResponse,
    RequestPermissionResponse,
    TerminalOutputResponse,
    TextContentBlock,
    ToolCallUpdate,
    WaitForTerminalExitResponse,
    WriteTextFileResponse,
)

EventHandler = Callable[[str, dict[str, Any]], Awaitable[None] | None]
_SECRET = re.compile(
    r"(?i)(authorization|cookie|password|secret|session[_-]?token|access[_-]?key|api[_-]?key)(\s*[=:]\s*)(\S+)"
)


def sanitize(value: str, limit: int = 2000) -> str:
    value = re.sub(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b", "AWS_KEY_REDACTED", value)
    value = _SECRET.sub(r"\1\2<redacted>", value)
    return value if len(value) <= limit else value[:limit] + "…[truncated]"


class ReadOnlyClient(Client):
    def __init__(self, emit: EventHandler) -> None:
        self.emit = emit
        self.response_parts: list[str] = []

    async def _event(self, name: str, payload: dict[str, Any]) -> None:
        result = self.emit(name, payload)
        if asyncio.iscoroutine(result):
            await result

    async def request_permission(
        self,
        session_id: str,
        tool_call: ToolCallUpdate,
        options: list[PermissionOption],
        **kwargs: Any,
    ) -> RequestPermissionResponse:
        await self._event(
            "permission/denied",
            {"sessionId": session_id, "tool": tool_call.model_dump(mode="json")},
        )
        return RequestPermissionResponse(outcome=DeniedOutcome(outcome="denied"))

    async def session_update(self, session_id: str, update: Any, **kwargs: Any) -> None:
        payload = update.model_dump(mode="json", by_alias=True, exclude_none=True)
        await self._event("session/update", {"sessionId": session_id, "update": payload})
        if isinstance(update, AgentMessageChunk) and isinstance(update.content, TextContentBlock):
            self.response_parts.append(update.content.text)

    async def write_text_file(self, *args: Any, **kwargs: Any) -> WriteTextFileResponse | None:
        raise RequestError.method_not_found("fs/write_text_file")

    async def read_text_file(self, *args: Any, **kwargs: Any) -> ReadTextFileResponse:
        raise RequestError.method_not_found("fs/read_text_file")

    async def create_terminal(self, *args: Any, **kwargs: Any) -> CreateTerminalResponse:
        raise RequestError.method_not_found("terminal/create")

    async def terminal_output(self, *args: Any, **kwargs: Any) -> TerminalOutputResponse:
        raise RequestError.method_not_found("terminal/output")

    async def release_terminal(self, *args: Any, **kwargs: Any) -> ReleaseTerminalResponse | None:
        raise RequestError.method_not_found("terminal/release")

    async def wait_for_terminal_exit(
        self, *args: Any, **kwargs: Any
    ) -> WaitForTerminalExitResponse:
        raise RequestError.method_not_found("terminal/wait_for_exit")

    async def kill_terminal(self, *args: Any, **kwargs: Any) -> KillTerminalResponse | None:
        raise RequestError.method_not_found("terminal/kill")

    async def create_elicitation(
        self, message: str, mode: ElicitationMode, **kwargs: Any
    ) -> CreateElicitationResponse:
        await self._event("elicitation/declined", {"message": sanitize(message)})
        return DeclineElicitationResponse(action="decline")

    async def complete_elicitation(self, elicitation_id: str, **kwargs: Any) -> None:
        return None

    async def ext_method(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        raise RequestError.method_not_found(method)

    async def ext_notification(self, method: str, params: dict[str, Any]) -> None:
        await self._event("extension/ignored", {"method": method})


class KiroACPClient:
    def __init__(
        self,
        root: Path,
        *,
        agent: str | None = None,
        command: str = "kiro-cli",
        emit: EventHandler | None = None,
        debug: bool = False,
    ) -> None:
        self.root = root.expanduser().resolve(strict=True)
        self.agent = agent
        self.command = command
        self.emit = emit or (lambda _name, _payload: None)
        self.debug = debug
        self.process: asyncio.subprocess.Process | None = None
        self.connection: Any = None
        self.session_id: str | None = None
        self.client = ReadOnlyClient(self._emit)
        self._stderr_task: asyncio.Task[None] | None = None

    async def _emit(self, name: str, payload: dict[str, Any]) -> None:
        if not self.debug and name.startswith("wire/"):
            return
        result = self.emit(name, payload)
        if asyncio.iscoroutine(result):
            await result

    async def _read_stderr(self) -> None:
        assert self.process and self.process.stderr
        while line := await self.process.stderr.readline():
            await self._emit("stderr", {"text": sanitize(line.decode(errors="replace").rstrip())})

    async def start(self) -> None:
        args = ["acp"] + (["--agent", self.agent] if self.agent else [])
        await self._emit("process/start", {"command": self.command, "args": args})
        self.process = await asyncio.create_subprocess_exec(
            self.command,
            *args,
            cwd=self.root,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        if self.process.stdin is None or self.process.stdout is None:
            raise RuntimeError("kiro-cli não expôs stdin/stdout")
        self._stderr_task = asyncio.create_task(self._read_stderr())
        self.connection = connect_to_agent(self.client, self.process.stdin, self.process.stdout)

    async def initialize(self) -> Any:
        if self.connection is None:
            await self.start()
        await self._emit("request/initialize", {"protocolVersion": PROTOCOL_VERSION})
        response = await self.connection.initialize(
            protocol_version=PROTOCOL_VERSION,
            client_capabilities=ClientCapabilities(),
            client_info=Implementation(
                name="smart-folder-acp", title="Smart Folder ACP", version="0.1.0"
            ),
        )
        await self._emit(
            "response/initialize",
            response.model_dump(mode="json", by_alias=True, exclude_none=True),
        )
        return response

    async def new_session(self) -> str:
        if self.connection is None:
            await self.initialize()
        await self._emit("request/session/new", {"cwd": str(self.root), "mcpServers": []})
        response = await self.connection.new_session(cwd=str(self.root), mcp_servers=[])
        self.session_id = response.session_id
        await self._emit("response/session/new", {"sessionId": self.session_id})
        return self.session_id

    async def prompt(self, prompt: str) -> str:
        if self.session_id is None:
            await self.new_session()
        self.client.response_parts.clear()
        await self._emit(
            "request/session/prompt", {"sessionId": self.session_id, "characters": len(prompt)}
        )
        response = await self.connection.prompt(
            session_id=self.session_id, prompt=[text_block(prompt)]
        )
        await self._emit(
            "turn/end", response.model_dump(mode="json", by_alias=True, exclude_none=True)
        )
        return "".join(self.client.response_parts)

    async def cancel(self) -> None:
        if self.connection is not None and self.session_id is not None:
            await self.connection.cancel(session_id=self.session_id)
            await self._emit("session/cancel", {"sessionId": self.session_id})

    async def stop(self) -> None:
        if self.process and self.process.stdin:
            self.process.stdin.close()
            with contextlib.suppress(BrokenPipeError, ConnectionResetError):
                await self.process.stdin.wait_closed()
        if self.process and self.process.returncode is None:
            self.process.terminate()
            try:
                await asyncio.wait_for(self.process.wait(), timeout=3)
            except TimeoutError:
                self.process.kill()
                await self.process.wait()
        if self._stderr_task:
            try:
                await asyncio.wait_for(self._stderr_task, timeout=1)
            except TimeoutError:
                self._stderr_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await self._stderr_task
        # O EOF do processo deve chegar ao receiver antes de fechar sua fila interna.
        await asyncio.sleep(0)
        if self.connection is not None:
            with contextlib.suppress(Exception):
                await self.connection.close()
            self.connection = None
        await self._emit("process/stop", {})

    async def __aenter__(self) -> Self:
        await self.start()
        return self

    async def __aexit__(self, *_args: object) -> None:
        await self.stop()

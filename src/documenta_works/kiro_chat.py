"""Ephemeral, tool-free Kiro ACP transport. Retrieval belongs to the caller."""

from __future__ import annotations

import asyncio
import contextlib
import inspect
import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from acp import PROTOCOL_VERSION, Client, RequestError, connect_to_agent, text_block
from acp.schema import (
    AgentMessageChunk,
    AuthCapabilities,
    ClientCapabilities,
    DeniedOutcome,
    Implementation,
    RequestPermissionResponse,
    TextContentBlock,
)

from . import __version__
from .kiro_version import is_supported

INITIALIZE_TIMEOUT = 20
TURN_TIMEOUT = 180
OUTPUT_LIMIT = 48000
_AGENT = "documenta-browser-chat"
_MESSAGES = {
    "authentication_required": "Faça login no Kiro CLI neste ambiente e tente novamente.",
    "kiro_incompatible": "Este chat requer Kiro CLI 2.20.1 ou mais novo com engine v2.",
    "kiro_missing": "Kiro CLI não encontrado neste ambiente.",
    "kiro_timeout": "O Kiro excedeu o tempo de resposta.",
    "cancelled": "Resposta cancelada.",
    "kiro_failed": "Não foi possível obter a resposta do Kiro.",
    "output_limit": "A resposta do Kiro excedeu o limite de tamanho.",
}


class KiroChatError(Exception):
    """Only stable codes and fixed, safe messages cross the provider boundary."""

    def __init__(self, code: str):
        self.code = code if code in _MESSAGES else "kiro_failed"
        super().__init__(_MESSAGES[self.code])


class _ChatClient(Client):
    def __init__(self, on_chunk: Callable, cancel_event: threading.Event):
        self.on_chunk = on_chunk
        self.cancel_event = cancel_event
        self.session_id: str | None = None
        self.parts: list[str] = []
        self.length = 0
        self.failure: str | None = None
        self.failed = asyncio.Event()
        self.active = False

    async def request_permission(self, *args: Any, **kwargs: Any):
        # ACP 0.11.1 spells the denied variant "cancelled".
        return RequestPermissionResponse(outcome=DeniedOutcome(outcome="cancelled"))

    async def session_update(self, session_id: str, update: Any, **kwargs: Any):
        if (
            not self.active
            or self.failure
            or self.cancel_event.is_set()
            or session_id != self.session_id
            or not isinstance(update, AgentMessageChunk)
            or not isinstance(update.content, TextContentBlock)
        ):
            return
        text = update.content.text
        if self.length + len(text) > OUTPUT_LIMIT:
            self.failure = "output_limit"
            self.failed.set()
            return
        self.parts.append(text)
        self.length += len(text)
        try:
            result = self.on_chunk(text)
            if inspect.isawaitable(result):
                await result
        except Exception:
            # Notifications run in SDK background tasks: never leak callback exceptions to logs.
            self.failure = "kiro_failed"
            self.failed.set()

    async def _deny(self, *args: Any, **kwargs: Any):
        raise RequestError.method_not_found("unsupported")

    read_text_file = _deny
    write_text_file = _deny
    create_terminal = _deny
    terminal_output = _deny
    release_terminal = _deny
    wait_for_terminal_exit = _deny
    kill_terminal = _deny
    ext_method = _deny
    create_elicitation = _deny

    async def ext_notification(self, *args: Any, **kwargs: Any):
        # Notifications have no response; discard unsupported operations.
        return None

    async def complete_elicitation(self, *args: Any, **kwargs: Any):
        return None


async def _drain(reader):
    while await reader.read(8192):
        pass


def _signal_process(process, sig):
    if os.name == "posix":
        # Only spawned with start_new_session=True; never signal the caller group.
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, sig)
    elif process.returncode is None:
        # No image-name matching: only the process created for this turn and its children.
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(process.pid)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
            check=False,
        )
        if process.returncode is None and sig != signal.SIGTERM:
            process.kill()


async def _cleanup(process, connection, stderr_task, session_id, cancel):
    if connection is not None and session_id and cancel:
        with contextlib.suppress(Exception):
            await asyncio.wait_for(connection.cancel(session_id=session_id), 1)
    if process is not None:
        if process.stdin:
            with contextlib.suppress(Exception):
                process.stdin.close()
        with contextlib.suppress(Exception):
            _signal_process(process, signal.SIGTERM)
        with contextlib.suppress(Exception):
            await asyncio.wait_for(process.wait(), 2)
        # The parent may have exited while descendants still hold pipes open.
        with contextlib.suppress(Exception):
            _signal_process(process, signal.SIGKILL if os.name == "posix" else signal.SIGTERM)
        with contextlib.suppress(Exception):
            await asyncio.wait_for(process.wait(), 2)
    if stderr_task:
        stderr_task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await stderr_task
    if connection is not None:
        with contextlib.suppress(Exception):
            await asyncio.wait_for(connection.close(), 1)


class KiroACPProvider:
    def __init__(self, paths):
        # Common provider interface; no application/project/home data is read here.
        self.paths = paths

    def _probe(self):
        from .assistants import resolve_binary

        command = resolve_binary("kiro-cli", which=shutil.which)
        if not command:
            raise KiroChatError("kiro_missing")
        try:
            result = subprocess.run(
                [command, "--version"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=5,
                check=False,
            )
        except FileNotFoundError:
            raise KiroChatError("kiro_missing") from None
        except subprocess.TimeoutExpired:
            raise KiroChatError("kiro_timeout") from None
        except Exception:
            raise KiroChatError("kiro_failed") from None
        match = re.fullmatch(r"kiro-cli (\d+\.\d+\.\d+)\s*", result.stdout)
        if result.returncode != 0 or not match or not is_supported(match[1]):
            raise KiroChatError("kiro_incompatible")
        return command, match[1]

    def readiness(self) -> dict:
        """Version check only. Does not validate login or start a model."""
        try:
            _, version = self._probe()
        except KiroChatError as error:
            return dict(id="kiro", label="Kiro", available=False, version=None, message=str(error))
        return dict(
            id="kiro",
            label="Kiro",
            available=True,
            version=version,
            message="Kiro CLI disponível; o login será verificado ao enviar a pergunta.",
        )

    async def reply(self, prompt: str, on_chunk: Callable, cancel_event: threading.Event) -> str:
        if cancel_event.is_set():
            raise KiroChatError("cancelled")
        try:
            probe = asyncio.create_task(asyncio.to_thread(self._probe))
            try:
                while not probe.done():
                    if cancel_event.is_set():
                        raise KiroChatError("cancelled")
                    await asyncio.wait([probe], timeout=0.1)
                command, _ = await probe
            finally:
                probe.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await probe
            return await self._reply(command, prompt, on_chunk, cancel_event)
        except KiroChatError:
            raise
        except asyncio.CancelledError:
            raise KiroChatError("cancelled") from None
        except TimeoutError:
            raise KiroChatError("kiro_timeout") from None
        except RequestError as error:
            code = "authentication_required" if error.code == -32000 else "kiro_failed"
            raise KiroChatError(code) from None
        except Exception:
            raise KiroChatError("kiro_failed") from None

    async def _reply(self, command, prompt, on_chunk, cancel_event):
        process = connection = stderr_task = None
        client = _ChatClient(on_chunk, cancel_event)
        success = False
        with tempfile.TemporaryDirectory(prefix="documenta-chat-") as directory:
            root = Path(directory)
            root.chmod(0o700)
            # Format generated and read back by Kiro CLI >= 2.20.1:
            # kiro-cli settings --workspace chat.disableInheritingDefaultResources true
            # Do not inherit personal steering, skills or AGENTS.md as model context.
            settings_dir = root / ".kiro" / "settings"
            settings_dir.mkdir(parents=True, mode=0o700)
            settings = settings_dir / "cli.json"
            settings.write_text(
                json.dumps(
                    {
                        "chat.disableInheritingDefaultResources": True,
                    }
                ),
                encoding="utf-8",
            )
            settings.chmod(0o600)
            agent_dir = root / ".kiro" / "agents"
            agent_dir.mkdir(parents=True, mode=0o700)
            profile = agent_dir / f"{_AGENT}.json"
            profile.write_text(
                json.dumps(
                    {
                        "name": _AGENT,
                        "description": "Responde somente com o contexto fornecido pelo aplicativo.",
                        "prompt": "Responda usando apenas o contexto recebido. Não use ferramentas.",
                        "tools": [],
                        "allowedTools": [],
                        "resources": [],
                        "mcpServers": {},
                        "includeMcpJson": False,
                    }
                ),
                encoding="utf-8",
            )
            profile.chmod(0o600)
            task = watcher = None
            try:
                if cancel_event.is_set():
                    raise KiroChatError("cancelled")
                kwargs = (
                    {"start_new_session": True}
                    if os.name == "posix"
                    else {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
                )
                spawn = asyncio.create_task(
                    asyncio.create_subprocess_exec(
                        command,
                        "acp",
                        "--agent",
                        _AGENT,
                        "--agent-engine",
                        "v2",
                        cwd=root,
                        stdin=asyncio.subprocess.PIPE,
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE,
                        **kwargs,
                    )
                )
                try:
                    process = await asyncio.shield(spawn)
                except FileNotFoundError:
                    raise KiroChatError("kiro_missing") from None
                except asyncio.CancelledError:
                    process = await spawn
                    raise
                stderr_task = asyncio.create_task(_drain(process.stderr))
                connection = connect_to_agent(client, process.stdin, process.stdout)

                async def run():
                    async with asyncio.timeout(INITIALIZE_TIMEOUT):
                        initialized = await connection.initialize(
                            protocol_version=PROTOCOL_VERSION,
                            client_capabilities=ClientCapabilities(auth=AuthCapabilities()),
                            client_info=Implementation(
                                name="documenta-works-chat", version=__version__
                            ),
                        )
                        if initialized.protocol_version != PROTOCOL_VERSION:
                            raise KiroChatError("kiro_incompatible")
                    async with asyncio.timeout(INITIALIZE_TIMEOUT):
                        session = await connection.new_session(cwd=str(root), mcp_servers=[])
                    client.session_id = session.session_id
                    if cancel_event.is_set():
                        raise KiroChatError("cancelled")
                    client.active = True
                    await connection.prompt(
                        session_id=client.session_id, prompt=[text_block(prompt)]
                    )
                    # Notifications are dispatched independently of the prompt response.
                    await asyncio.sleep(0)
                    if client.failure:
                        raise KiroChatError(client.failure)
                    if cancel_event.is_set():
                        raise KiroChatError("cancelled")
                    return "".join(client.parts)

                async def watch():
                    while True:
                        if cancel_event.is_set():
                            raise KiroChatError("cancelled")
                        if client.failure:
                            raise KiroChatError(client.failure)
                        try:
                            await asyncio.wait_for(client.failed.wait(), 0.1)
                        except TimeoutError:
                            pass

                task = asyncio.create_task(run())
                watcher = asyncio.create_task(watch())
                async with asyncio.timeout(TURN_TIMEOUT):
                    done, _ = await asyncio.wait(
                        [task, watcher], return_when=asyncio.FIRST_COMPLETED
                    )
                    if watcher in done:
                        await watcher
                    result = await task
                success = True
                return result
            finally:
                client.active = False
                for pending in (task, watcher):
                    if pending:
                        pending.cancel()
                for pending in (task, watcher):
                    if pending:
                        with contextlib.suppress(asyncio.CancelledError, Exception):
                            await pending
                cleanup = asyncio.create_task(
                    _cleanup(process, connection, stderr_task, client.session_id, not success)
                )
                try:
                    await asyncio.shield(cleanup)
                except asyncio.CancelledError:
                    await cleanup
                    raise

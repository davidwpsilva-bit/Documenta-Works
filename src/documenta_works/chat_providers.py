"""Local assistant CLIs for the browser conversation."""

import asyncio
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import tempfile
import tomllib

from . import assistants
from .chat_controller import ChatError, MAX_OUTPUT
from .config import read_config


LABELS = {"codex": "Codex", "claude-code": "Claude Code"}
CODEX_DISABLE_FEATURES = ("shell_tool", "shell_snapshot", "hooks", "plugins", "apps")
CLI_ARGS = {
    "codex": (
        "exec", "--sandbox", "read-only", "--skip-git-repo-check", "--ephemeral",
        "--ignore-user-config", "--disable", "shell_tool", "--disable", "shell_snapshot",
        "--disable", "hooks", "--disable", "plugins", "--disable", "apps",
        "-c", "approval_policy=never", "-c", "web_search=disabled", "--json", "-",
    ),
    "claude-code": (
        "--print", "--safe-mode", "--tools", "", "--no-session-persistence", "--output-format", "json",
    ),
}
_MAX_CLI_OUTPUT = 1024 * 1024
_MAX_STDERR_BYTES = 16384


def _subprocess_argv(binary: str, args: list[str]) -> tuple[str, list[str]]:
    if os.name == "nt" and binary.lower().endswith((".cmd", ".bat")):
        return os.environ.get("COMSPEC", "cmd.exe"), ["/d", "/c", binary, *args]
    return binary, args


_MODEL_NAME_RE = re.compile(r"^[A-Za-z0-9._:/-]{1,100}$")


def _codex_configured_model() -> str | None:
    """Read ONLY the safe model identifier from Codex user config (never MCPs, hooks, or secrets)."""
    try:
        base = Path(os.environ["CODEX_HOME"]) if os.environ.get("CODEX_HOME") else Path.home() / ".codex"
        cfg = base / "config.toml"
        if cfg.is_symlink() or not cfg.is_file() or cfg.stat().st_size > 262144:
            return None
        data = tomllib.loads(cfg.read_text(encoding="utf-8"))
        model = data.get("model")
        if isinstance(model, str) and _MODEL_NAME_RE.fullmatch(model.strip()):
            return model.strip()
    except (OSError, ValueError, TypeError):
        pass
    return None


def _cli_version_tuple(binary: str) -> tuple[int, ...]:
    cmd, args = _subprocess_argv(binary, ["--version"])
    try:
        res = subprocess.run(
            [cmd, *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
            creationflags=_window_flags(),
        )
        if res.returncode != 0:
            return ()
        match = re.search(r"\b(\d+(?:\.\d+){1,3})\b", res.stdout)
        return tuple(int(p) for p in match.group(1).split(".")) if match else ()
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return ()


def _codex_supported_disable_features(binary: str) -> tuple[str, ...]:
    """Return only features recognized (and not removed) by this installed Codex CLI."""
    cmd, args = _subprocess_argv(binary, ["features", "list"])
    try:
        result = subprocess.run(
            [cmd, *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
            creationflags=_window_flags(),
        )
        if result.returncode != 0 or not result.stdout.strip():
            return CODEX_DISABLE_FEATURES
        available = set()
        for line in result.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[1].lower() != "removed":
                available.add(parts[0])
        if not available:
            return CODEX_DISABLE_FEATURES
        return tuple(f for f in CODEX_DISABLE_FEATURES if f in available)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return CODEX_DISABLE_FEATURES


def _extract_codex_message(item) -> str | None:
    if not isinstance(item, dict):
        return None
    text = item.get("text")
    if isinstance(text, str) and text.strip():
        return text
    content = item.get("content")
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict) and isinstance(block.get("text"), str):
                parts.append(block["text"])
        joined = "".join(parts)
        if joined.strip():
            return joined
    return None


def _parse_codex_events(raw_output: bytes) -> tuple[str | None, list[str]]:
    messages: list[str] = []
    errors: list[str] = []
    text_stream = raw_output.decode("utf-8", errors="replace").lstrip("\ufeff")
    for line in text_stream.splitlines():
        stripped = line.strip()
        if not stripped or not stripped.startswith("{"):
            continue
        try:
            event = json.loads(stripped)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        etype = event.get("type")
        if etype == "item.completed":
            item = event.get("item")
            if isinstance(item, dict) and item.get("type") == "agent_message":
                extracted = _extract_codex_message(item)
                if extracted:
                    messages.append(extracted)
        elif etype in {"error", "turn.failed"}:
            err = event.get("error")
            if isinstance(err, dict) and isinstance(err.get("message"), str):
                errors.append(err["message"])
            elif isinstance(event.get("message"), str):
                errors.append(event["message"])
    return (messages[-1] if messages else None), errors


def _parse_claude_output(raw_output: bytes) -> tuple[str | None, list[str]]:
    text_stream = raw_output.decode("utf-8", errors="replace").lstrip("\ufeff").strip()
    if not text_stream:
        return None, []
    candidates = [text_stream] + [line.strip() for line in reversed(text_stream.splitlines()) if line.strip().startswith("{")]
    for candidate in candidates:
        try:
            event = json.loads(candidate)
        except ValueError:
            continue
        if isinstance(event, dict):
            if event.get("is_error"):
                msg = event.get("result") or event.get("error") or ""
                return None, [str(msg)] if msg else []
            result = event.get("result")
            if isinstance(result, str) and result.strip():
                return result, []
    return None, []


def _classify_cli_failure(stderr_bytes: bytes, event_errors: list[str]) -> str:
    combined = (
        stderr_bytes.decode("utf-8", errors="replace") + "\n" + "\n".join(event_errors)
    ).casefold()
    if any(
        token in combined
        for token in (
            "401",
            "unauthorized",
            "not logged in",
            "please log in",
            "login required",
            "authentication",
            "invalid_api_key",
            "api key",
            "refresh_token",
            "token expired",
            "sign in",
            "auth.json",
        )
    ):
        return "authentication_required"
    if any(
        token in combined
        for token in (
            "429",
            "rate limit",
            "rate_limit",
            "usage limit",
            "usage_limit",
            "quota",
            "insufficient_quota",
            "too many requests",
            "limit reached",
        )
    ):
        return "assistant_rate_limited"
    if any(
        token in combined
        for token in (
            "model_not_found",
            "model_not_in_accessible_catalog",
            "not supported when using codex",
            "does not exist or you do not have access",
        )
    ):
        return "assistant_model_unsupported"
    if any(
        token in combined
        for token in (
            "unexpected argument",
            "unrecognized",
            "unknown option",
            "unknown feature",
            "invalid value",
            "no such option",
        )
    ):
        return "assistant_incompatible"
    if any(
        token in combined
        for token in (
            "timed out",
            "timeout",
            "connection refused",
            "connection reset",
            "dns",
            "failed to lookup",
            "network",
            "certificate",
            "tls",
            "proxy",
            "econnrefused",
            "enotfound",
        )
    ):
        return "assistant_network"
    return "assistant_failed"


def configured_provider(paths):
    try:
        selected = read_config(paths.config / "config.json").get("assistant")
    except (OSError, ValueError, TypeError):
        selected = None
    if selected == "claude-desktop":
        selected = "claude-code"
    if selected not in assistants.BINARIES:
        selected = next((key for key in (*LABELS, "kiro")
                         if assistants.resolve_binary(assistants.BINARIES[key])), "codex")
    if selected == "kiro":
        from .kiro_chat import KiroACPProvider

        return KiroACPProvider(paths)
    return AssistantCLI(selected)


class AssistantCLI:
    def __init__(self, assistant):
        self.id = assistant
        self.label = LABELS[assistant]
        self._codex_features = None

    def _binary(self):
        binary = assistants.resolve_binary(assistants.BINARIES[self.id])
        if self.id == "codex" and os.name == "nt":
            desktop = (assistants.codex_desktop() or {}).get("cliPath")
            if desktop and not binary:
                return desktop
            if desktop and binary and os.path.normcase(desktop) != os.path.normcase(binary):
                if _cli_version_tuple(desktop) > _cli_version_tuple(binary):
                    return desktop
        return binary

    def _build_args(self, binary: str, output_file: Path | None, *, model: str | None = None) -> list[str]:
        if self.id != "codex":
            return list(CLI_ARGS[self.id])
        if self._codex_features is None:
            self._codex_features = _codex_supported_disable_features(binary)
        args = [
            "exec", "--sandbox", "read-only", "--skip-git-repo-check", "--ephemeral",
            "--ignore-user-config",
        ]
        if model:
            args.extend(["-m", model])
        for feature in self._codex_features:
            args.extend(["--disable", feature])
        args.extend(["-c", "approval_policy=never", "-c", "web_search=disabled", "--json"])
        if output_file is not None:
            args.extend(["-o", str(output_file)])
        args.append("-")
        return args

    def readiness(self):
        details = dict(id=self.id, label=self.label, available=False, version=None)
        binary = self._binary()
        if not binary:
            return {**details, "message": f"{self.label} CLI não encontrado neste ambiente. "
                    "Instale a interface de linha de comando e entre com sua conta para usar o chat integrado."}
        help_cmd, help_args = _subprocess_argv(binary, ["exec", "--help"] if self.id == "codex" else ["--help"])
        ver_cmd, ver_args = _subprocess_argv(binary, ["--version"])
        required = ("--ignore-user-config", "--ephemeral") if self.id == "codex" else (
            "--safe-mode", "--tools", "--no-session-persistence",
        )
        try:
            options = subprocess.run([help_cmd, *help_args], capture_output=True, text=True, encoding="utf-8",
                                     errors="replace", timeout=5, creationflags=_window_flags())
            if options.returncode != 0 or not all(flag in options.stdout for flag in required):
                raise ValueError()
            version = subprocess.run([ver_cmd, *ver_args], capture_output=True, text=True,
                                     encoding="utf-8", errors="replace", timeout=5,
                                     creationflags=_window_flags())
            match = re.search(r"\b\d+(?:\.\d+){1,3}\b", version.stdout)
            if version.returncode != 0 or not match:
                raise ValueError()
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return {**details, "message": f"Atualize o {self.label} CLI para usar o chat integrado."}
        return {**details, "available": True, "version": match[0],
                "message": f"{self.label} disponível. O login será verificado ao enviar a pergunta."}

    async def reply(self, prompt, on_chunk, cancel_event):
        if cancel_event.is_set():
            raise ChatError("cancelled")
        binary = self._binary()
        if not binary:
            raise ChatError("assistant_missing")
        configured_model = _codex_configured_model() if self.id == "codex" else None
        attempts = [configured_model, None] if configured_model else [None]
        last_error: ChatError | None = None
        for idx, model in enumerate(attempts):
            try:
                return await self._run_once(binary, prompt, on_chunk, cancel_event, model=model)
            except ChatError as err:
                last_error = err
                if err.code == "assistant_model_unsupported" and idx + 1 < len(attempts) and not cancel_event.is_set():
                    continue
                raise
        raise last_error or ChatError("assistant_failed")

    async def _run_once(self, binary, prompt, on_chunk, cancel_event, *, model=None):
        with tempfile.TemporaryDirectory(prefix="documenta-chat-") as directory:
            output_file = Path(directory) / "last-message.txt" if self.id == "codex" else None
            args = self._build_args(binary, output_file, model=model)
            cmd, args = _subprocess_argv(binary, args)
            try:
                process = await asyncio.create_subprocess_exec(
                    cmd, *args, cwd=directory,
                    stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE, creationflags=_window_flags(),
                    start_new_session=os.name != "nt",
                )
            except OSError:
                raise ChatError("assistant_missing") from None
            task = asyncio.create_task(self._exchange(process, prompt, output_file))
            try:
                while not task.done():
                    if cancel_event.is_set():
                        raise ChatError("cancelled")
                    await asyncio.wait([task], timeout=.1)
                answer = task.result()
                if cancel_event.is_set():
                    raise ChatError("cancelled")
                on_chunk(answer)
                return answer
            finally:
                if not task.done():
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)
                if process.returncode is None:
                    await _stop_process(process)

    async def _exchange(self, process, prompt, output_file=None):
        async def write_stdin():
            try:
                process.stdin.write(prompt.encode("utf-8"))
                await process.stdin.drain()
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            finally:
                try:
                    process.stdin.close()
                except OSError:
                    pass

        async def read_stdout():
            buf = bytearray()
            while chunk := await process.stdout.read(16384):
                buf.extend(chunk)
                if len(buf) > _MAX_CLI_OUTPUT:
                    raise ChatError("output_limit")
            return bytes(buf)

        async def read_stderr():
            buf = bytearray()
            if process.stderr is None:
                return b""
            while chunk := await process.stderr.read(4096):
                if len(buf) < _MAX_STDERR_BYTES:
                    buf.extend(chunk[: _MAX_STDERR_BYTES - len(buf)])
            return bytes(buf)

        _, output, stderr_bytes = await asyncio.gather(write_stdin(), read_stdout(), read_stderr())
        code = await process.wait()
        event_errors: list[str] = []
        text: str | None = None
        if self.id == "codex":
            text, event_errors = _parse_codex_events(output)
            if (not text or not text.strip()) and code == 0 and output_file is not None and output_file.is_file():
                try:
                    fallback = output_file.read_text(encoding="utf-8", errors="replace")
                    if fallback.strip():
                        text = fallback
                except OSError:
                    pass
            if code != 0:
                text = None
        else:
            text, event_errors = _parse_claude_output(output)
            if code != 0:
                text = None
        if not isinstance(text, str) or not text.strip():
            raise ChatError(_classify_cli_failure(stderr_bytes, event_errors))
        if len(text) > MAX_OUTPUT:
            raise ChatError("output_limit")
        return text


def _window_flags():
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


async def _stop_process(process):
    try:
        if os.name == "nt":
            killer = await asyncio.create_subprocess_exec(
                "taskkill.exe", "/pid", str(process.pid), "/t", "/f",
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
                creationflags=_window_flags(),
            )
            if await asyncio.wait_for(killer.wait(), timeout=4):
                raise OSError("assistant_process_cleanup")
        else:
            os.killpg(process.pid, signal.SIGKILL)
    except (OSError, TimeoutError):
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
    await asyncio.wait_for(process.communicate(), timeout=4)

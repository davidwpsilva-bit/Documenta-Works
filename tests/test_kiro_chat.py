"""Provider contract tests; never invoke a real paid Kiro turn."""

import asyncio
import contextlib
import json
import signal
import stat
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from acp import RequestError
from acp.schema import AgentMessageChunk, AgentThoughtChunk, TextContentBlock


def module():
    # Missing implementation is an explicit RED assertion rather than a collection error.
    import importlib.util

    assert importlib.util.find_spec("documenta_works.kiro_chat"), "Kiro provider not implemented"
    return importlib.import_module("documenta_works.kiro_chat")


class Process:
    pid = 987654321

    def __init__(self):
        self.returncode = None
        self.stdin = SimpleNamespace(close=lambda: None)
        self.stdout = asyncio.StreamReader()
        self.stderr = asyncio.StreamReader()
        self.stderr.feed_data(b"secret https://auth.invalid/token\n")
        self.stderr.feed_eof()
        self.stopped = False

    def terminate(self):
        self.stopped = True
        self.returncode = -15

    def kill(self):
        self.stopped = True
        self.returncode = -9

    async def wait(self):
        return self.returncode


@pytest.fixture
async def harness(monkeypatch):
    m = module()
    state = SimpleNamespace(
        process=Process(),
        chunks=["Olá", " mundo"],
        fail=None,
        hang=None,
        commands=[],
        cancelled=False,
        closed=False,
    )
    monkeypatch.setattr(m.shutil, "which", lambda name: "/fake/kiro-cli")
    monkeypatch.setattr(
        m.subprocess,
        "run",
        lambda *a, **k: SimpleNamespace(stdout="kiro-cli 2.20.1\n", returncode=0),
    )

    async def spawn(*args, **kwargs):
        state.commands.append((args, kwargs))
        root = Path(kwargs["cwd"])
        state.root = root
        assert stat.S_IMODE(root.stat().st_mode) == 0o700
        settings = root / ".kiro/settings/cli.json"
        assert json.loads(settings.read_text()) == {"chat.disableInheritingDefaultResources": True}
        assert stat.S_IMODE(settings.stat().st_mode) == 0o600
        state.profile = json.loads((root / ".kiro/agents/documenta-browser-chat.json").read_text())
        return state.process

    class Connection:
        async def initialize(self, **kw):
            state.capabilities = kw["client_capabilities"].model_dump()
            if state.hang == "initialize":
                await asyncio.Future()
            if state.fail == "initialize":
                raise RequestError.auth_required({"url": "https://secret.invalid"})
            return SimpleNamespace(protocol_version=m.PROTOCOL_VERSION)

        async def new_session(self, **kw):
            assert kw["mcp_servers"] == []
            assert kw["cwd"] == str(state.root)
            if state.hang == "new_session":
                await asyncio.Future()
            if getattr(state, "cancel_on_new", None):
                state.cancel_on_new.set()
            return SimpleNamespace(session_id="session")

        async def prompt(self, **kw):
            state.prompt = kw["prompt"]
            if state.fail == "prompt":
                raise ValueError("secret https://auth.invalid")
            if state.hang == "prompt":
                await asyncio.Future()
            await state.client.session_update(
                "session",
                AgentThoughtChunk(
                    session_update="agent_thought_chunk",
                    content=TextContentBlock(type="text", text="hidden"),
                ),
            )
            for chunk in state.chunks:
                await state.client.session_update(
                    "session",
                    AgentMessageChunk(
                        session_update="agent_message_chunk",
                        content=TextContentBlock(type="text", text=chunk),
                    ),
                )
            return SimpleNamespace(stop_reason="end_turn")

        async def cancel(self, **kw):
            state.cancelled = True

        async def close(self):
            state.closed = True

    def connect(client, *args):
        state.client = client
        return Connection()

    monkeypatch.setattr(m.asyncio, "create_subprocess_exec", spawn)
    monkeypatch.setattr(m, "connect_to_agent", connect)
    monkeypatch.setattr(m.os, "killpg", lambda pid, sig: state.process.terminate())
    return m, state


def test_readiness_and_sanitized_errors(monkeypatch):
    m = module()
    monkeypatch.setattr(m.shutil, "which", lambda _: None)
    p = m.KiroACPProvider(None)
    assert p.readiness() == dict(
        id="kiro",
        label="Kiro",
        available=False,
        version=None,
        message=str(m.KiroChatError("kiro_missing")),
    )
    error = m.KiroChatError("https://auth.invalid/secret")
    assert error.code == "kiro_failed"
    assert "secret" not in str(error)
    monkeypatch.setattr(m.shutil, "which", lambda _: "/fake/kiro-cli")
    for version, expected in [("2.20.1", True), ("2.20.2", True), ("2.20.0", False), ("1.9.0", False)]:
        monkeypatch.setattr(
            m.subprocess,
            "run",
            lambda *a, **k: SimpleNamespace(stdout=f"kiro-cli {version}\n", returncode=0),
        )
        assert p.readiness()["available"] is expected


async def test_reply_isolated_profile_streaming_and_cleanup(harness):
    m, s = harness
    seen = []
    assert (
        await m.KiroACPProvider(None).reply("PRIVATE CONTEXT", seen.append, threading.Event())
        == "Olá mundo"
    )
    assert seen == ["Olá", " mundo"]
    assert "PRIVATE" not in json.dumps(s.profile)
    assert s.profile["tools"] == s.profile["allowedTools"] == s.profile["resources"] == []
    assert s.profile["mcpServers"] == {} and s.profile["includeMcpJson"] is False
    assert s.profile["name"] == "documenta-browser-chat"
    args, kw = s.commands[0]
    assert args == (
        "/fake/kiro-cli",
        "acp",
        "--agent",
        "documenta-browser-chat",
        "--agent-engine",
        "v2",
    )
    assert "shell" not in kw and "env" not in kw
    assert kw["start_new_session"] is True
    assert not s.capabilities["fs"]["read_text_file"]
    assert not s.capabilities["fs"]["write_text_file"]
    assert not s.capabilities["terminal"]
    assert s.process.stopped
    assert s.closed and not s.root.exists()


async def test_denies_all_agent_requests(harness):
    m, s = harness
    await m.KiroACPProvider(None).reply("x", lambda _: None, threading.Event())
    assert await s.client.ext_notification("unsupported", {}) is None
    assert await s.client.complete_elicitation("unsupported") is None
    response = await s.client.request_permission("s", None, [])
    assert response.outcome.outcome == "cancelled"
    for method in (
        "read_text_file",
        "write_text_file",
        "create_terminal",
        "terminal_output",
        "release_terminal",
        "wait_for_terminal_exit",
        "kill_terminal",
        "ext_method",
        "create_elicitation",
    ):
        with pytest.raises(RequestError):
            await getattr(s.client, method)("unsupported", {})


@pytest.mark.parametrize("phase", ["initialize", "new_session", "prompt"])
async def test_cancellation_during_each_phase_cleans_up(harness, phase):
    m, s = harness
    s.hang = phase
    event = threading.Event()
    task = asyncio.create_task(m.KiroACPProvider(None).reply("x", lambda _: None, event))
    await asyncio.sleep(0.03)
    event.set()
    with pytest.raises(m.KiroChatError) as exc:
        await asyncio.wait_for(task, 1)
    assert exc.value.code == "cancelled"
    assert s.process.stopped and s.closed and not s.root.exists()
    if phase == "prompt":
        assert s.cancelled


@pytest.mark.parametrize(
    "phase,code", [("initialize", "authentication_required"), ("prompt", "kiro_failed")]
)
async def test_failure_sanitized_and_cleaned(harness, phase, code):
    m, s = harness
    s.fail = phase
    with pytest.raises(m.KiroChatError) as exc:
        await m.KiroACPProvider(None).reply("x", lambda _: None, threading.Event())
    assert exc.value.code == code
    assert "secret" not in str(exc.value) and "https" not in str(exc.value)
    assert s.process.stopped and s.closed and not s.root.exists()


async def test_output_limit_stops_callback_and_cancels(harness):
    m, s = harness
    s.chunks = ["x" * 48000, "overflow"]
    seen = []
    with pytest.raises(m.KiroChatError) as exc:
        await m.KiroACPProvider(None).reply("x", seen.append, threading.Event())
    assert exc.value.code == "output_limit"
    assert sum(map(len, seen)) == 48000
    assert s.cancelled and s.process.stopped


async def test_initialization_timeout(harness, monkeypatch):
    m, s = harness
    s.hang = "initialize"
    monkeypatch.setattr(m, "INITIALIZE_TIMEOUT", 0.01)
    with pytest.raises(m.KiroChatError) as exc:
        await m.KiroACPProvider(None).reply("x", lambda _: None, threading.Event())
    assert exc.value.code == "kiro_timeout"
    assert s.closed and s.process.stopped


async def test_already_cancelled_never_spawns(harness):
    m, s = harness
    event = threading.Event()
    event.set()
    with pytest.raises(m.KiroChatError) as exc:
        await m.KiroACPProvider(None).reply("x", lambda _: None, event)
    assert exc.value.code == "cancelled"
    assert s.commands == []


async def test_cancel_at_session_creation_does_not_send_prompt(harness):
    m, s = harness
    event = threading.Event()
    s.cancel_on_new = event
    with pytest.raises(m.KiroChatError) as exc:
        await m.KiroACPProvider(None).reply("x", lambda _: None, event)
    assert exc.value.code == "cancelled"
    assert not hasattr(s, "prompt")
    assert s.cancelled and s.closed and s.process.stopped


def test_windows_tree_cleanup_targets_only_own_pid(monkeypatch):
    m = module()
    calls = []
    monkeypatch.setattr(m.subprocess, "run", lambda *args, **kw: calls.append((args, kw)))
    with monkeypatch.context() as scoped:
        scoped.setattr(m.os, "name", "nt")
        m._signal_process(SimpleNamespace(pid=12345, returncode=None), signal.SIGTERM)
        m._signal_process(SimpleNamespace(pid=54321, returncode=0), signal.SIGTERM)
    assert len(calls) == 1
    args, kwargs = calls[0]
    assert args == (["taskkill", "/T", "/F", "/PID", "12345"],)
    assert "shell" not in kwargs
    assert kwargs["stdout"] == kwargs["stderr"] == m.subprocess.DEVNULL
    assert kwargs["timeout"] <= 5


async def test_turn_timeout_cancels_session(harness, monkeypatch):
    m, s = harness
    s.hang = "prompt"
    monkeypatch.setattr(m, "TURN_TIMEOUT", 0.02)
    with pytest.raises(m.KiroChatError) as exc:
        await m.KiroACPProvider(None).reply("x", lambda _: None, threading.Event())
    assert exc.value.code == "kiro_timeout"
    assert s.cancelled and s.closed and s.process.stopped


async def test_external_task_cancel_cleans_process(harness):
    m, s = harness
    s.hang = "prompt"
    task = asyncio.create_task(
        m.KiroACPProvider(None).reply("x", lambda _: None, threading.Event())
    )
    await asyncio.sleep(0.03)
    task.cancel()
    with pytest.raises(m.KiroChatError) as exc:
        await task
    assert exc.value.code == "cancelled"
    assert s.cancelled and s.closed and s.process.stopped


async def test_callback_error_does_not_escape_or_log(harness, caplog):
    m, s = harness

    def broken_callback(_):
        raise ValueError("SECRET CALLBACK")

    with pytest.raises(m.KiroChatError) as exc:
        await m.KiroACPProvider(None).reply("x", broken_callback, threading.Event())
    assert exc.value.code == "kiro_failed"
    assert "SECRET" not in caplog.text
    assert s.cancelled


async def test_cancel_during_version_probe_is_prompt(harness, monkeypatch):
    m, s = harness
    started = threading.Event()
    release = threading.Event()

    def probe(_):
        started.set()
        release.wait(2)
        return "/fake/kiro-cli", "2.20.1"

    monkeypatch.setattr(m.KiroACPProvider, "_probe", probe)
    event = threading.Event()
    task = asyncio.create_task(m.KiroACPProvider(None).reply("x", lambda _: None, event))
    await asyncio.to_thread(started.wait, 1)
    event.set()
    try:
        with pytest.raises(m.KiroChatError) as exc:
            await asyncio.wait_for(asyncio.shield(task), 0.4)
        assert exc.value.code == "cancelled"
        assert s.commands == []
    finally:
        release.set()
        with contextlib.suppress(Exception):
            await task


async def test_real_sdk_with_fake_stdio_agent(monkeypatch, caplog):
    """Exercise ACP 0.11.1 serialization/routing without invoking Kiro."""
    m = module()
    original_spawn = asyncio.create_subprocess_exec
    captured = {}
    monkeypatch.setattr(m.shutil, "which", lambda _: "/fake/kiro-cli")
    monkeypatch.setattr(
        m.subprocess,
        "run",
        lambda *a, **k: SimpleNamespace(stdout="kiro-cli 2.20.1\n", returncode=0),
    )
    script = r"""
import json, sys
def send(value):
    print(json.dumps(dict(jsonrpc="2.0", **value)), flush=True)
def request(method, params):
    send(dict(id=100, method=method, params=params))
    return json.loads(sys.stdin.readline())
for line in sys.stdin:
    msg = json.loads(line)
    method = msg.get("method")
    if method == "initialize":
        assert not msg["params"]["clientCapabilities"].get("terminal", False)
        result = dict(protocolVersion=1, agentCapabilities={}, authMethods=[])
    elif method == "session/new":
        assert msg["params"]["mcpServers"] == []
        result = dict(sessionId="session")
    elif method == "session/prompt":
        answer = request("session/request_permission", dict(sessionId="session",
            toolCall=dict(toolCallId="t", title="blocked"),
            options=[dict(optionId="yes", name="yes", kind="allow_once")]))
        assert answer["result"]["outcome"]["outcome"] == "cancelled"
        for method, params in [
            ("fs/read_text_file", dict(sessionId="session", path="/private")),
            ("fs/write_text_file", dict(sessionId="session", path="/private", content="x")),
            ("terminal/create", dict(sessionId="session", command="false")),
            ("_unsupported", {})]:
            assert request(method, params)["error"]["code"] == -32601
        print("SECRET STDERR https://auth.invalid", file=sys.stderr, flush=True)
        for text in ["um", " dois", " três"]:
            send(dict(method="session/update", params=dict(sessionId="session",
                update=dict(sessionUpdate="agent_message_chunk", content=dict(type="text", text=text)))))
        result = dict(stopReason="end_turn")
    else:
        continue
    send(dict(id=msg["id"], result=result))
"""

    async def spawn(*args, **kwargs):
        captured["root"] = Path(kwargs["cwd"])
        process = await original_spawn(sys.executable, "-u", "-c", script, **kwargs)
        captured["process"] = process
        return process

    monkeypatch.setattr(m.asyncio, "create_subprocess_exec", spawn)
    chunks = []
    result = await m.KiroACPProvider(None).reply("synthetic", chunks.append, threading.Event())
    assert result == "um dois três"
    assert chunks == ["um", " dois", " três"]
    assert captured["process"].returncode is not None
    assert not captured["root"].exists()
    assert "SECRET" not in caplog.text

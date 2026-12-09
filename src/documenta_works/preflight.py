import platform as host
import re
import shutil
import subprocess
import sys
from .kiro_version import is_supported

RUNTIME_MODULES = ("anyio", "mcp", "keyring", "google.auth", "google_auth_oauthlib", "sqlite3")


def missing_runtime_modules():
    """Import-check modules the product needs in the Python running it (names only)."""
    import importlib

    missing = []
    for name in RUNTIME_MODULES:
        try:
            importlib.import_module(name)
        except Exception:  # noqa: BLE001 - any import failure means broken/missing module
            missing.append(name)
    return missing


def runtime_check():
    missing = missing_runtime_modules()
    return {
        "label": "Dependências do runtime",
        "ok": not missing,
        "message": "Python em uso importou as dependências do Documenta Works."
        if not missing
        else "Este processo foi iniciado por um Python sem: "
        + ", ".join(missing)
        + ". Abra pelo lançador instalado (documenta-works open) ou pelo runtime do instalador, não pelo Python do sistema.",
    }


def validate_mcp_python(python=None, config=None):
    """Verify the target Python imports runtime dependencies and starts the MCP server."""
    from pathlib import Path
    from .doctor import probe_mcp

    target = Path(python or sys.executable)
    try:
        same_python = target.resolve() == Path(sys.executable).resolve()
    except OSError:
        same_python = str(target) == str(sys.executable)
    if same_python:
        runtime = runtime_check()
        if not runtime["ok"]:
            return {"ok": False, "message": runtime["message"]}
    probe = probe_mcp(python=target, config=config)
    if not probe["ok"]:
        return {
            "ok": False,
            "message": probe.get(
                "message",
                "O Python selecionado não iniciou o conector MCP local. Use o lançador instalado (documenta-works open).",
            ),
        }
    return {"ok": True, "message": probe["message"]}


def platform_name():
    if sys.platform == "win32":
        return "windows"
    if sys.platform.startswith("linux"):
        return "wsl" if "microsoft" in host.release().lower() else "linux"
    return "unsupported"


def inspect_environment(
    platform=None, machine=None, runner=subprocess.run, which=shutil.which, assistant="kiro"
):
    platform = platform or platform_name()
    machine = machine or host.machine().lower()
    blockers = []
    version = None
    mode = "cli"
    diagnostics = {}
    if platform not in {"linux", "wsl", "windows"}:
        blockers.append("Sistema não suportado pelo instalador.")
    if machine.lower() not in {"x86_64", "amd64"}:
        blockers.append("Arquitetura ainda não homologada: use x86_64.")
    if sys.version_info < (3, 12):
        blockers.append("Instale Python 3.12 ou superior.")
    from .assistants import ASSISTANTS, BINARIES, resolve_binary

    if assistant not in ASSISTANTS:
        blockers.append("Escolha Kiro, Codex, Claude Code ou Claude Desktop.")
    elif assistant == "codex":
        from .codex_detection import inspect_codex

        codex = inspect_codex(platform, runner, which)
        mode, version, diagnostics = codex["mode"], codex["version"], codex["diagnostics"]
        blockers.extend(codex["blockers"])
    elif assistant == "claude-code":
        binary = resolve_binary(BINARIES[assistant], which)
        if not binary:
            blockers.append(
                f"{ASSISTANTS[assistant]} não detectado no terminal. Use a instalação já aprovada pela TI ou selecione outra opção."
            )
        else:
            try:
                result = runner([binary, "--version"], capture_output=True, text=True, timeout=15)
                if result.returncode:
                    blockers.append("A IA selecionada não respondeu à verificação local de versão.")
                match = re.search(r"\d+\.\d+\.\d+", result.stdout)
                version = match[0] if match else None
            except (OSError, subprocess.TimeoutExpired):
                blockers.append(
                    "Não foi possível executar a IA selecionada. Confira a instalação/PATH."
                )
    elif assistant == "claude-desktop":
        pass  # Guided export only. No claim that a GUI app is installed/detected.
    elif not resolve_binary("kiro-cli", which):
        blockers.append("Kiro CLI ausente. Instale pelo canal aprovado da TI.")
    else:
        try:
            result = runner(
                [resolve_binary("kiro-cli", which), "--version"],
                capture_output=True,
                text=True,
                timeout=15,
            )
            match = re.search(r"kiro-cli\s+(\d+\.\d+\.\d+)", result.stdout)
            version = match[1] if match and result.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired):
            pass
        if not is_supported(version):
            blockers.append(
                "Kiro incompatível: exige CLI 2.20.1 ou mais novo com engine v2; não será usado agente padrão."
            )
    return {
        "platform": platform,
        "architecture": machine,
        "python_version": host.python_version(),
        "assistant": assistant,
        "assistant_version": version,
        "assistant_mode": mode,
        "diagnostics": diagnostics,
        "kiro_version": version if assistant == "kiro" else None,
        "engine": "v2" if assistant == "kiro" and is_supported(version) else None,
        "blockers": blockers,
        "platformHomologated": False,
    }

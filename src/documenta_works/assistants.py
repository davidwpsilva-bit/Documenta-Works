"""Global MCP and named agents; legacy workspace exports remain explicitly available."""

import hashlib
from functools import lru_cache
import subprocess
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import time
from .paths import atomic_json
from .profiles import PROMPT

ASSISTANTS = {
    "kiro": "Kiro CLI",
    "codex": "Codex CLI / aplicativo com workspace",
    "claude-code": "Claude Code",
    "claude-desktop": "Claude Desktop (orientações)",
}
BINARIES = {"kiro": "kiro-cli", "codex": "codex", "claude-code": "claude"}
TOOL_NAMES = ["find_documents", "list_clients", "inventory_status", "read_document", "search_context", "prepare_context_index"]

_ORIG_SHUTIL_WHICH = shutil.which
_LINUX_BINARY_CACHE: dict[str, tuple[str | None, float]] = {}
_LINUX_NEGATIVE_TTL = 15.0
_LOGIN_SHELL_PATH_CACHE: list[str] | None = None
_PRUNE_HOME_DIRS = frozenset({
    ".cache", ".git", ".hg", ".svn", "Trash", ".Trash", ".mozilla", ".thunderbird",
    ".steam", ".wine", ".var", "Videos", "Music", "Pictures", "Downloads",
    "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", ".tox",
    "venv", ".venv", ".venv-agent", ".gradle", ".m2",
})
_PRUNE_SYSTEM_DIRS = frozenset({
    "proc", "sys", "dev", "run", "tmp", "boot", "lost+found", "mnt", "media",
    "cdrom", "cache", "log", "docker", "containerd", "doc", "man", "locale",
    "icons", "fonts", "themes", "terminfo", "zoneinfo", "include", "src",
    "__pycache__", ".git",
})
_SKIP_ROOT_ENTRIES = frozenset({
    "proc", "sys", "dev", "run", "tmp", "boot", "etc", "var", "mnt", "media",
    "lost+found", "lib", "lib64", "lib32", "libx32", "root", "cdrom", "home",
    "opt", "usr", "bin", "sbin", "srv", "snap",
})


class IntegrationPreserved(ValueError):
    """Static, secret-free reason why existing host configuration was left untouched."""


KIRO_UNSUPPORTED = "versão do Kiro incompatível com a homologada"


def kiro_support(which=shutil.which, runner=None):
    """Single source for 'is this Kiro usable?': returns (reason_or_None, kiro_version)."""
    from .preflight import inspect_environment

    report = inspect_environment(which=which, runner=runner or subprocess.run)
    if report["blockers"]:
        return KIRO_UNSUPPORTED, None
    return None, report["kiro_version"]


def clear_binary_cache():
    """Clear cached Linux binary discovery results (useful in tests and forced re-checks)."""
    global _LOGIN_SHELL_PATH_CACHE
    _LINUX_BINARY_CACHE.clear()
    _LOGIN_SHELL_PATH_CACHE = None


def _is_executable(path: Path) -> bool:
    try:
        return path.is_file() and os.access(path, os.X_OK)
    except OSError:
        return False


def _version_sort_key(text: str):
    parts = re.findall(r"\d+|\D+", str(text))
    return tuple((1, int(p)) if p.isdigit() else (0, p) for p in parts)


def _login_shell_path_dirs(runner=subprocess.run) -> list[str]:
    global _LOGIN_SHELL_PATH_CACHE
    if _LOGIN_SHELL_PATH_CACHE is not None:
        return list(_LOGIN_SHELL_PATH_CACHE)
    dirs: list[str] = []
    seen: set[str] = set()
    shell_candidates = []
    env_shell = os.environ.get("SHELL")
    if env_shell and Path(env_shell).is_file():
        shell_candidates.append(env_shell)
    for fallback in ("/bin/bash", "/usr/bin/bash", "/bin/zsh", "/usr/bin/zsh", "/bin/sh"):
        if fallback not in shell_candidates and Path(fallback).is_file():
            shell_candidates.append(fallback)
    for shell in shell_candidates[:2]:
        try:
            res = runner(
                [shell, "-lc", 'printf "%s" "$PATH"'],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=2,
            )
            if res.returncode == 0 and res.stdout:
                for entry in res.stdout.strip().split(os.pathsep):
                    if entry and entry not in seen and Path(entry).is_dir():
                        seen.add(entry)
                        dirs.append(entry)
                if dirs:
                    break
        except (OSError, subprocess.TimeoutExpired, ValueError):
            continue
    _LOGIN_SHELL_PATH_CACHE = dirs
    return list(dirs)


def _sorted_glob_dirs(pattern_root: Path, relative_glob: str) -> list[Path]:
    try:
        if not pattern_root.is_dir():
            return []
        matches = [p for p in pattern_root.glob(relative_glob) if p.is_dir()]
    except OSError:
        return []
    matches.sort(key=lambda p: tuple(_version_sort_key(part) for part in p.parts), reverse=True)
    return matches


def _linux_known_candidate_dirs(
    binary: str, home: Path, *, include_system_dirs: bool = True
) -> list[Path]:
    dirs: list[Path] = [
        home / ".local/bin",
        home / "bin",
    ]
    if binary == "codex":
        dirs.append(home / ".codex/bin")
        dirs.extend(_sorted_glob_dirs(home / ".codex/packages/standalone/releases", "*"))
        dirs.extend(_sorted_glob_dirs(home / ".codex/packages/app-server-daemon/releases", "*"))
    elif binary == "claude":
        dirs.extend([
            home / ".claude/local",
            home / ".claude/local/node_modules/.bin",
            home / ".claude/bin",
        ])
    elif binary == "kiro-cli":
        dirs.extend([
            home / ".kiro/bin",
            home / ".local/share/kiro-cli/bin",
        ])
        if include_system_dirs:
            dirs.append(Path("/opt/kiro/bin"))

    nvm_root = Path(os.environ.get("NVM_DIR") or (home / ".nvm"))
    dirs.extend(_sorted_glob_dirs(nvm_root / "versions/node", "*/bin"))
    dirs.extend([
        home / ".fnm/current/bin",
        home / ".local/share/fnm/current/bin",
    ])
    dirs.extend(_sorted_glob_dirs(home / ".fnm/node-versions", "*/installation/bin"))
    dirs.extend(_sorted_glob_dirs(home / ".local/share/fnm/node-versions", "*/installation/bin"))
    dirs.append(home / ".volta/bin")
    dirs.extend(_sorted_glob_dirs(home / ".volta/tools/image/node", "*/bin"))
    dirs.extend([
        home / ".asdf/shims",
        home / ".local/share/mise/shims",
        home / ".mise/shims",
        home / ".nodenv/shims",
        home / ".n/bin",
    ])
    dirs.extend(_sorted_glob_dirs(home / ".asdf/installs/nodejs", "*/bin"))
    dirs.extend(_sorted_glob_dirs(home / ".local/share/mise/installs/node", "*/bin"))
    dirs.extend(_sorted_glob_dirs(home / ".nodenv/versions", "*/bin"))

    pnpm_home = os.environ.get("PNPM_HOME")
    if pnpm_home:
        dirs.append(Path(pnpm_home))
    dirs.extend([
        home / ".npm-global/bin",
        home / ".npm/bin",
        home / ".npm-packages/bin",
        home / ".local/share/npm/bin",
        home / "npm/bin",
        home / ".config/npm/bin",
        home / ".local/share/pnpm",
        home / ".pnpm-global/bin",
        home / ".yarn/bin",
        home / ".config/yarn/global/node_modules/.bin",
        home / ".bun/bin",
        home / ".cargo/bin",
        home / "go/bin",
        home / ".deno/bin",
        home / ".pixi/bin",
        home / ".rye/shims",
        home / ".nix-profile/bin",
        home / ".linuxbrew/bin",
        home / ".local/share/flatpak/exports/bin",
    ])
    if include_system_dirs:
        dirs.extend(_sorted_glob_dirs(Path("/usr/local/n/versions/node"), "*/bin"))
        dirs.extend([
            Path("/home/linuxbrew/.linuxbrew/bin"),
            Path("/nix/var/nix/profiles/default/bin"),
            Path("/usr/local/bin"),
            Path("/usr/local/sbin"),
            Path("/usr/bin"),
            Path("/bin"),
            Path("/snap/bin"),
            Path("/var/lib/flatpak/exports/bin"),
        ])
        user = os.environ.get("USER")
        if user:
            dirs.append(Path(f"/etc/profiles/per-user/{user}/bin"))
        dirs.extend(_sorted_glob_dirs(Path("/opt"), "*/bin"))
        dirs.extend(_sorted_glob_dirs(Path("/opt"), "*"))
    return dirs


def _walk_find_executables(
    targets: set[str],
    root: Path,
    *,
    max_depth: int,
    prune_names: frozenset[str],
    deadline: float,
    found: dict[str, str],
) -> None:
    remaining = targets - found.keys()
    if not remaining or time.monotonic() >= deadline or not root.is_dir():
        return
    base_depth = len(root.parts)
    try:
        for dirpath, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
            if not remaining or time.monotonic() >= deadline:
                return
            current = Path(dirpath)
            depth = len(current.parts) - base_depth
            if filenames:
                for name in list(remaining):
                    if name in filenames:
                        candidate = current / name
                        if _is_executable(candidate):
                            found[name] = str(candidate)
                            remaining.discard(name)
                if not remaining:
                    return
            if depth >= max_depth:
                dirnames[:] = []
                continue
            kept = []
            for d in dirnames:
                if d in prune_names:
                    continue
                if current.name == "node_modules" and d != ".bin":
                    continue
                if d == "node_modules" and depth >= max_depth - 1:
                    continue
                kept.append(d)
            dirnames[:] = kept
    except OSError:
        return


def _ensure_dir_in_path(binary_path: str) -> None:
    parent = str(Path(binary_path).parent)
    if not parent:
        return
    current = os.environ.get("PATH", "")
    parts = [p for p in current.split(os.pathsep) if p] if current else []
    if parent in parts:
        return
    if _is_executable(Path(parent) / "node"):
        parts.insert(0, parent)
    else:
        parts.append(parent)
    os.environ["PATH"] = os.pathsep.join(parts)


def _scan_linux_binaries(
    targets: set[str],
    *,
    home: Path | None = None,
    system_roots: list[Path] | None = None,
    include_login_shell: bool = True,
    max_scan_seconds: float = 2.5,
) -> dict[str, str | None]:
    """Search Linux broadly for one or more executables in a single bounded pass."""
    resolved_home = home or Path.home()
    found: dict[str, str] = {}
    remaining = set(targets)

    # 1. Login shell PATH (picks up custom ~/.profile, ~/.bash_profile, ~/.zprofile, Nix, etc.)
    if include_login_shell and remaining:
        for entry in _login_shell_path_dirs():
            for name in list(remaining):
                candidate = Path(entry) / name
                if _is_executable(candidate):
                    found[name] = str(candidate)
                    remaining.discard(name)
            if not remaining:
                break

    # 2. Known user/system/version-manager directories
    if remaining:
        for name in list(remaining):
            seen_dirs: set[str] = set()
            for directory in _linux_known_candidate_dirs(
                name, resolved_home, include_system_dirs=(system_roots is None)
            ):
                key = str(directory)
                if key in seen_dirs:
                    continue
                seen_dirs.add(key)
                candidate = directory / name
                if _is_executable(candidate):
                    found[name] = str(candidate)
                    remaining.discard(name)
                    break

    # 3. Single bounded deep filesystem walk across home + system/custom Linux install roots
    if remaining:
        deadline = time.monotonic() + max_scan_seconds
        _walk_find_executables(
            remaining,
            resolved_home,
            max_depth=6,
            prune_names=_PRUNE_HOME_DIRS,
            deadline=deadline,
            found=found,
        )
        remaining -= found.keys()

        if remaining and time.monotonic() < deadline:
            if system_roots is None:
                roots = [
                    Path("/opt"),
                    Path("/usr/local"),
                    Path("/srv"),
                    Path("/snap"),
                    Path("/home/linuxbrew"),
                    Path("/var/lib/snapd/snap"),
                    Path("/usr/lib"),
                    Path("/usr/share"),
                ]
                try:
                    for entry in sorted(Path("/").iterdir(), key=lambda p: p.name):
                        if entry.name in _SKIP_ROOT_ENTRIES or entry.is_symlink() or not entry.is_dir():
                            continue
                        roots.append(entry)
                except OSError:
                    pass
            else:
                roots = list(system_roots)

            for root in roots:
                if not remaining or time.monotonic() >= deadline:
                    break
                _walk_find_executables(
                    remaining,
                    root,
                    max_depth=5,
                    prune_names=_PRUNE_SYSTEM_DIRS,
                    deadline=deadline,
                    found=found,
                )
                remaining -= found.keys()

    return {name: found.get(name) for name in targets}


def resolve_linux_binary(
    binary: str,
    *,
    home: Path | None = None,
    system_roots: list[Path] | None = None,
    include_login_shell: bool = True,
    max_scan_seconds: float = 2.5,
) -> str | None:
    """Search Linux broadly (login shell PATH, version managers, known dirs, and bounded FS walk)."""
    return _scan_linux_binaries(
        {binary},
        home=home,
        system_roots=system_roots,
        include_login_shell=include_login_shell,
        max_scan_seconds=max_scan_seconds,
    ).get(binary)


def resolve_binary(binary, which=shutil.which):
    found = which(binary)
    if found:
        return found
    if sys.platform == "win32":
        home = Path.home()
        local = Path(os.environ.get("LOCALAPPDATA", home / "AppData/Local"))
        candidates = []
        if binary == "codex":
            candidates += [local / "Programs/OpenAI/Codex/bin/codex.exe"]
        if binary == "claude":
            candidates += [home / ".local/bin/claude.exe"]
        if binary in {"codex", "claude"}:
            roaming = Path(os.environ.get("APPDATA", home / "AppData/Roaming"))
            candidates += [roaming / ("npm/" + binary + ".cmd")]
        return next((str(p) for p in candidates if p.is_file()), None)
    if sys.platform.startswith("linux") and which is _ORIG_SHUTIL_WHICH:
        now = time.monotonic()
        cached = _LINUX_BINARY_CACHE.get(binary)
        if cached is not None:
            cached_path, ts = cached
            if cached_path is not None and _is_executable(Path(cached_path)):
                _ensure_dir_in_path(cached_path)
                return cached_path
            if cached_path is None and (now - ts) < _LINUX_NEGATIVE_TTL:
                return None
        targets = set(BINARIES.values()) if binary in BINARIES.values() else {binary}
        scanned = _scan_linux_binaries(targets)
        ts = time.monotonic()
        for name, path in scanned.items():
            _LINUX_BINARY_CACHE[name] = (path, ts)
            if path:
                _ensure_dir_in_path(path)
        return scanned.get(binary)
    return None


def inspect_codex_desktop(runner):
    # Current-user package query only: no admin, no install, no all-users scan.
    if sys.platform != "win32":
        return None
    try:
        result = runner(
            [
                "powershell.exe",
                "-NoLogo",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "Get-AppxPackage -Name OpenAI.Codex -ErrorAction Stop | Select-Object Name,Version,InstallLocation | ConvertTo-Json -Compress",
            ],
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        data = json.loads(result.stdout) if result.returncode == 0 else None
        if (
            isinstance(data, dict)
            and data.get("Name") == "OpenAI.Codex"
            and isinstance(data.get("Version"), str)
        ):
            result = {"version": data["Version"]}
            location = data.get("InstallLocation")
            if isinstance(location, str) and location:
                candidate = Path(location) / "app" / "resources" / "codex.exe"
                if candidate.is_absolute() and candidate.is_file():
                    result["cliPath"] = str(candidate)
            return result
    except (OSError, subprocess.TimeoutExpired, ValueError):
        pass
    return None


@lru_cache(maxsize=1)
def codex_desktop():
    return inspect_codex_desktop(subprocess.run)


def detect_assistants(which=shutil.which):
    found = {key: bool(resolve_binary(binary, which)) for key, binary in BINARIES.items()}
    if not found["codex"] and sys.platform == "win32":
        found["codex"] = bool(codex_desktop())
    return found


def auto_integrate(paths, python=None, which=shutil.which, runner=None):
    """Prepare global entries for every detected host; preserve personal entries and never login."""
    python = Path(python or sys.executable)
    detected = detect_assistants(which)
    result = {
        "prepared": {},
        "missing": [],
        "errors": {},
        "warnings": {},
        "hostSessionVerified": False,
    }
    for assistant, available in detected.items():
        if not available:
            result["missing"].append(assistant)
            continue
        try:
            if assistant == "kiro":
                problem, kiro_version = kiro_support(which, runner)
                if problem:
                    from .global_integration import diagnose_global

                    diagnosis = diagnose_global("kiro", paths)
                    if diagnosis["state"] == "broken":
                        raise IntegrationPreserved(diagnosis["reason"])
                    # Same classification as doctor: unsupported and never integrated is
                    # informational, not a pending integration.
                    result["warnings"][assistant] = (
                        "Kiro detectado, mas não integrado: " + problem + ". Informativo."
                    )
                    continue
                from .global_integration import install_global

                result["prepared"][assistant] = install_global(
                    "kiro", paths, python, kiro_version=kiro_version
                )
            else:
                result["prepared"][assistant] = prepare_integration(assistant, paths, python)
        except IntegrationPreserved as error:
            result["errors"][assistant] = "Configuração preservada: " + str(error) + "."
        except (ValueError, RuntimeError, OSError):
            result["errors"][assistant] = (
                "Configuração preservada; confira versão, permissões ou arquivos alterados."
            )
    return result


def integration_pending(result):
    """True only for a really pending/broken integration (exit code 2 of auto-install)."""
    if result["errors"] or result.get("shortcut_error"):
        return True
    return not result["prepared"] and not result.get("warnings")


def _check_owned(path):
    marker = path.with_suffix(".owned")
    if (
        path.is_symlink()
        or marker.is_symlink()
        or any(parent.is_symlink() for parent in path.parents)
    ):
        raise IntegrationPreserved("caminho simbólico recusado")
    if path.exists():
        try:
            own = json.loads(marker.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            raise IntegrationPreserved(
                "arquivo do agente existente sem marcador de propriedade (arquivo pessoal)"
            ) from None
        if (
            own.get("owner") != "documenta-works"
            or own.get("sha256") != hashlib.sha256(path.read_bytes()).hexdigest()
        ):
            raise IntegrationPreserved("arquivo do agente alterado desde a instalação")


def write_owned_text(path, text):
    _check_owned(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, name = tempfile.mkstemp(prefix=".dw-export-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as file:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        os.replace(name, path)
        atomic_json(
            path.with_suffix(".owned"),
            {"owner": "documenta-works", "sha256": hashlib.sha256(path.read_bytes()).hexdigest()},
        )
    finally:
        if os.path.exists(name):
            os.unlink(name)


def remove_integration_exports(paths, only=None):
    removed = []
    preserved = []
    expected = {
        "kiro": [".kiro/agents/documenta-works.json"],
        "codex": [".codex/config.toml", "AGENTS.md", "GUIA-INSTALACAO.md"],
        "claude-code": [".mcp.json", "CLAUDE.md", "GUIA-INSTALACAO.md"],
        "claude-desktop": ["claude_desktop_config.fragment.json", "GUIA-INSTALACAO.md"],
    }
    for assistant, names in expected.items():
        if only is not None and assistant not in only:
            continue
        for name in names:
            path = (
                paths.config
                / ("workspace" if assistant == "kiro" else "workspace-" + assistant)
                / name
            )
            if not path.exists() and not path.is_symlink():
                continue
            label = assistant + "/" + name
            try:
                _check_owned(path)
                path.unlink()
                path.with_suffix(".owned").unlink(missing_ok=True)
                removed.append(label)
            except (OSError, ValueError):
                preserved.append(label)
    return {"removed": removed, "preserved": preserved}


def prepare_workspace_integration(assistant, paths, python=None):
    if assistant not in {"codex", "claude-code", "claude-desktop"}:
        raise ValueError("Use o configurador de perfil Kiro ou escolha uma IA suportada.")
    python = Path(python or sys.executable)
    workspace = paths.config / ("workspace-" + assistant)
    config = paths.config / "config.json"
    args = ["-I", "-m", "documenta_works.bootstrap", "mcp", "--config", str(config)]
    prompt = PROMPT.replace("modelo Kiro", "modelo da IA escolhida")
    guide = f"# Documenta Works na sua IA — {ASSISTANTS[assistant]}\n\nVocê mantém seu login e assinatura existentes. O Documenta Works fornece um conector MCP local; não inclui uma assinatura de IA. Perguntas e resultados selecionados podem ser enviados ao provedor e consumir créditos do seu plano.\n\nWorkspace preparado: `{workspace}`\n\nAntes: execute `documenta-works doctor --online` e `documenta-works sync` com sua conta Google conectada. Nenhum token Google deve ser colado na IA.\n\n"
    outputs = {}
    if assistant == "codex":
        target = workspace / ".codex/config.toml"
        table = {
            "command": str(python),
            "args": args,
            "enabled": True,
            "required": True,
            "enabled_tools": TOOL_NAMES,
            "startup_timeout_sec": 20,
            "tool_timeout_sec": 120,
        }

        def toml(value):
            return json.dumps(value, ensure_ascii=False)

        content = (
            "[mcp_servers.documenta_works]\n"
            + "\n".join(key + " = " + toml(value) for key, value in table.items())
            + "\n"
        )
        # JSON scalars/lists used here have the same syntax as TOML basic values.
        import tomllib

        tomllib.loads(content)
        outputs[target] = content
        outputs[workspace / "AGENTS.md"] = prompt + "\n"
        guide += "1. Abra este workspace no Codex ou, no terminal, entre nessa pasta e execute `codex`.\n2. Revise e aceite a confiança desta pasta somente se reconhecer o pacote aprovado. O Codex só carrega configuração de projeto confiável.\n3. Confira `/mcp`: documenta_works deve conectar e mostrar find_documents, list_clients, inventory_status, read_document e search_context. Não prossiga com resultados se houver erro de conexão.\n4. Pergunte: Onde encontro o kickoff de <cliente da sua pasta>? Confira título, caminho, data e link.\n\nO instalador não modifica ~/.codex/config.toml nem aprova a pasta automaticamente. Outros MCPs/ferramentas já configurados no Codex seguem as políticas do seu aplicativo; este export não é um sandbox exclusivo de ferramentas. A allowlist restringe somente o servidor documenta_works.\n\nFonte: https://developers.openai.com/codex/mcp/\n"
    else:
        target = workspace / (
            ".mcp.json" if assistant == "claude-code" else "claude_desktop_config.fragment.json"
        )
        content = (
            json.dumps(
                {"mcpServers": {"documenta_works": {"command": str(python), "args": args}}},
                ensure_ascii=False,
                indent=2,
            )
            + "\n"
        )
        outputs[target] = content
        if assistant == "claude-code":
            outputs[workspace / "CLAUDE.md"] = prompt + "\n"
            guide += "1. Abra este workspace no Claude Code (execute `claude` nesta pasta).\n2. Revise a confiança do projeto e aprove o MCP local no diálogo do próprio Claude Code. Nenhuma aprovação é preenchida pelo instalador.\n3. Confira `/mcp` e confirme as três ferramentas do documenta_works antes da primeira busca.\n4. Faça uma pergunta de teste com um cliente autorizado e confira a fonte.\n\nPara uma sessão limitada a este arquivo MCP, o Claude Code documenta --strict-mcp-config e --mcp-config. A disponibilidade depende da versão instalada; não são executados automaticamente nesta candidata. Outros recursos do aplicativo continuam sob a política corporativa.\n\nFonte: https://code.claude.com/docs/en/mcp\n"
        else:
            guide += "1. No Claude Desktop, abra Settings > Desktop app > Extensions/Manage e confira com a TI a instalação de uma extensão customizada aprovada.\n2. O fragmento JSON nesta pasta descreve o servidor para a TI; não é uma extensão .mcpb e não pode ser importado como se fosse uma. Nenhuma configuração do Desktop foi alterada. A extensão/integração final ainda deve ser preparada e aprovada pela TI.\n3. Use runtime no mesmo sistema do aplicativo: não copie um caminho Python Linux/WSL para o Claude Desktop Windows. A ponte WSL → Desktop não foi implementada/homologada.\n4. Depois da instalação aprovada, confira as três ferramentas nas configurações do aplicativo e faça uma busca autorizada.\n\nEsta opção fornece orientação, não anuncia integração Desktop instalada.\n\nFonte: https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop\n"
    guide += "\nEstado: arquivos preparados; sessão do provedor NÃO homologada por este export. O MCP verifica acesso atual ao Drive. Para perguntas por assunto use search_context; para título conhecido use find_documents. Aprofunde com read_document e responda com o link da fonte. A leitura exige consentimento Google Docs; não altera arquivos nem comprova validade de contratos.\n"
    guide += "\nRegistro: cada chamada MCP cria JSON local em logs/requests por usuário, sem argumentos ou respostas. Guarde o audit.requestId retornado. Pedidos fora do MCP com terminal autorizado: documenta-works record-request --operation other --outcome ok (ou pending/failed/cancelled). Esses registros são autorrelatos. Consulte AGENTS.md/CLAUDE.md do pacote para pedidos antes da instalação. Não habilite shell para contornar permissões.\n"
    outputs[workspace / "GUIA-INSTALACAO.md"] = guide
    for path in outputs:
        _check_owned(path)
    for path, text in outputs.items():
        write_owned_text(path, text)
    return {
        "assistant": assistant,
        "workspace": str(workspace),
        "mcpConfig": str(target),
        "guide": str(workspace / "GUIA-INSTALACAO.md"),
        "status": "prepared",
        "hostSessionVerified": False,
    }


def prepare_integration(assistant, paths, python=None, scope="user"):
    """Public default is user-global. Legacy workspace export remains explicit."""
    if scope == "workspace" or assistant == "claude-desktop":
        return prepare_workspace_integration(assistant, paths, python)
    if scope != "user":
        raise ValueError("Escopo de integração desconhecido.")
    from .global_integration import install_global

    result = install_global(assistant, paths, python)
    result["legacyCleanup"] = remove_integration_exports(paths, only={assistant})
    return result

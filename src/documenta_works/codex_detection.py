"""Native CLI, desktop fallback, then WSL diagnosis; never bridge runtimes implicitly."""

import subprocess
from . import assistants
from .wsl_probe import codex_version, probe_codex


def inspect_codex(platform, runner, which):
    binary = assistants.resolve_binary("codex", which)
    details = {
        "native": {"status": "not_found"},
        "desktop": "not_checked",
        "wsl": {"status": "not_checked", "installations": []},
    }
    native = details["native"]
    if binary:
        try:
            response = runner([binary, "--version"], capture_output=True, text=True, timeout=5)
            version = codex_version(response.stdout) if response.returncode == 0 else None
            native.update(status="available" if version else "failed", exitCode=response.returncode)
            if version:
                return {"mode": "cli", "version": version, "diagnostics": details, "blockers": []}
        except (OSError, subprocess.TimeoutExpired):
            native["status"] = "unverified"
    if platform == "windows":
        desktop = assistants.codex_desktop()
        details["desktop"] = "available" if desktop else "not_found"
        if desktop:
            return {
                "mode": "desktop",
                "version": desktop["version"],
                "diagnostics": details,
                "blockers": [],
            }
        details["wsl"] = probe_codex(runner=runner, which=which)
        if details["wsl"]["installations"]:
            names = ", ".join(item["distribution"] for item in details["wsl"]["installations"])
            blocker = (
                "Codex encontrado no WSL ("
                + names
                + "), mas este instalador está no Windows. Abra o WSL e execute bash install.sh --web na pasta do pacote para usar esse ambiente, com seu próprio cofre e configuração. Nenhuma ponte Windows/WSL foi ativada."
            )
        else:
            code = native.get("exitCode")
            reason = f" (código {code})" if code is not None else ""
            blocker = (
                "Codex nativo não validado"
                + reason
                + "; o aplicativo Windows também não foi confirmado. "
            )
            if details["wsl"]["status"] == "unverified":
                blocker += "Não foi possível concluir a verificação do WSL."
            elif details["wsl"]["truncated"]:
                blocker += "WSL parcialmente verificado (limite de quatro distribuições); Codex não confirmado nessa amostra."
            else:
                blocker += (
                    "Codex não confirmado nas distribuições WSL verificadas ou WSL indisponível."
                )
            blocker += " Confira a instalação no ambiente em que deseja usar o MCP."
    else:
        blocker = (
            "Codex não validado neste Linux/WSL. Confira a instalação no mesmo ambiente do MCP."
        )
    return {"mode": "cli", "version": None, "diagnostics": details, "blockers": [blocker]}

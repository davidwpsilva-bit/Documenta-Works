"""Assemble development installer, wheel and checksums from an allowlist. No publish/sign."""

from pathlib import Path
import hashlib
import json
import shutil


def build_bundle(root, output, wheel, oauth_client=None):
    output = Path(output)
    if output.exists():
        raise ValueError("Choose a new staging directory")
    output.mkdir(parents=True)
    shutil.copyfile(
        Path(root) / "src/documenta_works/desktop_oauth.py", output / "desktop_oauth.py"
    )
    shutil.copyfile(
        Path(root) / "scripts/prepare_company_package.py", output / "prepare_company_package.py"
    )
    shutil.copyfile(
        Path(root) / "src/documenta_works/browser_launcher.py", output / "browser_launcher.py"
    )
    shutil.copyfile(Path(root) / "docs/INSTRUCOES-PARA-IA.md", output / "INSTRUCOES-PARA-IA.md")
    shutil.copyfile(Path(root) / "docs/AJUDA-PARA-IA.md", output / "AJUDA-PARA-IA.md")
    (output / "wheels").mkdir()
    shutil.copyfile(wheel, output / "wheels" / Path(wheel).name)
    for name in ("AGENTS.md", "CLAUDE.md"):
        shutil.copyfile(Path(root) / "docs/AGENTS-INSTALADOR.md", output / name)
    for name in (
        "install.sh",
        "Install-DocumentaWorks.ps1",
        "bootstrap_install.py",
        "installer_ui.py",
        "Abrir-Configuracao.ps1",
        "Abrir-Configuracao.cmd",
        "Instalar-Com-Tela.cmd",
        "installer_gui.pyw",
        "abrir-configuracao.sh",
    ):
        shutil.copyfile(Path(root) / "scripts" / name, output / name)
    shutil.copyfile(Path(root) / "packaging/agent/requirements.lock", output / "requirements.lock")
    shutil.copyfile(Path(root) / "docs/instalacao-automatica-mcp.md", output / "LEIA-ME.md")
    shutil.copyfile(
        Path(root) / "docs/instalacao-documenta-works.md", output / "instalacao-documenta-works.md"
    )
    shutil.copyfile(
        Path(root) / "docs/integracao-ia-existente.md", output / "integracao-ia-existente.md"
    )
    shutil.copyfile(
        Path(root) / "docs/instalacao-automatica-mcp.md", output / "instalacao-automatica-mcp.md"
    )
    shutil.copyfile(
        Path(root) / "docs/AUTOMATIZAR-INSTALACAO-OAUTH.md",
        output / "AUTOMATIZAR-INSTALACAO-OAUTH.md",
    )
    shutil.copyfile(
        Path(root) / "docs/GUIA-TI-CONFIGURAR-OAUTH-GOOGLE.md",
        output / "GUIA-TI-CONFIGURAR-OAUTH-GOOGLE.md",
    )
    if oauth_client is not None:
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "desktop_oauth_build", Path(root) / "src/documenta_works/desktop_oauth.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        config = module.read_client(oauth_client)
        (output / "oauth").mkdir(mode=0o700)
        target = output / "oauth/google-oauth-client.json"
        target.write_text(json.dumps(config), encoding="utf-8")
        target.chmod(0o600)
    checks = {
        p.relative_to(output).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in output.rglob("*")
        if p.is_file()
    }
    (output / "checksums.json").write_text(json.dumps(checks, indent=2), encoding="utf-8")
    return output


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output")
    parser.add_argument("wheel")
    parser.add_argument("--oauth-client")
    args = parser.parse_args()
    build_bundle(Path(__file__).resolve().parents[1], args.output, args.wheel, args.oauth_client)

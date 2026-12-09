"""TI utility: include an approved Desktop client, never user tokens, in a new ZIP."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import zipfile


def prepare(oauth_file, output, source=None):
    source = Path(source or Path(__file__).resolve().parent)
    checks = json.loads((source / "checksums.json").read_text(encoding="utf-8"))
    if not {
        "AGENTS.md",
        "CLAUDE.md",
        "bootstrap_install.py",
        "desktop_oauth.py",
        "prepare_company_package.py",
    }.issubset(checks):
        raise ValueError("Pacote de origem incompleto.")
    payload = {}
    for name, digest in checks.items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts or "\\" in name:
            raise ValueError("Nome inválido no pacote.")
        file = source / relative
        if file.is_symlink() or any(p.is_symlink() for p in file.parents):
            raise ValueError("Arquivo simbólico recusado.")
        content = file.read_bytes()
        if hashlib.sha256(content).hexdigest() != digest:
            raise ValueError("Integridade do pacote de origem inválida.")
        payload[name] = content
    spec = importlib.util.spec_from_file_location(
        "desktop_client_package", source / "desktop_oauth.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    config = module.read_client(oauth_file)
    payload["oauth/google-oauth-client.json"] = json.dumps(config).encode("utf-8")
    checks = {name: hashlib.sha256(value).hexdigest() for name, value in payload.items()}
    payload["checksums.json"] = json.dumps(checks, indent=2).encode("utf-8")
    output = Path(output)
    if output.is_symlink() or any(p.is_symlink() for p in output.parents):
        raise ValueError("Destino simbólico recusado.")
    output.parent.mkdir(parents=True, exist_ok=True)
    handle = output.open("xb")  # Existing packages are never replaced.
    try:
        with handle, zipfile.ZipFile(handle, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, value in payload.items():
                archive.writestr(name, value)
    except BaseException:
        output.unlink(missing_ok=True)
        raise
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oauth-client", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        target = prepare(args.oauth_client, args.output)
        print(
            f"Pacote corporativo criado: {target}. Inclui configuração Desktop; não inclui login ou tokens de usuários."
        )
        return 0
    except Exception:
        print(
            "Pacote não criado. Confira configuração Desktop aprovada, integridade da origem e destino novo. Nenhuma credencial foi exibida."
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

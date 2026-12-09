"""Stable entry point: authenticated version dispatch and conservative cleanup."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
from .paths import resolve_paths, atomic_json


def _receipt(paths, version):
    return paths.releases / "receipts" / (version + ".json")


def install_update(package, manifest_file, signature_file, trusted_key_file, paths):
    from .paths import operation_lock

    with operation_lock(paths.releases / ".update.lock"):
        return _install_update(package, manifest_file, signature_file, trusted_key_file, paths)


def _install_update(package, manifest_file, signature_file, trusted_key_file, paths):
    from .release import activate_release, verify_release, ReleaseError, _version
    from . import __version__

    manifest = json.loads(Path(manifest_file).read_text(encoding="utf-8"))
    signature = Path(signature_file).read_bytes()
    key = Path(trusted_key_file).read_bytes()
    verify_release(package, manifest, signature, key)
    if _version(manifest["version"]) < _version(__version__):
        raise ReleaseError("Downgrade recusado.")
    # Receipts are immutable per version. A rejected replacement must never
    # invalidate the receipt referenced by the current pointer.
    receipt_path = _receipt(paths, manifest["version"])
    if receipt_path.exists():
        previous = json.loads(receipt_path.read_text(encoding="utf-8"))
        if previous.get("manifest") != manifest or previous.get("trusted_key") != key.hex():
            raise ReleaseError("Versão já registrada com conteúdo ou chave diferente.")
    else:
        atomic_json(
            receipt_path,
            {"manifest": manifest, "signature": signature.hex(), "trusted_key": key.hex()},
        )

    def validate(staged):
        # Trusted code only. No OAuth, model, personal config or online diagnostics.
        code = "import sys; sys.path.insert(0,sys.argv[1]); from documenta_works.catalog import normalize; from documenta_works.cli import main; from documenta_works.mcp_server import create_server; assert normalize('Teste')=='teste'; assert {t.name for t in create_server()._tool_manager.list_tools()} in ({'find_documents','list_clients','inventory_status'},{'find_documents','list_clients','inventory_status','read_document'},{'find_documents','list_clients','inventory_status','read_document','search_context'},{'find_documents','list_clients','inventory_status','read_document','search_context','prepare_context_index'})"
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-c", code, str(staged)], capture_output=True, timeout=20
        )
        return result.returncode == 0

    return activate_release(
        package, manifest, signature, key, releases=paths.releases, validate=validate
    )


def active_release(paths):
    from .release import (
        verify_manifest,
        _verify_tree,
        _no_symlinks,
        _version,
        canonical_manifest,
        ReleaseError,
    )

    pointer = paths.releases / "current.json"
    if not pointer.exists():
        return None
    _no_symlinks(pointer)
    current = json.loads(pointer.read_text(encoding="utf-8"))
    _version(current["version"])
    receipt = json.loads(_receipt(paths, current["version"]).read_text(encoding="utf-8"))
    manifest = receipt["manifest"]
    verify_manifest(
        manifest, bytes.fromhex(receipt["signature"]), bytes.fromhex(receipt["trusted_key"])
    )
    if (
        hashlib.sha256(canonical_manifest(manifest)).hexdigest() != current["manifest_sha256"]
        or manifest["version"] != current["version"]
    ):
        raise ReleaseError("Ponteiro não autenticado.")
    directory = paths.releases / current["version"]
    _no_symlinks(directory)
    _verify_tree(directory, manifest)
    return directory


def uninstall_owned(paths):
    from .profiles import _digest
    from .assistants import remove_integration_exports

    from .global_integration import remove_globals
    from .shortcuts import remove_shortcuts

    exports = remove_integration_exports(paths)
    for other in (remove_globals(paths), remove_shortcuts(paths)):
        exports["removed"].extend(other["removed"])
        exports["preserved"].extend(other["preserved"])
    removed = exports["removed"]
    preserved = exports["preserved"]
    profile = paths.config / "workspace/.kiro/agents/documenta-works.json"
    marker = profile.with_suffix(".owned")
    if profile.exists():
        try:
            own = json.loads(marker.read_text(encoding="utf-8"))
            if (
                profile.is_symlink()
                or own.get("owner") != "documenta-works"
                or own.get("sha256") != _digest(profile)
            ):
                raise ValueError()
            profile.unlink()
            marker.unlink()
            removed.append("perfil local próprio")
        except Exception:
            preserved.append("perfil alterado ou não pertencente à instalação")
    install = paths.config / "install.json"
    if install.exists():
        try:
            own = json.loads(install.read_text(encoding="utf-8"))
            launcher = paths.launcher
            if (
                launcher.is_file()
                and not launcher.is_symlink()
                and own.get("owner") == "documenta-works"
                and own.get("launcher_sha256") == _digest(launcher)
            ):
                launcher.unlink()
                removed.append("lançador próprio")
        except Exception:
            preserved.append("lançador não verificado")
    return {
        "removed": removed,
        "preserved": preserved,
        "dataRemoved": False,
        "credentialsRemoved": False,
        "remoteAuthorizationRevoked": False,
        "runtimeRetained": "O runtime é preservado enquanto este processo está em uso. A TI pode removê-lo depois de fechar os processos; não apaga inventários ou cofre.",
    }


def main():
    mode = "mcp" if len(sys.argv) > 1 and sys.argv[1] == "mcp" else "cli"
    args = sys.argv[2:] if mode == "mcp" else sys.argv[1:]
    try:
        active = active_release(resolve_paths())
        if active:
            # A new process avoids mixed modules from old and new release.
            code = (
                "import sys; sys.path.insert(0,sys.argv.pop(1)); from documenta_works."
                + ("mcp_server" if mode == "mcp" else "cli")
                + " import main; raise SystemExit(main())"
            )
            raise SystemExit(
                subprocess.call([sys.executable, "-I", "-B", "-c", code, str(active), *args])
            )
    except SystemExit:
        raise
    except Exception:
        print(
            "Release ativa inválida; inicialização bloqueada. Solicite reparo à TI.",
            file=sys.stderr,
        )
        raise SystemExit(1)
    if mode == "mcp":
        from .mcp_server import main as run

        sys.argv = [sys.argv[0], *args]
        run()
    else:
        from .cli import main as run

        raise SystemExit(run(args))


if __name__ == "__main__":
    main()


def mcp_main():
    sys.argv.insert(1, "mcp")
    return main()

"""Reviewed local bundle installer. No downloads/execution before explicit consent.

Bundle origin must be approved out of band by TI. SHA-256 here detects corruption,
not publisher identity. Corporate signing/distribution remains a release gate.
"""

import hashlib
import json
import os
import re
import shutil
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import time
import venv
import webbrowser
from urllib.parse import urlsplit
from contextlib import contextmanager, nullcontext

VERSION = "0.6.17"


def open_browser(url):
    # The bundled helper is hashed with all other installer files. A source-tree
    # bootstrap without the copied helper keeps the system browser fallback.
    helper = Path(__file__).resolve().with_name("browser_launcher.py")
    if helper.is_file():
        import importlib.util

        spec = importlib.util.spec_from_file_location("dw_installer_browser", helper)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.open_browser(url)
    return webbrowser.open(url)


class InstallerError(ValueError):
    """User-facing installer message containing no provider output or secrets."""


class InstallerBusy(InstallerError, RuntimeError):
    pass


@contextmanager
def install_lock(config):
    lock = config / ".install.lock"
    no_symlinks(lock)
    config.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise InstallerBusy(
            "Outra instalação está em andamento; se interrompida, solicite revisão do lock à TI."
        ) from None
    try:
        with os.fdopen(fd, "w") as handle:
            handle.write("active")
        yield
    finally:
        lock.unlink(missing_ok=True)


def version_tuple(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d+\.\d+\.\d+", value):
        raise InstallerError("Versão da instalação inválida; solicite revisão à TI.")
    return tuple(int(part) for part in value.split("."))


def no_symlinks(path):
    if path.is_symlink() or any(p.is_symlink() for p in path.parents):
        raise InstallerError("Caminho simbólico recusado.")


def existing_install(ownfile, launcher, base):
    for path in (ownfile, launcher, base):
        no_symlinks(path)
    own = json.loads(ownfile.read_text(encoding="utf-8")) if ownfile.exists() else {}
    if ownfile.exists():
        if own.get("owner") != "documenta-works":
            raise InstallerError("Registro pessoal existente; preservado.")
        version_tuple(own.get("version"))
        runtime = Path(own.get("runtime", ""))
        no_symlinks(runtime)
        if not runtime.is_absolute() or runtime.parent != base / "runtimes":
            raise InstallerError("Runtime registrado fora da instalação; preservado.")
        marker = runtime / ".documenta-owned"
        no_symlinks(marker)
        if not marker.is_file() or marker.read_text() != "documenta-works:" + own["version"]:
            raise InstallerError("Runtime registrado não verificado; solicite reparo à TI.")
    if launcher.exists() and (
        own.get("owner") != "documenta-works"
        or own.get("launcher_sha256") != hashlib.sha256(launcher.read_bytes()).hexdigest()
    ):
        raise InstallerError("Lançador pessoal existente ou alterado; preservado.")
    return own


def write_receipt(path, value):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, name = tempfile.mkstemp(prefix=".dw-install-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(value, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def assert_owned_runtime(runtime):
    if runtime.is_symlink() or any(p.is_symlink() for p in runtime.parents):
        raise InstallerError("Caminho simbólico recusado.")
    if runtime.exists() and (
        not (runtime / ".documenta-owned").is_file()
        or (runtime / ".documenta-owned").read_text() != f"documenta-works:{VERSION}"
    ):
        raise InstallerError("Runtime existente não pertence a esta instalação; preservado.")


def verify_bundle(bundle):
    checksums_path = bundle / "checksums.json"
    if not checksums_path.is_file():
        raise InstallerError(
            "Arquivos do instalador não encontrados. Extraia o arquivo ZIP antes de abrir o instalador."
        )
    checks = json.loads(checksums_path.read_text(encoding="utf-8"))
    for name, digest in checks.items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts or "\\" in name:
            raise InstallerError("Pacote inválido.")
        target = bundle / path
        if not target.is_file():
            raise InstallerError(
                "Pacote incompleto. Extraia toda a pasta do ZIP antes de executar o instalador."
            )
        if target.is_symlink() or hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise InstallerError("Integridade do pacote inválida.")
    oauth_file = bundle / "oauth/google-oauth-client.json"
    if (
        oauth_file.exists() or oauth_file.is_symlink()
    ) and "oauth/google-oauth-client.json" not in checks:
        raise InstallerError(
            "Configuração OAuth fora do manifesto; use o preparador corporativo da TI."
        )
    wheels = list((bundle / "wheels").glob(f"documenta_works-{VERSION}-*.whl"))
    if (
        len(wheels) != 1
        or wheels[0].relative_to(bundle).as_posix() not in checks
        or "requirements.lock" not in checks
        or not {"AGENTS.md", "CLAUDE.md"}.issubset(checks)
    ):
        raise InstallerError("Bundle incompleto; solicite o pacote aprovado à TI.")
    return wheels[0]


def write_launcher(launcher, payload, windows):
    launcher.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, name = tempfile.mkstemp(prefix=".dw-launcher-", dir=launcher.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        if not windows:
            os.chmod(name, 0o700)
        os.replace(name, launcher)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def stage(progress, index, message=None):
    if progress:
        progress.step(index, message)


def native_options(progress, capture=False):
    if not progress or not hasattr(progress, "on_url"):
        return {}
    options = {
        "stdin": subprocess.DEVNULL,
        "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0),
    }
    if not capture:
        options.update(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return options


def prepare_runtime(parent, wheel, bundle, windows, output_fn, progress=None):
    """Only the new, unactivated directory may be removed on preparation failure."""
    no_symlinks(parent)
    parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    runtime = Path(tempfile.mkdtemp(prefix=VERSION + "-", dir=parent))
    try:
        stage(progress, 2, "Criando ambiente isolado. Aguarde...")
        (runtime / ".documenta-owned").write_text(f"documenta-works:{VERSION}")
        venv.EnvBuilder(with_pip=True, clear=False).create(runtime)
        python = runtime / ("Scripts/python.exe" if windows else "bin/python")
        stage(progress, 3, "Baixando e instalando dependências do PyPI. Aguarde...")
        subprocess.run(
            [
                str(python),
                "-m",
                "pip",
                "--isolated",
                "install",
                "--index-url",
                "https://pypi.org/simple",
                "--constraint",
                str(bundle / "requirements.lock"),
                str(wheel),
            ],
            check=True,
            capture_output=bool(progress and progress.enabled),
            **native_options(progress, capture=True),
        )
        stage(progress, 4, "Verificando inicialização e ferramentas MCP...")
        subprocess.run(
            [
                str(python),
                "-I",
                "-B",
                "-c",
                "from documenta_works.cli import main; from documenta_works.mcp_server import create_server; assert {t.name for t in create_server()._tool_manager.list_tools()}=={'find_documents','list_clients','inventory_status','read_document','search_context','prepare_context_index'}",
            ],
            check=True,
            capture_output=True,
            timeout=20,
            **native_options(progress, capture=True),
        )
        output_fn("Preparando modelo multilíngue ONNX para embeddings locais. O download não envia documentos.")
        subprocess.run(
            [str(python), "-I", "-m", "documenta_works.cli", "prepare-model"],
            check=True, capture_output=True, timeout=900,
            **native_options(progress, capture=True),
        )
        return runtime, python
    except BaseException:
        try:
            no_symlinks(runtime)
            marker = runtime / ".documenta-owned"
            no_symlinks(marker)
            if marker.exists() and marker.read_text() != f"documenta-works:{VERSION}":
                raise InstallerError("Marcador alterado; limpeza automática recusada.")
            shutil.rmtree(runtime)
        except (OSError, InstallerError):
            output_fn(
                f"Não foi possível remover o runtime incompleto. Solicite revisão à TI: {runtime}"
            )
        raise


def configure_integrations(python, output_fn, progress=None):
    stage(progress, 6, "Detectando e configurando as IAs instaladas...")
    with progress.paused() if progress else nullcontext():
        cleanup = subprocess.call(
            [str(python), "-I", "-m", "documenta_works.cli", "prune-records"],
            **native_options(progress),
        )
        if cleanup:
            output_fn(
                "Aviso: limpeza de registros antigos pendente. Revise permissões dos logs; os componentes e o inventário foram preservados."
            )
        code = subprocess.call(
            [str(python), "-I", "-m", "documenta_works.cli", "auto-install"],
            **native_options(progress),
        )
    if code == 0:
        output_fn("Componentes prontos; integrações preparadas. Aprove a conexão no aplicativo.")
    elif code == 2:
        if progress:
            progress.warning(6)
        output_fn(
            "Componentes prontos; integração pendente (código 2). Revise as IAs detectadas; configurações pessoais foram preservadas."
        )
    elif code == 130:
        output_fn("Verificação de integrações cancelada; componentes preservados.")
    else:
        output_fn(
            "Falha na execução do configurador de integrações (código 1); componentes preservados. Execute auto-install novamente após revisar o diagnóstico."
        )
        code = 1
    return code


def provision_oauth(bundle, python, output_fn, progress=None):
    source = bundle / "oauth/google-oauth-client.json"
    if source.exists():
        output_fn(
            "Preparando configuração OAuth corporativa do pacote. Configurações existentes serão preservadas; login continuará individual."
        )
        with progress.paused() if progress else nullcontext():
            subprocess.run(
                [
                    str(python),
                    "-I",
                    "-m",
                    "documenta_works.cli",
                    "import-oauth",
                    "--file",
                    str(source),
                ],
                check=True,
                timeout=20,
                **native_options(progress),
            )


def launch_web(python, progress=None, context=None):
    args = [str(python), "-I", "-X", "utf8", "-m", "documenta_works.cli", "setup-web"]
    if context:
        args += ["--context", str(context), "--consume-context"]
    else:
        args += ["--resume"]
    if not progress or not hasattr(progress, "on_url"):
        return subprocess.call(args)
    process = subprocess.Popen(
        args + ["--no-browser"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    try:
        line = process.stdout.readline().strip()
        url = line.removeprefix("Configuração local: ")
        parsed = urlsplit(url)
        if parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or not parsed.port:
            raise InstallerError("Não foi possível abrir a tela local de conexão.")
        progress.on_url(url)
        try:
            open_browser(url)
        except Exception:
            pass
        while process.poll() is None:
            if progress.cancelled.is_set():
                process.terminate()
                process.wait(timeout=10)
                return 130
            time.sleep(0.2)
        return process.returncode
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=10)


def install(
    bundle, home=None, input_fn=input, output_fn=print, progress=None, web=False, context=None
):
    bundle = Path(bundle).absolute()
    candidate = bundle / "documenta-works-setup.json"
    context = Path(context).absolute() if context else candidate if candidate.exists() else None
    if context and not web:
        raise InstallerError("Contexto da IA exige instalação visual --web.")
    home = Path(home or Path.home())
    windows = sys.platform == "win32"
    base = (
        home / "AppData/Local/DocumentaWorks" if windows else home / ".local/share/documenta-works"
    )
    config = base / "config" if windows else home / ".config/documenta-works"
    launcher = base / "bin/documenta-works.cmd" if windows else home / ".local/bin/documenta-works"
    runtime = base / "runtimes" / VERSION
    output_fn(
        "Documenta Works — instalação por usuário, sem administrador. Busca de metadados e leitura de Google Docs sob demanda; nenhuma movimentação. Use apenas bundle cuja origem foi aprovada pela TI."
    )
    output_fn(f"Runtime: {runtime}\nConfiguração: {config}\nLançador: {launcher}")
    output_fn(
        "A instalação criará uma virtualenv e instalará dependências fixadas via PyPI HTTPS e preparará o modelo ONNX multilíngue público (download inicial aproximado de 220 MB) para embeddings locais. Nenhuma dependência do sistema/Kiro será instalada silenciosamente."
    )
    output_fn(
        "Se houver configuração OAuth corporativa no pacote, ela será importada sem substituir uma existente. Não serão importados tokens de usuário."
    )
    if input_fn("Autoriza preparar esses componentes? [s/N]: ").strip().lower() != "s":
        return 130
    with install_lock(config):
        return install_components(
            bundle, windows, base, config, launcher, runtime, output_fn, progress, web, context
        )


def install_components(
    bundle,
    windows,
    base,
    config,
    launcher,
    runtime,
    output_fn,
    progress=None,
    web=False,
    context=None,
):
    stage(progress, 1, "Verificando pacote, versão e instalação existente...")
    if sys.version_info < (3, 12):
        raise InstallerError("Instale Python 3.12 ou superior pelo canal aprovado.")
    assert_owned_runtime(runtime)
    wheel = verify_bundle(bundle)
    ownfile = config / "install.json"
    own = existing_install(ownfile, launcher, base)
    updating = bool(own)
    if updating and version_tuple(own["version"]) > version_tuple(VERSION):
        raise InstallerError("O pacote é de uma versão mais antiga; downgrade recusado.")
    releases = base / "releases"
    if (releases / "current.json").exists():
        raise InstallerError(
            "Release assinada ativa: use documenta-works update com o pacote assinado da TI."
        )
    if updating:
        output_fn(
            f"Instalação {own['version']} detectada. Atualização para {VERSION}; conta e inventário serão preservados."
        )
    if updating and own["version"] == VERSION and launcher.is_file():
        if progress:
            for index in (2, 3, 5, 7):
                progress.skip(index)
        stage(progress, 4, "Verificando o runtime existente, sem reinstalar...")
        python = Path(own["runtime"]) / ("Scripts/python.exe" if windows else "bin/python")
        no_symlinks(python)
        subprocess.run(
            [str(python), "-I", "-m", "documenta_works.cli", "--help"],
            check=True,
            capture_output=True,
            timeout=20,
            **native_options(progress, capture=True),
        )
        output_fn(
            "Esta versão já está instalada. Apenas as integrações serão verificadas; sem pip ou novo login."
        )
        provision_oauth(bundle, python, output_fn, progress)
        integrated = configure_integrations(python, output_fn, progress)
        if web:
            with progress.paused() if progress else nullcontext():
                return launch_web(python, progress, context)
        return integrated
    # Never repair dependencies in the runtime used by an existing launcher.
    # venv entry points contain absolute paths, so keep this new location stable.
    runtime, python = prepare_runtime(runtime.parent, wheel, bundle, windows, output_fn, progress)
    provision_oauth(bundle, python, output_fn, progress)
    stage(progress, 5, "Ativando a versão validada; runtime anterior preservado...")
    if windows:
        if any(c in str(python) for c in '%\r\n"'):
            raise InstallerError("Caminho não suportado pelo lançador Windows.")
        payload = f'@echo off\r\n"{python}" -I -m documenta_works.bootstrap %*\r\n'
    else:
        payload = (
            f'#!/bin/sh\nexec {shlex.quote(str(python))} -I -m documenta_works.bootstrap "$@"\n'
        )
    config.mkdir(parents=True, exist_ok=True, mode=0o700)
    launcher.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Keep the prior launcher usable until the new runtime passed its smoke test.
    old_payload = None
    if launcher.exists():
        with launcher.open(encoding="utf-8", newline="") as handle:
            old_payload = handle.read()
    receipt = {
        "owner": "documenta-works",
        "version": VERSION,
        "runtime": str(runtime),
        "launcher_sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
    }
    if updating:
        receipt["previous_runtime"] = own["runtime"]
        receipt["previous_version"] = own["version"]
    try:
        write_launcher(launcher, payload, windows)
        write_receipt(ownfile, receipt)
    except BaseException:
        if old_payload is not None:
            write_launcher(launcher, old_payload, windows)
        else:
            launcher.unlink(missing_ok=True)
        raise
    output_fn(
        f"Componentes instalados. Adicione {launcher.parent} ao PATH, se necessário. O PATH não foi alterado automaticamente."
    )
    output_fn("Detectando IAs e instalando Documenta Works globalmente para seu usuário...")
    integrated = configure_integrations(python, output_fn, progress)
    if updating or (config / "config.json").exists():
        if progress:
            progress.skip(7)
        output_fn(
            "Componentes atualizados. Conta, credenciais e inventário preservados; setup não será repetido. Use configure se desejar trocar a conta ou pasta."
        )
        if not (config / "config.json").exists():
            output_fn(
                "Configuração Google ainda não concluída. Execute documenta-works setup quando desejar conectar."
            )
        if web:
            with progress.paused() if progress else nullcontext():
                return launch_web(python, progress, context)
        return integrated
    stage(progress, 7, "Ação do usuário: siga o assistente de conta Google e pasta.")
    with progress.paused() if progress else nullcontext():
        setup = (
            launch_web(python, progress, context)
            if web
            else subprocess.call([str(python), "-I", "-m", "documenta_works.bootstrap", "setup"])
        )
    if not setup and progress:
        progress.complete(7)
    return setup if setup else integrated


def main(argv=None):
    import argparse
    from installer_ui import TerminalPanel

    parser = argparse.ArgumentParser(
        description="Documenta Works — instalação / atualização guiada"
    )
    parser.add_argument("--no-ui", action="store_true", help="Usar somente texto simples.")
    parser.add_argument(
        "--web", action="store_true", help="Abrir o assistente de configuração no navegador local."
    )
    parser.add_argument(
        "--demo", action="store_true", help="Mostrar painel de demonstração sem instalar nada."
    )
    parser.add_argument(
        "--context", type=Path, help="Contexto temporário criado pela IA; exige --web."
    )
    args = parser.parse_args(argv)
    error_message = None
    with TerminalPanel(VERSION + (" | DEMO" if args.demo else ""), enabled=not args.no_ui) as panel:
        try:
            if args.demo:
                import time

                panel.message("DEMONSTRAÇÃO: nenhuma instalação, login ou acesso ao Drive.")
                for index in range(1, 8):
                    panel.step(index, "DEMONSTRAÇÃO — nenhum componente será instalado")
                    time.sleep(0.15)
                code = 0
            else:
                code = install(
                    Path(__file__).resolve().parent,
                    input_fn=panel.ask,
                    output_fn=panel.message,
                    progress=panel,
                    web=args.web,
                    context=args.context,
                )
        except (EOFError, KeyboardInterrupt):
            code = 130
        except InstallerError as error:
            error_message = f"Instalação não concluída: {error}"
            code = 1
        except Exception:
            error_message = "Instalação não concluída. Confira Python 3.12, pacote, rede e permissões. Use --no-ui para acompanhar a saída detalhada."
            code = 1
        panel.finish(code)
    if error_message:
        print(error_message)
    if args.demo:
        print("Demonstração encerrada: nada foi instalado e nenhuma conta foi conectada.")
    return code


if __name__ == "__main__":
    raise SystemExit(main())

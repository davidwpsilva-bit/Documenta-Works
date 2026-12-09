import tempfile
import os
import time
from pathlib import Path

from documenta_works.browser_setup import SetupController, make_server
from documenta_works.paths import resolve_paths
from documenta_works.drive import FOLDER, DriveError
from test_agent_sync_access import FakeDrive
import documenta_works.assistants as assistants
import documenta_works.global_integration as integration
import documenta_works.doctor as doctor

temporary = tempfile.TemporaryDirectory(prefix="dw-ui-032-")
paths = resolve_paths(Path(temporary.name), "linux")


class Drive(FakeDrive):
    def __init__(self):
        super().__init__()
        self.resource_keys = {}
        self.fail_once = os.environ.get("DOCUMENTA_TEST_RESUME") == "1"
        self.items["second"] = dict(id="second", name="Referências da equipe", mimeType=FOLDER)
        self.items["f2"] = dict(
            self.items["f1"], id="f2", parents=["second"], name="Kickoff de referência"
        )

    def browse_folders(self, parent="root", source="mine", page_token=None):
        if parent == "root":
            items = [self.items["client"]] if not page_token else [self.items["second"]]
            return dict(folders=items, nextPageToken="page-two" if not page_token else None)
        return dict(folders=[], nextPageToken=None)

    def children(self, parent):
        if parent == "second" and self.fail_once:
            self.fail_once = False
            raise DriveError("network_unavailable")
        return super().children(parent)


class Vault:
    def put(self, *args):
        pass


class Controller(SetupController):
    def check_assistant(self, assistant):
        return dict(blockers=[])

    def configure_client(self, config):
        from test_agent_oauth import CONFIG

        return super().configure_client(CONFIG)

    def connect(self, email, assistant):
        self.api = Drive()
        self.fixture_api = self.api
        self.auth = dict(account_id="account-a", credential_ref="synthetic")
        self.vault = Vault()
        self.restore_folder_selection(self.auth["account_id"])
        self.mark("Conta sintética conectada para validar a interface.")

    def prepare_semantic_index(self, automatic=False):
        """With DOCUMENTA_TEST_SLOW_SEMANTIC=1, simulate a long run with rising counts."""
        if os.environ.get("DOCUMENTA_TEST_SLOW_SEMANTIC") != "1":
            return super().prepare_semantic_index(automatic)
        total, step = 1540, 20
        started = time.monotonic() - 720  # shows "Preparando ha 12 min" from the start
        with self.lock:
            self.semantic_progress = dict(active=True, phase="starting", startedAt=started,
                                          updatedAt=time.monotonic(), processed=0, total=None)
        for done in range(step, total + 1, step):
            time.sleep(0.5)
            with self.lock:
                self.semantic_progress.update(
                    phase="saved", processed=done, total=total, indexedDocuments=done,
                    pendingDocuments=total - done, failures=0, updatedAt=time.monotonic())
        with self.lock:
            self.semantic_progress.update(phase="complete", active=False, finishedAt=time.monotonic())
            self.message = "Indice semantico pronto (simulado)."

    def diagnose(self, assistant):
        self.remember_mcp_probe(
            assistant, integration.registered_mcp(assistant, self.paths), {"ok": True}
        )
        self.diagnostic_checks = [
            dict(label=n, ok=True, message="Verificado no teste sintético.")
            for n in ["IA", "Integração", "MCP", "Cofre"]
        ]


assistants.prepare_integration = lambda *a, **kw: {}
integration.registered_mcp = lambda *a: dict(command="python", args=[])
doctor.probe_mcp = lambda **kw: dict(ok=True)
controller = Controller(paths)
if True:  # Every setup now prepares semantic context, using synthetic dependencies.
    from documenta_works.config import read_config
    from documenta_works.search import AuthorizedSearch
    from documenta_works.paths import context_key
    import documenta_works.config as config_module
    import documenta_works.vault as vault_module

    stores = {}

    def synthetic_service(path):
        context = read_config(path)
        from documenta_works.folder_scope import SelectedFolders

        api = (
            SelectedFolders(controller.fixture_api, context)
            if context.get("root_ids")
            else controller.fixture_api
        )
        service = AuthorizedSearch(
            api,
            context,
            paths.data / "contexts" / context_key(context["account_id"], context["root_id"]),
        )

        from documenta_works.semantic_context import SemanticContext
        from test_semantic_context import MemoryStore, Embeddings
        store = stores.setdefault(context["root_id"], MemoryStore())
        service.semantic = SemanticContext(service, store, Embeddings)
        return service

    config_module.load_service = synthetic_service
    vault_module.SecureVault = Vault
server = make_server(controller)
print(f"http://127.0.0.1:{server.server_port}/{server.session}/", flush=True)
try:
    server.serve_forever()
finally:
    server.server_close()
    temporary.cleanup()

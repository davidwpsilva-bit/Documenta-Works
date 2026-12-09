"""Non-secret user context. Credential material is exclusively in OS vault."""

import json
from pathlib import Path
from .paths import resolve_paths, context_key


def read_config(path=None):
    path = Path(path or resolve_paths().config / "config.json")
    value = json.loads(path.read_text(encoding="utf-8"))
    if value.get("schemaVersion") != 1:
        raise ValueError("Configuração incompatível; execute setup.")
    for key in ("account_id", "root_id", "credential_ref"):
        if not isinstance(value.get(key), str) or not value[key]:
            raise ValueError("Contexto incompleto; execute configure.")
    if "root_ids" in value:
        from .folder_scope import parse_selection, selection_id

        roots, _ = parse_selection(value["root_ids"])
        if selection_id(roots) != value["root_id"]:
            raise ValueError("Seleção de pastas incompatível.")
    return value


def load_service(path=None):
    from .vault import SecureVault
    from .oauth import load_credentials
    from .drive import DriveClient
    from .search import AuthorizedSearch

    config = read_config(path)
    vault = SecureVault()
    credentials = load_credentials(vault, config["credential_ref"])
    keys = {}
    if config.get("resource_key_ref"):
        key = vault.get(config["resource_key_ref"])
        keys[config["root_id"]] = key.decode() if isinstance(key, bytes) else key
    api = DriveClient(credentials, resource_keys=keys)
    if "root_ids" in config:
        from .folder_scope import SelectedFolders

        refs = config.get("resource_key_refs", {})
        if not isinstance(refs, dict) or set(refs) - set(config["root_ids"]):
            raise ValueError("Referências de pastas inválidas.")
        for rid, ref in refs.items():
            keys[rid] = vault.get(ref).decode()
        api.resource_keys = keys
        api = SelectedFolders(api, config)
    directory = (
        resolve_paths().data / "contexts" / context_key(config["account_id"], config["root_id"])
    )
    from .local_embeddings import LocalEmbeddings, MODEL_FINGERPRINT, DIMENSION
    from .semantic_context import SemanticContext
    from .semantic_store import SemanticStore

    service = AuthorizedSearch(api, config, directory)
    store = SemanticStore(directory, context_key(config["account_id"], config["root_id"]),
                          vault, MODEL_FINGERPRINT, DIMENSION)
    service.semantic = SemanticContext(service, store, lambda: LocalEmbeddings(resolve_paths().data / "models"))
    return service

import copy
import hashlib
import json
import os

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from documenta_works.semantic_store import SemanticStore, SemanticIndexError


class Vault:
    def __init__(self):
        self.keys = {}
    def get(self, ref):
        return self.keys.get(ref)
    def put(self, ref, value):
        self.keys[ref] = value


def store(tmp_path, vault=None, context="account"):
    return SemanticStore(tmp_path, context, vault or Vault(), "model-v1", 3)


def populated(s):
    state = s.load()
    state["documents"]["drive_doc-1"] = {"version": "v1", "chunks": [{
        "offset": 0, "length": 12, "digest": hashlib.sha256(b"secret words").hexdigest(),
        "vector": [1., 0., 0.]}]}
    return state


def test_roundtrip_private_and_isolated(tmp_path):
    v = Vault()
    s = store(tmp_path, v)
    state = populated(s)
    s.save(state)
    path = tmp_path / "semantic-index.enc"
    assert s.load() == state
    assert path.stat().st_mode & 0o777 == 0o600
    assert b"drive_doc" not in path.read_bytes()
    assert b"secret words" not in path.read_bytes()
    assert len(v.keys["semantic-account"]) == 32
    with pytest.raises(SemanticIndexError):
        store(tmp_path, v, "other").load()
    with pytest.raises(SemanticIndexError):
        SemanticStore(tmp_path, "account", v, "other-model", 3).load()


def test_legacy_checkpoint_resumes_under_size_limit(tmp_path, monkeypatch):
    import documenta_works.semantic_store as module

    vault = Vault()
    s = SemanticStore(tmp_path, "account", vault, "model-v1", 384)
    state = populated(s)
    vector = [1 / (384 ** 0.5)] * 384
    state["documents"]["drive_doc-1"]["chunks"][0]["vector"] = vector
    key, nonce = os.urandom(32), os.urandom(12)
    vault.put(s.ref, key)
    plain = json.dumps(state, separators=(",", ":")).encode()
    s.path.write_bytes(b"DWS1" + nonce + AESGCM(key).encrypt(nonce, plain, s.aad))
    monkeypatch.setattr(module, "MAX_BYTES", s.path.stat().st_size + 1024)

    updated = s.load()
    updated["documents"]["drive_doc-2"] = copy.deepcopy(updated["documents"]["drive_doc-1"])
    s.save(updated)

    assert s.path.read_bytes().startswith(b"DWS2")
    assert s.load() == updated


def test_saving_verified_checkpoint_skips_reparsing_but_checks_tampering(tmp_path, monkeypatch):
    s = store(tmp_path)
    state = populated(s)
    s.save(state)
    original_load = s.load
    loads = []

    def counted_load():
        loads.append(True)
        return original_load()

    monkeypatch.setattr(s, "load", counted_load)
    state["cursor"] = 1
    s.save(state)
    assert not loads
    raw = s.path.read_bytes()
    changed = raw[:-1] + bytes([raw[-1] ^ 1])
    s.path.write_bytes(changed)
    with pytest.raises(SemanticIndexError, match="semantic_save_failed"):
        s.save(state)
    assert loads == [True]
    assert s.path.read_bytes() == changed


def test_tamper_and_missing_key_never_replace(tmp_path):
    v = Vault()
    s = store(tmp_path, v)
    state = populated(s)
    s.save(state)
    p = tmp_path / "semantic-index.enc"
    raw = p.read_bytes()
    p.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
    with pytest.raises(SemanticIndexError):
        s.load()
    v.keys.clear()
    with pytest.raises(SemanticIndexError):
        s.save(state)
    assert not v.keys


@pytest.mark.parametrize("change", [
    lambda s: s.update(model="wrong"),
    lambda s: s.update(dimension=4),
    lambda s: s.update(query="private"),
    lambda s: s.update(cursor=True),
    lambda s: s["documents"]["drive_doc-1"].update(title="private"),
    lambda s: s["documents"]["drive_doc-1"]["chunks"][0].update(vector=[float("nan"), 0, 0]),
    lambda s: s["documents"]["drive_doc-1"]["chunks"][0].update(vector=[2, 0, 0]),
    lambda s: s["documents"]["drive_doc-1"]["chunks"][0].update(offset=-1),
])
def test_validation(tmp_path, change):
    s = store(tmp_path)
    state = populated(s)
    change(state)
    with pytest.raises(SemanticIndexError):
        s.save(state)
    assert not (tmp_path / "semantic-index.enc").exists()


def test_atomic_failure_preserves_previous(tmp_path, monkeypatch):
    s = store(tmp_path)
    state = populated(s)
    s.save(state)
    changed = copy.deepcopy(state)
    changed["cursor"] = 9
    def fail(*args):
        raise OSError("sensitive backend detail")
    monkeypatch.setattr(os, "replace", fail)
    with pytest.raises(SemanticIndexError, match="^semantic_"):
        s.save(changed)
    assert s.load() == state
    assert not list(tmp_path.glob(".semantic-*"))


def test_symlink_ancestor_and_unavailable_vault(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    with pytest.raises(SemanticIndexError):
        store(link / "child").load()
    class Broken(Vault):
        def get(self, ref):
            raise RuntimeError("secret")
    with pytest.raises(SemanticIndexError):
        store(real, Broken()).save(populated(store(real)))


def test_existing_key_reused_and_account_keys_distinct(tmp_path):
    v = Vault()
    first = store(tmp_path / "a", v)
    second = store(tmp_path / "b", v, "other")
    first.save(first.load())
    old = v.keys["semantic-account"]
    first.save(first.load())
    second.save(second.load())
    assert v.keys["semantic-account"] == old
    assert old != v.keys["semantic-other"]


def test_rejects_document_and_chunk_limits(tmp_path):
    from documenta_works.semantic_store import MAX_CHUNKS, MAX_DOCUMENTS
    s = store(tmp_path)
    state = s.load()
    state["documents"] = {f"doc{i}": {"version": "1", "chunks": []} for i in range(MAX_DOCUMENTS + 1)}
    with pytest.raises(SemanticIndexError):
        s.save(state)
    state = populated(s)
    state["documents"]["drive_doc-1"]["chunks"] *= MAX_CHUNKS + 1
    with pytest.raises(SemanticIndexError):
        s.save(state)


def test_optional_get_only_for_new_index(tmp_path):
    from documenta_works.vault import VaultError
    class NativeContract(Vault):
        def __init__(self):
            super().__init__()
            self.optional_reads = 0
        def get(self, ref):
            if ref not in self.keys:
                raise VaultError("missing")
            return self.keys[ref]
        def get_optional(self, ref):
            self.optional_reads += 1
            return self.keys.get(ref)
    v = NativeContract()
    s = store(tmp_path, v)
    state = populated(s)
    s.save(state)
    assert v.optional_reads == 1
    assert s.load() == state
    s.save(state)
    assert v.optional_reads == 1
    v.keys.clear()
    with pytest.raises(SemanticIndexError):
        s.load()
    with pytest.raises(SemanticIndexError):
        s.save(state)
    assert not v.keys and v.optional_reads == 1


def test_optional_vault_error_never_means_absence(tmp_path):
    from documenta_works.vault import VaultError
    class Locked(Vault):
        def get_optional(self, ref):
            raise VaultError("locked", code="locked")
    v = Locked()
    s = store(tmp_path, v)
    with pytest.raises(SemanticIndexError):
        s.save(populated(s))
    assert not v.keys
    assert not s.path.exists()


def test_save_without_posix_fchmod(tmp_path, monkeypatch):
    monkeypatch.delattr(os, "fchmod", raising=False)
    s = store(tmp_path)
    state = populated(s)
    s.save(state)
    assert s.load() == state
    assert b"drive_doc" not in s.path.read_bytes()


def test_readonly_cache_reuses_valid_state_and_detects_tamper(tmp_path):
    v = Vault()
    s = store(tmp_path, v)
    state = populated(s)
    s.save(state)
    first = s.load_readonly()
    second = s.load_readonly()
    assert first is second
    assert first == state
    p = tmp_path / "semantic-index.enc"
    raw = p.read_bytes()
    p.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
    with pytest.raises(SemanticIndexError):
        s.load_readonly()

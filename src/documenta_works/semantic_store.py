"""Authenticated, context-bound semantic metadata. Document content is never stored."""
import base64
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import stat
import struct
import tempfile
import threading

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAX_BYTES = 1024 * 1024 * 1024
MAX_DOCUMENTS = 10000
MAX_CHUNKS = 200000


class SemanticIndexError(Exception):
    """Sanitized failure without user data or backend details."""


_STORE_LOCK = threading.Lock()
_STORE_CACHE = {}


class SemanticStore:
    """New keys use optional lookup; existing indexes always require strict get."""

    def __init__(self, directory, context_id, vault, fingerprint, dimension):
        self.directory = Path(directory).absolute()
        self.context_id = context_id
        self.vault = vault
        self.fingerprint = fingerprint
        self.dimension = dimension
        self.vector_codec = struct.Struct(f"<{dimension}d")
        self.path = self.directory / "semantic-index.enc"
        self.ref = "semantic-" + context_id
        self.aad = json.dumps([context_id, fingerprint], separators=(",", ":")).encode()
        self._verified_checkpoint = None

    def _paths(self):
        for p in [self.path, *self.path.parents]:
            if p.is_symlink():
                raise SemanticIndexError("semantic_unsafe_path")
        if self.path.exists() and not stat.S_ISREG(self.path.stat().st_mode):
            raise SemanticIndexError("semantic_unsafe_path")

    def _initial(self):
        return {"schemaVersion": 1, "model": self.fingerprint, "dimension": self.dimension,
                "documents": {}, "cursor": 0, "inventoryStamp": ""}

    def _validate(self, state, *, packed=False):
        def integer(value):
            return type(value) is int and value >= 0
        if (type(state) is not dict or set(state) != set(self._initial())
                or type(state["schemaVersion"]) is not int or state["schemaVersion"] != 1
                or state["model"] != self.fingerprint
                or type(state["dimension"]) is not int or state["dimension"] != self.dimension
                or not integer(state["cursor"]) or not isinstance(state["inventoryStamp"], str)
                or type(state["documents"]) is not dict or len(state["documents"]) > MAX_DOCUMENTS):
            raise ValueError()
        count = 0
        for doc_id, doc in state["documents"].items():
            if (not isinstance(doc_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", doc_id)
                    or type(doc) is not dict or not {"version", "chunks"} <= set(doc)
                    or set(doc) - {"version", "chunks", "indexedAt"}
                    or not isinstance(doc["version"], str) or type(doc["chunks"]) is not list):
                raise ValueError()
            if "indexedAt" in doc:
                from datetime import datetime
                if not isinstance(doc["indexedAt"], str):
                    raise ValueError()
                datetime.fromisoformat(doc["indexedAt"].replace("Z", "+00:00"))
            count += len(doc["chunks"])
            if count > MAX_CHUNKS:
                raise ValueError()
            for chunk in doc["chunks"]:
                if (type(chunk) is not dict
                        or set(chunk) != {"offset", "length", "digest", "vector"}
                        or not integer(chunk["offset"]) or not integer(chunk["length"])
                        or chunk["length"] == 0 or not isinstance(chunk["digest"], str)
                        or not re.fullmatch(r"[0-9a-f]{64}", chunk["digest"])):
                    raise ValueError()
                vector = chunk["vector"]
                if packed:
                    encoded_size = ((self.vector_codec.size + 2) // 3) * 4
                    if type(vector) is not str or len(vector) != encoded_size:
                        raise ValueError()
                    vector = list(self.vector_codec.unpack(base64.b64decode(vector, validate=True)))
                    chunk["vector"] = vector
                if (type(vector) is not list or len(vector) != self.dimension
                        or any(type(x) not in (int, float) or not math.isfinite(x) for x in vector)
                        or not math.isclose(math.hypot(*vector), 1., abs_tol=1e-4)):
                    raise ValueError()

    def _key(self, existing):
        # An exception is not evidence of absence: never overwrite on vault errors.
        getter = self.vault.get
        if not existing:
            getter = getattr(self.vault, "get_optional", getter)
        key = getter(self.ref)
        if key is None and not existing:
            key = secrets.token_bytes(32)
            self.vault.put(self.ref, key)
            if self.vault.get(self.ref) != key:
                raise ValueError()
        if not isinstance(key, bytes) or len(key) != 32:
            raise ValueError()
        return key

    def _cache_key(self):
        return (str(self.path), self.context_id, self.fingerprint)

    def _load(self, *, cache_readonly=False):
        try:
            self._paths()
            if not self.path.exists():
                return self._initial()
            st = self.path.stat()
            if st.st_size > MAX_BYTES:
                raise ValueError()
            key = self._key(True)
            key_digest = hashlib.sha256(key).digest()
            stat_sig = (st.st_ino, st.st_mtime_ns, st.st_size)
            cache_key = self._cache_key()
            if cache_readonly:
                with _STORE_LOCK:
                    entry = _STORE_CACHE.get(cache_key)
                if entry is not None and entry[0] == stat_sig and entry[1] == key_digest:
                    with open(self.path, "rb") as stream:
                        if hashlib.file_digest(stream, "sha256").digest() == entry[2]:
                            self._verified_checkpoint = (st.st_size, key_digest, entry[2])
                            return entry[3]
            with open(self.path, "rb") as stream:
                raw = stream.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES or raw[:4] not in (b"DWS1", b"DWS2"):
                raise ValueError()
            plain = AESGCM(key).decrypt(raw[4:16], raw[16:], self.aad)
            state = json.loads(plain)
            self._validate(state, packed=raw[:4] == b"DWS2")
            file_digest = hashlib.sha256(raw).digest()
            self._verified_checkpoint = (len(raw), key_digest, file_digest)
            if cache_readonly:
                with _STORE_LOCK:
                    _STORE_CACHE[cache_key] = (stat_sig, key_digest, file_digest, state)
            return state
        except Exception:
            raise SemanticIndexError("semantic_load_failed") from None

    def load(self):
        return self._load(cache_readonly=False)

    def load_readonly(self):
        return self._load(cache_readonly=True)

    def _checkpoint_matches(self, key_digest):
        """Skip decoding only when both the encrypted bytes and vault key match."""
        proof = self._verified_checkpoint
        if proof is None or proof[:2] != (self.path.stat().st_size, key_digest):
            return False
        with self.path.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").digest() == proof[2]

    def _pack(self, state):
        # Store IEEE 754 doubles so packing preserves the values used for ranking.
        documents = {}
        for doc_id, doc in state["documents"].items():
            chunks = []
            for chunk in doc["chunks"]:
                vector = base64.b64encode(self.vector_codec.pack(*chunk["vector"])).decode("ascii")
                chunks.append({**chunk, "vector": vector})
            documents[doc_id] = {**doc, "chunks": chunks}
        return {**state, "documents": documents}

    def save(self, state):
        temporary = None
        try:
            self._validate(state)
            self._paths()
            plain = json.dumps(self._pack(state), allow_nan=False, separators=(",", ":")).encode()
            if len(plain) + 32 > MAX_BYTES:
                raise ValueError()
            existing = self.path.exists()
            key = self._key(existing)
            key_digest = hashlib.sha256(key).digest()
            if existing and not self._checkpoint_matches(key_digest):
                self.load()  # Reauthenticate an unfamiliar or changed on-disk copy.
                if self._verified_checkpoint is None or self._verified_checkpoint[1] != key_digest:
                    raise ValueError()
            nonce = secrets.token_bytes(12)
            raw = b"DWS2" + nonce + AESGCM(key).encrypt(nonce, plain, self.aad)
            self.directory.mkdir(parents=True, exist_ok=True)
            self._paths()
            fd, temporary = tempfile.mkstemp(prefix=".semantic-", dir=self.directory)
            with os.fdopen(fd, "wb") as stream:
                # mkstemp uses 0600 on POSIX. Windows keeps its inherited ACL;
                # plaintext and the vault key never enter this file.
                fchmod = getattr(os, "fchmod", None)
                if fchmod is not None:
                    fchmod(stream.fileno(), 0o600)
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            self._paths()
            os.replace(temporary, self.path)
            temporary = None
            self._verified_checkpoint = (len(raw), key_digest, hashlib.sha256(raw).digest())
            with _STORE_LOCK:
                _STORE_CACHE.pop(self._cache_key(), None)
        except Exception:
            raise SemanticIndexError("semantic_save_failed") from None
        finally:
            if temporary is not None:
                try:
                    os.unlink(temporary)
                except OSError:
                    raise SemanticIndexError("semantic_cleanup_failed") from None

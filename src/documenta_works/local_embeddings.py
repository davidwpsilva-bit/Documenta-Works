"""Pinned CPU embeddings; only explicit preparation may access the network."""
import hashlib
import json
import math
import os
import re
import shutil
import tempfile
import threading
import uuid
from pathlib import Path

MODEL_ID = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
REVISION = "faf4aa4225822f3bc6376869cb1164e8e3feedd0"
MODEL_FINGERPRINT = f"{MODEL_ID}@{REVISION}:mean:fastembed0.7.4:chunker112tokens16overlap"
DIMENSION = 384
MODEL_FILES = ("model_optimized.onnx", "config.json", "tokenizer.json",
               "tokenizer_config.json", "special_tokens_map.json")


class EmbeddingError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


# SHA256 of the five public files at REVISION (not mutable HF branch names).
HASHES = {
    "model_optimized.onnx": "634d0f66c29dc934c8fa72b8a4fe91dd4d420a22f1d82a241058d4316e659a99",
    "config.json": "c8ec081fdad2df991bf5abbf18418fec7a5cdaa421f60ffb060a30040b8c376f",
    "tokenizer.json": "fa685fc160bbdbab64058d4fc91b60e62d207e8dc60b9af5c002c5ab946ded00",
    "tokenizer_config.json": "0666eebf692422757e1dddf3c9fb1ded73ba3dc726c5828671fc89e45bf3609f",
    "special_tokens_map.json": "8c785abebea9ae3257b61681b4e6fd8365ceafde980c21970d001e834cf10835",
}


def _safe_directory(directory):
    for path in [directory, *directory.parents]:
        if path.is_symlink():
            raise EmbeddingError("model_unsafe_path")


def _resolve_model(root):
    root = root.absolute()
    _safe_directory(root)
    pointer = root / "current.json"
    if pointer.is_symlink():
        raise EmbeddingError("model_unsafe_path")
    if not pointer.exists():
        return root  # Legacy HF snapshots are accepted only after hash validation.
    try:
        if pointer.stat().st_size > 4096:
            raise ValueError()
        state = json.loads(pointer.read_text(encoding="utf-8"))
        if (type(state) is not dict or set(state) != {"directory"}
                or not isinstance(state["directory"], str)
                or not re.fullmatch(re.escape(REVISION) + r"-[0-9a-f]{32}",
                                    state["directory"])):
            raise ValueError()
        target = root / state["directory"]
        _safe_directory(target)
        return target
    except EmbeddingError:
        raise
    except Exception:
        raise EmbeddingError("model_incompatible") from None


def _verify_files(directory):
    _safe_directory(directory)
    for name in MODEL_FILES:
        path = directory / name
        try:
            if not path.is_file():
                raise EmbeddingError("model_missing")
            # Individual HF cache files may be symlinks to public blobs.
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            if digest != HASHES[name]:
                raise EmbeddingError("model_incompatible")
        except EmbeddingError:
            raise
        except Exception:
            raise EmbeddingError("model_incompatible") from None


def model_ready(model_dir):
    root = Path(model_dir).absolute()
    try:
        _verify_files(_resolve_model(root))
        return True
    except EmbeddingError as error:
        if error.code == "model_unsafe_path":
            raise
        return False


def _classify_download_error(exc):
    if isinstance(exc, EmbeddingError):
        return exc.code
    cls_name = type(exc).__name__.casefold()
    msg = str(exc).casefold()
    if "ssl" in cls_name or "certificate" in msg or "ssl" in msg:
        return "model_tls_error"
    if isinstance(exc, TimeoutError) or "timeout" in cls_name or "timed out" in msg:
        return "model_timeout"
    if isinstance(exc, ConnectionError) or "connection" in cls_name or "name or service not known" in msg or "getaddrinfo" in msg:
        return "model_network_unavailable"
    return "embedding_unavailable"


def prepare_local_model(model_dir):
    root = Path(model_dir).absolute()
    staging = version = temporary = None
    activated = False
    try:
        try:
            _verify_files(_resolve_model(root))
            return Path(model_dir)
        except EmbeddingError as error:
            if error.code == "model_unsafe_path":
                raise
        root.mkdir(parents=True, exist_ok=True)
        _safe_directory(root)
        staging = Path(tempfile.mkdtemp(prefix=".staging-", dir=root))
        from huggingface_hub import snapshot_download
        snapshot_download(repo_id="qdrant/paraphrase-multilingual-MiniLM-L12-v2-onnx-Q",
                          revision=REVISION, local_dir=str(staging),
                          token=False, allow_patterns=list(MODEL_FILES))
        _verify_files(staging)
        # Move staging into its immutable version directory BEFORE opening
        # ONNX/tokenizer handles (Windows blocks renaming directories with
        # open memory-mapped or file handles). Activation only happens on
        # atomic replacement of current.json below.
        version = root / (REVISION + "-" + uuid.uuid4().hex)
        os.rename(staging, version)
        staging = None
        LocalEmbeddings(version).embed(["Local multilingual model validation."])
        fd, temporary = tempfile.mkstemp(prefix=".current-", suffix=".json", dir=root)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump({"directory": version.name}, stream)
            stream.flush()
            os.fsync(stream.fileno())
        if (root / "current.json").is_symlink():
            raise EmbeddingError("model_unsafe_path")
        os.replace(temporary, root / "current.json")
        temporary = None
        activated = True
        return Path(model_dir)
    except EmbeddingError:
        raise
    except Exception as exc:
        raise EmbeddingError(_classify_download_error(exc)) from None
    finally:
        if staging is not None:
            shutil.rmtree(staging, ignore_errors=True)
        if version is not None and not activated:
            shutil.rmtree(version, ignore_errors=True)
        if temporary is not None:
            try:
                os.unlink(temporary)
            except OSError:
                pass


_BACKEND_LOCK = threading.Lock()
_TOKENIZER_CACHE = {}
_MODEL_CACHE = {}


class LocalEmbeddings:
    fingerprint = MODEL_FINGERPRINT
    dimension = DIMENSION

    def __init__(self, model_dir):
        self.model_dir = Path(model_dir)
        self._resolved_dir = None
        self._tokenizer = None
        self._model = None

    def _verify(self):
        directory = self._resolved_dir or _resolve_model(self.model_dir)
        _verify_files(directory)
        self._resolved_dir = directory
        return directory

    def _tokens(self):
        if self._tokenizer is None:
            directory = self._verify()
            key = str(directory)
            try:
                with _BACKEND_LOCK:
                    tokenizer = _TOKENIZER_CACHE.get(key)
                    if tokenizer is None:
                        from tokenizers import Tokenizer
                        tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
                        tokenizer.no_truncation()
                        tokenizer.no_padding()
                        _TOKENIZER_CACHE[key] = tokenizer
                    self._tokenizer = tokenizer
            except Exception:
                raise EmbeddingError("tokenization_failed") from None
        return self._tokenizer

    def _encoding(self, text):
        if not isinstance(text, str):
            raise EmbeddingError("invalid_input")
        try:
            return self._tokens().encode(text, add_special_tokens=False)
        except EmbeddingError:
            raise
        except Exception:
            raise EmbeddingError("tokenization_failed") from None

    def chunks(self, text):
        self._verify()
        encoding = self._encoding(text)
        offsets = [(a, b) for a, b in encoding.offsets if b > a]
        chunks = []
        start = 0
        while start < len(text):
            end = min(start + 900, len(text))
            relevant = [(a, b) for a, b in offsets if b > start and a < end]
            if len(relevant) > 112:
                end = min(end, relevant[112][0])
            # Splitting a long token can create more tokens: validate the actual slice.
            while end > start and len(self._encoding(text[start:end]).ids) > 112:
                end -= 1
            if end <= start:
                raise EmbeddingError("tokenization_failed")
            chunks.append({"offset": start, "length": end - start, "text": text[start:end]})
            if end == len(text):
                break
            included = [(a, b) for a, b in offsets if start <= a and b <= end]
            overlap = included[-16][0] if len(included) > 16 else end
            start = overlap if start < overlap < end else end
        return chunks

    def embed(self, texts):
        if not isinstance(texts, (list, tuple)):
            raise EmbeddingError("invalid_input")
        self._verify()
        for text in texts:
            if len(self._encoding(text).ids) > 112 or len(text) > 900:
                raise EmbeddingError("invalid_input")
        if not texts:
            return []
        if self._model is None:
            try:
                from importlib.metadata import version
                if version("fastembed") != "0.7.4":
                    raise EmbeddingError("model_incompatible")
            except EmbeddingError:
                raise
            except Exception:
                raise EmbeddingError("embedding_unavailable") from None
        try:
            if self._model is None:
                directory = self._verify()
                key = str(directory)
                with _BACKEND_LOCK:
                    model = _MODEL_CACHE.get(key)
                    if model is None:
                        from fastembed import TextEmbedding
                        model = TextEmbedding(model_name=MODEL_ID,
                            specific_model_path=key, local_files_only=True,
                            threads=2, providers=["CPUExecutionProvider"])
                        _MODEL_CACHE[key] = model
                    self._model = model
            vectors = []
            for vector in self._model.embed(list(texts)):
                values = [float(x) for x in vector]
                norm = math.hypot(*values)
                if (len(values) != DIMENSION or not all(math.isfinite(x) for x in values)
                        or not math.isfinite(norm) or norm == 0):
                    raise ValueError()
                vectors.append([x / norm for x in values])
            if len(vectors) != len(texts):
                raise ValueError()
            return vectors
        except Exception:
            raise EmbeddingError("embedding_unavailable") from None

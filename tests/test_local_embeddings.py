import hashlib
import json
import os
import sys
import types
import pytest
from documenta_works.local_embeddings import LocalEmbeddings, EmbeddingError, DIMENSION


def test_lazy_missing_model_is_sanitized(tmp_path):
    e = LocalEmbeddings(tmp_path / "private-name")
    assert e.dimension == DIMENSION == 384
    with pytest.raises(EmbeddingError) as caught:
        e.embed(["secret query"])
    assert caught.value.code == "model_missing"
    assert "secret" not in str(caught.value)
    assert "private-name" not in str(caught.value)


def test_chunks_cover_unicode_whitespace_and_long_input(tmp_path):
    pytest.importorskip("tokenizers")
    from tokenizers import Tokenizer, models, pre_tokenizers
    e = LocalEmbeddings(tmp_path)
    tokenizer = Tokenizer(models.WordLevel({"[UNK]": 0}, unk_token="[UNK]"))
    tokenizer.pre_tokenizer = pre_tokenizers.Whitespace()
    e._tokenizer = tokenizer
    for text in ["  início 日本語 " * 300, "a" * 2600, " " * 1900, ""]:
        chunks = e.chunks(text)
        covered = set()
        for chunk in chunks:
            start, size = chunk["offset"], chunk["length"]
            assert chunk["text"] == text[start:start + size]
            assert 0 < size <= 900
            assert len(tokenizer.encode(chunk["text"], add_special_tokens=False).ids) <= 112
            covered.update(range(start, start + size))
        assert covered == set(range(len(text)))


def test_embed_normalizes_and_rejects_truncation(tmp_path):
    pytest.importorskip("tokenizers")
    from tokenizers import Tokenizer, models, pre_tokenizers
    e = LocalEmbeddings(tmp_path)
    e._tokenizer = Tokenizer(models.WordLevel({"[UNK]": 0}, unk_token="[UNK]"))
    e._tokenizer.pre_tokenizer = pre_tokenizers.Whitespace()
    class Backend:
        def embed(self, texts):
            return [[2.] + [0.] * 383 for _ in texts]
    e._model = Backend()
    assert e.embed(["hello"])[0] == [1.] + [0.] * 383
    with pytest.raises(EmbeddingError):
        e.embed(["word " * 113])
    with pytest.raises(EmbeddingError):
        e.embed([None])


def test_runtime_pooling_version_must_match_fingerprint(tmp_path, monkeypatch):
    import importlib.metadata
    pytest.importorskip("tokenizers")
    from tokenizers import Tokenizer, models
    e = LocalEmbeddings(tmp_path)
    e._tokenizer = Tokenizer(models.WordLevel({"[UNK]": 0}, unk_token="[UNK]"))
    monkeypatch.setattr(importlib.metadata, "version", lambda name: "0.5.1")
    with pytest.raises(EmbeddingError) as caught:
        e.embed(["hello"])
    assert caught.value.code == "model_incompatible"




@pytest.fixture(autouse=True)
def synthetic_hashes(tmp_path, monkeypatch):
    import documenta_works.local_embeddings as module
    payloads = {name: ("synthetic " + name).encode() for name in module.MODEL_FILES}
    monkeypatch.setattr(module, "HASHES", {
        name: hashlib.sha256(data).hexdigest() for name, data in payloads.items()
    }, raising=False)
    for name, data in payloads.items():
        (tmp_path / name).write_bytes(data)
    return payloads


@pytest.mark.parametrize("filename", ["model_optimized.onnx", "config.json", "tokenizer.json",
                                     "tokenizer_config.json", "special_tokens_map.json"])
def test_hash_tampering_blocks_even_loaded_inference(tmp_path, filename):
    e = LocalEmbeddings(tmp_path)
    class Tokenizer:
        def encode(self, *args, **kwargs):
            return types.SimpleNamespace(ids=[1])
    class Backend:
        def embed(self, texts):
            return [[1.] + [0.] * 383]
    e._tokenizer, e._model = Tokenizer(), Backend()
    assert e.embed(["hello"])
    (tmp_path / filename).write_bytes(b"tampered")
    with pytest.raises(EmbeddingError):
        e.embed(["hello"])


def test_prepare_atomic_activation_and_reuse(tmp_path, monkeypatch, synthetic_hashes):
    from documenta_works.local_embeddings import prepare_local_model, REVISION, MODEL_FILES
    root = tmp_path / "root"
    calls = []
    def download(**kwargs):
        calls.append(kwargs)
        target = __import__("pathlib").Path(kwargs["local_dir"])
        for name, data in synthetic_hashes.items():
            (target / name).write_bytes(data)
    monkeypatch.setitem(sys.modules, "huggingface_hub", types.SimpleNamespace(
        snapshot_download=download))
    monkeypatch.setattr(LocalEmbeddings, "embed", lambda self, texts: [[1.] + [0.] * 383])
    assert prepare_local_model(root) == root
    pointer = (root / "current.json").read_bytes()
    assert prepare_local_model(root) == root
    assert len(calls) == 1
    assert calls[0]["revision"] == REVISION and calls[0]["token"] is False
    assert calls[0]["allow_patterns"] == list(MODEL_FILES)
    assert calls[0]["local_dir"] != str(root)
    assert (root / "current.json").read_bytes() == pointer
    target = root / json.loads(pointer)["directory"]
    assert target.is_dir() and REVISION in target.name


def test_prepare_failed_activation_preserves_pointer(tmp_path, monkeypatch, synthetic_hashes):
    from documenta_works.local_embeddings import prepare_local_model
    root = tmp_path / "root"
    root.mkdir()
    pointer = root / "current.json"
    pointer.write_text('{"directory":"old"}')
    original = pointer.read_bytes()
    def download(**kwargs):
        from pathlib import Path
        for name, data in synthetic_hashes.items():
            (Path(kwargs["local_dir"]) / name).write_bytes(data)
    monkeypatch.setitem(sys.modules, "huggingface_hub", types.SimpleNamespace(
        snapshot_download=download))
    monkeypatch.setattr(LocalEmbeddings, "embed", lambda self, texts: [[1.] + [0.] * 383])
    monkeypatch.setattr(os, "replace", lambda *args: (_ for _ in ()).throw(OSError()))
    with pytest.raises(EmbeddingError):
        prepare_local_model(root)
    assert pointer.read_bytes() == original
    assert not list(root.glob(".staging-*"))


@pytest.mark.parametrize("directory", ["../escape", "/tmp/escape", "nested/model", "..\\escape"])
def test_pointer_rejects_traversal(tmp_path, directory):
    (tmp_path / "current.json").write_text(json.dumps({"directory": directory}))
    with pytest.raises(EmbeddingError):
        LocalEmbeddings(tmp_path).embed(["hello"])


def test_pointer_symlink_rejected(tmp_path):
    source = tmp_path / "source.json"
    source.write_text('{"directory":"version"}')
    (tmp_path / "current.json").symlink_to(source)
    with pytest.raises(EmbeddingError):
        LocalEmbeddings(tmp_path).embed(["hello"])


def test_prepare_corrupt_download_never_activates(tmp_path, monkeypatch):
    from documenta_works.local_embeddings import prepare_local_model
    root = tmp_path / "root"
    monkeypatch.setitem(sys.modules, "huggingface_hub", types.SimpleNamespace(
        snapshot_download=lambda **kwargs: None))
    with pytest.raises(EmbeddingError):
        prepare_local_model(root)
    assert not (root / "current.json").exists()


@pytest.mark.parametrize("filename", ["model_optimized.onnx", "config.json", "tokenizer.json",
                                     "tokenizer_config.json", "special_tokens_map.json"])
def test_hashes_checked_before_tokenizer_load(tmp_path, filename, monkeypatch):
    (tmp_path / filename).write_bytes(b"tampered")
    monkeypatch.setitem(sys.modules, "tokenizers", None)
    with pytest.raises(EmbeddingError) as caught:
        LocalEmbeddings(tmp_path).chunks("hello")
    assert caught.value.code == "model_incompatible"


def test_version_directory_symlink_rejected(tmp_path):
    from documenta_works.local_embeddings import REVISION
    name = REVISION + "-" + "a" * 32
    outside = tmp_path / "outside"
    outside.mkdir()
    (tmp_path / name).symlink_to(outside, target_is_directory=True)
    (tmp_path / "current.json").write_text(json.dumps({"directory": name}))
    with pytest.raises(EmbeddingError):
        LocalEmbeddings(tmp_path).chunks("hello")

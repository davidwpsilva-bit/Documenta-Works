"""Inventory-driven preparation; all Google interactions use the synthetic rig."""
import copy
import json

from documenta_works.operation_budget import BudgetExceeded
from documenta_works.sync import _sync_inventory as sync_inventory
from test_semantic_context import Embeddings, MemoryStore
from test_agent_sync_access import FakeDrive, context
from documenta_works.search import AuthorizedSearch
from documenta_works.semantic_context import SemanticContext
from documenta_works.drive import DriveError


def rig(tmp_path):
    api = FakeDrive()
    api.items["f1"]["mimeType"] = "application/vnd.google-apps.document"
    api.items["f2"] = dict(api.items["f1"], id="f2")
    texts = {"f1": "Restauração de backup.", "f2": "Férias e reembolso."}
    reads = []
    def read(fid):
        reads.append(fid)
        return {"documentId": fid, "body": {"content": [
            {"paragraph": {"elements": [{"textRun": {"content": texts[fid]}}]}}
        ]}}
    api.read_document = read
    sync_inventory(api, context(), tmp_path)
    service = AuthorizedSearch(api, context(), tmp_path)
    store = MemoryStore()
    return api, texts, reads, service, store, SemanticContext(service, store, Embeddings)


def inventory(tmp_path, change):
    path = tmp_path / "inventory_latest.json"
    data = json.loads(path.read_text())
    change(data)
    path.write_text(json.dumps(data))


def test_unchanged_prepare_only_checks_inventory_access(tmp_path):
    api, _, reads, _, store, semantic = rig(tmp_path)
    assert semantic.prepare()["status"] == "complete"
    before = copy.deepcopy(store.state["documents"])
    api.calls.clear()
    reads.clear()
    api.denied.add("f1")
    result = semantic.prepare()
    assert result["status"] == "complete"
    assert result["processed"] == result["pendingDocuments"] == result["failures"] == 0
    assert not reads
    assert not ({"f1", "f2", "client"} & set(api.calls))
    assert "root" in api.calls
    assert store.state["documents"] == before
    assert not semantic.search("Como recuperar dados?")["results"]


def test_changed_inventory_version_embeds_only_changed_doc(tmp_path):
    api, texts, reads, _, store, semantic = rig(tmp_path)
    semantic.prepare()
    api.items["f2"]["version"] = "2"
    texts["f2"] = "Texto revisado."
    sync_inventory(api, context(), tmp_path)
    reads.clear()
    api.calls.clear()
    result = semantic.prepare(1)
    assert result["status"] == "complete"
    assert result["processed"] == 1
    assert reads == ["f2"]
    assert "f1" not in api.calls
    assert store.state["documents"]["f2"]["version"] == "2"


def test_failures_are_reported_and_retry_next_call(tmp_path):
    api, _, reads, _, store, semantic = rig(tmp_path)
    api.denied.add("f1")
    result = semantic.prepare(1)
    assert result["failures"] == 1
    assert result["pendingDocuments"] == 2
    assert semantic.prepare(1)["processed"] == 1  # advances to f2
    api.denied.clear()
    reads.clear()
    result = semantic.prepare(1)
    assert result["status"] == "complete"
    assert result["failures"] == 0
    assert reads == ["f1"]
    assert set(store.state["documents"]) == {"f1", "f2"}


def test_progress_reports_remaining_documents_during_batch(tmp_path):
    _, _, _, _, _, semantic = rig(tmp_path)
    events = []
    result = semantic.prepare(1, progress=events.append)
    assert result["pendingDocuments"] == 1
    assert any(event.get("pendingDocuments") == 2 and event.get("total") == 2
               for event in events)
    assert any(event.get("phase") == "saved" and event.get("pendingDocuments") == 1
               and event.get("indexedDocuments") == 1 for event in events)


def test_progress_does_not_count_stale_vectors_as_indexed(tmp_path):
    api, _, _, _, _, semantic = rig(tmp_path)
    assert semantic.prepare()["status"] == "complete"
    api.items["f2"]["version"] = "2"
    sync_inventory(api, context(), tmp_path)
    events = []
    semantic.prepare(1, progress=events.append)
    pending = next(event for event in events if event["phase"] == "pending")
    assert pending["total"] == 2
    assert pending["indexedDocuments"] == 1
    assert pending["pendingDocuments"] == 1


def test_disabled_docs_api_stops_batch_with_actionable_status(tmp_path):
    api, _, reads, _, store, semantic = rig(tmp_path)

    def disabled(_file_id):
        raise DriveError("docs_api_disabled")

    api.read_document = disabled
    result = semantic.prepare(1)
    assert result["status"] == "docs_api_disabled"
    assert "Google Docs API" in result["message"]
    assert not reads and not store.state["documents"]


def test_removals_pruned_without_authorizing_remaining_docs(tmp_path):
    api, _, reads, _, store, semantic = rig(tmp_path)
    semantic.prepare()
    inventory(tmp_path, lambda data: data.update(files=data["files"][1:]))
    api.calls.clear()
    reads.clear()
    result = semantic.prepare()
    assert result["status"] == "complete"
    assert set(store.state["documents"]) == {"f2"}
    assert not reads and "f2" not in api.calls


def test_final_inventory_version_change_prevents_completion(tmp_path):
    _, _, _, service, _, semantic = rig(tmp_path)
    original = service._current_index
    calls = 0
    def current():
        nonlocal calls
        calls += 1
        result = copy.deepcopy(original())
        if calls >= 2:
            result["files"][0]["version"] = "newer"
        return result
    service._current_index = current
    result = semantic.prepare()
    assert result["status"] == "partial"
    assert result["pendingDocuments"] >= 1


def test_incomplete_inventory_cannot_complete(tmp_path):
    *_, semantic = rig(tmp_path)
    inventory(tmp_path, lambda data: data.update(complete=False))
    assert semantic.prepare()["status"] == "partial"


def test_cursor_is_bound_to_inventory_and_legacy_cursor_is_safe(tmp_path):
    api, texts, reads, _, store, semantic = rig(tmp_path)
    semantic.prepare(1)
    store.state["cursor"] = 9999
    api.items["f1"]["version"] = "2"
    texts["f1"] = "Nova revisão."
    sync_inventory(api, context(), tmp_path)
    reads.clear()
    assert semantic.prepare(1)["status"] == "partial"
    assert reads == ["f1"]
    assert semantic.prepare(1)["status"] == "complete"


def test_budget_interrupt_preserves_checkpoint_and_retries(tmp_path):
    _, _, reads, _, store, semantic = rig(tmp_path)
    model = semantic.model()
    embed = model.embed
    calls = 0
    def interrupted(texts):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise BudgetExceeded()
        return embed(texts)
    model.embed = interrupted
    assert semantic.prepare()["status"] == "partial"
    assert set(store.state["documents"]) == {"f1"}
    model.embed = embed
    reads.clear()
    assert semantic.prepare()["status"] == "complete"
    assert reads == ["f2"]


def test_model_mismatch_never_reuses_or_overwrites_vectors(tmp_path):
    _, _, reads, _, store, semantic = rig(tmp_path)
    semantic.prepare()
    before = copy.deepcopy(store.state)
    semantic.model().fingerprint = "different-model"
    reads.clear()
    assert semantic.prepare()["status"] == "semantic_index_unavailable"
    assert store.state == before and not reads


def test_pending_batch_limit_and_chunk_progress(tmp_path):
    api, texts, reads, _, store, semantic = rig(tmp_path)
    for n in range(205):
        fid = f"doc{n:03}"
        api.items[fid] = dict(api.items["f1"], id=fid)
        texts[fid] = "Conteúdo para o índice."
    sync_inventory(api, context(), tmp_path)
    events = []
    result = semantic.prepare(100, progress=events.append)
    assert result["processed"] == 100
    assert len(reads) == len(store.state["documents"]) == 100
    assert result["pendingDocuments"] == 107
    assert result["failures"] == 0
    assert any(e["phase"] == "embedding" and e["chunksDone"] == e["chunksTotal"] == 1 for e in events)
    assert semantic.prepare(100)["processed"] == 100
    assert semantic.prepare(100)["status"] == "complete"
    reads.clear()
    assert semantic.prepare()["processed"] == 0
    assert not reads


def test_changed_doc_failure_retains_vectors_and_reports_pending(tmp_path):
    api, _, reads, _, store, semantic = rig(tmp_path)
    semantic.prepare()
    previous = copy.deepcopy(store.state["documents"]["f1"])
    api.items["f1"]["version"] = "2"
    sync_inventory(api, context(), tmp_path)
    api.denied.add("f1")
    reads.clear()
    result = semantic.prepare()
    assert result["status"] == "partial"
    assert result["failures"] == result["pendingDocuments"] == result["processed"] == 1
    assert store.state["documents"]["f1"] == previous
    assert not reads
    api.denied.clear()
    assert semantic.prepare()["status"] == "complete"
    assert reads == ["f1"]


def test_revocation_during_embedding_does_not_save_vectors(tmp_path):
    api, _, _, _, store, semantic = rig(tmp_path)
    model = semantic.model()
    embed = model.embed
    def revoked(texts):
        api.denied.add("client")
        return embed(texts)
    model.embed = revoked
    result = semantic.prepare()
    assert result["status"] == "partial"
    assert result["failures"] == result["pendingDocuments"] == 2
    assert not store.state["documents"]


def test_empty_inventory_completes_and_prunes_without_document_calls(tmp_path):
    api, _, reads, _, store, semantic = rig(tmp_path)
    semantic.prepare()
    inventory(tmp_path, lambda data: data.update(files=[]))
    api.calls.clear()
    reads.clear()
    result = semantic.prepare()
    assert result["status"] == "complete"
    assert result["processed"] == result["pendingDocuments"] == result["failures"] == 0
    assert not store.state["documents"] and not reads
    assert set(api.calls) == {"root"}


def test_missing_inventory_version_is_pending_without_read(tmp_path):
    api, _, reads, _, _, semantic = rig(tmp_path)
    inventory(tmp_path, lambda data: data["files"][0].pop("version"))
    result = semantic.prepare()
    assert result["status"] == "partial"
    assert result["failures"] == result["pendingDocuments"] == 1
    assert reads == ["f2"]


def encrypted_rig(tmp_path):
    """Use production validation, encryption and checkpoint persistence."""
    from documenta_works.semantic_store import SemanticStore
    from test_semantic_store import Vault
    api, texts, reads, service, _, semantic = rig(tmp_path)
    store = SemanticStore(tmp_path / "semantic", "synthetic-context", Vault(), Embeddings.fingerprint, 2)
    semantic.store = store
    return api, texts, reads, service, store, semantic


def test_timeout_returns_saved_counters_and_can_continue(tmp_path):
    _, _, reads, _, store, semantic = encrypted_rig(tmp_path)
    model = semantic.model()
    embed = model.embed
    def interrupted(texts):
        if len(reads) == 2:
            raise BudgetExceeded()
        return embed(texts)
    model.embed = interrupted
    result = semantic.prepare()
    assert result["status"] == "partial"
    assert result["processed"] == 1 and result["failures"] == 0
    assert set(store.load()["documents"]) == {"f1"}
    model.embed = embed
    reads.clear()
    assert semantic.prepare()["status"] == "complete"
    assert reads == ["f2"]


def test_timeout_preserves_failures_to_stop_parent_continuation(tmp_path):
    api, _, _, _, store, semantic = encrypted_rig(tmp_path)
    api.denied.add("f1")
    def interrupted(texts):
        raise BudgetExceeded()
    semantic.model().embed = interrupted
    result = semantic.prepare()
    assert result["status"] == "partial"
    assert result["processed"] == result["failures"] == 1
    assert not store.load()["documents"]


def test_timeout_in_final_inventory_returns_all_saved_counters(tmp_path):
    _, _, _, service, store, semantic = encrypted_rig(tmp_path)
    current = service._current_index
    def interrupted():
        if len(store.load()["documents"]) == 2:
            raise BudgetExceeded()
        return current()
    service._current_index = interrupted
    result = semantic.prepare()
    assert result["status"] == "partial"
    assert result["processed"] == 2 and result["failures"] == 0
    assert len(store.load()["documents"]) == 2


def test_timeout_before_checkpoint_reports_zero_counters(tmp_path):
    _, _, _, service, _, semantic = encrypted_rig(tmp_path)
    def interrupted():
        raise BudgetExceeded()
    service._current_index = interrupted
    result = semantic.prepare()
    assert result["status"] == "partial"
    assert result["processed"] == result["failures"] == 0


def seed_chunks(store, counts, versions=None):
    import hashlib
    state = store.load()
    chunk = {"offset": 0, "length": 1, "digest": hashlib.sha256(b"x").hexdigest(), "vector": [1.0, 0.0]}
    state["documents"] = {fid: {"version": (versions or {}).get(fid, "1"),
                                "chunks": [dict(chunk) for _ in range(count)]}
                          for fid, count in counts.items()}
    store.save(state)
    return state["documents"]


def test_aggregate_chunk_limit_blocks_before_embedding_and_preserves_store(tmp_path):
    from documenta_works.semantic_store import MAX_CHUNKS
    _, texts, _, _, store, semantic = encrypted_rig(tmp_path)
    before = seed_chunks(store, {"f1": MAX_CHUNKS - 1})
    texts["f2"] = "x" * 401  # two chunks; aggregate would be MAX_CHUNKS + 1
    embeds = []
    semantic.model().embed = lambda texts: embeds.append(texts) or [[1.0, 0.0] for _ in texts]
    for _ in range(2):
        result = semantic.prepare()
        assert result["status"] == "semantic_index_limit"
        assert not embeds
        assert store.load()["documents"] == before


def test_aggregate_chunk_limit_allows_exact_boundary(tmp_path):
    from documenta_works.semantic_store import MAX_CHUNKS
    _, _, _, _, store, semantic = encrypted_rig(tmp_path)
    seed_chunks(store, {"f1": MAX_CHUNKS - 1})
    assert semantic.prepare()["status"] == "complete"
    assert sum(len(doc["chunks"]) for doc in store.load()["documents"].values()) == MAX_CHUNKS


def test_replacing_document_excludes_its_previous_chunks_from_limit(tmp_path):
    from documenta_works.semantic_store import MAX_CHUNKS
    _, _, _, _, store, semantic = encrypted_rig(tmp_path)
    seed_chunks(store, {"f1": MAX_CHUNKS - 1, "f2": 1}, versions={"f1": "old"})
    result = semantic.prepare()
    assert result["status"] == "complete"
    assert result["processed"] == 1
    assert sum(len(doc["chunks"]) for doc in store.load()["documents"].values()) == 2


def test_limit_in_later_document_preserves_earlier_checkpoint(tmp_path):
    from documenta_works.semantic_store import MAX_CHUNKS
    api, texts, _, _, store, semantic = encrypted_rig(tmp_path)
    api.items["f3"] = dict(api.items["f1"], id="f3")
    texts["f3"] = "x" * 401
    sync_inventory(api, context(), tmp_path)
    seed_chunks(store, {"f1": MAX_CHUNKS - 2})
    embeds = []
    semantic.model().embed = lambda texts: embeds.append(texts) or [[1.0, 0.0] for _ in texts]
    result = semantic.prepare()
    assert result["status"] == "semantic_index_limit"
    assert result["processed"] == 1 and result["failures"] == 1
    assert len(embeds) == 1
    assert set(store.load()["documents"]) == {"f1", "f2"}


def test_single_document_chunk_overflow_returns_explicit_limit_before_embed(tmp_path):
    from documenta_works.semantic_store import MAX_CHUNKS
    _, _, _, _, store, semantic = encrypted_rig(tmp_path)
    model = semantic.model()
    model.chunks = lambda text: [{"offset": 0, "length": 1, "text": text[:1]} for _ in range(MAX_CHUNKS + 1)]
    embeds = []
    model.embed = lambda texts: embeds.append(texts) or [[1.0, 0.0] for _ in texts]
    result = semantic.prepare()
    assert result["status"] == "semantic_index_limit"
    assert result["processed"] == 0 and result["failures"] == 1
    assert not embeds and not store.load()["documents"]

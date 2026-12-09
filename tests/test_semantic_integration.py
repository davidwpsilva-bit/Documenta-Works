from types import SimpleNamespace

import pytest

from documenta_works.browser_setup import SetupController
from documenta_works.mcp_server import create_server
from documenta_works.paths import resolve_paths
from documenta_works.request_audit import RequestJournal


@pytest.mark.asyncio
async def test_index_tool_discloses_local_writes_and_journals_no_text(tmp_path):
    class Service:
        def prepare_context_index(self, max_documents):
            return {'status': 'complete', 'processed': max_documents, 'local': True}
    server = create_server(lambda: Service(), lambda: RequestJournal(tmp_path))
    tools = await server.list_tools()
    indexed = next(t for t in tools if t.name == 'prepare_context_index')
    assert indexed.annotations.readOnlyHint is False
    result = await server.call_tool('prepare_context_index', {'max_documents': 1})
    assert 'complete' in str(result) and 'local' in str(result)
    assert any(b'prepare_context_index' in p.read_bytes() for p in tmp_path.rglob('*') if p.is_file())


def test_ui_indexing_is_explicit_preserves_ready_and_sanitized(tmp_path, monkeypatch):
    controller = SetupController(resolve_paths(tmp_path, 'linux'))
    controller.ready = True
    controller.command = 'codex'
    calls = []
    service = SimpleNamespace(prepare_context_index=lambda max_documents, progress=None: calls.append(max_documents) or {
        'status': 'partial', 'indexedDocuments': 12, 'pendingDocuments': 3})
    monkeypatch.setattr('documenta_works.config.load_service', lambda path: service)
    controller.prepare_semantic_index()
    assert calls == [100] and controller.ready and controller.command == 'codex'
    assert 'em parte' in controller.message.lower()

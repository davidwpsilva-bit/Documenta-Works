"""Normal update repairs versions omitted from the Drive Changes feed."""
import pytest

from documenta_works.search import AuthorizedSearch
from documenta_works.semantic_context import SemanticContext
from documenta_works.sync import sync_inventory
from test_incremental_sync import ChangesDrive, CTX, baseline, snapshot
from test_semantic_context import MemoryStore, Embeddings


@pytest.fixture
def stale_pending(tmp_path):
    api = ChangesDrive()
    for fid in ('one', 'two'):
        api.items[fid].update(mimeType='application/vnd.google-apps.document', version='1',
                             webViewLink=f'https://docs.google.com/document/d/{fid}/edit')
    api.read_document = lambda fid: {'documentId': fid, 'body': {'content': [
        {'paragraph': {'elements': [{'textRun': {'content': 'Restauração de backup.'}}]}}
    ]}}
    baseline(api, tmp_path)
    service = AuthorizedSearch(api, CTX, tmp_path)
    store = MemoryStore()
    service.semantic = SemanticContext(service, store, lambda: Embeddings())
    assert service.semantic.prepare(100)['status'] == 'complete'
    del store.state['documents']['one']
    api.items['one']['version'] = '2'
    api.changes_for()  # Deliberately no event for the modified document.
    assert sync_inventory(api, CTX, tmp_path)['status'] == 'complete'
    assert next(f for f in snapshot(tmp_path)['files'] if f['id'] == 'one')['version'] == '1'
    return api, service, store


@pytest.mark.parametrize('missing_parent', [False, True])
def test_normal_update_and_prepare_repairs_stale_pending_without_full_scan(stale_pending, tmp_path, missing_parent):
    api, service, store = stale_pending
    if missing_parent:
        original_get = api.get
        def get(fid):
            value = original_get(fid)
            if fid == 'one':
                value.pop('parents', None)
            return value
        api.get = get
    cursor = snapshot(tmp_path)['driveChanges']['tokens']
    api.listed.clear()
    result = service.prepare_context_index(100)
    assert result['status'] == 'complete'
    assert result['pendingDocuments'] == 0
    assert store.state['documents']['one']['version'] == '2'
    updated = snapshot(tmp_path)
    assert next(f for f in updated['files'] if f['id'] == 'one')['version'] == '2'
    assert updated['driveChanges']['nodes']['one']['version'] == '2'
    assert updated['driveChanges']['nodes']['one']['parents'] == ['a']
    assert updated['driveChanges']['tokens'] == cursor
    assert 'b' not in api.listed and 'actual' not in api.listed
    api.pages['next'] = {'changes': [], 'newStartPageToken': 'after-repair'}
    assert sync_inventory(api, CTX, tmp_path)['status'] == 'complete'
    assert next(f for f in snapshot(tmp_path)['files'] if f['id'] == 'one')['version'] == '2'


def test_pending_metadata_refresh_never_restores_document_moved_outside(stale_pending, tmp_path):
    api, service, store = stale_pending
    from test_incremental_sync import folder
    api.items['outside'] = folder('outside')
    api.items['one']['parents'] = ['outside']
    before = (tmp_path/'inventory_latest.json').read_bytes()
    result = service.prepare_context_index(100)
    assert result['status'] == 'partial'
    assert 'one' not in store.state['documents']
    assert (tmp_path/'inventory_latest.json').read_bytes() == before


def test_stale_ids_are_reported_for_targeted_reconciliation(stale_pending):
    _, service, _ = stale_pending
    result = service.semantic.prepare(100)
    assert result['failureReasons']['stale_inventory'] == 1
    assert result['staleInventoryIds'] == ['one']


def test_document_changing_during_retry_stays_pending(stale_pending):
    api, service, store = stale_pending
    original_read = api.read_document
    reads = []
    def read(fid):
        reads.append(fid)
        value = original_read(fid)
        if fid == 'one':
            api.items['one']['version'] = '3'
        return value
    api.read_document = read
    result = service.prepare_context_index(100)
    assert result['status'] == 'partial'
    assert result['failureReasons']['stale_document'] == 1
    assert reads.count('one') == 1
    assert 'one' not in store.state['documents']


def test_refresh_network_failure_preserves_inventory_and_cursor(stale_pending, tmp_path):
    from documenta_works.drive import DriveError
    api, service, _ = stale_pending
    before = (tmp_path/'inventory_latest.json').read_bytes()
    original_get = api.get
    calls = []
    def get(fid):
        if fid == 'one':
            calls.append(fid)
            if len(calls) == 2:
                raise DriveError('network_unavailable')
        return original_get(fid)
    api.get = get
    result = service._refresh_document_metadata(['one'])
    assert result == {'updated': 0, 'status': 'network_unavailable'}
    assert (tmp_path/'inventory_latest.json').read_bytes() == before


def test_normal_update_does_not_compete_with_active_sync(stale_pending, tmp_path):
    from documenta_works.sync_checkpoint import checkpoint_lock
    _, service, _ = stale_pending
    before = (tmp_path/'inventory_latest.json').read_bytes()
    with checkpoint_lock(tmp_path/'.sync.lock'):
        result = service.prepare_context_index(100)
    assert result['status'] == 'partial'
    assert result['metadataRefresh'] == {'updated': 0, 'status': 'sync_in_progress'}
    assert (tmp_path/'inventory_latest.json').read_bytes() == before

from types import SimpleNamespace

import pytest

from documenta_works.drive import DriveClient, DriveError
from documenta_works.mcp_server import create_server
from documenta_works.request_audit import RequestJournal
from test_context_search import rig, DOC


def client():
    return DriveClient(SimpleNamespace(scopes=['https://www.googleapis.com/auth/documents.readonly']))


def test_drive_query_is_escaped_and_only_ids_requested():
    api = client()
    calls = []
    def request(endpoint, params):
        calls.append((endpoint, params))
        return {'files': [{'id': 'f1', 'name': 'MUST NOT RETURN'}], 'nextPageToken': 'next', 'incompleteSearch': True}
    api._request = request
    result = api.search_content(["quinn's", 'paper\\draft'], page_token='page')
    assert result == {'files': [{'id': 'f1'}], 'nextPageToken': 'next', 'incompleteSearch': True}
    params = calls[0][1]
    assert "fullText contains 'quinn\\'s'" in params['q']
    assert "fullText contains 'paper\\\\draft'" in params['q']
    assert "mimeType = '" + DOC + "'" in params['q']
    assert params['fields'] == 'nextPageToken,incompleteSearch,files(id)'
    assert params['pageToken'] == 'page'


@pytest.mark.parametrize('terms', [[], ['x'] * 13, [None], ['x\n'], ['a' * 81]])
def test_adapter_rejects_invalid_terms(terms):
    api = client()
    api._request = lambda *args: pytest.fail('Invalid query must never reach Google')
    with pytest.raises(DriveError, match='invalid_query'):
        api.search_content(terms)


def test_page_limit_and_cycle_fail_safely(tmp_path):
    api, bodies, service = rig(tmp_path)
    calls = []
    def search(terms, page_token=None):
        calls.append(page_token)
        return {'files': [], 'nextPageToken': str(len(calls))}
    api.search_content = search
    result = service.search_keyword_context('migração banco')
    assert len(calls) == 3 and result['status'] == 'partial'
    api.search_content = lambda *args, **kwargs: {'files': [], 'nextPageToken': 'same'}
    assert service.search_keyword_context('migração banco')['status'] == 'access_unverified'


def test_limit_reached_and_duplicate_ids_do_not_repeat_reads(tmp_path):
    api, bodies, service = rig(tmp_path)
    api.items['f2'] = dict(api.items['f1'], id='f2', webViewLink='https://docs.google.com/document/d/f2/edit')
    bodies['f2'] = bodies['f1']
    from documenta_works.sync import sync_inventory
    from test_agent_sync_access import context
    sync_inventory(api, context(), tmp_path)
    api.search_content = lambda *args, **kwargs: {'files': [{'id': 'f1'}, {'id': 'f1'}, {'id': 'f2'}]}
    result = service.search_keyword_context('migração banco', limit=1)
    assert api.reads == ['f1'] and result['status'] == 'partial'
    assert len(result['results']) == 1


@pytest.mark.asyncio
async def test_mcp_context_registered_and_journal_does_not_save_query_or_text(tmp_path):
    class Service:
        def search_context(self, query, client, limit):
            return {'status': 'ok', 'results': [{'text': 'PRIVATE_CONTENT', 'source': {'webViewLink': 'https://docs.google.com/document/d/f1/edit'}}]}
    server = create_server(lambda: Service(), lambda: RequestJournal(tmp_path))
    result = await server.call_tool('search_context', {'query': 'PRIVATE_QUESTION'})
    assert 'PRIVATE_CONTENT' in str(result) and 'webViewLink' in str(result)
    contents = b''.join(p.read_bytes() for p in tmp_path.rglob('*') if p.is_file())
    assert b'search_context' in contents
    assert b'PRIVATE_CONTENT' not in contents and b'PRIVATE_QUESTION' not in contents


def test_renamed_client_does_not_match_stale_inventory_name(tmp_path):
    api, bodies, service = rig(tmp_path)
    api.items['client']['name'] = 'Empresa diferente'
    result = service.search_keyword_context('migração banco', client='Empresa Árvore')
    assert not result['results'] and not api.reads


def test_expired_budget_does_not_start_another_client_verification(tmp_path, monkeypatch):
    api, bodies, service = rig(tmp_path)
    clock = [0]
    monkeypatch.setattr('documenta_works.context_search.time.monotonic', lambda: clock[0])
    def search(*args, **kwargs):
        clock[0] = 100
        return {'files': [{'id': 'f1'}]}
    api.search_content = search
    service._authorized = lambda *args, **kwargs: pytest.fail('Budget expired before client check')
    result = service.search_keyword_context('migração banco', client='Empresa Árvore')
    assert result['status'] == 'partial' and not result['results']


def test_confirmed_alias_does_not_survive_move_to_another_client(tmp_path):
    import json
    api, bodies, service = rig(tmp_path)
    (tmp_path / 'folder_associations.json').write_text(json.dumps({'client': {'confirmed': True, 'name': 'Apelido aprovado'}}))
    assert service.search_keyword_context('migração banco', client='Apelido aprovado')['results']
    old_read = api.read_document
    api.items['other-client'] = {'id': 'other-client', 'name': 'Outra empresa', 'mimeType': 'application/vnd.google-apps.folder', 'parents': ['root']}
    def read(fid):
        result = old_read(fid)
        api.items[fid]['parents'] = ['other-client']
        return result
    api.read_document = read
    result = service.search_keyword_context('migração banco', client='Apelido aprovado')
    assert not result['results'] and result['status'] == 'partial'


def test_revoked_alias_during_read_holds_context(tmp_path):
    import json
    api, bodies, service = rig(tmp_path)
    associations = tmp_path / 'folder_associations.json'
    associations.write_text(json.dumps({'client': {'confirmed': True, 'name': 'Apelido aprovado'}}))
    old_read = api.read_document
    def read(fid):
        result = old_read(fid)
        associations.write_text('{}')
        return result
    api.read_document = read
    result = service.search_keyword_context('migração banco', client='Apelido aprovado')
    assert result['status'] == 'partial' and not result['results']


def test_caps_content_reads_without_exposing_unverified_counts(tmp_path):
    api, bodies, service = rig(tmp_path)
    for number in range(20):
        fid = f'other{number}'
        api.items[fid] = dict(api.items['f1'], id=fid)
        bodies[fid] = 'Assunto diferente.'
    bodies['f1'] = 'Assunto diferente.'
    from documenta_works.sync import sync_inventory
    from test_agent_sync_access import context
    sync_inventory(api, context(), tmp_path)
    result = service.search_keyword_context('migração banco')
    assert len(api.reads) == 10 and result['status'] == 'partial'
    assert not result['results']
    assert 'totalCandidates' not in result and 'total' not in result


def test_changed_version_before_return_drops_excerpt(tmp_path):
    api, bodies, service = rig(tmp_path)
    original = service._authorized
    checks = []
    def authorize(item, strict=False):
        checks.append(1)
        if len(checks) == 3:
            api.items['f1']['version'] = '2'
        return original(item, strict=strict)
    service._authorized = authorize
    result = service.search_keyword_context('migração banco')
    assert not result['results'] and result['status'] == 'partial'


def test_invalid_client_does_not_disable_client_filter(tmp_path):
    api, bodies, service = rig(tmp_path)
    for invalid in ['!!!', '   ']:
        result = service.search_keyword_context('migração banco', client=invalid)
        assert result['status'] == 'invalid_request' and not result['results']
    assert not api.searches and not api.reads


def test_tab_name_is_not_body_evidence(tmp_path):
    api, bodies, service = rig(tmp_path)
    def read(fid):
        return {'documentId': fid, 'tabs': [{'tabProperties': {'title': 'Migração banco'},
            'documentTab': {'body': {'content': [{'paragraph': {'elements': [
                {'textRun': {'content': 'Assunto sem os termos procurados.'}}
            ]}}]}}}]}
    api.read_document = read
    result = service.search_keyword_context('migração banco')
    assert not result['results']


def test_removal_from_inventory_during_read_holds_text(tmp_path):
    import json
    api, bodies, service = rig(tmp_path)
    old_read = api.read_document
    def read(fid):
        result = old_read(fid)
        path = tmp_path / 'inventory_latest.json'
        inventory = json.loads(path.read_text())
        inventory['files'] = []
        path.write_text(json.dumps(inventory))
        return result
    api.read_document = read
    result = service.search_keyword_context('migração banco')
    assert result['status'] == 'partial' and not result['results']


def test_budget_is_enforced_between_internal_authorization_and_content_operations(tmp_path, monkeypatch):
    api, bodies, service = rig(tmp_path)
    clock = [0]
    monkeypatch.setattr('documenta_works.context_search.time.monotonic', lambda: clock[0])
    old_get = api.get
    calls = []
    def get(fid):
        calls.append((fid, clock[0]))
        value = old_get(fid)
        if fid == 'f1':
            clock[0] += 50
        return value
    api.get = get
    result = service.search_keyword_context('migração banco')
    assert result['status'] == 'partial' and not result['results']
    assert not api.reads
    assert not any(start >= 45 for _, start in calls)
    # A cancelled search must not poison the next call in the same worker.
    api.get = old_get
    assert service.search_keyword_context('migração banco')['results']

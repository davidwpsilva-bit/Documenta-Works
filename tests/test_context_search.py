import json

import pytest

from documenta_works.drive import DriveError
from documenta_works.search import AuthorizedSearch
from documenta_works.sync import sync_inventory
from test_agent_sync_access import FakeDrive, context

DOC = 'application/vnd.google-apps.document'


def rig(tmp_path):
    api = FakeDrive()
    api.items['f1']['mimeType'] = DOC
    api.items['f1']['name'] = 'Documento sem tema no título'
    bodies = {'f1': 'Planejamos a migração do banco PostgreSQL para Aurora.'}
    api.reads, api.searches = [], []

    def read(fid):
        api.reads.append(fid)
        return {'documentId': fid, 'body': {'content': [
            {'paragraph': {'elements': [{'textRun': {'content': bodies[fid]}}]}}
        ]}}

    def search(terms, page_token=None):
        api.searches.append((terms, page_token))
        return {'files': [{'id': fid} for fid in bodies], 'nextPageToken': None}

    api.read_document, api.search_content = read, search
    sync_inventory(api, context(), tmp_path)
    return api, bodies, AuthorizedSearch(api, context(), tmp_path)


def test_searches_body_when_title_does_not_match(tmp_path):
    api, bodies, service = rig(tmp_path)
    assert not service.search('', query='migração banco')['results']
    result = service.search_keyword_context('Qual documento fala sobre migração de banco?')
    assert result['status'] == 'ok' and len(result['results']) == 1
    hit = result['results'][0]
    assert 'PostgreSQL para Aurora' in hit['text']
    assert hit['source']['fileId'] == 'f1' and hit['source']['webViewLink']
    assert hit['matchedTerms'] == ['migracao', 'banco']
    assert result['basis'] == 'drive_fulltext_verified_content'
    assert all(b'PostgreSQL' not in p.read_bytes() for p in tmp_path.rglob('*') if p.is_file())


def test_finds_passage_after_first_read_page(tmp_path):
    api, bodies, service = rig(tmp_path)
    bodies['f1'] = 'Introdução. ' * 2000 + 'Migração do banco confirmada no anexo.'
    result = service.search_keyword_context('migração banco')
    hit = result['results'][0]
    assert hit['offset'] > 12000 and len(hit['text']) <= 1200
    assert 'anexo' in hit['text']


def test_metadata_only_match_is_not_content_evidence(tmp_path):
    api, bodies, service = rig(tmp_path)
    api.items['f1']['name'] = 'Migração banco'
    bodies['f1'] = 'Este documento trata de outro assunto.'
    result = service.search_keyword_context('migração banco')
    assert result['results'] == [] and result['status'] == 'ok'


def test_outside_inventory_ids_never_read_or_exposed(tmp_path):
    api, bodies, service = rig(tmp_path)
    bodies['outside-secret'] = 'PRIVATE'
    result = service.search_keyword_context('migração banco')
    assert api.reads == ['f1']
    assert 'outside-secret' not in json.dumps(result)
    assert 'PRIVATE' not in json.dumps(result)


@pytest.mark.parametrize('failure', ['move', 'revoke', 'account'])
def test_invalid_access_returns_no_context(tmp_path, failure):
    api, bodies, service = rig(tmp_path)
    if failure == 'move':
        api.items['client']['parents'] = ['outside']
    elif failure == 'revoke':
        api.denied.add('client')
    else:
        api.identity = lambda: 'other'
    result = service.search_keyword_context('migração banco')
    assert not result['results'] and not api.reads
    assert 'PostgreSQL' not in json.dumps(result)


def test_revocation_after_first_read_drops_retained_results(tmp_path):
    api, bodies, service = rig(tmp_path)
    old_read = service._authorized
    calls = []
    def auth(original, strict=False):
        calls.append(1)
        if len(calls) >= 3:
            raise DriveError('access_denied')
        return old_read(original, strict=strict)
    service._authorized = auth
    result = service.search_keyword_context('migração banco')
    assert not result['results'] and 'PostgreSQL' not in json.dumps(result)


def test_client_filter_and_unknown_client_do_not_expose_stale_names(tmp_path):
    api, bodies, service = rig(tmp_path)
    assert service.search_keyword_context('migração banco', client='Empresa Árvore')['results']
    api.searches.clear()
    result = service.search_keyword_context('migração banco', client='Empresa diferente')
    assert result['status'] == 'client_not_found' and not result['results'] and not api.searches
    assert 'Empresa Árvore' not in json.dumps(result)


def test_pages_google_and_marks_incomplete_coverage(tmp_path):
    api, bodies, service = rig(tmp_path)
    def search(terms, page_token=None):
        api.searches.append(page_token)
        return {'files': [] if page_token is None else [{'id': 'f1'}],
                'nextPageToken': 'page-2' if page_token is None else None,
                'incompleteSearch': page_token is not None}
    api.search_content = search
    result = service.search_keyword_context('migração banco')
    assert api.searches == [None, 'page-2']
    assert result['results'] and result['status'] == 'partial'
    assert not result['coverage']['complete']


def test_query_validation_happens_before_network(tmp_path):
    api, bodies, service = rig(tmp_path)
    for query in ['', 'a' * 301, 'qual o que de sobre', None]:
        assert service.search_keyword_context(query)['status'] == 'invalid_request'
    assert not api.searches and not api.reads


def test_missing_consent_is_actionable(tmp_path):
    api, bodies, service = rig(tmp_path)
    def search(terms, page_token=None):
        raise DriveError('content_authorization_required')
    api.search_content = search
    result = service.search_keyword_context('migração banco')
    assert result['status'] == 'content_authorization_required' and not result['results']

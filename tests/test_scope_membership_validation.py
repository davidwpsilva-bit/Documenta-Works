"""Security cases for live folder membership when files.get omits parents.

Live folder listings must prove membership; stale inventory alone is insufficient.
"""
from copy import deepcopy

import pytest

from documenta_works.folder_scope import SelectedFolders, selection_id
from documenta_works.search import AuthorizedSearch
from documenta_works.sync import sync_inventory
from test_agent_sync_access import FakeDrive, context, FOLDER


@pytest.fixture
def membership(tmp_path):
    api = FakeDrive()
    api.items['boundary'] = dict(api.items.pop('root'), id='boundary')
    api.items['client']['parents'] = ['boundary']
    ctx = dict(context(), root_id='boundary')
    api.items['f1']['mimeType'] = 'application/vnd.google-apps.document'
    api.reads = []
    def read(fid):
        api.reads.append(fid)
        return {'documentId': fid, 'body': {'content': [
            {'paragraph': {'elements': [{'textRun': {'content': 'Authorized test evidence.'}}]}}
        ]}}
    api.read_document = read
    sync_inventory(api, ctx, tmp_path)
    raw_get = api.get
    def get(fid):
        value = raw_get(fid)
        if fid == 'f1':
            value.pop('parents', None)
        return value
    api.get = get
    return api, AuthorizedSearch(api, ctx, tmp_path)


@pytest.mark.parametrize('selected', [False, True])
def test_live_listing_inside_selected_boundary_allows_parentless_document(membership, selected):
    api, service = membership
    if selected:
        ctx = dict(context(), root_id=selection_id(['boundary']), root_ids=['boundary'])
        service = AuthorizedSearch(SelectedFolders(api, ctx), ctx, service.index.data_dir)
        service.index.load()
        service.index.inventory['rootId'] = ctx['root_id']
    result = service.read_document('f1')
    assert result['status'] == 'ok'
    assert result['text'] == 'Authorized test evidence.'
    expected_path = ['Documentação', 'Empresa Árvore'] if selected else ['Empresa Árvore']
    assert result['source']['path'] == expected_path


def test_missing_parent_and_no_live_membership_never_releases_content(membership):
    api, service = membership
    api.items['f1']['parents'] = ['elsewhere']
    result = service.read_document('f1')
    assert result['contentRead'] is False
    assert 'text' not in result
    assert not api.reads


def test_parent_moved_outside_selection_never_releases_content(membership):
    api, service = membership
    api.items['outside'] = {'id': 'outside', 'name': 'Other', 'mimeType': FOLDER}
    api.items['client']['parents'] = ['outside']
    result = service.read_document('f1')
    assert result['contentRead'] is False
    assert 'text' not in result
    assert not api.reads


def test_inaccessible_parent_never_releases_content(membership):
    api, service = membership
    api.denied.add('client')
    result = service.read_document('f1')
    assert result['contentRead'] is False
    assert 'text' not in result
    assert not api.reads


def test_multiple_live_parents_are_not_replaced_by_inventory_parent(membership):
    api, service = membership
    api.get = lambda fid: deepcopy(api.items[fid])
    api.items['f1']['parents'] = ['client', 'outside']
    result = service.read_document('f1')
    assert result['contentRead'] is False
    assert 'text' not in result
    assert not api.reads


@pytest.mark.parametrize('change', ['move', 'revoke', 'version'])
def test_post_read_revalidation_rejects_changes_after_live_membership(membership, change):
    api, service = membership
    original_read = api.read_document
    def read(fid):
        value = original_read(fid)
        if change == 'move':
            api.items['f1']['parents'] = ['outside']
        elif change == 'revoke':
            api.denied.add('client')
        else:
            api.items['f1']['version'] = '2'
        return value
    api.read_document = read
    result = service.read_document('f1')
    assert api.reads == ['f1'], 'The valid pre-read membership must be exercised first'
    assert result['contentRead'] is False
    assert 'text' not in result


def test_membership_can_be_confirmed_after_first_listing_page(membership):
    api, service = membership
    original_children = api.children
    def children(fid):
        if fid == 'client':
            # Drive adapter flattens pages into this iterator.
            yield {'id': 'other', 'name': 'Other document', 'mimeType': 'application/vnd.google-apps.document', 'parents': ['client']}
        yield from original_children(fid)
    api.children = children
    result = service.read_document('f1')
    assert result['status'] == 'ok'
    assert result['text'] == 'Authorized test evidence.'


def test_interrupted_parent_listing_never_releases_content(membership):
    api, service = membership
    def children(fid):
        yield {'id': 'other', 'name': 'Other document', 'mimeType': 'application/vnd.google-apps.document'}
        raise OSError('Simulated interrupted listing')
    api.children = children
    result = service.read_document('f1')
    assert result['contentRead'] is False
    assert 'text' not in result
    assert not api.reads


@pytest.mark.parametrize('mismatch', ['wrong_id', 'trashed', 'version', 'mime'])
def test_live_listing_cannot_authorize_a_different_or_changed_document(membership, mismatch):
    api, service = membership
    entry = dict(api.items['f1'])
    if mismatch == 'wrong_id':
        entry['id'] = 'different'
    elif mismatch == 'trashed':
        entry['trashed'] = True
    elif mismatch == 'version':
        entry['version'] = '2'
    else:
        entry['mimeType'] = FOLDER
    api.children = lambda fid: iter([entry])
    result = service.read_document('f1')
    assert result['contentRead'] is False
    assert 'text' not in result
    assert not api.reads


def test_membership_listing_is_bounded_and_cannot_use_a_late_match(membership):
    api, service = membership
    def children(fid):
        for i in range(10001):
            yield {'id': f'other{i}', 'mimeType': 'application/vnd.google-apps.document'}
        yield dict(api.items['f1'])
    api.children = children
    result = service.read_document('f1')
    assert result['contentRead'] is False
    assert 'text' not in result
    assert not api.reads


@pytest.mark.parametrize('selected', [False, True])
def test_missing_resource_key_is_discovered_under_selected_root(membership, selected):
    from documenta_works.drive import DriveError
    api, service = membership
    raw_get, raw_children = api.get, api.children
    discovered = set()
    def get(fid):
        if fid == 'client' and fid not in discovered:
            raise DriveError('not_found')
        return raw_get(fid)
    def children(fid):
        for item in raw_children(fid):
            if fid == 'boundary' and item['id'] == 'client':
                discovered.add('client')
            yield item
    api.get, api.children = get, children
    if selected:
        ctx = dict(context(), root_id=selection_id(['boundary']), root_ids=['boundary'])
        service = AuthorizedSearch(SelectedFolders(api, ctx), ctx, service.index.data_dir)
        service.index.load()
        service.index.inventory['rootId'] = ctx['root_id']
    result = service.read_document('f1')
    assert result['status'] == 'ok'
    assert result['text'] == 'Authorized test evidence.'


def test_key_discovery_never_searches_outside_selected_roots(membership):
    from documenta_works.drive import DriveError
    api, service = membership
    raw_get, raw_children = api.get, api.children
    api.items['client']['parents'] = ['outside']
    def get(fid):
        if fid == 'client':
            raise DriveError('not_found')
        return raw_get(fid)
    visited = []
    def children(fid):
        visited.append(fid)
        assert fid != 'outside', 'Discovery must not expand beyond selected roots'
        yield from raw_children(fid)
    api.get, api.children = get, children
    result = service.read_document('f1')
    assert result['contentRead'] is False
    assert not api.reads
    assert visited == ['boundary']


def test_permission_denial_does_not_trigger_resource_key_discovery(membership):
    api, service = membership
    api.denied.add('client')
    api.children = lambda fid: pytest.fail('Explicit denial must not trigger discovery')
    result = service.read_document('f1')
    assert result['contentRead'] is False
    assert not api.reads


def test_resource_key_discovery_uses_drive_header_without_exposing_key(tmp_path):
    import io
    import json
    from urllib.error import HTTPError
    from urllib.parse import urlsplit, parse_qs
    from documenta_works.drive import DriveClient
    from test_agent_drive import Credentials
    file = {'id': 'f1', 'name': 'Evidence', 'mimeType': 'application/vnd.google-apps.document', 'version': '1'}
    folder = {'id': 'client', 'name': 'Customer', 'mimeType': FOLDER, 'parents': ['boundary']}
    def opener(request, **kwargs):
        parts = urlsplit(request.full_url)
        if parts.path.endswith('/files/f1'):
            value = file
        elif parts.path.endswith('/files/client'):
            if request.get_header('X-goog-drive-resource-keys') != 'client/TEST_RESOURCE_KEY':
                raise HTTPError(request.full_url, 404, '', {}, io.BytesIO(b'{}'))
            value = folder
        elif parts.path.endswith('/files'):
            query = parse_qs(parts.query)['q'][0]
            if query == "'boundary' in parents and trashed = false":
                value = {'files': [dict(folder, resourceKey='TEST_RESOURCE_KEY')]}
            elif query == "'client' in parents and trashed = false":
                value = {'files': [file]}
            else:
                pytest.fail('Unexpected scope queried')
        else:
            pytest.fail('Unexpected endpoint')
        return io.BytesIO(json.dumps(value).encode())
    api = DriveClient(Credentials(), opener=opener)
    service = AuthorizedSearch(api, dict(context(), root_id='boundary'), tmp_path)
    result = service._authorized(dict(file, parents=['client']), strict=True)
    assert result['path'] == ['Customer']
    assert result['id'] == 'f1'
    assert 'TEST_RESOURCE_KEY' not in json.dumps(result)
    assert not [path for path in tmp_path.rglob('*') if path.is_file()]


def test_resource_key_discovery_has_a_total_listing_limit(membership):
    from documenta_works.drive import DriveError
    api, service = membership
    raw_get = api.get
    def get(fid):
        if fid == 'client':
            raise DriveError('not_found')
        return raw_get(fid)
    def children(fid):
        for i in range(10001):
            yield {'id': f'other{i}', 'mimeType': 'application/vnd.google-apps.document'}
        pytest.fail('Discovery must stop before exhausting an unbounded listing')
    api.get, api.children = get, children
    result = service.read_document('f1')
    assert result['contentRead'] is False
    assert not api.reads

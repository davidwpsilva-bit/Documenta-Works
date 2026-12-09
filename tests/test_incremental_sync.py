import json
from copy import deepcopy

import pytest

from documenta_works.drive import DriveError, FOLDER
from documenta_works.folder_scope import SelectedFolders, selection_id
from documenta_works.paths import atomic_json
from documenta_works.sync import sync_inventory


def folder(fid, parent=None, **kw):
    return dict(id=fid, name=fid, mimeType=FOLDER,
                parents=[parent] if parent else [], **kw)


def doc(fid, parent, **kw):
    return dict(id=fid, name=fid, mimeType='application/pdf', parents=[parent], **kw)


class ChangesDrive:
    def __init__(self):
        self.items = {'actual': folder('actual'), 'a': folder('a', 'actual'),
                      'one': doc('one', 'a'), 'b': folder('b', 'actual'),
                      'two': doc('two', 'b')}
        self.pages = {'s': {'changes': [], 'newStartPageToken': 'n'}}
        self.starts, self.listed, self.changed, self.denied = [], [], [], set()
        self.resource_keys = {}
        self.fail_folder = None

    def identity(self):
        return 'account'

    def get(self, fid):
        fid = 'actual' if fid == 'root' else fid
        if fid in self.denied:
            raise DriveError('access_denied')
        if fid not in self.items:
            raise DriveError('not_found')
        return deepcopy(self.items[fid])

    def children(self, fid):
        self.listed.append(fid)
        if fid == self.fail_folder:
            raise DriveError('network_unavailable')
        return [deepcopy(x) for x in self.items.values() if fid in x.get('parents', [])]

    def start_page_token(self, drive_id=None):
        self.starts.append(drive_id)
        return 's'

    def changes(self, token, drive_id=None):
        self.changed.append((drive_id, token))
        page = self.pages[token]
        if isinstance(page, Exception):
            raise page
        return deepcopy(page)

    def changes_for(self, *ids, removed=()):
        self.pages['n'] = {'changes': [dict(fileId=fid, removed=fid in removed)
                                      for fid in ids], 'newStartPageToken': 'next'}
        self.listed.clear()


CTX = dict(account_id='account', root_id='root')


def snapshot(tmp):
    return json.loads((tmp / 'inventory_latest.json').read_text())


def baseline(api, tmp, ctx=CTX):
    result = sync_inventory(api, ctx, tmp)
    assert result['status'] == 'complete', result
    assert result['mode'] == 'baseline'
    return snapshot(tmp)


def test_baseline_captures_before_first_listing_and_cursor_is_atomic(tmp_path):
    api = ChangesDrive()
    original = api.children
    def children(fid):
        assert api.starts == [None]
        work = json.loads((tmp_path / 'incremental-baseline.json').read_text())
        assert work['tokens'] == {'user': 's'}
        return original(fid)
    api.children = children
    old = baseline(api, tmp_path)
    assert old['driveChanges']['tokens'] == {'user': 'n'}
    assert old['driveChanges']['roots'] == ['actual']
    api.changes_for('one')
    api.items['one']['name'] = 'updated'
    result = sync_inventory(api, CTX, tmp_path)
    assert result['mode'] == 'incremental' and result['status'] == 'complete'
    assert not api.listed
    assert next(f for f in snapshot(tmp_path)['files'] if f['id'] == 'one')['name'] == 'updated'


def test_baseline_resume_keeps_original_token_before_any_page(tmp_path):
    api = ChangesDrive()
    api.fail_folder = 'b'
    assert sync_inventory(api, CTX, tmp_path)['status'] == 'failed'
    assert not (tmp_path / 'inventory_latest.json').exists()
    api.fail_folder = None
    api.listed.clear()
    api.items['one']['name'] = 'during-pause'
    api.pages['s']['changes'] = [{'fileId': 'one'}]
    result = sync_inventory(api, CTX, tmp_path)
    assert result['status'] == 'complete' and result['resumed']
    assert api.starts == [None]
    assert api.listed == ['b']
    assert next(f for f in snapshot(tmp_path)['files'] if f['id'] == 'one')['name'] == 'during-pause'


@pytest.mark.parametrize('failure', ['network', 'cycle', 'missing_final', 'budget'])
def test_failed_changes_preserve_snapshot_and_cursor(tmp_path, failure):
    api = ChangesDrive()
    baseline(api, tmp_path)
    before = (tmp_path / 'inventory_latest.json').read_bytes()
    api.pages['n'] = {'changes': [{'fileId': 'one'}], 'nextPageToken': 'page2'}
    api.items['one']['name'] = 'uncommitted'
    api.pages['page2'] = {'changes': [], 'newStartPageToken': 'next'}
    limits = {}
    if failure == 'network':
        api.pages['page2'] = DriveError('network_unavailable')
    elif failure == 'cycle':
        api.pages['page2'] = {'changes': [], 'nextPageToken': 'n'}
    elif failure == 'missing_final':
        api.pages['page2'] = {'changes': []}
    else:
        limits['max_pages'] = 1
    result = sync_inventory(api, CTX, tmp_path, **limits)
    assert result['status'] == 'failed'
    assert (tmp_path / 'inventory_latest.json').read_bytes() == before
    assert not api.listed[3:]  # no complete traversal fallback
    assert api.starts == [None]


@pytest.mark.parametrize('removed', [False, True])
def test_folder_moved_out_or_removed_prunes_descendants_only(tmp_path, removed):
    api = ChangesDrive()
    baseline(api, tmp_path)
    api.items['outside'] = folder('outside')
    api.items['a']['parents'] = ['outside']
    api.changes_for('a', removed=['a'] if removed else [])
    assert sync_inventory(api, CTX, tmp_path)['status'] == 'complete'
    assert {f['id'] for f in snapshot(tmp_path)['files']} == {'two'}
    assert not api.listed


def test_incoming_existing_subtree_and_rename_only_scan_affected_subtree(tmp_path):
    api = ChangesDrive()
    baseline(api, tmp_path)
    api.items.update(c=folder('c', 'a'), new=doc('new', 'c'))
    api.items['a']['name'] = 'renamed'
    api.changes_for('a')
    assert sync_inventory(api, CTX, tmp_path)['status'] == 'complete'
    assert api.listed == ['a', 'c']
    files = {f['id']: f for f in snapshot(tmp_path)['files']}
    assert files['new']['path'] == ['renamed', 'c']
    assert files['one']['clientFolder']['name'] == 'renamed'
    assert files['two']['path'] == ['b']


def test_new_doc_move_remove_and_revocation(tmp_path):
    api = ChangesDrive()
    baseline(api, tmp_path)
    api.items['new'] = doc('new', 'b')
    api.items['one']['parents'] = ['b']
    api.denied.add('two')
    api.changes_for('new', 'one', 'two')
    assert sync_inventory(api, CTX, tmp_path)['status'] == 'complete'
    files = {f['id']: f for f in snapshot(tmp_path)['files']}
    assert set(files) == {'new', 'one'}
    assert files['one']['path'] == ['b']
    assert not api.listed


@pytest.mark.parametrize('kind', ['cycle', 'missing_ancestor', 'ambiguous'])
def test_ancestry_is_live_not_cached_snapshot(tmp_path, kind):
    api = ChangesDrive()
    baseline(api, tmp_path)
    before = (tmp_path / 'inventory_latest.json').read_bytes()
    if kind == 'cycle':
        api.items['a']['parents'] = ['a']
    elif kind == 'missing_ancestor':
        del api.items['a']
    else:
        api.items['a']['parents'] = ['actual', 'b']
    api.changes_for('one')
    result = sync_inventory(api, CTX, tmp_path)
    if kind == 'missing_ancestor':
        assert result['status'] == 'complete'
        assert 'one' not in {f['id'] for f in snapshot(tmp_path)['files']}
    else:
        assert result['status'] == 'failed'
        assert (tmp_path / 'inventory_latest.json').read_bytes() == before


def test_old_snapshot_automatically_migrates_once_on_explicit_sync(tmp_path):
    api = ChangesDrive()
    atomic_json(tmp_path / 'inventory_latest.json', dict(accountId='account', rootId='root', files=[]))
    baseline(api, tmp_path)
    api.changes_for()
    assert sync_inventory(api, CTX, tmp_path)['mode'] == 'incremental'
    assert not api.listed
    assert api.starts == [None]


@pytest.mark.parametrize('limit', [dict(max_files=1), dict(max_folders=1),
                                 dict(deadline_seconds=0), dict(max_changes=1)])
def test_limits_preserve_published_inventory(tmp_path, limit):
    api = ChangesDrive()
    baseline(api, tmp_path)
    before = (tmp_path / 'inventory_latest.json').read_bytes()
    api.changes_for('one', 'two')
    assert sync_inventory(api, CTX, tmp_path, **limit)['status'] == 'failed'
    assert (tmp_path / 'inventory_latest.json').read_bytes() == before


def test_account_and_root_binding(tmp_path):
    api = ChangesDrive()
    baseline(api, tmp_path)
    before = (tmp_path / 'inventory_latest.json').read_bytes()
    api.identity = lambda: 'other'
    assert sync_inventory(api, CTX, tmp_path)['reason'] == 'account_mismatch'
    api.identity = lambda: 'account'
    assert sync_inventory(api, dict(CTX, root_id='a'), tmp_path)['status'] == 'failed'
    assert (tmp_path / 'inventory_latest.json').read_bytes() == before


def test_mixed_selection_has_per_shared_drive_and_user_feeds(tmp_path):
    api = ChangesDrive()
    api.items['b']['driveId'] = 'team'
    api.items['two']['driveId'] = 'team'
    roots = ['a', 'b']
    ctx = dict(CTX, root_ids=roots, root_id=selection_id(roots))
    wrapped = SelectedFolders(api, ctx)
    old = baseline(wrapped, tmp_path, ctx)
    assert old['driveChanges']['tokens'] == {'user': 'n', 'team': 'n'}
    assert set(api.starts) == {None, 'team'}
    assert set(api.changed) == {(None, 's'), ('team', 's')}
    api.changes_for('one', 'two')
    api.pages['n']['changes'].insert(0, dict(changeType='drive', driveId='unrelated'))
    assert sync_inventory(wrapped, ctx, tmp_path)['status'] == 'complete'
    assert not api.listed
    assert {f['id'] for f in snapshot(tmp_path)['files']} == {'one', 'two'}


def test_failure_of_one_shared_drive_feed_preserves_all_cursors(tmp_path):
    api = ChangesDrive()
    api.items['a']['driveId'] = 'team'
    ctx = dict(CTX, root_ids=['a', 'b'], root_id=selection_id(['a', 'b']))
    wrapped = SelectedFolders(api, ctx)
    baseline(wrapped, tmp_path, ctx)
    before = (tmp_path / 'inventory_latest.json').read_bytes()
    api.changes_for('one')
    original = api.changes
    def changes(token, drive_id=None):
        if drive_id == 'team':
            raise DriveError('access_denied')
        return original(token, drive_id)
    api.changes = changes
    assert sync_inventory(wrapped, ctx, tmp_path)['status'] == 'failed'
    assert (tmp_path / 'inventory_latest.json').read_bytes() == before


def test_atomic_promotion_failure_preserves_previous_cursor(tmp_path, monkeypatch):
    api = ChangesDrive()
    baseline(api, tmp_path)
    before = (tmp_path / 'inventory_latest.json').read_bytes()
    api.changes_for('one')
    original = atomic_json
    def write(path, value):
        if path.name == 'inventory_latest.json':
            raise OSError('disk failure')
        original(path, value)
    monkeypatch.setattr('documenta_works.incremental_sync.atomic_json', write)
    assert sync_inventory(api, CTX, tmp_path)['status'] == 'failed'
    assert (tmp_path / 'inventory_latest.json').read_bytes() == before


def test_legacy_fake_adapter_and_virtual_scope_keep_explicit_full_mode(tmp_path):
    from test_agent_sync_access import FakeDrive, context
    api = FakeDrive()
    result = sync_inventory(api, context(), tmp_path / 'fake')
    assert result['status'] == 'complete' and result['mode'] == 'full'
    assert result['mode_reason'] == 'adapter_without_changes'
    api.start_page_token = lambda: pytest.fail('virtual must use legacy traversal')
    api.changes = lambda token: pytest.fail('virtual must use legacy traversal')
    for virtual in ['all_shared', 'all_drive']:
        result = sync_inventory(api, dict(context(), root_id=virtual), tmp_path / virtual)
        assert result['status'] == 'complete' and result['mode'] == 'full'
        assert result['mode_reason'] == 'virtual_scope_requires_full_inventory'


def test_corpus_tombstone_does_not_remove_still_accessible_file(tmp_path):
    api = ChangesDrive()
    baseline(api, tmp_path)
    api.items['one']['parents'] = ['b']
    api.changes_for('one', removed=['one'])
    assert sync_inventory(api, CTX, tmp_path)['status'] == 'complete'
    assert next(f for f in snapshot(tmp_path)['files'] if f['id'] == 'one')['path'] == ['b']


def test_deleted_file_and_folder_access_revocation(tmp_path):
    api = ChangesDrive()
    baseline(api, tmp_path)
    del api.items['one']
    api.denied.add('b')
    api.changes_for('one', 'b', removed=['one', 'b'])
    assert sync_inventory(api, CTX, tmp_path)['status'] == 'complete'
    assert snapshot(tmp_path)['files'] == []


def test_overlapping_selected_root_survives_ancestor_move_out(tmp_path):
    api = ChangesDrive()
    api.items['nested'] = folder('nested', 'a')
    api.items['independent'] = doc('independent', 'nested')
    roots = ['actual', 'nested']
    ctx = dict(CTX, root_ids=roots, root_id=selection_id(roots))
    wrapped = SelectedFolders(api, ctx)
    baseline(wrapped, tmp_path, ctx)
    api.items['outside'] = folder('outside')
    api.items['a']['parents'] = ['outside']
    api.changes_for('a')
    assert sync_inventory(wrapped, ctx, tmp_path)['status'] == 'complete'
    files = {f['id']: f for f in snapshot(tmp_path)['files']}
    assert set(files) == {'two', 'independent'}
    assert files['independent']['path'] == ['nested']


def test_one_shared_drive_root_uses_only_its_feed(tmp_path):
    api = ChangesDrive()
    api.items['a']['driveId'] = 'team'
    api.items['one']['driveId'] = 'team'
    old = baseline(api, tmp_path, dict(CTX, root_id='a'))
    assert old['driveChanges']['tokens'] == {'team': 'n'}
    assert api.starts == ['team'] and api.changed == [('team', 's')]
    assert {f['id'] for f in old['files']} == {'one'}


def test_ui_progress_and_result_distinguish_baseline_and_changes(tmp_path):
    api = ChangesDrive()
    events = []
    result = sync_inventory(api, CTX, tmp_path, progress=events.append)
    assert result['mode'] == 'baseline'
    assert any(e['mode'] == 'baseline' and e['phase'] == 'reading_folders' for e in events)
    api.changes_for()
    events.clear()
    result = sync_inventory(api, CTX, tmp_path, progress=events.append)
    assert result['mode'] == 'incremental'
    assert events and all(e['phase'] == 'checking_changes' for e in events)
    assert not api.listed


def test_existing_outside_subtree_enters_without_descendant_change_events(tmp_path):
    api = ChangesDrive()
    api.items.update(outside=folder('outside'), incoming=folder('incoming', 'outside'),
                     nested=folder('nested', 'incoming'), olddoc=doc('olddoc', 'nested'))
    baseline(api, tmp_path)
    api.items['incoming']['parents'] = ['a']
    api.changes_for('incoming')
    assert sync_inventory(api, CTX, tmp_path)['status'] == 'complete'
    assert api.listed == ['incoming', 'nested']
    assert next(f for f in snapshot(tmp_path)['files'] if f['id'] == 'olddoc')['path'] == ['a', 'incoming', 'nested']


def test_successful_pagination_promotes_terminal_cursor_and_all_changes(tmp_path):
    api = ChangesDrive()
    baseline(api, tmp_path)
    api.items['one']['name'], api.items['two']['name'] = 'first-page', 'second-page'
    api.pages['n'] = {'changes': [{'fileId': 'one'}], 'nextPageToken': 'p2'}
    api.pages['p2'] = {'changes': [{'fileId': 'two'}], 'newStartPageToken': 'terminal'}
    assert sync_inventory(api, CTX, tmp_path)['status'] == 'complete'
    saved = snapshot(tmp_path)
    assert saved['driveChanges']['tokens'] == {'user': 'terminal'}
    assert {f['name'] for f in saved['files']} == {'first-page', 'second-page'}


def test_malformed_persisted_cursor_fails_without_traversal(tmp_path):
    api = ChangesDrive()
    old = baseline(api, tmp_path)
    old['driveChanges'] = ['bad']
    atomic_json(tmp_path / 'inventory_latest.json', old)
    before = (tmp_path / 'inventory_latest.json').read_bytes()
    api.listed.clear()
    assert sync_inventory(api, CTX, tmp_path)['status'] == 'failed'
    assert (tmp_path / 'inventory_latest.json').read_bytes() == before
    assert not api.listed


@pytest.mark.parametrize('unavailable', ['deleted', 'denied', 'moved', 'trashed'])
def test_baseline_pending_folder_can_disappear_before_resume(tmp_path, unavailable):
    api = ChangesDrive()
    api.fail_folder = 'b'
    assert sync_inventory(api, CTX, tmp_path)['status'] == 'failed'
    api.fail_folder = None
    if unavailable == 'deleted':
        del api.items['b']
    elif unavailable == 'denied':
        api.denied.add('b')
    elif unavailable == 'moved':
        api.items['outside'] = folder('outside')
        api.items['b']['parents'] = ['outside']
    else:
        api.items['b']['trashed'] = True
    # Replay is reached even without a convenient tombstone payload.
    result = sync_inventory(api, CTX, tmp_path)
    assert result['status'] == 'complete', result
    assert result['resumed']
    assert api.starts == [None]
    assert api.changed == [(None, 's')]
    assert {f['id'] for f in snapshot(tmp_path)['files']} == {'one'}
    assert snapshot(tmp_path)['driveChanges']['tokens'] == {'user': 'n'}


def test_baseline_transient_pending_failure_still_blocks_promotion(tmp_path):
    api = ChangesDrive()
    api.fail_folder = 'b'
    assert sync_inventory(api, CTX, tmp_path)['status'] == 'failed'
    assert sync_inventory(api, CTX, tmp_path)['status'] == 'failed'
    assert api.starts == [None] and not api.changed
    assert not (tmp_path / 'inventory_latest.json').exists()
    state = json.loads((tmp_path / 'incremental-baseline.json').read_text())
    assert state['pending'] == ['b'] and state['tokens'] == {'user': 's'}


def test_baseline_selected_root_revocation_remains_fail_closed(tmp_path):
    api = ChangesDrive()
    api.fail_folder = 'a'
    ctx = dict(CTX, root_id='a')
    assert sync_inventory(api, ctx, tmp_path)['status'] == 'failed'
    api.fail_folder = None
    api.denied.add('a')
    assert sync_inventory(api, ctx, tmp_path)['status'] == 'failed'
    assert api.starts == [None] and not api.changed
    assert not (tmp_path / 'inventory_latest.json').exists()

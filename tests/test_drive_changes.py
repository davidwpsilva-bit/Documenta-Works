import pytest

from documenta_works.drive import DriveClient, DriveError


def test_changes_requests_metadata_only_and_per_drive_cursor():
    api = DriveClient(None)
    calls = []
    def request(endpoint, params):
        calls.append((endpoint, params))
        if endpoint == 'changes/startPageToken':
            return {'startPageToken': 'before'}
        return {'changes': [], 'newStartPageToken': 'after'}
    api._request = request
    assert api.start_page_token(drive_id='team') == 'before'
    assert api.changes('before', drive_id='team')['newStartPageToken'] == 'after'
    assert all(p['driveId'] == 'team' for _, p in calls)
    params = calls[1][1]
    assert params['includeRemoved'] == params['includeCorpusRemovals'] == 'true'
    assert params['supportsAllDrives'] == params['includeItemsFromAllDrives'] == 'true'
    assert 'fileId' in params['fields'] and 'file(' not in params['fields']


@pytest.mark.parametrize('page', [None, {}, {'changes': []},
    {'changes': [], 'nextPageToken': 'n', 'newStartPageToken': 's'},
    {'changes': [], 'newStartPageToken': '\n'}])
def test_malformed_changes_rejected(page):
    api = DriveClient(None)
    api._request = lambda *a: page
    with pytest.raises(DriveError):
        api.changes('valid')


@pytest.mark.parametrize('token', [None, '', '\n', 'a' * 4097, 1])
def test_invalid_token_never_reaches_network(token):
    api = DriveClient(None)
    api._request = lambda *a: pytest.fail('no network')
    with pytest.raises(DriveError):
        api.changes(token)

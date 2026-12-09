import io
import json
from types import SimpleNamespace
from urllib.error import HTTPError

import pytest

from documenta_works import oauth
from documenta_works.drive import DriveClient, DriveError
from documenta_works.mcp_server import create_server
from documenta_works.request_audit import RequestJournal


META = 'https://www.googleapis.com/auth/drive.metadata.readonly'
DOCS = 'https://www.googleapis.com/auth/documents.readonly'
SHEETS = 'https://www.googleapis.com/auth/spreadsheets.readonly'
SLIDES = 'https://www.googleapis.com/auth/presentations.readonly'


class Credentials:
    def __init__(self, scopes):
        self.scopes = scopes
        self.granted_scopes = None

    def before_request(self, request, method, url, headers):
        headers['Authorization'] = 'Bearer SENTINEL'


class Response(io.BytesIO):
    def __init__(self, data, url):
        super().__init__(data)
        self.url = url

    def geturl(self):
        return self.url


def test_docs_http_includes_all_tabs_and_restricts_download_size():
    seen = []
    def opener(request, timeout):
        seen.append((request, timeout))
        return Response(json.dumps({'documentId': 'f1', 'body': {}}).encode(), request.full_url)
    client = DriveClient(Credentials([META, DOCS]), opener=opener)
    assert client.read_document('f1')['documentId'] == 'f1'
    assert seen[0][0].full_url.startswith('https://docs.googleapis.com/v1/documents/f1?')
    assert 'includeTabsContent=true' in seen[0][0].full_url
    assert seen[0][1] == 20
    client.opener = lambda request, timeout: Response(b'x' * (2 * 1024 * 1024 + 1), request.full_url)
    with pytest.raises(DriveError, match='document_too_large'):
        client.read_document('f1')


def test_missing_content_consent_does_not_make_request():
    def opener(*args, **kwargs):
        pytest.fail('Must not contact Docs with metadata-only credentials')
    with pytest.raises(DriveError, match='content_authorization_required'):
        DriveClient(Credentials([META]), opener=opener).read_document('f1')


def test_provider_error_body_never_reaches_caller():
    def opener(request, timeout):
        raise HTTPError(request.full_url, 403, 'PRIVATE CONTENT', {}, io.BytesIO(b'PRIVATE TOKEN'))
    with pytest.raises(DriveError) as result:
        DriveClient(Credentials([META, DOCS]), opener=opener).read_document('f1')
    assert str(result.value) == 'content_access_denied'


def test_redirect_handler_never_forwards_credentials():
    from documenta_works.document_content import NoRedirect
    from urllib.request import Request

    handler = NoRedirect()
    request = Request('https://docs.googleapis.com/v1/documents/f1', headers={'Authorization': 'Bearer SENTINEL'})
    with pytest.raises(DriveError, match='unexpected_redirect'):
        handler.redirect_request(request, None, 302, 'redirect', {}, 'https://outside.example/')


def test_oauth_new_scope_and_legacy_restore_without_inventing_consent(monkeypatch):
    assert set(oauth.SCOPES) == {META, DOCS, SHEETS, SLIDES, oauth.DRIVE_READONLY_SCOPE}
    seen = []
    monkeypatch.setattr('google.oauth2.credentials.Credentials.from_authorized_user_info',
                        lambda info, scopes: seen.append(scopes) or object())
    oauth._restore_credentials({'scopes': [META]})
    assert seen == [[META]]
    vault = SimpleNamespace(get=lambda ref: json.dumps({'scopes': [META]}))
    monkeypatch.setattr(oauth, '_restore_credentials', lambda info: SimpleNamespace(expired=False))
    assert oauth.load_credentials(vault, 'test') is not None


@pytest.mark.asyncio
async def test_read_tool_returns_source_and_journal_contains_no_text(tmp_path):
    class Service:
        def read_document(self, file_id, offset, limit, expected_version):
            return {'status': 'ok', 'text': 'PRIVATE_DOCUMENT_SENTINEL',
                    'source': {'webViewLink': 'https://docs.google.com/document/d/f1/edit'}}
    server = create_server(lambda: Service(), lambda: RequestJournal(tmp_path))
    result = await server.call_tool('read_document', {'file_id': 'f1'})
    assert 'PRIVATE_DOCUMENT_SENTINEL' in str(result)
    assert 'webViewLink' in str(result)
    assert all(b'PRIVATE_DOCUMENT_SENTINEL' not in p.read_bytes()
               for p in tmp_path.rglob('*') if p.is_file())
    assert any(b'read_document' in p.read_bytes() for p in tmp_path.rglob('*') if p.is_file())

import io
from urllib.error import HTTPError, URLError
import pytest
from documenta_works.drive import DriveClient, DriveError, parse_root


class Credentials:
    def before_request(self, request, method, url, headers):
        headers["Authorization"] = "Bearer SECRET_SENTINEL"


@pytest.mark.parametrize("code,kind", [(403, "access_denied"), (429, "rate_limited")])
def test_http_errors_sanitized_and_bounded(code, kind):
    calls = []

    def opener(request, **kw):
        calls.append(request)
        raise HTTPError(
            request.full_url, code, "SECRET_SENTINEL", {}, io.BytesIO(b"SECRET_SENTINEL")
        )

    client = DriveClient(Credentials(), opener=opener, sleep=lambda _: None)
    with pytest.raises(DriveError, match=kind) as caught:
        client.get("file")
    assert "SECRET_SENTINEL" not in str(caught.value)
    assert len(calls) == (3 if code == 429 else 1)


def test_network_error_safe():
    def opener(*args, **kw):
        raise URLError("SECRET_SENTINEL")

    with pytest.raises(DriveError, match="network_unavailable"):
        DriveClient(Credentials(), opener=opener).get("f")


def test_root_url():
    assert parse_root("https://drive.google.com/drive/folders/abc?resourcekey=xyz") == (
        "abc",
        "xyz",
    )
    assert parse_root("tudo") == ("all_drive", None)
    assert parse_root("all_drive") == ("all_drive", None)
    assert parse_root("compartilhados comigo") == ("all_shared", None)
    assert parse_root("https://drive.google.com/drive/shared-with-me") == ("all_shared", None)
    assert parse_root("https://drive.google.com/drive/my-drive") == ("all_drive", None)
    with pytest.raises(DriveError):
        parse_root("https://attacker.test/drive/folders/abc")
    with pytest.raises(DriveError):
        parse_root("abc' or trashed=true")


def test_pagination_queries_only_parent_and_metadata():
    pages = [b'{"nextPageToken":"next","files":[{"id":"a"}]}', b'{"files":[{"id":"b"}]}']
    requests = []

    def opener(request, **kw):
        requests.append(request)
        return io.BytesIO(pages.pop(0))

    result = list(DriveClient(Credentials(), opener=opener).children("root"))
    assert [x["id"] for x in result] == ["a", "b"]
    assert all("alt=media" not in r.full_url and r.get_method() == "GET" for r in requests)


def test_shared_folders_lists_only_shared_with_me_folders():
    payload = b'{"files":[{"id":"folder1","name":"Clientes - Documentacao Tecnica","webViewLink":"https://drive.google.com/drive/folders/folder1"},{"id":"bad/id","name":"Ignored"}]}'
    requests = []

    def opener(request, **kw):
        requests.append(request)
        return io.BytesIO(payload)

    folders = DriveClient(Credentials(), opener=opener).shared_folders(limit=20)
    assert folders == [
        {
            "id": "folder1",
            "name": "Clientes - Documentacao Tecnica",
            "webViewLink": "https://drive.google.com/drive/folders/folder1",
        }
    ]
    assert len(requests) == 1
    assert "sharedWithMe+%3D+true" in requests[0].full_url
    assert "alt=media" not in requests[0].full_url


def test_keepalive_requests_session_reuses_connection_and_blocks_redirects(monkeypatch):
    import sys
    import types

    calls = []

    class Response:
        def __init__(self, status_code, url, content):
            self.status_code = status_code
            self.url = url
            self.content = content
            self.headers = {}

        def iter_content(self, chunk_size=65536):
            yield self.content

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    sessions = []

    class FakeSession:
        def __init__(self):
            sessions.append(self)

        def get(self, url, headers=None, timeout=20, allow_redirects=False, stream=False):
            calls.append((url, allow_redirects))
            if "redirect" in url:
                return Response(302, url, b"")
            if "forbidden" in url:
                return Response(403, url, b"SECRET_BODY")
            return Response(200, url, b'{"id":"ok"}')

    fake_requests = types.SimpleNamespace(
        Session=FakeSession,
        exceptions=types.SimpleNamespace(RequestException=OSError),
    )
    monkeypatch.setitem(sys.modules, "requests", fake_requests)
    client = DriveClient(Credentials(), sleep=lambda _: None)
    assert client.get("doc1")["id"] == "ok"
    assert client.get("doc2")["id"] == "ok"
    assert len(sessions) == 1
    assert all(allow is False for _, allow in calls)
    with pytest.raises(DriveError, match="unexpected_redirect"):
        client.get("redirect")
    with pytest.raises(DriveError, match="access_denied"):
        client.get("forbidden")

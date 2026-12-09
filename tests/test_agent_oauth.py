import json
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest

from documenta_works import oauth

CONFIG = {
    "installed": {
        "client_id": "public-client",
        "client_secret": "public-desktop-secret",
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
    }
}
SCOPE = "https://www.googleapis.com/auth/drive.metadata.readonly"


class Vault:
    def __init__(self):
        self.data = {}

    def put(self, ref, secret):
        self.data[ref] = secret

    def get(self, ref):
        return self.data[ref]


class Credentials:
    scopes = oauth.SCOPES
    granted_scopes = oauth.SCOPES
    refresh_token = "REFRESH_SENTINEL"

    def to_json(self):
        return json.dumps({"refresh_token": self.refresh_token, "scopes": self.scopes})


class Flow:
    def __init__(self):
        self.credentials = Credentials()
        self.fetched = False

    def authorization_url(self, **kwargs):
        self.options = kwargs
        return "https://accounts.google.com/auth?state=nonce", "nonce"

    def fetch_token(self, **kwargs):
        assert kwargs == {"code": "auth-code", "timeout": 30}
        self.fetched = True


class Server:
    redirect_uri = "http://127.0.0.1:12345/"

    def __init__(self, query="state=nonce&code=auth-code"):
        self.query = query
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.closed = True

    def wait(self, timeout):
        return self.query


@pytest.fixture
def rig(monkeypatch):
    flow, server, vault = Flow(), Server(), Vault()

    def make_flow(config):
        assert config == CONFIG
        return flow

    monkeypatch.setattr(oauth, "_make_flow", make_flow)
    monkeypatch.setattr(oauth, "_LoopbackServer", lambda: server)
    monkeypatch.setattr(
        oauth,
        "_read_identity",
        lambda credentials: {
            "permissionId": "permission-123",
            "emailAddress": "synthetic@example.invalid",
        },
    )
    return SimpleNamespace(flow=flow, server=server, vault=vault)


def test_authenticate_stores_only_credentials_in_vault(rig):
    result = oauth.authenticate(CONFIG, rig.vault, browser=lambda url: True)
    assert result["account_id"] == "permission-123"
    assert set(result) == {"account_id", "credential_ref"}
    assert (
        json.loads(rig.vault.data[result["credential_ref"]])["refresh_token"] == "REFRESH_SENTINEL"
    )
    assert "REFRESH_SENTINEL" not in repr(result)
    assert rig.flow.redirect_uri == "http://127.0.0.1:12345/"
    assert rig.flow.options["access_type"] == "offline"
    assert rig.server.closed


def test_reporting_authorization_is_scoped_and_separate(rig, monkeypatch):
    drive = oauth.authenticate(CONFIG, rig.vault, browser=lambda url: True)
    credentials = rig.flow.credentials
    credentials.scopes = credentials.granted_scopes = oauth.REPORT_SCOPES

    def make_flow(config, scopes):
        assert config == CONFIG
        assert set(scopes) == {SCOPE, "https://www.googleapis.com/auth/gmail.send"}
        return rig.flow

    monkeypatch.setattr(oauth, "_make_flow", make_flow)
    reporting = oauth.authenticate(
        CONFIG, rig.vault, expected_account=drive["account_id"], browser=lambda url: True,
        error_reports=True,
    )
    assert reporting["sender"] == "synthetic@example.invalid"
    assert reporting["credential_ref"] != drive["credential_ref"]
    assert set(json.loads(rig.vault.get(drive["credential_ref"]))["scopes"]) == set(oauth.SCOPES)


@pytest.mark.parametrize(
    "query",
    [
        "state=wrong&code=auth-code",
        "code=auth-code",
        "state=nonce&error=access_denied",
        "state=nonce&code=a&code=b",
        "state=nonce&state=nonce&code=a",
        "state=nonce",
        "state=nonce&code=",
        "state=nonce&code=auth-code&error=access_denied",
    ],
)
def test_invalid_callback_never_exchanges_or_stores(rig, query):
    rig.server.query = query
    with pytest.raises(oauth.AuthError) as caught:
        oauth.authenticate(CONFIG, rig.vault, browser=lambda url: True)
    assert caught.value.phase == "callback_validation"
    assert not rig.flow.fetched
    assert not rig.vault.data
    assert rig.server.closed


@pytest.mark.parametrize("expected", ["other-id", "other@example.invalid"])
def test_unexpected_account_not_stored(rig, expected):
    with pytest.raises(oauth.AuthError) as caught:
        oauth.authenticate(CONFIG, rig.vault, expected, browser=lambda url: True)
    assert caught.value.phase == "account_match"
    assert not rig.vault.data


@pytest.mark.parametrize("expected", ["permission-123", "synthetic@example.invalid"])
def test_expected_permission_id_or_email_accepted(rig, expected):
    assert (
        oauth.authenticate(CONFIG, rig.vault, expected, browser=lambda url: True)["account_id"]
        == "permission-123"
    )


def test_no_vault_does_not_open_browser(rig):
    def forbidden(url):
        pytest.fail("browser must not open")

    with pytest.raises(oauth.AuthError):
        oauth.authenticate(CONFIG, None, browser=forbidden)


def test_timeout_sanitized_and_server_closed(rig):
    def timeout(seconds):
        raise TimeoutError("REFRESH_SENTINEL")

    rig.server.wait = timeout
    with pytest.raises(oauth.AuthError) as caught:
        oauth.authenticate(CONFIG, rig.vault, browser=lambda url: True)
    assert caught.value.phase == "callback_wait"
    assert "REFRESH_SENTINEL" not in str(caught.value)
    assert caught.value.__suppress_context__
    assert rig.server.closed
    assert not rig.vault.data


@pytest.mark.parametrize("problem", ["browser", "token", "vault", "identity"])
def test_external_errors_never_leak_secrets(rig, monkeypatch, caplog, capsys, problem):
    def fail(*args, **kwargs):
        raise RuntimeError("REFRESH_SENTINEL")

    def browser(url):
        return True

    if problem == "browser":
        browser = fail
    elif problem == "token":
        rig.flow.fetch_token = fail
    elif problem == "vault":
        rig.vault.put = fail
    else:
        monkeypatch.setattr(oauth, "_read_identity", fail)
    with pytest.raises(oauth.AuthError) as caught:
        oauth.authenticate(CONFIG, rig.vault, browser=browser)
    assert caught.value.phase == {
        "browser": "browser",
        "token": "token_exchange",
        "vault": "vault_write",
        "identity": "drive_identity",
    }[problem]
    assert "REFRESH_SENTINEL" not in str(caught.value) + caplog.text + str(capsys.readouterr())
    assert caught.value.__suppress_context__
    assert not rig.vault.data


def test_browser_refusal_is_cancelled(rig):
    with pytest.raises(oauth.AuthError):
        oauth.authenticate(CONFIG, rig.vault, browser=lambda url: False)
    assert not rig.flow.fetched


def test_extra_granted_scope_rejected(rig):
    rig.flow.credentials.granted_scopes = [SCOPE, "https://www.googleapis.com/auth/drive"]
    with pytest.raises(oauth.AuthError):
        oauth.authenticate(CONFIG, rig.vault, browser=lambda url: True)
    assert not rig.vault.data


def test_missing_refresh_token_rejected(rig):
    rig.flow.credentials.refresh_token = None
    with pytest.raises(oauth.AuthError) as caught:
        oauth.authenticate(CONFIG, rig.vault, browser=lambda url: True)
    assert caught.value.phase == "token_validation"
    assert not rig.vault.data


def test_loading_returns_google_credentials_without_secret_metadata(monkeypatch):
    vault = Vault()
    vault.put(
        "opaque", json.dumps({"refresh_token": "REFRESH_SENTINEL", "scopes": [SCOPE]}).encode()
    )
    expected = object()

    def restore(info):
        assert info["refresh_token"] == "REFRESH_SENTINEL"
        return expected

    monkeypatch.setattr(oauth, "_restore_credentials", restore)
    assert oauth.load_credentials(vault, "opaque") is expected


def test_loading_malformed_secret_fails_sanitized():
    vault = Vault()
    vault.put("opaque", b"REFRESH_SENTINEL")
    with pytest.raises(oauth.AuthError) as caught:
        oauth.load_credentials(vault, "opaque")
    assert "REFRESH_SENTINEL" not in str(caught.value)


def test_expired_credentials_refreshed_and_persisted(monkeypatch):
    vault = Vault()
    vault.put("opaque", json.dumps({"scopes": [SCOPE], "token": "OLD"}).encode())
    credentials = SimpleNamespace(
        expired=True, to_json=lambda: json.dumps({"scopes": [SCOPE], "token": "NEW"})
    )
    monkeypatch.setattr(oauth, "_restore_credentials", lambda info: credentials)
    refreshed = []
    monkeypatch.setattr(
        oauth, "_refresh_credentials", lambda creds: refreshed.append(creds), raising=False
    )
    assert oauth.load_credentials(vault, "opaque") is credentials
    assert refreshed == [credentials]
    assert json.loads(vault.get("opaque"))["token"] == "NEW"


def test_refresh_failure_preserves_stored_credentials(monkeypatch):
    vault = Vault()
    original = json.dumps({"scopes": [SCOPE], "token": "OLD"}).encode()
    vault.put("opaque", original)
    monkeypatch.setattr(oauth, "_restore_credentials", lambda info: SimpleNamespace(expired=True))

    def fail(credentials):
        raise RuntimeError("REFRESH_SENTINEL")

    monkeypatch.setattr(oauth, "_refresh_credentials", fail, raising=False)
    with pytest.raises(oauth.AuthError) as caught:
        oauth.load_credentials(vault, "opaque")
    assert caught.value.phase == "credential_load"
    assert "REFRESH_SENTINEL" not in str(caught.value)
    assert vault.get("opaque") == original


@pytest.mark.parametrize(
    "bad", ["https://attacker.invalid/token", "http://oauth2.googleapis.com/token"]
)
def test_loading_untrusted_token_endpoint_rejected(monkeypatch, bad):
    vault = Vault()
    vault.put("opaque", json.dumps({"scopes": [SCOPE], "token_uri": bad}).encode())
    with pytest.raises(oauth.AuthError):
        oauth.load_credentials(vault, "opaque")


def test_official_flow_requests_pkce_and_readonly_metadata_docs_scopes(monkeypatch):
    import sys

    calls = []

    class InstalledAppFlow:
        @classmethod
        def from_client_config(cls, config, **kwargs):
            calls.append((config, kwargs))
            return "flow"

    module = SimpleNamespace(InstalledAppFlow=InstalledAppFlow)
    monkeypatch.setitem(sys.modules, "google_auth_oauthlib.flow", module)
    assert oauth._make_flow(CONFIG) == "flow"
    assert calls == [(CONFIG, {"scopes": list(oauth.SCOPES), "autogenerate_code_verifier": True})]


def test_callback_handler_does_not_log_or_echo_code(capsys, caplog):
    from io import BytesIO

    class Connection:
        def makefile(self, *args):
            return BytesIO(
                b"GET /?state=nonce&code=CODE_SENTINEL HTTP/1.1\r\nHost: 127.0.0.1:12345\r\n\r\n"
            )

        def sendall(self, data):
            output.extend(data)

    output = bytearray()
    server = SimpleNamespace(server_port=12345, callback_query=None)
    oauth._CallbackHandler(Connection(), ("127.0.0.1", 1), server)
    assert server.callback_query == "state=nonce&code=CODE_SENTINEL"
    assert b"200 OK" in output
    assert b"Cache-Control: no-store" in output
    assert b"CODE_SENTINEL" not in output
    assert "CODE_SENTINEL" not in caplog.text + str(capsys.readouterr())


@pytest.mark.parametrize(
    "target,host",
    [
        ("/favicon.ico", "127.0.0.1:12345"),
        ("/", "attacker.invalid"),
        ("http://attacker.invalid/", "127.0.0.1:12345"),
    ],
)
def test_callback_rejects_other_paths_and_hosts(target, host):
    from io import BytesIO

    class Connection:
        def makefile(self, *args):
            return BytesIO(f"GET {target} HTTP/1.1\r\nHost: {host}\r\n\r\n".encode())

        def sendall(self, data):
            output.extend(data)

    output = bytearray()
    server = SimpleNamespace(server_port=12345, callback_query=None)
    oauth._CallbackHandler(Connection(), ("127.0.0.1", 1), server)
    assert server.callback_query is None
    assert b"400" in output


@pytest.mark.parametrize(
    "bad",
    [
        {},
        {"web": CONFIG["installed"]},
        {"installed": {**CONFIG["installed"], "token_uri": "https://attacker.invalid"}},
    ],
)
def test_config_rejected_before_browser(rig, bad):
    def forbidden(url):
        pytest.fail("must reject before opening browser")

    with pytest.raises(oauth.AuthError):
        oauth.authenticate(bad, rig.vault, browser=forbidden)
    assert not rig.vault.data


@pytest.mark.parametrize("timeout", [0, -1, float("inf"), float("nan"), None])
def test_invalid_timeout_prevents_authentication(rig, timeout):
    with pytest.raises(oauth.AuthError):
        oauth.authenticate(CONFIG, rig.vault, timeout=timeout)
    assert not rig.vault.data


def test_official_library_generates_s256_pkce_without_http():
    pytest.importorskip("google_auth_oauthlib.flow")
    import base64
    import hashlib

    flow = oauth._make_flow(CONFIG)
    flow.redirect_uri = "http://127.0.0.1:12345/"
    url, state = flow.authorization_url(access_type="offline")
    params = parse_qs(urlsplit(url).query)
    assert urlsplit(url).hostname == "accounts.google.com"
    assert set(params["scope"][0].split()) == set(oauth.SCOPES)
    assert params["state"] == [state]
    assert params["code_challenge_method"] == ["S256"]
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(flow.code_verifier.encode()).digest())
        .rstrip(b"=")
        .decode()
    )
    assert params["code_challenge"] == [challenge]
    assert params["redirect_uri"] == ["http://127.0.0.1:12345/"]


def test_official_credentials_restore_and_apply_without_http():
    pytest.importorskip("google.oauth2.credentials")
    vault = Vault()
    info = {
        "token": "ACCESS_SENTINEL",
        "refresh_token": "REFRESH_SENTINEL",
        "client_id": "public",
        "client_secret": "public-desktop-secret",
        "token_uri": "https://oauth2.googleapis.com/token",
        "scopes": [SCOPE],
        "expiry": "2099-01-01T00:00:00Z",
    }
    vault.put("opaque", json.dumps(info).encode())
    credentials = oauth.load_credentials(vault, "opaque")
    headers = {}
    credentials.apply(headers)
    assert headers["authorization"] == "Bearer ACCESS_SENTINEL"
    assert list(credentials.scopes) == [SCOPE]
    assert json.loads(vault.get("opaque"))["token"] == "ACCESS_SENTINEL"


def test_provider_debug_logs_cannot_disclose_tokens(rig, caplog):
    import logging

    caplog.set_level(logging.DEBUG)
    logger = logging.getLogger("requests_oauthlib.oauth2_session")
    original_filters = list(logger.filters)

    def fetch(**kwargs):
        logger.debug("Obtained token %s", "REFRESH_SENTINEL")

    rig.flow.fetch_token = fetch
    assert (
        oauth.authenticate(CONFIG, rig.vault, browser=lambda url: True)["account_id"]
        == "permission-123"
    )
    assert "REFRESH_SENTINEL" not in caplog.text
    assert logger.filters == original_filters


def test_ambiguous_web_and_installed_config_rejected(rig, monkeypatch):
    monkeypatch.setattr(oauth, "_make_flow", lambda config: rig.flow)
    config = {**CONFIG, "web": {**CONFIG["installed"], "token_uri": "https://attacker.invalid"}}
    with pytest.raises(oauth.AuthError):
        oauth.authenticate(config, rig.vault, browser=lambda url: True)
    assert not rig.vault.data


def test_loopback_uses_ephemeral_local_binding_and_always_closes(monkeypatch):
    bindings = []

    class HTTPServer:
        def __init__(self, address, handler):
            bindings.append(address)
            self.server_port = 12345
            self.closed = False

        def handle_request(self):
            self.callback_query = "state=nonce&code=auth-code"

        def server_close(self):
            self.closed = True

    monkeypatch.setattr(oauth, "HTTPServer", HTTPServer)
    with oauth._LoopbackServer() as server:
        raw = server._server
        assert server.wait(0.5) == "state=nonce&code=auth-code"
        assert server.redirect_uri == "http://127.0.0.1:12345/"
    assert bindings == [("127.0.0.1", 0)]
    assert raw.closed


def test_loopback_timeout_closes_without_callback(monkeypatch):
    class HTTPServer:
        server_port = 12345

        def __init__(self, *args):
            self.closed = False

        def handle_request(self):
            pass

        def server_close(self):
            self.closed = True

    monkeypatch.setattr(oauth, "HTTPServer", HTTPServer)
    ticks = iter([0.0, 0.1, 1.1])
    monkeypatch.setattr(oauth.time, "monotonic", lambda: next(ticks))
    with pytest.raises(TimeoutError), oauth._LoopbackServer() as server:
        raw = server._server
        server.wait(1)
    assert raw.closed


def test_expected_email_is_used_as_login_hint(rig):
    oauth.authenticate(CONFIG, rig.vault, "synthetic@example.invalid", browser=lambda url: True)
    assert rig.flow.options["login_hint"] == "synthetic@example.invalid"


def test_opaque_permission_id_not_sent_as_login_hint(rig):
    oauth.authenticate(CONFIG, rig.vault, "permission-123", browser=lambda url: True)
    assert "login_hint" not in rig.flow.options


def test_new_authorization_requests_readonly_media_and_accepts_legacy_credentials(monkeypatch):
    assert 'https://www.googleapis.com/auth/drive.readonly' in oauth.SCOPES
    assert not any(scope.endswith('/drive') for scope in oauth.SCOPES)
    vault = Vault()
    vault.put('legacy', json.dumps({'scopes': oauth.LEGACY_CONTENT_SCOPES, 'token_uri': oauth.TOKEN_URI}).encode())
    sentinel = SimpleNamespace(expired=False)
    monkeypatch.setattr(oauth, '_restore_credentials', lambda info: sentinel)
    assert oauth.load_credentials(vault, 'legacy') is sentinel

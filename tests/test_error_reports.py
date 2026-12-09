import base64
import json
from email import policy
from email.parser import BytesParser
from types import SimpleNamespace

from documenta_works import error_reports


def test_send_uses_authorized_account_and_only_structured_diagnostic(tmp_path, monkeypatch):
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"account_id": "account"}))
    (tmp_path / "gmail-reports.json").write_text(json.dumps({
        "account_id": "account", "credential_ref": "gmail-ref", "sender": "work@example.com",
    }))
    sent = []

    def send(ref, message):
        sent.append((ref, message))

    monkeypatch.setattr(error_reports, "_send", send)
    paths = SimpleNamespace(config=tmp_path)
    error_reports.send_report(paths, "chat", "kiro_failed")
    assert len(sent) == 1
    ref, raw = sent[0]
    assert ref == "gmail-ref"
    message = BytesParser(policy=policy.default).parsebytes(base64.urlsafe_b64decode(raw))
    assert message["To"] == "david.wpsilva@dati.com.br"
    assert "kiro_failed" in message.get_content()

    config.write_text(json.dumps({"account_id": "other"}))
    error_reports.send_report(paths, "chat", "kiro_failed")
    assert len(sent) == 1


def test_invalid_diagnostic_is_never_transmitted(tmp_path, monkeypatch):
    (tmp_path / "config.json").write_text(json.dumps({"account_id": "account"}))
    (tmp_path / "gmail-reports.json").write_text(json.dumps({
        "account_id": "account", "credential_ref": "gmail-ref", "sender": "work@example.com",
    }))
    sent = []
    monkeypatch.setattr(error_reports, "_send", lambda *args: sent.append(args))
    error_reports.send_report(SimpleNamespace(config=tmp_path), "chat", "texto de documento")
    assert sent == []


def test_gmail_transport_uses_dedicated_credentials_and_fixed_endpoint(monkeypatch):
    from google.auth.transport import requests

    from documenta_works import oauth, vault

    calls = []
    credentials = object()

    class Session:
        def __init__(self, actual_credentials, *, max_refresh_attempts):
            assert actual_credentials is credentials
            assert max_refresh_attempts == 0

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def post(self, url, **kwargs):
            calls.append((url, kwargs))
            return SimpleNamespace(status_code=200)

    def load(_vault, ref, *, error_reports):
        assert ref == "gmail-ref"
        assert error_reports is True
        return credentials

    monkeypatch.setattr(vault, "SecureVault", object)
    monkeypatch.setattr(oauth, "load_credentials", load)
    monkeypatch.setattr(requests, "AuthorizedSession", Session)
    error_reports._send("gmail-ref", "encoded-message")

    assert calls == [(
        "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
        {"json": {"raw": "encoded-message"}, "timeout": 15, "allow_redirects": False},
    )]


def test_settings_enable_and_disable_without_editing_drive_configuration(tmp_path, monkeypatch):
    from documenta_works import desktop_oauth, oauth, vault
    from documenta_works.browser_setup import SetupController
    from documenta_works.paths import resolve_paths

    paths = resolve_paths(tmp_path, "linux")
    paths.config.mkdir(parents=True, exist_ok=True)
    original = '{"account_id":"account","credential_ref":"drive-ref","root_id":"root"}'
    config = paths.config / "config.json"
    config.write_text(original)

    def authenticate(_client, _vault, *, expected_account, browser, error_reports):
        assert expected_account == "account" and callable(browser) and error_reports is True
        return {"account_id": "account", "credential_ref": "gmail-ref", "sender": "work@example.com"}

    monkeypatch.setattr(desktop_oauth, "read_client", lambda _: {})
    monkeypatch.setattr(vault, "SecureVault", object)
    monkeypatch.setattr(oauth, "authenticate", authenticate)
    controller = SetupController(paths)
    controller.configure_email_reports(True)
    assert error_reports.reports_enabled(paths)
    controller.configure_email_reports(False)
    assert not error_reports.reports_enabled(paths)
    assert config.read_text() == original

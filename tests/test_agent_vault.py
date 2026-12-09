import pytest

from documenta_works.vault import SecureVault, VaultError


class MemoryBackend:
    def __init__(self):
        self.entries = {}

    def set_password(self, service, ref, value):
        self.entries[service, ref] = value

    def get_password(self, service, ref):
        return self.entries.get((service, ref))

    def delete_password(self, service, ref):
        self.entries.pop((service, ref), None)


@pytest.fixture
def backend(monkeypatch):
    import documenta_works.vault as module

    monkeypatch.setattr(module, "_secure_backend_types", lambda: (MemoryBackend,))
    return MemoryBackend()


def test_vault_roundtrip_and_delete(backend):
    vault = SecureVault(backend=backend)
    vault.put("opaque-ref", b'{"refresh_token":"sentinel"}')
    assert vault.get("opaque-ref") == b'{"refresh_token":"sentinel"}'
    vault.delete("opaque-ref")
    with pytest.raises(VaultError):
        vault.get("opaque-ref")


def test_optional_read_distinguishes_missing_from_vault_failure(backend):
    vault = SecureVault(backend=backend)
    assert vault.get_optional('new-reference') is None
    vault.put('new-reference', b'private-key')
    assert vault.get_optional('new-reference') == b'private-key'
    def unavailable(*args):
        raise RuntimeError('PRIVATE_PROVIDER_DETAIL')
    backend.get_password = unavailable
    with pytest.raises(VaultError) as caught:
        vault.get_optional('new-reference')
    assert 'PRIVATE_PROVIDER_DETAIL' not in str(caught.value)


def test_unaccepted_backend_rejected_before_writing():
    with pytest.raises(VaultError):
        SecureVault(backend=MemoryBackend())


def test_subclass_cannot_override_secure_backend(backend):
    class Plaintext(MemoryBackend):
        pass

    with pytest.raises(VaultError):
        SecureVault(backend=Plaintext())


def test_backend_errors_are_sanitized(backend, capsys, caplog):
    def fail(*args):
        raise RuntimeError("SECRET_SENTINEL")

    backend.set_password = fail
    with pytest.raises(VaultError) as caught:
        SecureVault(backend=backend).put("ref", b"SECRET_SENTINEL")
    assert "SECRET_SENTINEL" not in str(caught.value)
    assert caught.value.__suppress_context__
    assert "SECRET_SENTINEL" not in caplog.text + str(capsys.readouterr())


@pytest.mark.parametrize("ref", ["", "line\nbreak", "a" * 257, None])
def test_invalid_reference_rejected(backend, ref):
    with pytest.raises(VaultError):
        SecureVault(backend=backend).put(ref, b"secret")
    assert backend.entries == {}


@pytest.mark.parametrize("operation", ["get", "delete"])
def test_read_delete_backend_errors_sanitized(backend, operation):
    vault = SecureVault(backend=backend)

    def fail(*args):
        raise RuntimeError("SECRET_SENTINEL")

    backend.get_password = fail
    with pytest.raises(VaultError) as caught:
        getattr(vault, operation)("ref")
    assert "SECRET_SENTINEL" not in str(caught.value)
    assert caught.value.__suppress_context__


def test_corrupt_backend_value_fails_closed(backend):
    backend.entries["documenta-works", "ref"] = "!invalid!"
    with pytest.raises(VaultError):
        SecureVault(backend=backend).get("ref")


@pytest.fixture
def windows_vault(backend, monkeypatch):
    monkeypatch.setattr(MemoryBackend, "__module__", "keyring.backends.Windows")
    write = backend.set_password

    def bounded_write(service, ref, value):
        if len(value.encode("utf-16-le")) > 2560:
            raise OSError("synthetic size limit")
        write(service, ref, value)

    backend.set_password = bounded_write
    return SecureVault(backend=backend)


def test_large_windows_credential_roundtrip_replace_and_delete(windows_vault, backend):
    data = bytes(range(256)) * 20
    windows_vault.put("ref", data[:960])
    assert windows_vault.get("ref") == data[:960]
    windows_vault.put("ref", data)
    assert windows_vault.get_optional("ref") == data
    windows_vault.put("ref", b"small")
    assert windows_vault.get("ref") == b"small"
    assert len(backend.entries) == 1
    windows_vault.put("ref", data)
    windows_vault.delete("ref")
    assert windows_vault.get_optional("ref") is None
    assert not backend.entries


def test_failed_windows_replace_retains_previous_value(windows_vault, backend):
    previous = b"p" * 3000
    windows_vault.put("ref", previous)
    old_entries = backend.entries.copy()
    write = backend.set_password

    def fail_commit(service, ref, value):
        if service == SecureVault.SERVICE:
            raise OSError("synthetic commit failure")
        write(service, ref, value)

    backend.set_password = fail_commit
    with pytest.raises(VaultError):
        windows_vault.put("ref", b"n" * 4000)
    assert windows_vault.get("ref") == previous
    assert backend.entries == old_entries

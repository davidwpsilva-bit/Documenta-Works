"""Fail-closed OS credential storage; never falls back to files or a chainer."""

from __future__ import annotations

import base64
import hashlib
import hmac
import importlib
import re
import uuid


class VaultError(RuntimeError):
    """A sanitized credential-store failure safe for a terminal diagnostic.

    ``code`` is a controlled identifier (see ``VAULT_HELP``); the UI shows only
    the fixed text mapped from it, never backend or exception messages.
    """

    def __init__(self, message="", code="unavailable"):
        super().__init__(message)
        self.code = code if code in VAULT_HELP else "unavailable"


VAULT_HELP = {
    "ok": "Cofre nativo gravou, leu e removeu um item de teste do Documenta Works.",
    "keyring_missing": "A biblioteca do cofre não está neste Python. Abra pelo lançador instalado (documenta-works open), não pelo Python do sistema.",
    "no_dbus": "Sessão D-Bus ausente neste Linux/WSL. O SecretService precisa de uma sessão de usuário com D-Bus.",
    "secretservice_daemon_missing": "Nenhum serviço de cofre (SecretService) está rodando neste Linux/WSL. A TI precisa instalar e iniciar um cofre (ex.: gnome-keyring) neste mesmo ambiente, ou use a instalação do Windows se a sua IA roda no Windows.",
    "locked": "O cofre do Linux/WSL existe, mas está bloqueado ou recusou a operação. Desbloqueie o chaveiro da sessão e tente novamente.",
    "probe_failed": "O backend do cofre foi reconhecido, mas falhou ao gravar, ler ou remover o item de teste do Documenta Works.",
    "unsupported_backend": "O cofre detectado não é um cofre nativo seguro aceito (sem fallback para arquivo aberto).",
    "unavailable": "Cofre nativo indisponível neste ambiente. Windows usa WinVault; Linux/WSL precisa de SecretService funcional.",
}


def _secure_backend_types() -> tuple[type, ...]:
    accepted = []
    for module, name in (
        ("keyring.backends.Windows", "WinVaultKeyring"),
        ("keyring.backends.macOS", "Keyring"),
        ("keyring.backends.SecretService", "Keyring"),
    ):
        try:
            accepted.append(getattr(importlib.import_module(module), name))
        except (ImportError, AttributeError):
            continue
    return tuple(accepted)


def _validate_ref(ref: str) -> None:
    if not isinstance(ref, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{1,256}", ref):
        raise VaultError("Referência de credencial inválida.")


def _classify_unavailable() -> str:
    """Return a controlled reason code; never inspects or returns secrets."""
    import os
    import sys

    try:
        importlib.import_module("keyring")
    except ImportError:
        return "keyring_missing"
    if sys.platform == "win32" or sys.platform == "darwin":
        return "unavailable"
    if not os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
        return "no_dbus"
    try:
        from keyring.backends import SecretService

        SecretService.Keyring.priority  # raises when the daemon is not reachable
    except ImportError:
        return "keyring_missing"
    except Exception as error:  # noqa: BLE001 - only classify, never expose
        text = str(error).lower()
        if "neither running nor activatable" in text or "not running" in text:
            return "secretservice_daemon_missing"
        if "lock" in text:
            return "locked"
        return "unavailable"
    return "unsupported_backend"


def _classify_operation_error(error: Exception) -> str:
    text = str(error).lower()
    if "lock" in text:
        return "locked"
    return "probe_failed"


def diagnose_vault(probe: bool = False) -> dict:
    """Controlled diagnosis for UI/doctor. ``probe`` writes, reads and deletes a
    unique non-secret sentinel under the Documenta Works namespace only."""
    try:
        vault = SecureVault()
    except VaultError as error:
        return {"ok": False, "code": error.code, "message": VAULT_HELP[error.code]}
    except Exception:  # noqa: BLE001 - sanitize unexpected mocked/backend errors
        return {"ok": False, "code": "unavailable", "message": VAULT_HELP["unavailable"]}
    if not probe:
        return {
            "ok": True,
            "code": "recognized",
            "message": "Backend nativo reconhecido; armazenamento e leitura de credenciais ainda não testados.",
        }
    ref = "diagnostic-probe-" + uuid.uuid4().hex
    sentinel = b"documenta-works-probe"
    cleaned = False
    try:
        vault.put(ref, sentinel)
        if vault.get(ref) != sentinel:
            raise VaultError("mismatch", code="probe_failed")
        vault.delete(ref)
        cleaned = True
    except VaultError as error:
        code = error.code if error.code in {"locked", "probe_failed"} else "probe_failed"
        return {"ok": False, "code": code, "message": VAULT_HELP[code]}
    except Exception as error:  # noqa: BLE001
        code = _classify_operation_error(error)
        return {"ok": False, "code": code, "message": VAULT_HELP[code]}
    finally:
        if not cleaned:
            try:
                vault.delete(ref)
            except Exception:  # noqa: BLE001
                pass
    return {"ok": True, "code": "ok", "message": VAULT_HELP["ok"]}


class SecureVault:
    """Bytes API over an explicitly supported native keyring backend.

    The service namespace is fixed. WSL may use a working SecretService;
    Windows bridging and plaintext keyrings are intentionally unsupported.
    Constructing this class does not write or probe a personal credential.
    """

    SERVICE = "documenta-works"

    def __init__(self, *, backend=None):
        explicit = backend is not None
        try:
            if backend is None:
                import keyring

                backend = keyring.get_keyring()
            if type(backend) not in _secure_backend_types():
                raise ValueError("unsupported backend")
            self._backend = backend
        except Exception:  # noqa: BLE001 - never expose backend exceptions or secrets
            code = "unsupported_backend" if explicit else _classify_unavailable()
            raise VaultError(
                "Cofre seguro indisponível. Configure WinVault, Keychain ou SecretService.",
                code=code,
            ) from None

    # Windows Credential Manager caps a blob at 2560 bytes (UTF-16), so secrets
    # larger than one item are split across chunk entries plus a manifest at ``ref``.
    # Supports reading legacy single items, 0.6.44 ``parts:<hex32>:<count>``,
    # 0.6.45-0.6.48 ``dwv2:<count>:<sha256>``, and atomic ``dwv3:<hex32>:<count>:<sha256>``.
    _SINGLE_ITEM_MAX_CHARS = 900
    _CHUNK_BYTES = 600
    _MANIFEST_PREFIX = "dwv2"
    _ATOMIC_MANIFEST = re.compile(r"dwv3:([a-f0-9]{32}):([1-9][0-9]{0,3}):([a-f0-9]{64})")
    _LEGACY_PARTS_MANIFEST = re.compile(r"parts:([a-f0-9]{32}):([1-9][0-9]{0,2})")

    def _part_ref(self, ref: str, index: int) -> str:
        return f"{ref}.part{index}"

    def _part_service(self, token: str, index: int) -> str:
        return f"{self.SERVICE}-part-{token}-{index}"

    def _manifest_parts(self, stored: str) -> int | None:
        """Part count if ``stored`` is a dwv2 manifest; None otherwise."""
        if not stored.startswith(self._MANIFEST_PREFIX + ":"):
            return None
        fields = stored.split(":")
        if len(fields) != 3 or not fields[1].isdigit() or not 0 < int(fields[1]) <= 10000:
            raise ValueError("invalid manifest")
        return int(fields[1])

    def _legacy_part_services(self, stored: str | None) -> list[str]:
        if not stored or not stored.startswith("parts:"):
            return []
        match = self._LEGACY_PARTS_MANIFEST.fullmatch(stored)
        if not match or not 2 <= int(match[2]) <= 128:
            raise ValueError("invalid legacy manifest")
        return [self._part_service(match[1], i) for i in range(int(match[2]))]

    def _atomic_manifest(self, stored: str | None) -> tuple[str, int, str] | None:
        if not stored or not stored.startswith("dwv3:"):
            return None
        match = self._ATOMIC_MANIFEST.fullmatch(stored)
        if not match or not 1 <= int(match[2]) <= 10000:
            raise ValueError("invalid atomic manifest")
        return match[1], int(match[2]), match[3]

    def _decode(self, ref: str, stored: str) -> bytes:
        atomic = self._atomic_manifest(stored)
        if atomic is not None:
            token, count, digest = atomic
            pieces = []
            for index in range(count):
                piece = self._backend.get_password(self._part_service(token, index), ref)
                if not piece:
                    raise ValueError("missing part")
                pieces.append(piece)
            secret = base64.b64decode("".join(pieces), validate=True)
            if not hmac.compare_digest(hashlib.sha256(secret).hexdigest(), digest):
                raise ValueError("integrity check failed")
            return secret
        if stored.startswith("parts:"):
            services = self._legacy_part_services(stored)
            pieces = []
            for service in services:
                piece = self._backend.get_password(service, ref)
                if not piece:
                    raise ValueError("missing legacy part")
                pieces.append(piece)
            return base64.b64decode("".join(pieces), validate=True)
        count = self._manifest_parts(stored)
        if count is None:
            return base64.b64decode(stored, validate=True)
        digest = stored.split(":")[2]
        pieces = []
        for index in range(1, count + 1):
            piece = self._backend.get_password(self.SERVICE, self._part_ref(ref, index))
            if not piece:
                raise ValueError("missing part")
            pieces.append(piece)
        secret = base64.b64decode("".join(pieces), validate=True)
        if not hmac.compare_digest(hashlib.sha256(secret).hexdigest(), digest):
            raise ValueError("integrity check failed")
        return secret

    def _delete_parts(self, ref: str, first: int, last: int) -> None:
        for index in range(first, last + 1):
            part = self._part_ref(ref, index)
            if self._backend.get_password(self.SERVICE, part) is not None:
                self._backend.delete_password(self.SERVICE, part)

    def _delete_service_parts(self, ref: str, services: list[str]) -> None:
        for service in services:
            if self._backend.get_password(service, ref) is not None:
                self._backend.delete_password(service, ref)

    def _previous_cleanup_info(self, ref: str) -> tuple[int, list[str]]:
        try:
            stored = self._backend.get_password(self.SERVICE, ref)
            if not stored:
                return 0, []
            atomic = self._atomic_manifest(stored)
            if atomic is not None:
                token, count, _ = atomic
                return 0, [self._part_service(token, i) for i in range(count)]
            if stored.startswith("parts:"):
                return 0, self._legacy_part_services(stored)
            return (self._manifest_parts(stored) or 0), []
        except Exception:  # noqa: BLE001 - best effort; stale parts are harmless
            return 0, []

    def put(self, ref: str, secret: bytes) -> None:
        _validate_ref(ref)
        if not isinstance(secret, bytes) or not secret:
            raise VaultError("Credencial inválida para o cofre.")
        previous_dwv2_parts, previous_services = self._previous_cleanup_info(ref)
        encoded = base64.b64encode(secret).decode("ascii")
        chunk_chars = self._CHUNK_BYTES // 3 * 4
        chunks = [encoded[i:i + chunk_chars] for i in range(0, len(encoded), chunk_chars)]
        written_services: list[str] = []
        try:
            if len(encoded) <= self._SINGLE_ITEM_MAX_CHARS:
                self._backend.set_password(self.SERVICE, ref, encoded)
                self._delete_parts(ref, 1, previous_dwv2_parts)
                self._delete_service_parts(ref, previous_services)
                return
            token = uuid.uuid4().hex
            for index, chunk in enumerate(chunks):
                service = self._part_service(token, index)
                self._backend.set_password(service, ref, chunk)
                written_services.append(service)
            manifest = f"dwv3:{token}:{len(chunks)}:{hashlib.sha256(secret).hexdigest()}"
            self._backend.set_password(self.SERVICE, ref, manifest)
            self._delete_parts(ref, 1, previous_dwv2_parts)
            self._delete_service_parts(ref, previous_services)
        except Exception as error:  # noqa: BLE001 - never expose backend exceptions or secrets
            try:
                self._delete_service_parts(ref, written_services)
            except Exception:  # noqa: BLE001 - cleanup is best effort
                pass
            raise VaultError(
                "Não foi possível gravar no cofre seguro.",
                code=_classify_operation_error(error),
            ) from None

    def get(self, ref: str) -> bytes:
        _validate_ref(ref)
        try:
            stored = self._backend.get_password(self.SERVICE, ref)
            if not stored:
                raise ValueError("missing credential")
            return self._decode(ref, stored)
        except Exception as error:  # noqa: BLE001 - never expose backend exceptions or secrets
            raise VaultError(
                "Credencial indisponível no cofre seguro. Reconecte a conta.",
                code=_classify_operation_error(error),
            ) from None

    def get_optional(self, ref: str) -> bytes | None:
        """Return None only when the native backend confirms absence, never on failure."""
        _validate_ref(ref)
        try:
            stored = self._backend.get_password(self.SERVICE, ref)
            if stored is None:
                return None
            if not stored:
                raise ValueError("invalid credential")
            return self._decode(ref, stored)
        except Exception as error:
            raise VaultError("Não foi possível consultar o cofre seguro.",
                             code=_classify_operation_error(error)) from None

    def delete(self, ref: str) -> None:
        _validate_ref(ref)
        try:
            stored = self._backend.get_password(self.SERVICE, ref)
            if stored is None:
                return
            dwv2_count, services = self._previous_cleanup_info(ref)
            self._delete_parts(ref, 1, dwv2_count)
            self._delete_service_parts(ref, services)
            self._backend.delete_password(self.SERVICE, ref)
        except Exception as error:  # noqa: BLE001 - never expose backend exceptions or secrets
            raise VaultError(
                "Não foi possível remover a credencial do cofre seguro.",
                code=_classify_operation_error(error),
            ) from None

"""Remove superseded runtimes of this installation; keep the current one and the rollback.

Only directories that carry our `.documenta-owned` marker, are direct children of
`<base>/runtimes/` (no symlink/junction), and are referenced neither by the install
receipt nor by any integration receipt are removed. Account, vault, inventory and
configuration live outside `runtimes/` and are never touched.
"""

import json
import os
from pathlib import Path
import re
import shutil
import time

MARKER = ".documenta-owned"
MARKER_PATTERN = re.compile(r"documenta-works:(\d+\.\d+\.\d+)")
REMOVING_PREFIX = ".dw-removing-"
RENAME_ATTEMPTS = 5
RENAME_RETRY_SECONDS = 0.2


def _is_link(path):
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def _norm(value):
    return os.path.normcase(os.path.normpath(str(value)))


def runtimes_root(paths):
    base = paths.data.parent if paths.platform == "windows" else paths.data
    return base / "runtimes"


def _read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def _marker_ok(candidate):
    marker = candidate / MARKER
    if _is_link(marker) or not marker.is_file():
        return False
    try:
        match = MARKER_PATTERN.fullmatch(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not match:
        return False
    name = candidate.name.removeprefix(REMOVING_PREFIX)
    return name == match.group(1) or name.startswith(match.group(1) + "-")


def plan_cleanup(paths):
    """Return {"remove": [Path], "keep": [(name, reason)], "blocked": reason|None}."""
    root = runtimes_root(paths)
    result = {"remove": [], "keep": [], "blocked": None}
    if not root.is_dir() or _is_link(root) or _is_link(root.parent):
        result["blocked"] = "pasta de runtimes ausente ou simbólica"
        return result
    try:
        receipt = _read_json(paths.config / "install.json")
        protected = {_norm(receipt["runtime"])}
        if receipt.get("previous_runtime"):
            protected.add(_norm(receipt["previous_runtime"]))
        if receipt.get("owner") != "documenta-works":
            raise ValueError("owner")
    except (OSError, ValueError, KeyError, TypeError):
        result["blocked"] = "recibo de instalação ausente ou inválido"
        return result
    registry_strings = []
    registry_file = paths.config / "global-integrations.json"
    if registry_file.exists():
        try:
            registry_strings = [_norm(s) for s in _strings(_read_json(registry_file))]
        except (OSError, ValueError):
            result["blocked"] = "registro de integrações ilegível"
            return result
    for candidate in sorted(root.iterdir()):
        name = candidate.name
        text = _norm(candidate)
        if _is_link(candidate) or not candidate.is_dir():
            result["keep"].append((name, "não é diretório próprio comum (link ou arquivo)"))
        elif text in protected:
            result["keep"].append((name, "runtime atual ou anterior (rollback)"))
        elif any(s == text or s.startswith(text + os.sep) for s in registry_strings):
            result["keep"].append((name, "referenciado por integração registrada"))
        elif not _marker_ok(candidate):
            result["keep"].append((name, "sem marcador próprio válido"))
        else:
            result["remove"].append(candidate)
    return result


class PartialRemoval(OSError):
    """Directory was renamed to .dw-removing-* but only partly deleted."""


def _windows_image_paths():
    """Yield full image paths of every process we may query; raise OSError if enumeration fails."""
    import ctypes
    from ctypes import wintypes

    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    capacity = 4096
    while True:
        pids = (wintypes.DWORD * capacity)()
        returned = wintypes.DWORD()
        if not psapi.EnumProcesses(pids, ctypes.sizeof(pids), ctypes.byref(returned)):
            raise OSError("enumeração de processos falhou")
        count = returned.value // ctypes.sizeof(wintypes.DWORD)
        if count < capacity:
            break
        capacity *= 2
    for pid in pids[:count]:
        if not pid:
            continue
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            continue  # protected/other-user process: cannot be running from our runtime
        try:
            buffer = ctypes.create_unicode_buffer(32768)
            size = wintypes.DWORD(len(buffer))
            if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
                yield buffer.value
        finally:
            kernel32.CloseHandle(handle)


def _posix_image_paths():
    proc = Path("/proc")
    if not proc.is_dir():
        return  # no evidence of use available
    for entry in proc.iterdir():
        if entry.name.isdigit():
            try:
                yield os.readlink(entry / "exe")
            except OSError:
                continue


def _image_roots(runtime):
    """Paths a live process may report for this runtime.

    A process started before the rename to .dw-removing-<name> keeps reporting the
    ORIGINAL path, so a leftover is also checked under <runtimes>/<name>, unless a real
    directory with that name exists (then it belongs to someone else: no false positive).
    """
    roots = [runtime]
    if runtime.name.startswith(REMOVING_PREFIX):
        original = runtime.with_name(runtime.name.removeprefix(REMOVING_PREFIX))
        if not original.exists():
            roots.append(original)
    return roots


def runtime_in_use(runtime):
    """True if any live process runs an executable inside `runtime`.

    On enumeration failure (Windows) answer True: when in doubt, preserve.
    """
    prefixes = [_norm(path) + os.sep for path in _image_roots(Path(runtime))]
    try:
        images = _windows_image_paths() if os.name == "nt" else _posix_image_paths()
        return any(_norm(image).startswith(tuple(prefixes)) for image in images)
    except OSError:
        return True


def _rename_tolerating_transient_lock(source, target):
    """Windows scanners/indexers briefly hold handles on a directory: retry only PermissionError."""
    for attempt in range(RENAME_ATTEMPTS):
        try:
            return os.rename(source, target)
        except PermissionError:
            if attempt == RENAME_ATTEMPTS - 1:
                raise
            time.sleep(RENAME_RETRY_SECONDS)


def remove_runtime(candidate):
    """Rename to .dw-removing-* then delete. Caller must have checked the runtime is not in use.

    A failed rename leaves the runtime intact (plain OSError); a failed delete after the
    rename raises PartialRemoval because the directory is then partly gone.
    """
    target = candidate
    if not candidate.name.startswith(REMOVING_PREFIX):
        target = candidate.with_name(REMOVING_PREFIX + candidate.name)
        _rename_tolerating_transient_lock(candidate, target)
    try:
        shutil.rmtree(target)
    except OSError:
        raise PartialRemoval(target.name) from None


def cleanup_runtimes(paths, dry_run=False, in_use=None):
    in_use = in_use or runtime_in_use
    plan = plan_cleanup(paths)
    report = {
        "dryRun": dry_run,
        "blocked": plan["blocked"],
        "wouldRemove": [],
        "removed": [],
        "inUse": [],
        "partial": [],
        "failed": [],
        "kept": [{"name": n, "reason": r} for n, r in plan["keep"]],
    }
    for candidate in plan["remove"]:
        if in_use(candidate):
            report["inUse"].append(candidate.name)
        elif dry_run:
            report["wouldRemove"].append(candidate.name)
        else:
            try:
                remove_runtime(candidate)
                report["removed"].append(candidate.name)
            except PartialRemoval as error:
                report["partial"].append({"name": candidate.name, "leftover": str(error)})
            except OSError:
                report["failed"].append({"name": candidate.name, "reason": "sem permissão; nada foi alterado"})
    return report

"""Resumable metadata traversal with durable work and atomic snapshot promotion."""

from collections import deque, defaultdict
from pathlib import Path
import re
import json
import sqlite3
import time

from .catalog import is_noise_file
from .drive import FOLDER, SHORTCUT, VIRTUAL_ROOTS, DriveError
from .paths import atomic_json
from .sync_checkpoint import SyncCheckpoint, checkpoint_lock


def _refresh_folder_edge(api, fid, root_id, verified, checkpoint):
    """Checkpoint locates a candidate edge; live API must prove it again."""
    if checkpoint is None:
        raise DriveError("outside_scope")
    row = checkpoint.db.execute("SELECT path FROM folders WHERE id=?", (fid,)).fetchone()
    path = json.loads(row[0]) if row else []
    if not path or len(path) > 64:
        raise DriveError("outside_scope")
    parents = checkpoint.db.execute(
        "SELECT id FROM folders WHERE path=?", (json.dumps(path[:-1]),)
    ).fetchall()
    if len(parents) != 1 or parents[0][0] == fid:
        raise DriveError("outside_scope")
    parent = parents[0][0]
    _folder_in_scope(api, parent, root_id, verified, checkpoint)
    found = None
    for item in api.children(parent):
        if item.get("id") == fid and item.get("mimeType") == FOLDER and not item.get("trashed"):
            found = dict(item, parents=[parent])
    if found is None:
        raise DriveError("outside_scope")
    return found


def _folder_in_scope(api, fid, root_id, verified, checkpoint=None):
    try:
        current = verified[root_id] if fid == root_id else api.get(fid)
    except DriveError as error:
        if str(error) != "not_found" or fid == root_id:
            raise
        _refresh_folder_edge(api, fid, root_id, verified, checkpoint)
        # Parent listing may have supplied a missing resource key. A genuine
        # missing/revoked object must still fail its individual metadata read.
        current = api.get(fid)
    if fid != root_id and not current.get("parents") and root_id not in VIRTUAL_ROOTS:
        current = _refresh_folder_edge(api, fid, root_id, verified, checkpoint)
    ancestors, nodes = {fid}, [current]
    for _ in range(64):
        if current.get("trashed") or current.get("mimeType") != FOLDER:
            raise DriveError("folder_unavailable")
        if (
            current["id"] == root_id
            or root_id in VIRTUAL_ROOTS
            or root_id in current.get("parents", [])
        ):
            break
        parents = current.get("parents", [])
        if len(parents) != 1 or parents[0] in ancestors:
            raise DriveError("outside_scope")
        parent_id = parents[0]
        if parent_id in verified:
            parent = verified[parent_id]
            if parent.get("trashed") or parent.get("mimeType") != FOLDER:
                raise DriveError("folder_unavailable")
            break
        ancestors.add(parent_id)
        current = api.get(parent_id)
        nodes.append(current)
    else:
        raise DriveError("depth_limit")
    for node in nodes:
        verified[node["id"]] = node


def _sync_inventory(
    api,
    context,
    data_dir,
    progress=lambda value: None,
    max_folders=10000,
    max_files=40000,
    deadline_seconds=900,
):
    data_dir = Path(data_dir)
    root_id = context["root_id"]
    try:
        if api.identity() != context["account_id"]:
            raise DriveError("account_mismatch")
        root = api.get(root_id)
        if root.get("mimeType") != FOLDER or root.get("trashed"):
            raise DriveError("invalid_root")
    except DriveError as error:
        return dict(
            status="failed",
            files=0,
            folders=0,
            reason=str(error),
        )
    except Exception:
        return dict(
            status="failed",
            files=0,
            folders=0,
            reason="Conta, raiz ou rede não validada; progresso e inventário anterior preservados.",
        )
    try:
        checkpoint = SyncCheckpoint(data_dir, context)
    except (ValueError, sqlite3.DatabaseError):
        return dict(
            status="failed",
            files=0,
            folders=0,
            reason="Checkpoint incompatível ou indisponível; dados anteriores preservados.",
        )
    try:
        return _collect(
            api,
            context,
            data_dir,
            checkpoint,
            root,
            progress,
            max_folders,
            max_files,
            deadline_seconds,
        )
    finally:
        checkpoint.close()


def _collect(api, context, data_dir, checkpoint, root, progress, max_folders, max_files, deadline):
    root_id = context["root_id"]
    files, parents = checkpoint.files(), checkpoint.parents()
    by_parent = defaultdict(set)
    for item_id, parent in parents.items():
        by_parent[parent].add(item_id)
    completed = checkpoint.completed()
    folders_at_start = len(completed)
    pending = deque(checkpoint.work())
    verified = {root_id: root}
    errors, attempted = set(), set()
    started = time.monotonic()
    try:
        while pending and len(completed | attempted) < max_folders:
            if time.monotonic() - started >= deadline:
                errors.add("time_limit")
                break
            fid, client, path = pending.popleft()
            if fid in completed or fid in attempted:
                continue
            attempted.add(fid)
            checkpoint.folder_state(fid, "active")
            checkpoint.commit()
            failed, exhausted, current_ids = False, False, set()
            try:
                _folder_in_scope(api, fid, root_id, verified, checkpoint)
                for index, item in enumerate(api.children(fid)):
                    if time.monotonic() - started >= deadline:
                        exhausted = True
                        errors.add("time_limit")
                        break
                    try:
                        if not isinstance(item, dict):
                            raise ValueError("invalid_metadata")
                        if item.get("trashed") or (
                            fid not in VIRTUAL_ROOTS and fid not in item.get("parents", [])
                        ):
                            continue
                        item_id, mime = item["id"], item["mimeType"]
                        if not isinstance(item_id, str) or not re.fullmatch(
                            r"[A-Za-z0-9_-]{1,200}", item_id
                        ):
                            raise ValueError("invalid_metadata")
                        if not isinstance(mime, str) or not isinstance(item.get("name"), str):
                            raise ValueError("invalid_metadata")
                        if mime != FOLDER and is_noise_file(item):
                            continue
                        if mime == SHORTCUT:
                            checkpoint.shortcut(item_id)
                        elif mime == FOLDER:
                            child_client = (
                                {"id": item_id, "name": item["name"]} if fid == root_id else client
                            )
                            child_path = path + [item["name"]]
                            if checkpoint.queue(item_id, child_client, child_path):
                                pending.append((item_id, child_client, child_path))
                        else:
                            if item_id not in files and len(files) >= max_files:
                                exhausted = True
                                errors.add("file_limit")
                                break
                            data = {
                                key: item.get(key)
                                for key in (
                                    "id",
                                    "name",
                                    "mimeType",
                                    "parents",
                                    "createdTime",
                                    "modifiedTime",
                                    "version",
                                    "webViewLink",
                                    "size",
                                )
                            }
                            data.update(clientFolder=client, path=path, rootId=root_id)
                            if item_id in parents:
                                by_parent[parents[item_id]].discard(item_id)
                            files[item_id], parents[item_id] = data, fid
                            by_parent[fid].add(item_id)
                            current_ids.add(item_id)
                            checkpoint.save_file(item_id, fid, data)
                    except (ValueError, KeyError, TypeError):
                        failed = True
                        errors.add("item_unavailable")
                    if index % 100 == 0:
                        checkpoint.commit()
            except (DriveError, OSError, ValueError, KeyError, TypeError):
                failed = True
                errors.add("folder_unavailable")
            if failed or exhausted:
                checkpoint.folder_state(fid, "failed")
            else:
                for old_id in by_parent[fid] - current_ids:
                    files.pop(old_id, None)
                    parents.pop(old_id, None)
                    checkpoint.remove_file(old_id)
                by_parent[fid] = current_ids
                checkpoint.folder_state(fid, "done")
                completed.add(fid)
            checkpoint.commit()
            progress(
                dict(
                    folders=len(completed),
                    files=len(files),
                    pending=checkpoint.pending_count(),
                    currentFolder=" / ".join(path) or root.get("name", root_id),
                    clientFolder=(client or {}).get("name"),
                    resumed=checkpoint.resumed,
                )
            )
            if exhausted:
                break
    except (KeyboardInterrupt, EOFError):
        errors.add("cancelled")
        checkpoint.commit()
    finally:
        checkpoint.commit()
    pending_count = checkpoint.pending_count()
    complete = pending_count == 0 and not errors
    snapshot = dict(
        schemaVersion=1,
        collectionId=checkpoint.meta["collection"],
        collectedAt=checkpoint.meta["captured"],
        accountId=context["account_id"],
        rootId=root_id,
        complete=complete,
        folders=len(completed),
        files=list(files.values()),
        shortcuts=checkpoint.shortcut_count(),
        pendingFolders=pending_count,
        errors=sorted(errors),
        scope="Raiz selecionada e subpastas; metadados apenas, atalhos não seguidos.",
    )
    candidate = data_dir / "candidate.json"
    atomic_json(candidate, snapshot)
    if complete:
        atomic_json(data_dir / "inventory_latest.json", snapshot)
        checkpoint.finish()
    return dict(
        status="complete" if complete else "partial",
        files=len(files),
        folders=len(completed),
        candidate_path=str(candidate),
        resumed=checkpoint.resumed,
        pending_folders=pending_count,
        errors=sorted(errors),
        can_resume_automatically=(
            pending_count > 0
            and errors == {"time_limit"}
            and folders_at_start < len(completed) < max_folders
        ),
    )


def sync_inventory(api, context, data_dir, progress=lambda value: None, *, auto_resume=False, **limits):
    try:
        with checkpoint_lock(Path(data_dir) / ".sync.lock"):
            from .incremental_sync import supports_changes, incremental_inventory
            if supports_changes(api) and context["root_id"] not in VIRTUAL_ROOTS:
                return incremental_inventory(api, context, data_dir, progress, **limits)
            limits.pop("baseline", None)
            if limits.pop("reset_baseline", False):
                try:
                    (Path(data_dir) / "sync-progress.sqlite3").unlink(missing_ok=True)
                except OSError:
                    pass
            def full_progress(value):
                progress(dict(value, mode="full", phase="reading_folders"))
            result = _sync_inventory(api, context, data_dir, full_progress, **limits)
            while auto_resume and result.get("can_resume_automatically"):
                result = _sync_inventory(api, context, data_dir, full_progress, **limits)
            result["mode"] = "full"
            result["mode_reason"] = ("virtual_scope_requires_full_inventory"
                                     if context["root_id"] in VIRTUAL_ROOTS
                                     else "adapter_without_changes")
            return result
    except RuntimeError:
        return dict(
            status="failed",
            reason="Outra sincronização está em andamento ou há lock legado para revisão; progresso e inventário anterior preservados.",
            files=0,
            folders=0,
        )

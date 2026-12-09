"""Local metadata-only checkpoint, isolated by authenticated account and scope."""

import json
import os
import sqlite3
import sys
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone


class CheckpointLockUnavailable(RuntimeError):
    """A checkpoint lock cannot be safely acquired."""


@contextmanager
def checkpoint_lock(path):
    """OS-owned exclusion survives neither normal exit nor a killed process.

    Keep the marker inode: unlinking an advisory lock permits concurrent owners.
    Unknown legacy PID locks remain fail-closed, without signalling any process.
    """
    marker = b"documenta-sync-advisory-v1\n"
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.is_symlink():
        raise CheckpointLockUnavailable("Lock simbólico recusado.")
    flags = os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags | os.O_CREAT | os.O_EXCL, 0o600)
        created = True
    except FileExistsError:
        fd = os.open(path, flags)
        created = False
    locked = False
    try:
        try:
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            locked = True
        except OSError:
            raise CheckpointLockUnavailable("Outra sincronização está em andamento.") from None
        if created:
            os.write(fd, marker)
            os.fsync(fd)
        elif os.read(fd, 100) != marker:
            raise CheckpointLockUnavailable("Lock legado ou desconhecido; solicite revisão à TI.")
        yield
    finally:
        if locked:
            if sys.platform == "win32":
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


class SyncCheckpoint:
    def __init__(self, directory, context):
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = directory / "sync-progress.sqlite3"
        if path.is_symlink():
            raise ValueError("Checkpoint simbólico recusado.")
        self.db = sqlite3.connect(path)
        try:
            path.chmod(0o600)
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
                CREATE TABLE IF NOT EXISTS folders
                    (id TEXT PRIMARY KEY, client TEXT, path TEXT, state TEXT);
                CREATE TABLE IF NOT EXISTS files
                    (id TEXT PRIMARY KEY, parent TEXT, data TEXT);
                CREATE TABLE IF NOT EXISTS shortcuts (id TEXT PRIMARY KEY);
            """)
            meta = dict(self.db.execute("SELECT key,value FROM meta"))
            if meta and (
                meta.get("account") != context["account_id"]
                or meta.get("root") != context["root_id"]
                or meta.get("version") != "1"
            ):
                raise ValueError("Checkpoint não corresponde ao contexto.")
            self.resumed = bool(meta and meta.get("complete") != "true")
            if not self.resumed:
                for table in ("meta", "files", "folders", "shortcuts"):
                    self.db.execute(f"DELETE FROM {table}")
                meta = dict(
                    version="1",
                    account=context["account_id"],
                    root=context["root_id"],
                    collection=uuid.uuid4().hex,
                    captured=datetime.now(timezone.utc).isoformat(),
                    complete="false",
                )
                self.db.executemany("INSERT INTO meta VALUES (?,?)", meta.items())
                self.queue(context["root_id"], None, [])
            else:
                self.db.execute(
                    "UPDATE folders SET state='queued' WHERE state IN ('active','failed')"
                )
            self.meta = meta
            self.db.commit()
        except BaseException:
            self.db.close()
            raise

    def queue(self, fid, client, path):
        return (
            self.db.execute(
                "INSERT OR IGNORE INTO folders VALUES (?,?,?,?)",
                (fid, json.dumps(client), json.dumps(path), "queued"),
            ).rowcount
            == 1
        )

    def work(self):
        return [
            (fid, json.loads(client), json.loads(path))
            for fid, client, path in self.db.execute(
                "SELECT id,client,path FROM folders WHERE state='queued' ORDER BY rowid"
            )
        ]

    def completed(self):
        return {row[0] for row in self.db.execute("SELECT id FROM folders WHERE state='done'")}

    def files(self):
        return {fid: json.loads(data) for fid, data in self.db.execute("SELECT id,data FROM files")}

    def parents(self):
        return dict(self.db.execute("SELECT id,parent FROM files"))

    def save_file(self, fid, parent, data):
        self.db.execute(
            "INSERT OR REPLACE INTO files VALUES (?,?,?)", (fid, parent, json.dumps(data))
        )

    def remove_file(self, fid):
        self.db.execute("DELETE FROM files WHERE id=?", (fid,))

    def folder_state(self, fid, state):
        self.db.execute("UPDATE folders SET state=? WHERE id=?", (state, fid))

    def shortcut(self, fid):
        self.db.execute("INSERT OR IGNORE INTO shortcuts VALUES (?)", (fid,))

    def shortcut_count(self):
        return self.db.execute("SELECT count(*) FROM shortcuts").fetchone()[0]

    def pending_count(self):
        return self.db.execute("SELECT count(*) FROM folders WHERE state!='done'").fetchone()[0]

    def finish(self):
        self.db.execute("UPDATE meta SET value='true' WHERE key='complete'")
        self.db.commit()

    def commit(self):
        self.db.commit()

    def close(self):
        self.db.close()

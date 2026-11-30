"""SQLite storage. `state` holds the latest known value per item; `changes`
is an append-only event log; `blobs` holds zlib-compressed /etc contents so
diffs can be rendered and old versions restored."""
import os
import sqlite3
import zlib

SCHEMA = """
CREATE TABLE IF NOT EXISTS snapshots(
  id INTEGER PRIMARY KEY, ts REAL NOT NULL, baseline INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS state(
  kind TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL,
  PRIMARY KEY(kind, key));
CREATE TABLE IF NOT EXISTS changes(
  id INTEGER PRIMARY KEY, snap_id INTEGER NOT NULL, ts REAL NOT NULL,
  kind TEXT NOT NULL, key TEXT NOT NULL, op TEXT NOT NULL,
  old TEXT, new TEXT);
CREATE INDEX IF NOT EXISTS changes_ts ON changes(ts);
CREATE TABLE IF NOT EXISTS blobs(hash TEXT PRIMARY KEY, data BLOB NOT NULL);
"""


def default_path():
    env = os.environ.get("WHY_BROKE_DB")
    if env:
        return env
    if os.geteuid() == 0:
        return "/var/lib/why-broke/db.sqlite"
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, "why-broke", "db.sqlite")


def connect(path=None):
    path = path or default_path()
    # The DB can hold copies of root-only /etc files, so keep it private.
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    old_umask = os.umask(0o077)
    try:
        con = sqlite3.connect(path)
    finally:
        os.umask(old_umask)
    os.chmod(path, 0o600)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def put_blob(con, h, text_bytes):
    con.execute("INSERT OR IGNORE INTO blobs(hash, data) VALUES(?,?)",
                (h, zlib.compress(text_bytes)))


def get_blob(con, h):
    if not h:
        return None
    row = con.execute("SELECT data FROM blobs WHERE hash=?", (h,)).fetchone()
    return zlib.decompress(row["data"]) if row else None

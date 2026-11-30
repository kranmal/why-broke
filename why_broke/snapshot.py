"""Take a snapshot: diff current system state against `state`, append the
differences to `changes`, then update `state`."""
import time

from . import collectors, db


def _diff(con, snap_id, ts, kind, current, baseline):
    old = {r["key"]: r["value"] for r in
           con.execute("SELECT key, value FROM state WHERE kind=?", (kind,))}
    events = []
    for k, v in current.items():
        if k not in old:
            events.append((k, "added", None, v))
        elif old[k] != v:
            events.append((k, "changed", old[k], v))
    for k, v in old.items():
        if k not in current:
            events.append((k, "removed", v, None))
    if not baseline:
        con.executemany(
            "INSERT INTO changes(snap_id, ts, kind, key, op, old, new) VALUES(?,?,?,?,?,?,?)",
            [(snap_id, ts, kind, k, op, o, n) for k, op, o, n in events])
    con.execute("DELETE FROM state WHERE kind=?", (kind,))
    con.executemany("INSERT INTO state(kind, key, value) VALUES(?,?,?)",
                    [(kind, k, v) for k, v in current.items()])
    return 0 if baseline else len(events)


def take(con, etc_root="/etc", now=None):
    ts = now or time.time()
    first = con.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0] == 0
    cur = con.execute("INSERT INTO snapshots(ts, baseline) VALUES(?,?)", (ts, int(first)))
    sid = cur.lastrowid
    hashes, contents = collectors.etc(etc_root)
    for h, data in contents.items():
        db.put_blob(con, h, data)
    n = 0
    for kind, current in (
        ("pkg", collectors.packages()),
        ("etc", hashes),
        ("kernel", collectors.kernel()),
        ("module", collectors.modules()),
        ("unit", collectors.units()),
        ("failed", collectors.failed()),
    ):
        n += _diff(con, sid, ts, kind, current, first)
    con.commit()
    return sid, n, first

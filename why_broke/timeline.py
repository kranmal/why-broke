import difflib
import re
import time

from . import db, journal

C = {"pkg": "\033[36m", "etc": "\033[33m", "kernel": "\033[35m", "module": "\033[34m",
     "unit": "\033[32m", "failed": "\033[31m", "err": "\033[91m"}
RST = "\033[0m"


def parse_since(text, now=None):
    now = now or time.time()
    t = text.strip().lower()
    if t == "yesterday":
        return now - 86400
    if t in ("today",):
        return time.mktime(time.localtime(now)[:3] + (0, 0, 0, 0, 0, -1))
    m = re.fullmatch(r"(\d+)\s*([smhdw])", t)
    if m:
        return now - int(m[1]) * {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}[m[2]]
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return time.mktime(time.strptime(text.strip(), fmt))
        except ValueError:
            pass
    raise ValueError("can't parse --since %r (try 2h, 3d, yesterday, 2026-11-01)" % text)


def fetch_changes(con, since, kinds=None):
    q = "SELECT * FROM changes WHERE ts>=?"
    args = [since]
    if kinds:
        q += " AND kind IN (%s)" % ",".join("?" * len(kinds))
        args += kinds
    return [dict(r) for r in con.execute(q + " ORDER BY ts, id", args)]


def etc_diff(con, ch, context=2):
    a, b = db.get_blob(con, ch["old"]), db.get_blob(con, ch["new"])
    if a is None and b is None:
        return None
    lines = difflib.unified_diff(
        (a or b"").decode("utf-8", "replace").splitlines(),
        (b or b"").decode("utf-8", "replace").splitlines(),
        "before", "after", lineterm="", n=context)
    return "\n".join(list(lines)[2:])


def describe(ch):
    k, op = ch["kind"], ch["op"]
    if k in ("pkg", "kernel"):
        if op == "changed":
            return "%s  %s → %s" % (ch["key"], ch["old"], ch["new"])
        return "%s %s %s" % (ch["key"], op, ch["new"] or ch["old"])
    if k == "etc":
        return "%s %s" % (ch["key"], op)
    if k == "unit":
        return "%s %s%s" % (ch["key"], op, " (%s → %s)" % (ch["old"], ch["new"]) if op == "changed" else "")
    if k == "failed":
        return "%s %s" % (ch["key"], "FAILED" if op == "added" else "recovered")
    return "%s %s" % (ch["key"], op)


def events(con, since, show_errors=True, kinds=None):
    """Merged, time-sorted [(ts, kind, text, change_or_None)]. Journal errors have kind 'err'."""
    evs = [(c["ts"], c["kind"], describe(c), c) for c in fetch_changes(con, since, kinds)]
    if show_errors:
        for e in journal.first_seen(journal.errors(since)):
            note = "%s: %s" % (e["unit"], e["msg"][:110])
            if e["count"] > 1:
                note += "  (x%d)" % e["count"]
            evs.append((e["ts"], "err", note, None))
    evs.sort(key=lambda e: e[0])
    return evs


def render(con, since, show_errors=True, diffs=True, color=True, kinds=None):
    out = []
    for ts, kind, text, ch in events(con, since, show_errors, kinds):
        stamp = time.strftime("%m-%d %H:%M", time.localtime(ts))
        tag = ("%-6s" % ("ERROR" if kind == "err" else kind))
        if color:
            tag = C.get(kind, "") + tag + RST
        idpart = "#%-5s" % ch["id"] if ch else "      "
        out.append("%s %s %s %s" % (stamp, idpart, tag, text))
        if diffs and ch and kind == "etc" and ch["op"] == "changed":
            d = etc_diff(con, ch)
            if d:
                out.append("\n".join("            " + l for l in d.splitlines()[:30]))
    return "\n".join(out) if out else "No changes recorded in that window."

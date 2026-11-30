"""Journal errors: read live from journald (not stored), grouped by unit."""
import json
import subprocess


def errors(since_ts, until_ts=None, limit=2000):
    cmd = ["journalctl", "-p", "err", "-o", "json", "--no-pager", "-n", str(limit),
           "--since", "@%d" % since_ts]
    if until_ts:
        cmd += ["--until", "@%d" % until_ts]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    res = []
    for line in out.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        msg = e.get("MESSAGE")
        if isinstance(msg, list):  # binary message
            continue
        res.append({
            "ts": int(e.get("__REALTIME_TIMESTAMP", 0)) / 1e6,
            "unit": e.get("_SYSTEMD_UNIT") or e.get("SYSLOG_IDENTIFIER") or "?",
            "msg": msg or "",
        })
    return res


def first_seen(errs):
    """{(unit, normalized msg): first event, count} so repeats collapse."""
    out = {}
    for e in sorted(errs, key=lambda e: e["ts"]):
        key = (e["unit"], "".join(c for c in e["msg"][:80] if not c.isdigit()))
        if key in out:
            out[key]["count"] += 1
        else:
            out[key] = dict(e, count=1)
    return sorted(out.values(), key=lambda e: e["ts"])

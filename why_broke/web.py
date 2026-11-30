"""Local web UI. Standard library only; binds to 127.0.0.1.

Safety model: the UI is read-only apart from "take a snapshot". It never applies
a rollback; it only shows the exact command to run in a terminal. Requests must
carry a Host of localhost, and the one POST needs a per-launch secret token."""
import json
import os
import secrets
import socket
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import db, rollback, snapshot, suspect, timeline

HERE = os.path.dirname(os.path.abspath(__file__))
KIND_LABELS = {"pkg": "Programs", "etc": "Settings files", "kernel": "Kernel", "module": "Drivers",
               "unit": "Services", "failed": "Failures", "err": "Errors"}


def humanize(ch):
    """(title, detail) in plain language for a recorded change."""
    k, op, key = ch["kind"], ch["op"], ch["key"]
    if k == "pkg":
        name = key.split(":")[0]
        if op == "changed":
            return "Program updated: " + name, "%s → %s" % (ch["old"], ch["new"])
        return ("Program installed: " if op == "added" else "Program removed: ") + name, ch["new"] or ch["old"] or ""
    if k == "etc":
        verb = {"changed": "edited", "added": "created", "removed": "deleted"}[op]
        return "Settings file %s" % verb, key
    if k == "kernel":
        return "Linux kernel changed", "%s → %s" % (ch["old"], ch["new"])
    if k == "module":
        return ("Driver loaded: " if op == "added" else "Driver unloaded: ") + key, ""
    if k == "unit":
        if op == "changed":
            return "Service setting changed: " + key, "%s → %s" % (ch["old"], ch["new"])
        return ("Service added: " if op == "added" else "Service removed: ") + key, ch["new"] or ch["old"] or ""
    if k == "failed":
        return ("Service failed: " if op == "added" else "Service recovered: ") + key, ""
    return key, op


def timeline_json(con, since, kinds, errors):
    out = []
    for ts, kind, text, ch in timeline.events(con, since, show_errors=errors, kinds=kinds):
        if ch is None:
            unit, _, msg = text.partition(": ")
            count = 1
            if msg.endswith(")") and "(x" in msg:
                msg, _, c = msg.rpartition("  (x")
                count = int(c.rstrip(")"))
            out.append({"id": None, "ts": ts, "kind": "err", "title": "Error from " + unit,
                        "detail": msg, "count": count})
            continue
        title, detail = humanize(ch)
        diff = timeline.etc_diff(con, ch) if kind == "etc" and ch["op"] == "changed" else None
        out.append({"id": ch["id"], "ts": ts, "kind": kind, "title": title, "detail": detail,
                    "diff": "\n".join(diff.splitlines()[:80]) if diff else None})
    return out[-1500:]


def suspect_json(con, symptom, since):
    scored, onset, errs = suspect.rank(con, symptom, since)
    res = []
    for score, c, why in scored[:10]:
        title, detail = humanize(c)
        res.append({"id": c["id"], "ts": c["ts"], "kind": c["kind"], "title": title, "detail": detail,
                    "score": round(score, 1), "why": why})
    first = errs[0] if errs else None
    return {"results": res, "onset": onset,
            "first_error": {"unit": first["unit"], "msg": first["msg"][:140]} if first else None}


def status_json(con, path):
    s = con.execute("SELECT COUNT(*) n, MIN(ts) a, MAX(ts) b FROM snapshots").fetchone()
    return {"snapshots": s["n"], "first": s["a"], "last": s["b"], "now": time.time(),
            "changes": con.execute("SELECT COUNT(*) FROM changes").fetchone()[0],
            "db": path, "root": os.geteuid() == 0}


def rollback_json(con, path, cid):
    try:
        ch, cmd, desc = rollback.plan(con, cid)
    except SystemExit as e:
        return {"ok": False, "reason": str(e.code)}
    return {"ok": True, "description": desc, "plan": " ".join(cmd) if cmd else None,
            "command": rollback.apply_command(path, cid)}


def make_handler(path, token, port, read_only_demo=False):
    allowed_hosts = {"127.0.0.1:%d" % port, "localhost:%d" % port}

    class H(BaseHTTPRequestHandler):
        server_version = "why-broke"

        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else body.encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)

        def _json(self, obj, code=200):
            self._send(code, json.dumps(obj))

        def _host_ok(self):
            return self.headers.get("Host", "") in allowed_hosts  # blocks DNS-rebinding

        def do_GET(self):
            if not self._host_ok():
                return self._json({"error": "bad host"}, 403)
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            try:
                if u.path == "/":
                    with open(os.path.join(HERE, "ui", "index.html"), encoding="utf-8") as f:
                        page = f.read()
                    return self._send(200, page.replace("__TOKEN__", token).replace(
                        "__DEMO__", "true" if read_only_demo else "false"), "text/html")
                con = db.connect(path)
                try:
                    if u.path == "/api/status":
                        return self._json(status_json(con, path))
                    if u.path == "/api/timeline":
                        since = timeline.parse_since(q.get("since", "1d"))
                        kinds = [k for k in q.get("kinds", "").split(",") if k] or None
                        return self._json({"events": timeline_json(con, since, kinds, q.get("errors", "1") == "1")})
                    if u.path == "/api/suspect":
                        since = timeline.parse_since(q.get("since", "3d"))
                        return self._json(suspect_json(con, q.get("symptom", ""), since))
                    if u.path.startswith("/api/rollback/"):
                        return self._json(rollback_json(con, path, int(u.path.rsplit("/", 1)[1])))
                finally:
                    con.close()
            except ValueError as e:
                return self._json({"error": str(e)}, 400)
            self._json({"error": "not found"}, 404)

        def do_POST(self):
            if not self._host_ok() or self.headers.get("X-WB-Token") != token:
                return self._json({"error": "forbidden"}, 403)
            origin = self.headers.get("Origin")
            if origin and origin.split("//", 1)[-1] not in allowed_hosts:
                return self._json({"error": "forbidden"}, 403)
            if self.path == "/api/snapshot":
                if read_only_demo:
                    return self._json({"error": "Demo mode: snapshots are disabled."}, 400)
                con = db.connect(path)
                try:
                    sid, n, first = snapshot.take(con)
                finally:
                    con.close()
                return self._json({"id": sid, "changes": n, "first": first})
            self._json({"error": "not found"}, 404)

    return H


def serve(path=None, port=8765, open_browser=True, demo=False):
    path = path or db.default_path()
    db.connect(path).close()
    srv = None
    for p in range(port, port + 20):
        token = secrets.token_urlsafe(24)
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", p), make_handler(path, token, p, demo))
            break
        except OSError:
            continue
    if srv is None:
        sys.exit("couldn't find a free port near %d" % port)
    url = "http://localhost:%d/" % srv.server_address[1]
    print("why-broke is running at %s\nPress Ctrl+C to stop." % url)
    if open_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        srv.server_close()

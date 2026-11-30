#!/usr/bin/env python3
"""Regenerate the example screenshots in docs/images.

Runs the real why-broke commands against a *made-up* laptop (nothing from your
own system is read) and renders the output as PNGs using headless Firefox.

    python3 contrib/make_screenshots.py
"""
import contextlib
import html
import io
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from why_broke import cli, db, demo, web  # noqa: E402

OUT = os.path.join(ROOT, "docs", "images")


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
        cli.main(argv)
    return buf.getvalue().rstrip("\n")


def render_png(title, command, output, path):
    esc = {1: "font-weight:700", 31: "color:#ff6b6b", 32: "color:#7bd88f", 33: "color:#e5c07b",
           34: "color:#6cb6ff", 35: "color:#d2a8ff", 36: "color:#56d4dd", 91: "color:#ff8080"}
    body, open_span = [], False
    for part in re.split(r"(\x1b\[[0-9;]*m)", output):
        m = re.fullmatch(r"\x1b\[([0-9;]*)m", part)
        if m:
            if open_span:
                body.append("</span>")
                open_span = False
            style = ";".join(esc[int(c)] for c in m.group(1).split(";") if c and int(c) in esc)
            if style:
                body.append('<span style="%s">' % style)
                open_span = True
        else:
            body.append(html.escape(part))
    if open_span:
        body.append("</span>")
    text = "".join(body)
    plain = re.sub(r"\x1b\[[0-9;]*m", "", output)
    lines = ["$ " + command] + plain.split("\n")
    cols = max(len(l) for l in lines)
    fs, cw, lh, pad, bar = 15, 9.03, 23, 26, 44
    width = int(cols * cw + pad * 2 + 4)
    height = int(len(lines) * lh + pad * 2 + bar)
    page = """<!doctype html><meta charset=utf-8><style>
html,body{margin:0;background:#fff}
.win{width:%dpx;height:%dpx;background:#1e2127;overflow:hidden;font-family:'DejaVu Sans Mono',monospace;font-size:%dpx;line-height:%dpx}
.bar{height:%dpx;background:#2c313a;position:relative;color:#9aa5b1;text-align:center;line-height:%dpx;font-size:13px;font-family:sans-serif}
.dot{position:absolute;top:15px;width:13px;height:13px;border-radius:50%%}
pre{margin:0;padding:%dpx;color:#d7dae0;font:inherit;white-space:pre}
.p{color:#7bd88f}.c{color:#fff;font-weight:700}
</style><div class=win><div class=bar>
<i class=dot style="left:18px;background:#ff5f56"></i><i class=dot style="left:40px;background:#ffbd2e"></i><i class=dot style="left:62px;background:#27c93f"></i>%s</div>
<pre><span class=p>$</span> <span class=c>%s</span>
%s</pre></div>""" % (width, height, fs, lh, bar, bar, pad, html.escape(title), html.escape(command), text)
    with tempfile.TemporaryDirectory(dir=os.path.expanduser("~")) as d:
        src = os.path.join(d, "s.html")
        open(src, "w").write(page)
        subprocess.run(["firefox", "--headless", "--screenshot", path,
                        "--window-size=%d,%d" % (width, height), "file://" + src],
                       check=True, capture_output=True, timeout=120)


def ui_shots(dbpath):
    """Screenshots of the web UI. The page's data requests are answered from
    JSON fetched up front, so the page is fully drawn when Firefox captures it."""
    import json
    import threading
    import urllib.request
    from http.server import ThreadingHTTPServer
    srv = ThreadingHTTPServer(("127.0.0.1", 0), web.make_handler(dbpath, "t", 0, True))
    port = srv.server_address[1]
    srv.RequestHandlerClass = web.make_handler(dbpath, "t", port, True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    get = lambda path: json.load(urllib.request.urlopen("http://127.0.0.1:%d%s" % (port, path)))
    try:
        tl = get("/api/timeline?since=3d&kinds=pkg,etc,kernel,module,unit,failed&errors=1")
        pipewire = next(e["id"] for e in tl["events"] if e["title"] == "Program updated: pipewire")
        data = {"/api/status": get("/api/status"), "/api/timeline": tl,
                "/api/suspect": get("/api/suspect?symptom=audio&since=3d"),
                "/api/rollback/%d" % pipewire: get("/api/rollback/%d" % pipewire)}
        page = urllib.request.urlopen("http://127.0.0.1:%d/" % port).read().decode()
    finally:
        srv.shutdown()
    # show what a real user would see, not this machine's paths
    data = json.loads(json.dumps(data).replace(ROOT, "~/why-broke").replace(dbpath, "~/.local/share/why-broke/db.sqlite"))
    page = page.replace('<html lang="en">', '<html lang="en" data-theme="light">')
    page = page.replace("async function api(path,opt){", "const DATA=%s;\nasync function api(path,opt){return DATA[path.split('?')[0]]}\nasync function _api(path,opt){" % json.dumps(data))
    page = page.replace('<option value="1d" selected>', '<option value="1d">').replace('<option value="3d">the last 3 days', '<option value="3d" selected>the last 3 days')

    def shot(name, w, h, extra_js=""):
        html_ = page.replace("</body>", "<script>%s</script></body>" % extra_js)
        with tempfile.TemporaryDirectory(dir=os.path.expanduser("~")) as d:
            src = os.path.join(d, "u.html")
            open(src, "w").write(html_)
            out = os.path.join(OUT, name)
            subprocess.run(["firefox", "--headless", "--screenshot", out, "--window-size=%d,%d" % (w, h),
                            "file://" + src], check=True, capture_output=True, timeout=120)
        print("wrote", os.path.relpath(out, ROOT))
    shot("06-ui-timeline.png", 980, 1020,
         "document.querySelector('[data-diff]').click();")
    shot("07-ui-culprit.png", 980, 1180, "tab('sus');findCulprit('audio');")
    shot("08-ui-undo.png", 980, 640, "undo(%d);" % pipewire)


def main():
    os.makedirs(OUT, exist_ok=True)
    work = tempfile.mkdtemp()
    dbpath = os.path.join(work, "demo.sqlite")
    shown = "~/.local/share/why-broke/db.sqlite"   # what a real user would see
    shots = {}
    demo.reset()
    patches = demo.patches()
    for p in patches:
        p.start()
    try:
        # first-run screenshot: real output from a brand-new database
        shots["snapshot-first"] = ("why-broke snapshot", run(["--db", os.path.join(work, "new.sqlite"), "snapshot"]))
        demo.reset()
        con = demo.build(dbpath)
        shots["status"] = ("why-broke status", run(["--db", dbpath, "status"]))
        shots["timeline"] = ("why-broke timeline --since 2d",
                             run(["--db", dbpath, "timeline", "--since", "2d", "--color"]))
        shots["suspect"] = ("why-broke suspect audio", run(["--db", dbpath, "suspect", "audio"]))
        rid = con.execute("SELECT id FROM changes WHERE kind='pkg' AND key='pipewire'").fetchone()[0]
        shots["rollback"] = ("why-broke rollback %d" % rid,
                             run(["--db", dbpath, "rollback", str(rid)]).replace(dbpath, shown).replace(ROOT, "~/why-broke"))
        ui_shots(dbpath)
    finally:
        for p in patches:
            p.stop()
    for i, (name, (cmd, out)) in enumerate(shots.items(), 1):
        path = os.path.join(OUT, "%02d-%s.png" % (i, name))
        render_png("Terminal – example laptop", cmd, out, path)
        print("wrote", os.path.relpath(path, ROOT))


if __name__ == "__main__":
    main()

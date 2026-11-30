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
import time
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from why_broke import cli, collectors, db  # noqa: E402

OUT = os.path.join(ROOT, "docs", "images")
H = 3600

ALSA_BEFORE = """monitor.alsa.rules = [
  {
    matches = [ { node.name = "~alsa_output.*" } ]
    actions = { update-props = { session.suspend-timeout-seconds = 5 } }
  }
]
"""
ALSA_AFTER = """monitor.alsa.rules = [
  {
    matches = [ { node.name = "~alsa_output.*" } ]
    actions = { update-props = { api.alsa.use-acp = false } }
  }
]
"""
FILES = {"/etc/hosts": "127.0.0.1 localhost\n",
         "/etc/wireplumber/wireplumber.conf.d/50-alsa.conf": ALSA_BEFORE}
PKGS = {"pipewire": "1.0.5-1", "wireplumber": "0.4.17-1", "firefox": "130.0", "vim": "9.1.0016",
        "bluez": "5.72-0ubuntu3", "linux-image-6.8.0-45-generic": "6.8.0-45.45"}
MODS = {"snd_hda_intel": "loaded", "snd_hda_codec_realtek": "loaded", "btusb": "loaded"}
KERNEL = {"release": "6.8.0-45-generic"}
FAILED = {}
ERRORS = []


def fake_etc(*_a, **_k):
    import hashlib
    hashes, contents = {}, {}
    for p, t in FILES.items():
        b = t.encode()
        h = hashlib.sha256(b).hexdigest()
        hashes[p], contents[h] = h, b
    return hashes, contents


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
        cli.main(argv)
    return buf.getvalue().rstrip("\n")


def build_scenario(dbpath, shots):
    from why_broke import snapshot
    now = time.time()
    con = db.connect(dbpath)
    snap = lambda ago: snapshot.take(con, "/etc", now=now - ago)

    shots["snapshot-first"] = ("why-broke snapshot", run(["--db", dbpath, "snapshot"]))
    # the CLI call above stamped "now"; rewind it so history looks 3 days old
    con.execute("UPDATE snapshots SET ts=?", (now - 72 * H,))
    con.commit()

    PKGS["firefox"] = "131.0"
    snap(30 * H)                                    # a harmless update

    PKGS.update({"pipewire": "1.2.0-1", "wireplumber": "0.5.2-1", "vim": "9.1.0100",
                 "linux-image-6.8.0-48-generic": "6.8.0-48.48"})
    FILES["/etc/wireplumber/wireplumber.conf.d/50-alsa.conf"] = ALSA_AFTER
    snap(20 * H)                                    # the big evening update

    KERNEL["release"] = "6.8.0-48-generic"          # reboot into new kernel
    del MODS["snd_hda_codec_realtek"]
    MODS["snd_sof_pci_intel_tgl"] = "loaded"
    FAILED["wireplumber.service"] = "failed"
    snap(19 * H)

    t = now - 19 * H + 90
    ERRORS.extend([
        {"ts": t, "unit": "wireplumber", "msg": "Failed to open ALSA device 'hw:0,0'"},
        {"ts": t + 2, "unit": "wireplumber", "msg": "Failed to open ALSA device 'hw:0,0'"},
        {"ts": t + 9, "unit": "pipewire", "msg": "alsa_output: node entered error state"},
        {"ts": t + 60, "unit": "wireplumber", "msg": "Failed to open ALSA device 'hw:0,0'"},
    ])
    return con, now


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


def main():
    os.makedirs(OUT, exist_ok=True)
    work = tempfile.mkdtemp()
    dbpath = os.path.join(work, "demo.sqlite")
    shots = {}
    patches = [
        mock.patch.object(collectors, "packages", lambda: dict(PKGS)),
        mock.patch.object(collectors, "modules", lambda: dict(MODS)),
        mock.patch.object(collectors, "kernel", lambda: dict(KERNEL)),
        mock.patch.object(collectors, "units", lambda: {"wireplumber.service": "enabled"}),
        mock.patch.object(collectors, "failed", lambda: dict(FAILED)),
        mock.patch.object(collectors, "etc", fake_etc),
        mock.patch("why_broke.journal.errors", lambda since, *a, **k: [e for e in ERRORS if e["ts"] >= since]),
    ]
    for p in patches:
        p.start()
    try:
        con, now = build_scenario(dbpath, shots)
        shots["status"] = ("why-broke status", run(["--db", dbpath, "status"]))
        shots["timeline"] = ("why-broke timeline --since 2d",
                             run(["--db", dbpath, "timeline", "--since", "2d", "--color"]))
        shots["suspect"] = ("why-broke suspect audio", run(["--db", dbpath, "suspect", "audio"]))
        rid = con.execute("SELECT id FROM changes WHERE kind='pkg' AND key='pipewire'").fetchone()[0]
        shots["rollback"] = ("why-broke rollback %d" % rid, run(["--db", dbpath, "rollback", str(rid)]))
    finally:
        for p in patches:
            p.stop()
    for i, (name, (cmd, out)) in enumerate(shots.items(), 1):
        path = os.path.join(OUT, "%02d-%s.png" % (i, name))
        render_png("Terminal – example laptop", cmd, out, path)
        print("wrote", os.path.relpath(path, ROOT))


if __name__ == "__main__":
    main()

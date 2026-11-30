import argparse
import os
import sys
import time

from . import __version__, db, rollback, snapshot, suspect, timeline


def _since(a):
    return timeline.parse_since(a.since)


def cmd_snapshot(a, con):
    sid, n, first = snapshot.take(con, a.etc)
    if first:
        print("Baseline snapshot #%d saved. Run again later (or install the timer) to record changes." % sid)
    else:
        print("Snapshot #%d: %d change(s) recorded." % (sid, n))
    if os.geteuid() != 0:
        print("note: not root, so unreadable /etc files were skipped (run with sudo for full coverage).",
              file=sys.stderr)


def cmd_timeline(a, con):
    kinds = a.kind.split(",") if a.kind else None
    print(timeline.render(con, _since(a), show_errors=not a.no_errors, diffs=not a.no_diff,
                          color=(sys.stdout.isatty() or a.color) and not a.no_color, kinds=kinds))


def cmd_suspect(a, con):
    scored, onset, errs = suspect.rank(con, a.symptom, _since(a))
    if errs:
        print("First related error: %s  %s: %s" % (
            time.strftime("%m-%d %H:%M", time.localtime(onset)), errs[0]["unit"], errs[0]["msg"][:100]))
    else:
        print("No related journal errors found; ranking by name match and recency only.")
    if not scored:
        print("No suspicious changes in that window.")
        return
    print("\nLikely culprits:")
    for i, (score, c, why) in enumerate(scored[:a.top], 1):
        print("%2d. [%5.1f] #%-5s %-6s %s" % (i, score, c["id"], c["kind"], timeline.describe(c)))
        print("             " + "; ".join(why))
    print("\nTry: why-broke rollback <#id>")


def cmd_rollback(a, con):
    ch, cmd, desc = rollback.plan(con, a.id)
    print(desc)
    if cmd:
        print("  $ " + " ".join(cmd))
    if not a.apply:
        print("(dry run – nothing was changed.) To apply it, run:")
        print("  " + rollback.apply_command(a.db or db.default_path(), a.id))
        return
    if os.geteuid() != 0:
        sys.exit("needs root. Run: " + rollback.apply_command(a.db or db.default_path(), a.id))
    sys.exit(rollback.apply(con, ch, cmd))


def cmd_status(a, con):
    snaps = con.execute("SELECT COUNT(*), MIN(ts), MAX(ts) FROM snapshots").fetchone()
    changes = con.execute("SELECT COUNT(*) FROM changes").fetchone()[0]
    if not snaps[0]:
        print("No snapshots yet. Run: why-broke snapshot")
        return
    f = lambda t: time.strftime("%Y-%m-%d %H:%M", time.localtime(t))
    print("%d snapshots (%s → %s), %d changes recorded" % (snaps[0], f(snaps[1]), f(snaps[2]), changes))


def cmd_ui(a, con):
    from . import web
    path = a.db or db.default_path()
    if a.demo:
        import tempfile
        from . import demo
        path = os.path.join(tempfile.mkdtemp(), "demo.sqlite")
        demo.start(path)
        print("Demo mode: showing a made-up laptop. Nothing from your system is read.")
    web.serve(path, a.port, not a.no_browser, a.demo)


def main(argv=None):
    p = argparse.ArgumentParser(prog="why-broke", description="What changed on my system?")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--db", help="database path")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("snapshot", help="record current state and diff against the last one")
    s.add_argument("--etc", default="/etc", help=argparse.SUPPRESS)
    s.set_defaults(fn=cmd_snapshot)

    t = sub.add_parser("timeline", aliases=["log"], help="unified timeline of changes and journal errors")
    t.add_argument("--since", default="1d")
    t.add_argument("--kind", help="comma list: pkg,etc,kernel,module,unit,failed")
    t.add_argument("--no-errors", action="store_true")
    t.add_argument("--no-diff", action="store_true")
    t.add_argument("--no-color", action="store_true")
    t.add_argument("--color", action="store_true", help="force colour even when piped")
    t.set_defaults(fn=cmd_timeline)

    u = sub.add_parser("suspect", help="rank likely culprits for a symptom (audio, wifi, display, … or keywords)")
    u.add_argument("symptom")
    u.add_argument("--since", default="3d")
    u.add_argument("--top", type=int, default=8)
    u.set_defaults(fn=cmd_suspect)

    r = sub.add_parser("rollback", help="revert a change by id (dry run unless --apply)")
    r.add_argument("id", type=lambda x: int(x.lstrip("#")))
    r.add_argument("--apply", action="store_true")
    r.set_defaults(fn=cmd_rollback)

    st = sub.add_parser("status", help="show database stats")
    st.set_defaults(fn=cmd_status)

    w = sub.add_parser("ui", help="open the graphical interface in your web browser")
    w.add_argument("--port", type=int, default=8765)
    w.add_argument("--no-browser", action="store_true", help="don't open a browser window")
    w.add_argument("--demo", action="store_true", help="show a made-up example laptop")
    w.set_defaults(fn=cmd_ui)

    a = p.parse_args(argv)
    a.fn(a, None if a.cmd == "ui" else db.connect(a.db))


if __name__ == "__main__":
    main()

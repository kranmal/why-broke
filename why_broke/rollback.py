import os
import shlex
import shutil
import subprocess
import time

from . import db


def plan(con, change_id):
    ch = con.execute("SELECT * FROM changes WHERE id=?", (change_id,)).fetchone()
    if not ch:
        raise SystemExit("no such change #%s" % change_id)
    ch = dict(ch)
    if ch["kind"] == "pkg" and ch["op"] == "changed":
        name = ch["key"].split(":")[0]
        return ch, ["apt-get", "install", "--allow-downgrades", "%s=%s" % (name, ch["old"])], \
            "Downgrade %s to %s (the version must still be in apt's cache or a repo)." % (name, ch["old"])
    if ch["kind"] == "pkg" and ch["op"] == "added":
        return ch, ["apt-get", "remove", ch["key"].split(":")[0]], "Remove newly installed package."
    if ch["kind"] == "etc" and ch["op"] == "changed":
        if db.get_blob(con, ch["old"]) is None:
            raise SystemExit("old content of %s wasn't stored (secret/large/binary file)." % ch["key"])
        return ch, None, "Restore previous contents of %s (current file is backed up)." % ch["key"]
    if ch["kind"] == "unit" and ch["op"] == "changed":
        verb = "enable" if ch["old"] == "enabled" else "disable" if ch["old"] == "disabled" else None
        if verb:
            return ch, ["systemctl", verb, ch["key"]], "Set %s back to %s." % (ch["key"], ch["old"])
    raise SystemExit("don't know how to roll back %s %s automatically." % (ch["kind"], ch["op"]))


def apply(con, ch, cmd):
    if cmd:
        return subprocess.call(cmd)
    path = ch["key"]
    backup = "%s.why-broke-%d" % (path, int(time.time()))
    shutil.copy2(path, backup)
    with open(path, "wb") as f:
        f.write(db.get_blob(con, ch["old"]))
    print("backup saved to", backup)
    return 0


def apply_command(db_path, change_id):
    """Exact shell command that applies a rollback. It always names the database
    explicitly: under sudo the default database is root's, whose change numbers
    differ from the user's, so omitting --db could undo the wrong change."""
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if shutil.which("why-broke"):
        prefix = "sudo why-broke"
    else:
        prefix = "cd %s && sudo python3 -m why_broke" % shlex.quote(repo)
    return "%s --db %s rollback %d --apply" % (prefix, shlex.quote(db_path), change_id)

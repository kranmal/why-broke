import os, tempfile, unittest, time
from unittest import mock
from why_broke import db, snapshot, timeline, suspect, rollback


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.etc = os.path.join(self.d, "etc")
        os.makedirs(self.etc)
        self.con = db.connect(os.path.join(self.d, "db.sqlite"))
        self.pk = {"pipewire": "1.0", "vim": "9.0"}
        self.patch = [
            mock.patch("why_broke.collectors.packages", lambda: dict(self.pk)),
            mock.patch("why_broke.collectors.modules", lambda: {}),
            mock.patch("why_broke.collectors.units", lambda: {}),
            mock.patch("why_broke.collectors.failed", lambda: {}),
            mock.patch("why_broke.journal.errors", lambda *a, **k: []),
        ]
        for p in self.patch: p.start()
        self.addCleanup(lambda: [p.stop() for p in self.patch])

    def w(self, name, text):
        with open(os.path.join(self.etc, name), "w") as f: f.write(text)

    def test_flow(self):
        self.w("pipewire.conf", "rate=48000\n")
        t0 = time.time()
        snapshot.take(self.con, self.etc, now=t0 - 100)
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM changes").fetchone()[0], 0)  # baseline
        self.pk["pipewire"] = "1.2"; self.pk["new"] = "1"
        self.w("pipewire.conf", "rate=44100\n")
        sid, n, _ = snapshot.take(self.con, self.etc, now=t0 - 50)
        self.assertEqual(n, 3)
        out = timeline.render(self.con, t0 - 200, color=False)
        self.assertIn("pipewire  1.0 → 1.2", out)
        self.assertIn("-rate=48000", out)
        scored, _, _ = suspect.rank(self.con, "audio", t0 - 200)
        self.assertTrue(scored and "pipewire" in scored[0][1]["key"])
        cid = [c for c in scored if c[1]["kind"] == "etc"][0][1]["id"]
        ch, cmd, _ = rollback.plan(self.con, cid)
        rollback.apply(self.con, ch, cmd)
        self.assertEqual(open(os.path.join(self.etc, "pipewire.conf")).read(), "rate=48000\n")
        # rollback restores a file at ch["key"], which is the real path under tmp etc


if __name__ == "__main__":
    unittest.main()

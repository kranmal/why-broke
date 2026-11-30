import json, os, tempfile, threading, unittest, urllib.request, urllib.error
from http.server import ThreadingHTTPServer
from why_broke import db, demo, web


class WebTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        demo.reset()
        cls.ps = demo.patches()
        for p in cls.ps: p.start()
        cls.path = os.path.join(tempfile.mkdtemp(), "d.sqlite")
        demo.build(cls.path)
        cls.token = "tok"
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), web.make_handler(cls.path, cls.token, 0, False))
        cls.port = cls.srv.server_address[1]
        cls.srv.RequestHandlerClass = web.make_handler(cls.path, cls.token, cls.port, False)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close()
        for p in cls.ps: p.stop()
        demo.reset()

    def get(self, path, host=None, method="GET", headers=None):
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path), method=method,
                                     headers=dict(headers or {}), data=b"" if method == "POST" else None)
        if host: req.add_header("Host", host)
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    def test_page_and_token(self):
        code, body = self.get("/")
        self.assertEqual(code, 200)
        self.assertIn('TOKEN="tok"', body)

    def test_timeline_and_suspect(self):
        code, body = self.get("/api/timeline?since=3d")
        ev = json.loads(body)["events"]
        self.assertTrue(any(e["kind"] == "err" for e in ev))
        self.assertTrue(any(e.get("diff") for e in ev))
        r = json.loads(self.get("/api/suspect?symptom=audio&since=3d")[1])
        self.assertTrue(r["results"] and r["first_error"])

    def test_rollback_only_plans(self):
        cid = next(e["id"] for e in json.loads(self.get("/api/timeline?since=3d")[1])["events"] if e["title"].startswith("Program updated: pipewire"))
        r = json.loads(self.get("/api/rollback/%d" % cid)[1])
        self.assertTrue(r["ok"]); self.assertIn("--db", r["command"]); self.assertIn("--apply", r["command"])

    def test_bad_host_and_token_rejected(self):
        self.assertEqual(self.get("/api/status", host="evil.example")[0], 403)
        self.assertEqual(self.get("/api/snapshot", method="POST")[0], 403)
        self.assertEqual(self.get("/api/snapshot", method="POST", headers={"X-WB-Token": "wrong"})[0], 403)

    def test_bad_since(self):
        self.assertEqual(self.get("/api/timeline?since=banana")[0], 400)


if __name__ == "__main__":
    unittest.main()

import unittest, tempfile, re
from pathlib import Path
from app import app, init, one


class Flow(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        app.config.update(TESTING=True, DATABASE=Path(self.temp.name) / "test.db")
        init()
        self.a = app.test_client()
        self.b = app.test_client()
        for client, name in [(self.a, "host"), (self.b, "guest")]:
            client.get("/login")
            self.post(
                client, "/login", mode="register", name=name, password="sample-only"
            )

    def post(self, c, path, **data):
        with c.session_transaction() as s:
            data["csrf"] = s["csrf"]
        return c.post(path, data=data, follow_redirects=True)

    def test_csrf(self):
        self.assertEqual(self.a.post("/logout").status_code, 403)

    def test_flow(self):
        a, b = self.a, self.b
        self.assertEqual(self.post(b, "/show").status_code, 403)
        self.post(a, "/show", title="Drama", venue="Hall", starts="2099-03-01T12:00")
        self.assertIn(b"confirmed", self.post(b, "/book/1", seat=["A1", "A2"]).data)
        self.assertIn(b"just booked", self.post(a, "/book/1", seat=["A3", "A1"]).data)
        with app.app_context():
            self.assertEqual(one("SELECT count(*) FROM tickets")[0], 2)
            ref = one("SELECT receipt FROM tickets")[0]
        self.assertEqual(self.post(a, "/cancel/" + ref).status_code, 403)
        self.post(b, "/cancel/" + ref)
        self.assertIn(b"confirmed", self.post(a, "/book/1", seat="A1").data)

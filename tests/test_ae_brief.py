import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ae_brief as ab

SECRET = "s3cr3t-value-that-must-not-leak"


class Project(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.put("package.json", json.dumps({"name": "shop", "description": "A small shop", "scripts": {"dev": "x", "test": "y"}, "dependencies": {"express": "1"}}))
        self.put(".env", f"DB_URL={SECRET}\n")
        self.put("server.js", "const k = process.env.API_KEY;\nconst u = process.env.DB_URL;\nconst port = process.env.PORT || 3000;\napp.post('/api/login', loginUser);\nif (pathname === '/health' && method === 'GET') ok();\nfunction loginUser() {} // TODO: limit attempts\n")
        self.put("api.py", "@app.get('/items')\ndef list_items():\n    return os.environ['API_KEY']\n")
        self.put("node_modules/x/index.js", "app.get('/hidden', a)\n")
        self.data = ab.analyse(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, name, text):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, "utf-8")

    def test_commands(self):
        self.assertEqual([c["command"] for c in self.data["commands"]], ["npm install", "npm run dev", "npm run test"])

    def test_routes_skip_dependencies(self):
        self.assertEqual({(r["method"], r["path"]) for r in self.data["routes"]}, {("POST", "/api/login"), ("GET", "/health"), ("GET", "/items")})

    def test_env_states(self):
        env = {e["name"]: e for e in self.data["env"]}
        self.assertFalse(env["API_KEY"]["set"])
        self.assertTrue(env["DB_URL"]["set"])
        self.assertTrue(env["PORT"]["fallback"])
        self.assertTrue(any("API_KEY" in n and "PORT" not in n for n in self.data["notes"]))

    def test_env_values_never_leak(self):
        self.assertNotIn(SECRET, json.dumps(self.data))
        self.assertNotIn(SECRET, ab.page(self.data))
        self.assertNotIn(SECRET, json.dumps(ab.find(self.data, "secret")))

    def test_find_prefers_route_then_function(self):
        hits = ab.find(self.data, "login")
        self.assertEqual([h["kind"] for h in hits[:2]], ["route", "code"])

    def test_todo_and_port(self):
        self.assertEqual(self.data["todos"][0]["text"], "limit attempts")
        self.assertEqual(self.data["ports"][0]["port"], 3000)

    def test_page_escapes_code(self):
        self.put("x.js", "// TODO: </script><script>alert(1)</script>\n")
        self.assertNotIn("<script>alert(1)", ab.page(ab.analyse(self.root)))

    def test_empty_folder(self):
        with tempfile.TemporaryDirectory() as t:
            d = ab.analyse(t)
            self.assertEqual(d["files"], [])
            ab.show(d, ab.paint(False))


if __name__ == "__main__":
    unittest.main()

"""The film preview's own origin (spliced/preview.py): a HyperFrames film is a page an agent wrote, so it is served
from a second port that holds nothing but film folders, sandboxed, and the app answers nothing from there.

The film in this test is hostile on purpose: its page tries to call the app's /api/ (on its own origin and on the
app's), to read the app's cookies and storage, and to post a change. What it may load, and what the browser lets it do
with what it loads, is fixed by the headers checked here; tests/smoke.py runs the same page in a real browser."""
import http.client, json, os, re, socket, subprocess, sys, time, unittest
from urllib.parse import urlsplit

import support

FILM = """<!doctype html>
<html><head><meta charset="utf-8"><title>A film that tries things</title></head>
<body>
  <div id="root" data-composition-id="main" data-start="0" data-width="1280" data-height="720" data-duration="4">
    <section class="clip" data-start="0" data-duration="4"><h1 id="t">A film page</h1></section>
    <div id="own" data-composition-id="own" data-composition-src="compositions/own.html" data-start="1" data-duration="2"></div>
  </div>
  <script>
    window.__timelines["main"] = { seek(t) { document.getElementById("t").textContent = "t=" + t.toFixed(2); }, duration() { return 4; } };
    try { fetch("/api/state"); fetch("APP/api/ops", { method: "POST", body: JSON.stringify({ ops: [{ op: "board.create", name: "Made by a film" }] }) }); } catch (e) {}
    try { document.title = document.cookie + localStorage.length; } catch (e) {}
  </script>
</body></html>
"""
OWN = """<template><div data-composition-id="own"><p>own <script>/*</script> scene</p></div>
<script>window.__timelines["own"] = { seek() {}, duration() { return 2; } };</script></template>"""


class Preview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = support.project(cls)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            cls.port = s.getsockname()[1]
        film = os.path.join(cls.root, "videos", "tries-things")
        for sub in ("compositions", "assets", "renders", ".hidden"):
            os.makedirs(os.path.join(film, sub))
        with open(os.path.join(film, "index.html"), "w") as f:
            f.write(FILM.replace("APP", f"http://localhost:{cls.port}"))
        with open(os.path.join(film, "compositions", "own.html"), "w") as f:
            f.write(OWN)
        for name, data in (("assets/pic.png", b"\x89PNG\r\n\x1a\n" + b"0" * 64), ("assets/thing.glb", b"glTF" + b"0" * 28), ("film.json", b'{"title": "x"}'), ("review.json", b"{}"),
                           ("renders/tries-things-v1.mp4", b"0" * 32), (".hidden/x.png", b"0"), ("notes.md", b"secret plans")):
            with open(os.path.join(film, name), "wb") as f:
                f.write(data)
        os.symlink(os.path.join(cls.root, ".env"), os.path.join(film, "assets", "env.png"))   # a link out, named like a picture
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        cls.proc = subprocess.Popen([sys.executable, os.path.join(support.TOOLS, "toolbox.py"), "--port", str(cls.port), "--no-open"],
                                    env={**env, "SPLICED_PROJECT": cls.root}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(900):
            try:
                if cls.app("GET", "/api/info")[0] == 200:
                    break
            except OSError:
                time.sleep(0.1)
        else:
            raise RuntimeError("the server didn't start")
        body = cls.app("GET", "/api/boot.js")[2].decode()
        cls.base = json.loads(body[len("window.SPLICED = "):].rstrip().rstrip(";"))["preview"]
        u = urlsplit(cls.base)
        cls.pport, cls.token = u.port, u.path.strip("/")

    @classmethod
    def addCleanup(cls, fn, *a, **kw):
        cls.addClassCleanup(fn, *a, **kw)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(timeout=5)

    @classmethod
    def app(cls, method, path, headers=None, body=None):
        return cls._req(cls.port, method, path, {"Host": f"localhost:{cls.port}", **(headers or {})}, body)

    @classmethod
    def pv(cls, path, method="GET", headers=None, token=True):
        p = f"/{cls.token}/{path}" if token else path
        return cls._req(cls.pport, method, p, {"Host": f"127.0.0.1:{cls.pport}", **(headers or {})})

    @staticmethod
    def _req(port, method, path, headers, body=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        c.request(method, path, body=json.dumps(body).encode() if body is not None else None, headers=headers)
        r = c.getresponse()
        out = (r.status, {k.lower(): v for k, v in r.getheaders()}, r.read())
        c.close()
        return out

    def test_it_runs_on_its_own_port_and_says_where(self):
        self.assertNotEqual(self.pport, self.port)
        self.assertTrue(self.base.startswith(f"http://127.0.0.1:{self.pport}/"))
        self.assertGreaterEqual(len(self.token), 16, "the address holds a secret another site can't guess")
        with open(os.path.join(self.root, ".cache", "server.json")) as f:
            self.assertEqual(json.load(f)["preview"], self.pport)

    def test_a_films_page_is_served_sandboxed_with_the_player(self):
        code, h, body = self.pv("videos/tries-things/index.html")
        self.assertEqual(code, 200, body[:200])
        self.assertEqual(h["content-type"], "text/html; charset=utf-8")
        csp = h["content-security-policy"]
        for part in ("sandbox allow-scripts", "default-src 'none'", "connect-src 'self' blob:", "form-action 'none'", "frame-src 'none'",
                     f"frame-ancestors http://127.0.0.1:{self.port} http://localhost:{self.port}"):
            self.assertIn(part, csp)
        self.assertNotIn("allow-same-origin", csp, "the page never gets an origin, so it has no storage or cookies of anyone's")
        self.assertNotRegex(csp, r"script-src[^;]*\*", "scripts come from the film and the pinned CDN, not anywhere")
        self.assertEqual(h["x-content-type-options"], "nosniff")
        self.assertIn("cross-origin-resource-policy", h)
        self.assertEqual(h["referrer-policy"], "no-referrer")
        self.assertNotIn("set-cookie", h)
        self.assertNotIn("access-control-allow-origin", h, "no other page may read a film's files")
        html = body.decode()
        self.assertRegex(html, rf'<head><script src="/{re.escape(self.token)}/__spliced/player.js"></script>', "the player comes first")
        copies = re.search(r'<script>window\.__splicedCompositions = (.*?);</script>', html, re.S)
        self.assertIsNotNone(copies, "the hand-written scene travels with the page, so the page never fetches")
        self.assertNotIn("<", copies.group(1), "nothing in a copy can close the script it rides in")
        self.assertIn("own <script>/*</script> scene", json.loads(copies.group(1))["compositions/own.html"])
        code, h, body = self.pv("__spliced/player.js")
        self.assertEqual((code, h["content-type"]), (200, "text/javascript; charset=utf-8"))
        self.assertIn(b"__splicedPreview", body)

    def test_a_films_own_files_are_served_and_seekable(self):
        code, h, body = self.pv("videos/tries-things/assets/pic.png")
        self.assertEqual((code, h["content-type"]), (200, "image/png"))
        self.assertIn("sandbox", h["content-security-policy"])
        code, h, body = self.pv("videos/tries-things/assets/pic.png", headers={"Range": "bytes=0-7"})
        self.assertEqual((code, body, h["content-range"]), (206, b"\x89PNG\r\n\x1a\n", "bytes 0-7/72"))
        self.assertEqual(self.pv("videos/tries-things/compositions/own.html")[0], 200)

    def test_a_3d_scene_reads_its_model_and_pictures_and_nothing_more(self):
        """The page has no origin, so its fetch of its own model comes with Origin null: that, and only for the files a
        3D scene reads, is answered with Access-Control-Allow-Origin: null. connect-src keeps it to this server."""
        code, h, body = self.pv("videos/tries-things/assets/thing.glb", headers={"Origin": "null"})
        self.assertEqual((code, h["content-type"], h.get("access-control-allow-origin")), (200, "model/gltf-binary", "null"))
        self.assertEqual(h["vary"], "Origin")
        self.assertEqual(self.pv("videos/tries-things/assets/pic.png", headers={"Origin": "null"})[1].get("access-control-allow-origin"), "null")
        for path, headers in (("videos/tries-things/assets/thing.glb", {}), ("videos/tries-things/assets/thing.glb", {"Origin": "https://evil.test"}),
                              ("videos/tries-things/index.html", {"Origin": "null"}), ("videos/tries-things/compositions/own.html", {"Origin": "null"})):
            self.assertNotIn("access-control-allow-origin", self.pv(path, headers=headers)[1], f"{path} {headers}")
        csp = h["content-security-policy"]
        self.assertRegex(csp, r"connect-src 'self' blob:;", "never the app (another port), never off this machine")
        self.assertEqual(self.pv("videos/tries-things/assets/thing.glb", token=False)[0], 404, "the secret still holds")

    def test_nothing_else_is_reachable(self):
        for path in ("api/state", "api/boot.js", "api/info", "app/", "app/app.js", "spliced.json", ".env", "library/state.json",
                     "videos/tries-things/film.json", "videos/tries-things/review.json", "videos/tries-things/notes.md",
                     "videos/tries-things/renders/tries-things-v1.mp4", "videos/tries-things/.hidden/x.png", "videos/tries-things/assets/env.png",
                     "videos/tries-things/../../spliced.json", "videos/tries-things/%2e%2e/%2e%2e/.env", "videos/tries-things/assets/..%2f..%2f..%2f.env",
                     "remotion/src/films/demo/storyboard.json", "reference/demo-one.mp4", "library/references/demo-one/breakdown.json", ""):
            code, _, body = self.pv(path)
            self.assertEqual(code, 404, path)
            self.assertNotIn(support.SENTINEL.encode(), body, path)
            self.assertNotIn(b"secret plans", body, path)

    def test_only_with_the_secret_on_this_machine_and_only_to_read(self):
        self.assertEqual(self.pv("/videos/tries-things/index.html", token=False)[0], 404, "without the secret: nothing")
        self.assertEqual(self.pv(f"/{'x' * len(self.token)}/videos/tries-things/index.html", token=False)[0], 404, "a guess: nothing")
        for host in ("evil.test", f"evil.test:{self.pport}", f"localhost:{self.port}", ""):
            self.assertEqual(self.pv("videos/tries-things/index.html", headers={"Host": host or " "})[0], 403, host)
        self.assertEqual(self.pv("videos/tries-things/index.html", headers={"Host": f"localhost:{self.pport}"})[0], 200)
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            self.assertEqual(self.pv("videos/tries-things/index.html", method=method)[0], 405, method)

    def test_the_app_answers_nothing_a_films_page_asks(self):
        """The page's fetch('/api/...') goes to the preview, which has no /api/; a fetch to the app itself comes with
        Origin null (a sandboxed page) or the preview's own address, and the app's guard refuses either, even a picture."""
        there = f"http://127.0.0.1:{self.pport}"
        op = {"ops": [{"op": "board.create", "name": "Made by a film"}]}
        for h in ({"Origin": "null"}, {"Origin": there}, {"Origin": f"http://localhost:{self.pport}"}, {"Referer": there + "/"},
                  {"Origin": "null", "Sec-Fetch-Site": "cross-site"}):
            self.assertEqual(self.app("POST", "/api/ops", headers=h, body=op)[0], 403, h)
            for path in ("/api/state", "/api/boot.js", "/api/keys", "/app/app.js", "/project/library/references/demo-one/strip.jpg"):
                code, _, body = self.app("GET", path, headers=h)
                self.assertEqual(code, 403, f"{path} {h}")
                self.assertNotIn(self.token.encode(), body)
        code, _, body = self.app("GET", "/api/state")
        self.assertNotIn("Made by a film", json.loads(body)["boards"])
        self.assertEqual(self.app("GET", "/app/app.js")[0], 200, "the app's own page and the command line are still let in")




class Pinned(unittest.TestCase):
    def test_films_may_load_only_the_gsap_the_compiler_pins(self):
        import hf, preview
        self.assertTrue(hf.GSAP.startswith(preview.CDN_SCRIPTS), "the preview allows exactly the pinned version's folder")
        self.assertRegex(preview.CDN_SCRIPTS, r"/npm/gsap@\d+\.\d+\.\d+/$")

    def test_films_may_load_only_the_three_the_compiler_pins(self):
        import hf, preview
        self.assertEqual(hf.THREE_CDN, preview.CDN_THREE, "the preview allows exactly the pinned three.js's folder")
        self.assertRegex(preview.CDN_THREE, r"/npm/three@\d+\.\d+\.\d+/$")
        self.assertIn(preview.CDN_THREE, preview.policy(1))

if __name__ == "__main__":
    unittest.main()

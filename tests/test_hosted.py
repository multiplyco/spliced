"""Hosted mode (spliced/hosted.py, SPLICED_HOSTED=1): the engine served to a team from elsewhere, behind a host that
signs every request. The localhost rules are replaced by a plug-in's verifier (plugins.verify), and with no verifier,
one that fails or one that says no, nothing is served. The stand-in verifier is tests/plugin_gate (an X-Gate header
stands for a signature); tests/plugin_gate2 is a second one, and two refuse everything.

Nothing here opens a browser, a dialog or Finder: the server runs with --no-open (and hosted mode never opens one),
SPLICED_PICKER is a stand-in, and the desktop endpoints are refused before they could run anything."""
import http.client, io, json, os, socket, stat, subprocess, sys, tempfile, time, unittest
from contextlib import redirect_stderr
from unittest import mock
from urllib.parse import quote

import support

GATE = os.path.join(support.HERE, "plugin_gate")
GATE2 = os.path.join(support.HERE, "plugin_gate2")
STANDIN = os.path.join(support.HERE, "plugin_standin")
APP_URL, PREVIEW_URL = "http://app.example.test/", "http://preview.example.test/"
DESKTOP = [("POST", "/api/pick-folder", {"for": "import"}), ("POST", "/api/folder/look", {"folder": support.FIXTURE}),
           ("POST", "/api/folder/import", {"folder": support.FIXTURE}), ("POST", "/api/reveal", {"path": "spliced.json"}),
           ("POST", "/api/projects/new", {"name": "Globex"}), ("POST", "/api/projects/open", {"root": "/"}),
           ("GET", "/api/connect", None), ("POST", "/api/connect", {"agents": True}), ("GET", "/api/fonts", None),
           ("GET", "/api/limits", None), ("POST", "/api/limits", {"switch": "fence", "lifted": True}),
           ("GET", "/api/connected-tools", None), ("POST", "/api/connected-tools", {"tool": "blender", "on": True}),
           ("GET", "/api/link-signin", None), ("POST", "/api/link-signin", {"browser": "chrome"})]


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Hosted(unittest.TestCase):
    """A hosted server on a throwaway copy of the fixture. Subclasses say which plug-ins are installed and how the
    stand-in verifier answers."""
    WHERE = (GATE, STANDIN)
    MODE = "header"
    DROP = ()   # settings left out

    @classmethod
    def setUpClass(cls):
        cls.root = support.project(cls)
        cls.port, cls.pport = free_port(), free_port()
        cls.log = os.path.join(os.path.dirname(cls.root), "gate.jsonl")
        cls.err = open(os.path.join(os.path.dirname(cls.root), "stderr.txt"), "w+")
        cls.addClassCleanup(cls.err.close)
        film = os.path.join(cls.root, "videos", "live-one")
        os.makedirs(film)
        with open(os.path.join(film, "index.html"), "w") as f:
            f.write('<!doctype html><html><head></head><body><div data-composition-id="main" data-duration="2"></div></body></html>')
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_", "GATE_", "STANDIN_"))}
        env.pop("PYTHONPATH", None)
        env.update({"SPLICED_PROJECT": cls.root, "PYTHONPATH": os.pathsep.join(cls.WHERE), "SPLICED_HOSTED": "1",
                    "SPLICED_HOST": "127.0.0.1", "SPLICED_PORT": str(cls.port), "SPLICED_PREVIEW_PORT": str(cls.pport),
                    "SPLICED_PUBLIC_URL": APP_URL, "SPLICED_PREVIEW_URL": PREVIEW_URL, "SPLICED_PICKER": "false",
                    "GATE_MODE": cls.MODE, "GATE_LOG": cls.log})
        for k in cls.DROP:
            env.pop(k, None)
        cls.before()
        # no --port: hosted, SPLICED_PORT names it
        cls.proc = subprocess.Popen([*support.as_person("toolbox.py"), "--no-open"], env=env,
                                    stdout=subprocess.DEVNULL, stderr=cls.err)
        for _ in range(900):
            if os.path.exists(os.path.join(cls.root, ".cache", "server.json")):
                break
            if cls.proc.poll() is not None:
                raise RuntimeError("the server stopped")
            time.sleep(0.1)
        else:
            raise RuntimeError("the server didn't start")
        with open(os.path.join(cls.root, ".cache", "server.json")) as f:
            cls.info = json.load(f)

    @classmethod
    def before(cls):
        """What a subclass leaves in the project before the server starts."""

    @classmethod
    def addCleanup(cls, fn, *a, **kw):
        cls.addClassCleanup(fn, *a, **kw)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(timeout=5)

    @classmethod
    def req(cls, method, path, body=None, headers=None, port=None, gate="good"):
        c = http.client.HTTPConnection("127.0.0.1", port or cls.port, timeout=10)
        h = {"Host": "app.example.test", **({"X-Gate": gate} if gate else {}), **(headers or {})}
        data = json.dumps(body).encode() if isinstance(body, (dict, list)) else body
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        out = (r.status, {k.lower(): v for k, v in r.getheaders()}, r.read() if not path.startswith("/api/events") else b"")
        c.close()
        return out


class Signed(Hosted):
    """The stand-in verifier answers by the X-Gate header: good (Ada Lovelace), grace (Grace Hopper), else no."""
    @classmethod
    def before(cls):
        # a leftover server.json.tmp that anyone can read: announce() must still leave the run key owner only
        os.makedirs(os.path.join(cls.root, ".cache"), exist_ok=True)
        tmp = os.path.join(cls.root, ".cache", "server.json.tmp")
        with open(tmp, "w") as f:
            f.write("{}")
        os.chmod(tmp, 0o644)

    def test_service_keys_are_the_hosts(self):
        env = os.path.join(self.root, ".env")
        with open(env, "rb") as f:
            was = f.read()
        for path, body in (("/api/keys", {"id": "pexels", "value": "abcdefghijklmnop1234"}), ("/api/keys", {"id": "pexels", "remove": True}),
                           ("/api/keys", {"id": "unsplash", "remove": True}), ("/api/stock/key", {"source": "pexels", "value": "abcdefghijklmnop1234"})):
            code, _, raw = self.req("POST", path, body)
            said = json.loads(raw)
            self.assertEqual((code, said.get("hosted")), (403, True), (path, body))
            self.assertIn("set by the host", said["error"])
        code, _, raw = self.req("GET", "/api/keys")
        self.assertEqual(code, 200, "which keys are set still answers")
        self.assertTrue(json.loads(raw)["keys"])
        self.assertNotIn(b"SENTINEL", raw, "and never a value")
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "keys", "remove", "unsplash"],
                           capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL,
                           env={**{k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}, "SPLICED_HOSTED": "1"})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("set by the host", r.stderr)
        with open(env, "rb") as f:
            self.assertEqual(f.read(), was, ".env is untouched")


    def test_a_signed_request_is_served_on_its_public_name(self):
        code, _, body = self.req("GET", "/app/")
        self.assertEqual(code, 200)
        self.assertIn(b"<title>Spliced</title>", body)
        info = json.loads(self.req("GET", "/api/info")[2])
        self.assertIs(info["hosted"], True)
        self.assertEqual((info["allows"]["finder"], info["allows"]["folder"]), (False, False), "no Finder and no folder on this computer")
        boot = json.loads(self.req("GET", "/api/boot.js")[2].decode()[len("window.SPLICED = "):].rstrip().rstrip(";"))
        self.assertIs(boot["hosted"], True)
        self.assertTrue(boot["preview"].startswith(PREVIEW_URL), "the page is given the preview's public address, never 127.0.0.1")
        self.assertEqual(self.info["url"], APP_URL + "app/", ".cache/server.json says where the app is served")
        self.assertEqual(self.info["port"], self.port, "bound on SPLICED_PORT")

    def test_an_unsigned_or_badly_signed_request_gets_nothing(self):
        for path in ("/app/", "/app/app.js", "/api/info", "/api/state", "/api/boot.js", "/api/standin/x", "/project/spliced.json", "/"):
            for gate in (None, "forged"):
                code, _, body = self.req("GET", path, gate=gate)
                self.assertEqual(code, 403, (path, gate))
                self.assertNotIn(b"Spliced</title>", body)
        self.assertEqual(self.req("POST", "/api/ops", {"ops": []}, gate=None)[0], 403)
        self.assertEqual(self.req("POST", "/api/standin", {"x": 1}, gate=None)[0], 403, "a plug-in's route too")
        self.assertEqual(self.req("HEAD", "/app/", gate=None)[0], 403)

    def test_a_note_says_whether_an_ai_wrote_it(self):
        pins = lambda: {x["note"]: x for x in json.loads(self.req("GET", "/api/productions/demo")[2])["pins"]}
        key = {"Host": f"127.0.0.1:{self.port}", "X-Spliced-Local": self.info["local_key"]}
        new = "/api/productions/demo/pins"
        self.req("POST", new, {"t": 1, "note": "From a person named Claude", "ai": True}, gate="claude")
        self.req("POST", new, {"t": 1, "note": "From the engine's own", "by": "Helper"}, headers=key, gate=None)
        env = {**{k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}, "SPLICED_HOSTED": "1"}
        cli = lambda *a: subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "film", *a],
                                        capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL, env=env, check=True)
        cli("note", "demo", "0:01", "Filed from the chat")
        cli("note", "demo", "0:01", "The person's words", "--by", "person")
        got = pins()
        self.assertEqual([(got[n]["by"], got[n].get("ai")) for n in ("From a person named Claude", "From the engine's own", "Filed from the chat", "The person's words")],
                         [("Claude", False), ("Helper", True), ("chat", True), ("person", None)], "who the host vouched for is a person, whatever the page says or they are called")
        pid = got["From a person named Claude"]["id"]
        cli("note-reply", "demo", pid, "Moved it", "--by", "Helper")
        self.req("PATCH", f"{new}/{pid}", {"reply": "Further left"}, gate="claude")
        self.assertEqual([(r["by"], r.get("ai")) for r in pins()["From a person named Claude"]["replies"]], [("Helper", True), ("Claude", False)], "and so are the answers")
        # what an AI reads says it by the mark too, never by the name
        self.req("POST", new, {"t": 1, "note": "Signed Ada", "by": "Ada Lovelace"}, headers=key, gate=None)
        cli("note-reply", "demo", pins()["Signed Ada"]["id"], "Half done", "--by", "Ada Lovelace")
        for command in ("notes", "status", "context"):
            said = {n: next(l for l in cli(command, "demo").stdout.splitlines() if n in l) for n in ("From a person named Claude", "Signed Ada", "The person's words")}
            for name, words in (("From a person named Claude", ("(from Claude, a person)", "last word from Claude, a person: Further left")), ("Signed Ada", ("(from you)", "last word from you: Half done"))):
                self.assertEqual([w for w in words if w not in said[name]], [], (command, said[name]))
            self.assertNotIn("(from", said["The person's words"], command)

    def test_the_host_name_is_not_the_check_any_more(self):
        self.assertEqual(self.req("GET", "/api/info", headers={"Host": "elsewhere.example:443"})[0], 200, "replaced, not stacked")
        self.assertEqual(self.req("GET", "/api/info", headers={"Host": "localhost:1"}, gate=None)[0], 403, "and localhost alone is nothing")

    def test_a_films_page_and_another_site_still_get_nothing(self):
        self.assertEqual(self.req("GET", "/api/info", headers={"Origin": "null"})[0], 403, "a sandboxed film page")
        self.assertEqual(self.req("GET", "/app/app.js", headers={"Origin": "null"})[0], 403)
        self.assertEqual(self.req("GET", "/api/info", headers={"Origin": PREVIEW_URL.rstrip("/")})[0], 403, "the preview's origin")
        self.assertEqual(self.req("GET", "/app/", headers={"Referer": PREVIEW_URL + "x/videos/live-one/index.html"})[0], 403)
        self.assertEqual(self.req("POST", "/api/ops", {"ops": []}, headers={"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.req("GET", "/api/info", headers={"Sec-Fetch-Site": "cross-site"})[0], 403)
        code, _, _ = self.req("POST", "/api/ops", {"ops": []}, headers={"Origin": APP_URL.rstrip("/"), "Sec-Fetch-Site": "same-origin"})
        self.assertEqual(code, 200, "the app's own public page")

    def test_streams_uploads_and_byte_ranges_pass_the_same_check(self):
        code, h, _ = self.req("GET", "/api/events")
        self.assertEqual((code, h.get("content-type")), (200, "text/event-stream"))
        self.assertEqual(self.req("GET", "/api/events", gate=None)[0], 403)
        # every video in reference/, as a browser asks for one (a name with spaces and brackets is percent-encoded)
        videos = sorted(os.path.join(dp, f)[len(self.root) + 1:] for dp, _, fs in os.walk(os.path.join(self.root, "reference")) for f in fs if f.endswith(".mp4"))
        self.assertTrue(videos)
        for video in videos:
            at = "/project/" + quote(video)
            code, h, body = self.req("GET", at, headers={"Range": "bytes=0-9"})
            self.assertEqual((code, len(body)), (206, 10), video)
            self.assertEqual(self.req("GET", at, headers={"Range": "bytes=0-9"}, gate=None)[0], 403, video)
        self.assertEqual(self.req("POST", "/api/uploads", b"GIF89a", headers={"X-Filename": "a.gif"}, gate=None)[0], 403)

    def test_each_desktop_endpoint_says_it_is_off(self):
        for method, path, body in DESKTOP:
            code, _, raw = self.req(method, path, body)
            said = json.loads(raw)
            self.assertEqual((code, said.get("hosted")), (403, True), path)
            self.assertTrue(said["error"] and len(said["error"]) < 160 and "\n" not in said["error"], path)
        self.assertEqual(self.req("GET", "/api/skills/local")[0], 403, "skills in this computer's folders: off")

    def test_references_come_as_web_links(self):
        with support.no_import_worker(self.root):
            link = "https://example.test/film"
            for urls in (["/films/one.mp4"], ["~/one.mp4"], ["one.mp4"], ["file:///films/one.mp4"], ["HTTPS://one.mp4"], [link, "/films/one.mp4"]):
                code, _, raw = self.req("POST", "/api/imports", {"urls": urls, "breakdown": False})
                self.assertEqual((code, json.loads(raw).get("hosted")), (403, True), urls)
            self.assertEqual(json.loads(self.req("GET", "/api/imports")[2])["jobs"], [], "nothing was queued")
            code, _, raw = self.req("POST", "/api/imports", {"urls": [f" {link} "], "breakdown": False})
            self.assertEqual((code, [j["src"] for j in json.loads(raw)["jobs"]]), (200, [link]))

    def test_a_stored_import_is_tried_again_only_when_it_is_a_web_link(self):
        jobs = os.path.join(self.root, ".cache", "imports")
        with support.no_import_worker(self.root):
            for jid, more in (("aaa111", {"src": "/films/one.mp4"}), ("bbb222", {"src": support.FIXTURE, "type": "folder"}), ("ccc333", {"src": "https://example.test/film"})):
                with open(os.path.join(jobs, jid + ".json"), "w") as f:
                    json.dump({"id": jid, "slug": None, "breakdown": False, "status": "failed", "created": "2026-12-01T10:00:00", "steps": {}, "log": [], **more}, f)
            for jid in ("aaa111", "bbb222"):
                code, _, raw = self.req("POST", f"/api/imports/{jid}/retry", {})
                self.assertEqual((code, json.loads(raw).get("hosted")), (403, True), jid)
            left = {j["id"]: j["status"] for j in json.loads(self.req("GET", "/api/imports")[2])["jobs"]}
            self.assertEqual(left, {"aaa111": "failed", "bbb222": "failed", "ccc333": "failed"}, "nothing was queued, and nothing was lost")
            code, _, raw = self.req("POST", "/api/imports/ccc333/retry", {})
            self.assertEqual((code, [j["status"] for j in json.loads(raw)["jobs"]]), (200, ["queued"]))

    def test_the_commands_an_agent_runs_take_web_links_only_too(self):
        """Its tools run these commands (mcp_server.py: reference_add, import_folder)."""
        def cli(on, *a):
            env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
            r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, *a], capture_output=True, text=True,
                               timeout=60, stdin=subprocess.DEVNULL, env={**env, **({"SPLICED_HOSTED": "1"} if on else {})})
            return r.returncode, r.stdout + r.stderr
        with support.no_import_worker(self.root):
            jobs = os.path.join(self.root, ".cache", "imports")
            pics = os.path.join(os.path.dirname(self.root), "pics")
            os.makedirs(pics)
            with open(os.path.join(pics, "one.png"), "wb") as f:
                f.write(b"not a real picture")
            for a in (("imports", "add", "/films/one.mp4"), ("import", pics), ("import", pics, "--go")):
                code, said = cli(True, *a)
                self.assertEqual((code, "Traceback" in said, "one.png" in said), (1, False, False), said)
            self.assertEqual([f for f in os.listdir(jobs) if f.endswith(".json")], [])
            r = subprocess.run([sys.executable, "-c", "import hosted, importer\nfor f, x in ((importer.add, ['/films/one.mp4']), (importer.add_folder, '/films')):\n"
                                "    try:\n        f(x); print('queued')\n    except hosted.Off:\n        print('refused')"], capture_output=True, text=True, timeout=60,
                               env={**os.environ, "SPLICED_HOSTED": "1", "SPLICED_PROJECT": self.root, "PYTHONPATH": support.TOOLS})
            self.assertEqual(r.stdout.split(), ["refused", "refused"], r.stderr)   # (wherever they are called from)
            self.assertEqual(cli(True, "imports", "add", "https://example.test/film", "--no-breakdown")[0], 0)
            for a in (("imports", "add", "/films/one.mp4", "--no-breakdown"), ("import", pics, "--go")):   # on a person's own computer
                code, said = cli(False, *a)
                self.assertEqual(code, 0, said)
            self.assertEqual(len([f for f in os.listdir(jobs) if f.endswith(".json")]), 3)

    def test_the_command_that_brings_a_reference_in_takes_web_links_only_too(self):
        """spliced reference add, which each import runs. Hosted, one thing that isn't a link refuses the lot, before any of it is brought in."""
        film, link = os.path.join(os.path.dirname(self.root), "one.mp4"), "http://127.0.0.1:9/film"
        with open(film, "wb") as f:
            f.write(b"not a real film")
        def add(on, *srcs):
            env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
            r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "add_reference.py"), "add", *srcs, "--no-analyze"], capture_output=True, text=True,
                               timeout=60, stdin=subprocess.DEVNULL, env={**env, "SPLICED_PROJECT": self.root, **({"SPLICED_HOSTED": "1"} if on else {})})
            return r.returncode, r.stdout + r.stderr
        def there():
            with open(os.path.join(self.root, "library", "references.tsv"), encoding="utf-8") as f:
                return f.read(), sorted(os.listdir(os.path.join(self.root, "reference")))
        was = there()
        for srcs in ([film], ["file://" + film], [film, link], [link, film]):
            code, said = add(True, *srcs)
            self.assertEqual((code, "Only web links can be added here" in said, "Traceback" in said), (1, True, False), (srcs, said))
        code, said = add(True, f" {link}")   # (taken for a link, so opened as one)
        self.assertIn("is not on the public internet", said)
        self.assertEqual(there(), was, "nothing was brought in")
        code, said = add(False, film)   # on a person's own computer
        self.assertEqual(code, 0, said)
        self.assertIn("one\t", there()[0])
        r = subprocess.run([sys.executable, "-c", "import sys, add_reference\nadd_reference.add(sys.argv[1], 'two', analyze=False)", film], capture_output=True, text=True,
                           timeout=60, env={**os.environ, "SPLICED_HOSTED": "1", "SPLICED_PROJECT": self.root, "PYTHONPATH": support.TOOLS})
        self.assertIn("Only web links can be added here", r.stderr)   # (wherever it is called from)

    def test_by_is_the_verified_identity(self):
        code, _, body = self.req("POST", "/api/ops", {"by": "claude", "ops": [{"op": "board.create", "name": "Signed board"}]}, gate="grace")
        self.assertEqual(code, 200, body)
        st = json.loads(self.req("GET", "/api/state")[2])
        self.assertEqual(st["log"][-1]["by"], "Grace Hopper", "who did it is the signed identity, whatever the page says")
        self.req("POST", "/api/productions/demo/pins", {"t": 1, "note": "Bigger logo", "by": "person"})
        pins = json.loads(self.req("GET", "/api/productions/demo")[2]).get("pins") or []
        if pins:   # (where a film's notes are listed depends on the film; the pin's own record is checked below)
            self.assertIn("Ada Lovelace", json.dumps(pins))
        with open(os.path.join(self.root, "remotion", "src", "films", "demo", "storyboard.json")) as f:
            self.assertIn("Ada Lovelace", f.read())

    def test_the_engines_own_processes_show_the_run_key(self):
        key = self.info.get("local_key")
        self.assertTrue(key and len(key) >= 32)
        mode = stat.S_IMODE(os.stat(os.path.join(self.root, ".cache", "server.json")).st_mode)
        self.assertEqual(mode, 0o600, "only the server's own user can read the key")
        local = {"Host": f"127.0.0.1:{self.port}"}   # the engine's own processes ask this machine by its own name
        self.assertEqual(self.req("GET", "/api/info", headers={**local, "X-Spliced-Local": key}, gate=None)[0], 200)
        self.assertEqual(self.req("GET", "/api/info", headers={**local, "X-Spliced-Local": key[:-1] + "x"}, gate=None)[0], 403)
        # a host's proxy on this machine reaches the server over its own address too: what it passes on is never the
        # engine's own, even with the key (sent to the public name, or marked as passed on)
        self.assertEqual(self.req("GET", "/api/info", headers={"X-Spliced-Local": key}, gate=None)[0], 403, "the public name")
        for passed in ("Forwarded", "X-Forwarded-For", "X-Forwarded-Host", "X-Forwarded-Proto", "X-Real-IP", "Via"):
            self.assertEqual(self.req("GET", "/api/info", headers={**local, "X-Spliced-Local": key, passed: "203.0.113.9"}, gate=None)[0], 403, passed)
        # with the host's signature it is the signed person's request, key or not
        self.assertEqual(self.req("GET", "/api/info", headers={"X-Spliced-Local": key, "X-Forwarded-For": "203.0.113.9"})[0], 200)
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "board", "boards"],
                           capture_output=True, text=True, timeout=60,
                           env={**{k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}, "SPLICED_HOSTED": "1"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("toolbox live at", r.stdout, "board.py reached the running server with the key")

    def test_the_preview_asks_the_verifier_and_keeps_its_own_origin(self):
        token = json.loads(self.req("GET", "/api/boot.js")[2].decode()[len("window.SPLICED = "):].rstrip().rstrip(";"))["preview"][len(PREVIEW_URL):].strip("/")
        path = f"/{token}/videos/live-one/index.html"
        self.assertEqual(self.req("GET", path, port=self.pport, gate=None, headers={"Host": "preview.example.test"})[0], 403)
        code, h, body = self.req("GET", path, port=self.pport, headers={"Host": "preview.example.test"})
        self.assertEqual(code, 200)
        self.assertIn("frame-ancestors http://app.example.test", h["content-security-policy"], "only the app's public page may frame it")
        self.assertIn("sandbox allow-scripts", h["content-security-policy"])
        self.assertEqual(self.req("GET", "/x/videos/live-one/index.html", port=self.pport, headers={"Host": "preview.example.test"})[0], 404, "the token still holds")
        self.assertEqual(self.req("GET", path, port=self.port)[0], 404, "a film's page is never served from the app's origin")
        with open(self.log) as f:
            seen = [json.loads(l) for l in f]
        self.assertIn("preview", {x["server"] for x in seen}, "the verifier is told which server asks")
        self.assertIn("app", {x["server"] for x in seen})
        self.assertTrue(all(x["has_host"] for x in seen), "it is shown the headers")

    def test_the_doctor_leaves_this_machine_alone(self):
        rows = {i["id"] for i in json.loads(self.req("GET", "/api/doctor")[2])["items"]}
        self.assertNotIn("apps", rows, "no chat apps of the host's machine")
        self.assertNotIn("app-code", rows)
        self.assertNotIn("lean", rows)
        self.assertIn("ffmpeg", rows, "what the server itself can run is still said")

    def test_deleting_a_film_keeps_it_in_the_project(self):
        code, _, body = self.req("DELETE", "/api/productions/demo")
        self.assertEqual(code, 200, body)
        r = json.loads(body)
        self.assertTrue(r["kept"].startswith(".trash/"), r["kept"])
        kept = os.path.join(self.root, r["kept"], "files")
        self.assertTrue(os.path.isfile(os.path.join(kept, "remotion", "src", "films", "demo", "storyboard.json")), "never a hard delete")
        self.assertFalse(os.path.exists(os.path.join(self.root, "remotion", "src", "films", "demo")))
        self.assertNotIn("demo", [p["slug"] for p in json.loads(self.req("GET", "/api/productions")[2]).get("films", [])] if isinstance(json.loads(self.req("GET", "/api/productions")[2]), dict) else [])

    def test_no_secret_reaches_the_log(self):
        self.err.flush()
        self.err.seek(0)
        said = self.err.read()
        self.assertNotIn("forged", said)
        self.assertNotIn(self.info["local_key"], said)


class Restart(Hosted):
    def test_a_restart_keeps_the_ports_the_key_and_the_check(self):
        """A change to spliced.json restarts the server in place (handoff.py): hosted, on the same ports, with the same
        run key, and still asking the verifier."""
        pid, key = self.info["pid"], self.info["local_key"]
        before = json.loads(self.req("GET", "/api/boot.js")[2].decode()[len("window.SPLICED = "):].rstrip().rstrip(";"))["preview"]
        cfg = os.path.join(self.root, "spliced.json")
        with open(cfg) as f:
            c = json.load(f)
        c["name"] = "Fixture again"
        with open(cfg, "w") as f:
            json.dump(c, f)
        for _ in range(200):
            time.sleep(0.1)
            try:
                boot = self.req("GET", "/api/boot.js")[2].decode()
            except OSError:
                continue
            if "Fixture again" in boot:
                break
        else:
            self.fail("the server didn't restart with the new settings")
        with open(os.path.join(self.root, ".cache", "server.json")) as f:
            now = json.load(f)
        self.assertEqual((now["pid"], now["port"], now["local_key"]), (pid, self.port, key), "the same process (exec), port and key")
        self.assertEqual(json.loads(boot[len("window.SPLICED = "):].rstrip().rstrip(";"))["preview"], before, "the preview keeps its address")
        self.assertEqual(self.req("GET", "/api/info", gate=None)[0], 403)
        self.assertEqual(self.req("GET", "/api/info", headers={"Host": f"127.0.0.1:{self.port}", "X-Spliced-Local": key}, gate=None)[0], 200)


class NoPublicUrl(Hosted):
    """Without SPLICED_PUBLIC_URL the app's own page is the name the request was sent to; another site's is refused."""
    DROP = ("SPLICED_PUBLIC_URL",)

    def test_another_sites_page_is_still_refused(self):
        op = {"ops": []}
        self.assertEqual(self.req("POST", "/api/ops", op, headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.req("GET", "/api/state", headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.req("POST", "/api/ops", op, headers={"Origin": "http://app.example.test"})[0], 200)
        boot = self.req("GET", "/api/boot.js")[2].decode()
        self.assertIn('"preview": null', boot, "no live previews without the app's public address to frame them")


class NoVerifier(Hosted):
    WHERE = (STANDIN,)

    def test_nothing_is_served(self):
        for method, path in (("GET", "/app/"), ("GET", "/api/info"), ("GET", "/api/standin/x"), ("POST", "/api/standin"), ("GET", "/")):
            self.assertEqual(self.req(method, path, {} if method == "POST" else None)[0], 403, path)
        self.err.flush()
        self.err.seek(0)
        self.assertIn("no plug-in verifies requests", self.err.read())


class TwoVerifiers(Hosted):
    WHERE = (GATE, GATE2)

    def test_nothing_is_served(self):
        self.assertEqual(self.req("GET", "/app/")[0], 403)
        self.assertEqual(self.req("GET", "/api/info")[0], 403)


class FailingVerifier(Hosted):
    MODE = "raise"

    def test_a_verifier_that_fails_refuses_and_its_words_stay_out_of_the_log(self):
        self.assertEqual(self.req("GET", "/app/", gate="sig-abc123")[0], 403)
        self.assertEqual(self.req("GET", "/api/info", gate="sig-abc123")[0], 403)
        time.sleep(0.2)
        self.err.flush()
        self.err.seek(0)
        said = self.err.read()
        self.assertIn("its verify failed (RuntimeError)", said)
        self.assertNotIn("sig-abc123", said)


class Verify(unittest.TestCase):
    """plugins.verify on its own: what counts as an identity."""

    def setUp(self):
        import plugins
        self.plugins = plugins
        was, failed = plugins._LOADED, list(plugins._FAILED)
        self.addCleanup(lambda: (setattr(plugins, "_LOADED", was), plugins._FAILED.__setitem__(slice(None), failed)))

    def install(self, *answers):
        mods = []
        for n, a in enumerate(answers):
            mods.append((f"v{n}", type("Mod", (), {"verify": staticmethod(a)})))
        self.plugins._LOADED = mods

    def ask(self):
        with redirect_stderr(io.StringIO()) as err:
            got = self.plugins.verify({"server": "app", "method": "GET", "path": "/", "headers": {"x": "secret-value"}, "client": "127.0.0.1"})
        return got, err.getvalue()

    def test_answers(self):
        def boom(r):
            raise ValueError("the header " + r["headers"]["x"])
        cases = [(lambda r: {"name": "  Ada \n Lovelace ", "id": "u1"}, {"name": "Ada Lovelace", "id": "u1"}), (lambda r: None, None),
                 (lambda r: False, None), (lambda r: True, None), (lambda r: "Ada", None), (lambda r: {"id": "u1"}, None),
                 (lambda r: {"name": "\x00"}, None), (boom, None)]
        for fn, want in cases:
            self.install(fn)
            got, err = self.ask()
            self.assertEqual(got, want)
            self.assertNotIn("secret-value", err)
        self.install(lambda r: {"name": "x" * 500})
        self.assertEqual(len(self.ask()[0]["name"]), 80)

    def test_none_or_two_refuse(self):
        self.install()
        self.assertIsNone(self.ask()[0])
        self.install(lambda r: {"name": "A"}, lambda r: {"name": "B"})
        self.assertIsNone(self.ask()[0])

    def test_shown_a_copy(self):
        def change(r):
            r["path"] = "/changed"
            return {"name": "A"}
        self.install(change)
        req = {"server": "app", "method": "GET", "path": "/", "headers": {}, "client": ""}
        self.plugins.verify(req)
        self.assertEqual(req["path"], "/")


class Settings(unittest.TestCase):
    """hosted.py: what the environment says, and that none of it counts with hosted mode off."""

    def env(self, **kw):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        return mock.patch.dict(os.environ, {**clean, **{"SPLICED_" + k: v for k, v in kw.items()}}, clear=True)

    def test_off_by_default_and_nothing_counts(self):
        import hosted
        with self.env(HOST="0.0.0.0", PORT="9000", PUBLIC_URL=APP_URL, PREVIEW_URL=PREVIEW_URL):
            self.assertFalse(hosted.on())
            self.assertEqual((hosted.host(), hosted.preview_host(), hosted.port("PORT"), hosted.public_url(), hosted.preview_url()),
                             ("127.0.0.1", "127.0.0.1", None, "", ""))
            self.assertIsNone(hosted.refusal("/api/reveal"))
            self.assertEqual(hosted.by("claude", "person"), "claude")

    def test_on(self):
        import hosted
        with self.env(HOSTED="1", HOST="0.0.0.0", PORT="9000", PREVIEW_PORT="x", PUBLIC_URL="https://app.example.test", PREVIEW_URL="https://pv.example.test/p"):
            self.assertTrue(hosted.on())
            self.assertEqual((hosted.host(), hosted.preview_host(), hosted.port("PORT"), hosted.port("PREVIEW_PORT")), ("0.0.0.0", "0.0.0.0", 9000, None))
            self.assertEqual((hosted.public_url(), hosted.preview_url()), ("https://app.example.test/", "https://pv.example.test/p/"))
        with self.env(HOSTED="1"):
            self.assertEqual(hosted.host(), "127.0.0.1", "hosted with no address named still binds only this machine")
        with self.env(HOSTED="1", PUBLIC_URL="https://app.example.test/", PREVIEW_URL="https://app.example.test/preview/"):
            self.assertEqual(hosted.preview_url(), "", "the preview is never on the app's origin")
        with self.env(HOSTED="1", PUBLIC_URL="javascript:alert(1)"):
            self.assertEqual(hosted.public_url(), "")

    def test_by_and_who(self):
        import hosted
        with self.env(HOSTED="1"):
            hosted.begin({"name": "Ada Lovelace"})
            self.addCleanup(hosted.end)
            self.assertEqual(hosted.by("claude", "person"), "Ada Lovelace")
            hosted.begin(None)   # the engine's own process: what it says
            self.assertEqual(hosted.by("claude", "person"), "claude")
            self.assertEqual(hosted.by(None, "person"), "person")


class Keys(unittest.TestCase):
    """A key in the environment wins over the project's .env when hosted; locally each tool reads as it always has."""

    def setUp(self):
        import apikeys
        self.apikeys = apikeys
        p = mock.patch.object(apikeys, "_lines", return_value=["# a comment", "export ELEVENLABS_API_KEY='from-file-key'", "PEXELS_API_KEY=from-file-pexels"])
        p.start()
        self.addCleanup(p.stop)

    def env(self, **kw):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_", "ELEVENLABS_", "PEXELS_"))}
        return mock.patch.dict(os.environ, {**clean, **kw}, clear=True)

    def test_precedence(self):
        v = self.apikeys.value
        with self.env(ELEVENLABS_API_KEY="from-env-key", PEXELS_API_KEY="from-env-pexels"):
            self.assertEqual(v("ELEVENLABS_API_KEY", env_first=False), "from-file-key", "locally, voice reads .env first")
            self.assertEqual(v("PEXELS_API_KEY", env_first=True), "from-env-pexels", "locally, stock reads the environment first")
        with self.env(ELEVENLABS_API_KEY="from-env-key", PEXELS_API_KEY="from-env-pexels", SPLICED_HOSTED="1"):
            self.assertEqual(v("ELEVENLABS_API_KEY", env_first=False), "from-env-key", "hosted, the environment wins")
            self.assertEqual(v("PEXELS_API_KEY", env_first=True), "from-env-pexels")
        with self.env(SPLICED_HOSTED="1"):
            self.assertEqual(v("ELEVENLABS_API_KEY", env_first=False), "from-file-key", "hosted with none in the environment: .env")
            self.assertEqual(v("UNSPLASH_ACCESS_KEY"), "")

    def test_stock_and_voice_read_through_it(self):
        import stock
        with self.env(SPLICED_HOSTED="1", PEXELS_API_KEY="from-env-pexels"):
            self.assertEqual(stock.env("PEXELS_API_KEY"), "from-env-pexels")
        with open(os.path.join(support.TOOLS, "voice.py")) as f:
            self.assertIn('apikeys.value("ELEVENLABS_API_KEY", env_first=False)', f.read(), "voice reads its key through the one helper")


class Bind(unittest.TestCase):
    def test_the_bind_address_comes_from_the_environment(self):
        """Only hosted: SPLICED_HOST is where the app's server binds (here 127.0.0.2, another loopback address, so
        nothing is opened to the network)."""
        if sys.platform == "darwin":
            try:
                with socket.socket() as s:
                    s.bind(("127.0.0.2", 0))
            except OSError:
                self.skipTest("this machine has no 127.0.0.2")
        root = support.project(self)
        port = free_port()
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        env.pop("PYTHONPATH", None)
        p = subprocess.Popen([*support.as_person("toolbox.py"), "--no-open"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             env={**env, "SPLICED_PROJECT": root, "SPLICED_HOSTED": "1", "SPLICED_HOST": "127.0.0.2", "SPLICED_PORT": str(port),
                                  "PYTHONPATH": GATE})
        self.addCleanup(lambda: (p.terminate(), p.wait(timeout=5)))
        for _ in range(900):
            if os.path.exists(os.path.join(root, ".cache", "server.json")):
                break
            time.sleep(0.1)
        def get(addr):
            c = http.client.HTTPConnection(addr, port, timeout=5)
            c.request("GET", "/api/info", headers={"X-Gate": "good"})
            return c.getresponse().status
        self.assertEqual(get("127.0.0.2"), 200)
        with self.assertRaises(OSError):
            get("127.0.0.1")


if __name__ == "__main__":
    unittest.main()

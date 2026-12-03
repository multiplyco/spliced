"""Plug-ins (spliced/plugins.py): a package installed beside Spliced adds commands, routes, web files, MCP tools, doctor
rows, a way to start a film and lines for agents, through the same doors as Spliced's own. The stand-in plug-ins are
in tests/plugin_standin (one of everything) and tests/plugin_broken (one that can't be loaded): each folder is a
place on the path with a package and its .dist-info, which is how importlib.metadata finds an installed entry point."""
import http.client, json, os, re, socket, subprocess, sys, time, unittest
from unittest import mock

import support

GOOD = os.path.join(support.HERE, "plugin_standin")
BROKEN = os.path.join(support.HERE, "plugin_broken")


def environ(*where, **extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_", "STANDIN_"))}
    env.pop("PYTHONPATH", None)
    if where:
        env["PYTHONPATH"] = os.pathsep.join(where)
    env.update(extra)
    return env


def cli(*args, where=(GOOD,), cwd=None, **extra):
    r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), *args], capture_output=True, text=True,
                       timeout=120, env=environ(*where, **extra), cwd=cwd)
    return r.returncode, r.stdout, r.stderr


class Commands(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)

    def test_a_plugin_command_is_listed_and_runs_like_spliceds_own(self):
        code, out, err = cli("--project", self.root)
        self.assertEqual(code, 0, err)
        self.assertIn("From plug-ins:", out)
        self.assertIn("hello", out)
        self.assertIn("The stand-in's command", out)
        code, out, err = cli("--project", self.root, "hello", "a", "b")
        self.assertEqual(code, 0, err)
        self.assertIn("project Fixture", out, "Spliced's own paths module, by its plain name, finds the project")
        self.assertIn("args a b", out)
        self.assertIn("environ set", out, "a plug-in's environ() reaches every command")

    def test_a_command_with_no_project(self):
        empty = os.path.dirname(self.root)
        code, out, err = cli("hello-anywhere", "x", cwd=empty)
        self.assertEqual(code, 0, err)
        self.assertIn("args x", out)
        code, out, err = cli("hello", cwd=empty)
        self.assertNotEqual(code, 0, "a command that needs a project still says so")

    def test_a_builtin_name_is_never_taken(self):
        code, out, err = cli("--project", self.root, "film", "list")
        self.assertEqual(code, 0, err)
        self.assertNotIn("args list", out, "`film` is Spliced's, whatever a plug-in says")
        self.assertIn("'film'", err, "the plug-in's command is left out, and said")
        self.assertNotIn("Traceback", err)

    def test_a_tool_in_an_environment_of_its_own_finds_the_same_plugins(self):
        """film.py runs with `uv run` in an environment uv makes for it, where the plug-in isn't installed: it finds it
        through SPLICED_PLUGIN_PATH. Here the plug-in is on the command line's path only (not PYTHONPATH), as an
        installed package is."""
        run = ("import runpy, sys; sys.path.append(sys.argv[1]); sys.argv = ['cli.py', *sys.argv[2:]]; "
               "runpy.run_path(sys.argv[0] if False else %r, run_name='__main__')" % os.path.join(support.TOOLS, "cli.py"))
        r = subprocess.run([sys.executable, "-c", run, GOOD, "--project", self.root, "film", "new", "acme-search", "--standin", "teaser"],
                           capture_output=True, text=True, timeout=300, env=environ())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("from the stand-in (teaser)", r.stdout)

    def test_no_plugins_with_the_switch(self):
        code, out, err = cli("--project", self.root, SPLICED_NO_PLUGINS="1")
        self.assertEqual(code, 0, err)
        self.assertNotIn("From plug-ins:", out)
        code, out, err = cli("--project", self.root, "hello", SPLICED_NO_PLUGINS="1")
        self.assertNotEqual(code, 0)
        self.assertIn("no command called 'hello'", err)

    def test_a_broken_plugin_is_one_sentence_and_spliced_goes_on(self):
        code, out, err = cli("--project", self.root, "hello", where=(GOOD, BROKEN))
        self.assertEqual(code, 0, err)
        self.assertIn("args", out, "the other plug-in still works")
        said = [l for l in err.splitlines() if "'broken'" in l]
        self.assertEqual(len(said), 1, err)
        self.assertIn("broken on purpose", said[0])
        self.assertNotIn("Traceback", err)
        code, out, err = cli("--project", self.root, "doctor", "--json", where=(BROKEN,))
        self.assertEqual(code, 0, err)
        rows = {i["id"]: i for i in json.loads(out)["items"]}
        self.assertIn("plugin:broken", rows)
        self.assertEqual((rows["plugin:broken"]["state"], rows["plugin:broken"]["optional"]), ("missing", True))

    def test_doctor_rows_and_how_to_get_a_program(self):
        code, out, err = cli("--project", self.root, "doctor", "--json")
        self.assertEqual(code, 0, err)
        rows = {i["id"]: i for i in json.loads(out)["items"]}
        self.assertEqual((rows["standin:ready"]["level"], rows["standin:ready"]["state"]), ("make", "ok"))
        sys.path.insert(0, GOOD)
        try:
            import plugins
            plugins._LOADED, plugins._FAILED[:] = None, []
            self.assertEqual(plugins.install_hint("node"), "the stand-in's way to get node")
            self.assertIsNone(plugins.install_hint("ffmpeg"))
            self.assertEqual(plugins.feedback(), {"details": {"Edition": "stand-in"}, "from": "someone@example.com"},
                             "what a Share feedback report says about who sent it")
        finally:
            sys.path.remove(GOOD)
            plugins._LOADED, plugins._FAILED[:] = None, []

    def test_a_plugin_names_the_engine_of_a_new_project(self):
        """DEFAULT_ENGINE: with the stand-in, a new project's films are made with HyperFrames; without it, with Remotion.
        An --engine named, and a project that already says its engine, are never changed by it."""
        tmp = os.path.dirname(self.root)

        def engine(d):
            with open(os.path.join(tmp, d, "spliced.json")) as f:
                return json.load(f)["engine"]
        for folder, args, where, want in (("with", (), (GOOD,), "hyperframes"), ("without", (), (), "remotion"),
                                          ("named", ("--engine", "remotion"), (GOOD,), "remotion")):
            code, out, err = cli("init", os.path.join(tmp, folder), *args, where=where, cwd=tmp)
            self.assertEqual(code, 0, err)
            self.assertEqual(engine(folder), want, folder)
        code, out, err = cli("init", "--help", cwd=tmp)
        self.assertIn("(default here: hyperframes)", out)
        code, out, err = cli("--project", self.root, "kit", "engine")
        self.assertEqual(out.strip(), "remotion", "an existing project keeps what it has")
        sys.path.insert(0, GOOD)
        try:
            import plugins
            plugins._LOADED, plugins._FAILED[:] = None, []
            self.assertEqual(plugins.default_engine(), "hyperframes")
            mod = dict(plugins.loaded())["standin"]
            with mock.patch.object(mod, "DEFAULT_ENGINE", "blender"):
                self.assertIsNone(plugins.default_engine(), "an engine that isn't one is left out")
                self.assertIsNone(plugins.default_engine())
                self.assertEqual(len([w for w in plugins.problems() if "DEFAULT_ENGINE" in w]), 1, "and said once")
        finally:
            sys.path.remove(GOOD)
            plugins._LOADED, plugins._FAILED[:] = None, []

    def test_agents_md_carries_the_plugins_lines(self):
        code, out, err = cli("--project", self.root, "agents", "install")
        self.assertEqual(code, 0, err)
        with open(os.path.join(self.root, "AGENTS.md")) as f:
            md = f.read()
        self.assertIn("The stand-in plug-in is here: `", md)
        self.assertNotIn("{cli}", md)

    def test_a_film_started_the_plugins_way(self):
        code, out, err = cli("--project", self.root, "film", "new", "--help")
        self.assertIn("--standin <kind>", out)
        code, out, err = cli("--project", self.root, "film", "new", "acme-search", "--standin", "feature video")
        self.assertEqual(code, 0, err)
        self.assertIn("from the stand-in (feature video)", out)
        code, out, err = cli("--project", self.root, "film", "status", "acme-search")
        self.assertEqual(code, 0, err)
        self.assertIn("Stand-in: feature video", out, "the plug-in's lines about a film")
        self.assertIn("no frames yet: build them from BRIEF.md", out)
        code, out, err = cli("--project", self.root, "film", "context", "acme-search")
        self.assertIn("Stand-in: feature video", out)
        code, out, err = cli("--project", self.root, "film", "new", "other", "--board", "Fixture board", "--standin", "x")
        self.assertNotEqual(code, 0, "one way at a time")
        code, out, err = cli("--project", self.root, "film", "new", "other", SPLICED_NO_PLUGINS="1")
        self.assertIn("--board", err)
        self.assertNotIn("--standin", err)


class Mcp(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)

    def call(self, *msgs, where=(GOOD,)):
        lines = "".join(json.dumps(m) + "\n" for m in msgs)
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "mcp_server.py")], input=lines, capture_output=True, text=True,
                           timeout=120, env=environ(*where, SPLICED_PROJECT=self.root))
        return [json.loads(l) for l in r.stdout.splitlines()]

    def test_a_plugins_tool_runs_its_command(self):
        tools, ok, bad = self.call({"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
                                   {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "standin_echo", "arguments": {"words": "hi there"}}},
                                   {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "standin_echo", "arguments": {}}})
        names = [t["name"] for t in tools["result"]["tools"]]
        self.assertEqual(names.count("film_status"), 1, "a name Spliced uses stays Spliced's")
        self.assertEqual(names[-1], "standin_echo", "the plug-ins' tools come after Spliced's own")
        res = ok["result"]
        self.assertFalse(res["isError"], res)
        self.assertIn("args hi there", res["content"][0]["text"], "it ran `spliced hello`")
        self.assertIn("Said by the stand-in.", res["content"][0]["text"])
        self.assertTrue(bad["result"]["isError"])
        self.assertIn("`words` is needed", bad["result"]["content"][0]["text"])

    def test_a_broken_plugin_leaves_the_tools_alone(self):
        (tools,) = self.call({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, where=(BROKEN,))
        self.assertIn("project_info", [t["name"] for t in tools["result"]["tools"]])


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = support.project(cls)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            cls.port = s.getsockname()[1]
        cls.proc = subprocess.Popen([sys.executable, os.path.join(support.TOOLS, "toolbox.py"), "--port", str(cls.port), "--no-open"],
                                    env=environ(GOOD, BROKEN, SPLICED_PROJECT=cls.root), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(900):
            try:
                if cls.req("GET", "/api/info")[0] == 200:
                    return
            except OSError:
                time.sleep(0.1)
        raise RuntimeError("the server didn't start")

    @classmethod
    def addCleanup(cls, fn, *a, **kw):
        cls.addClassCleanup(fn, *a, **kw)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(timeout=5)

    @classmethod
    def req(cls, method, path, body=None, headers=None, host=None):
        c = http.client.HTTPConnection("127.0.0.1", cls.port, timeout=10)
        h = {"Host": host or f"localhost:{cls.port}", **(headers or {})}
        data = json.dumps(body).encode() if isinstance(body, (dict, list)) else body
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        out = (r.status, {k.lower(): v for k, v in r.getheaders()}, r.read())
        c.close()
        return out

    def test_a_route_answers_behind_the_guard(self):
        code, _, body = self.req("GET", "/api/standin/abc")
        self.assertEqual((code, json.loads(body)), (200, {"standin": True, "what": "abc"}))
        code, _, body = self.req("POST", "/api/standin", {"x": 1})
        self.assertEqual((code, json.loads(body)), (200, {"echo": {"x": 1}}))
        self.assertEqual(self.req("GET", "/api/standin", host="evil.example:80")[0], 403, "the Host check comes first")
        self.assertEqual(self.req("GET", "/api/standin", headers={"Origin": "https://evil.example", "Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.req("POST", "/api/standin", {"x": 1}, headers={"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.req("GET", "/api/standin", headers={"Origin": "null"})[0], 403, "a film's page gets nothing")
        code, h, body = self.req("GET", "/api/standin-stream")
        self.assertEqual((code, h.get("content-type")), (200, "text/event-stream"))
        code, _, body = self.req("GET", "/api/standin-boom")
        self.assertEqual(code, 500)
        self.assertIn("the plug-in standin failed", json.loads(body)["error"])
        self.assertEqual(self.req("GET", "/api/info")[0], 200, "the server is still up")

    def test_a_missing_video_is_said_and_brought_by_the_plugin(self):
        """GET /api/media says whether a film's video is here and, when not, what the plug-in knows; POST brings it,
        with how far it has come, until it is served like any other file. A failure is a sentence, and can be tried again."""
        st = lambda f: json.loads(self.req("GET", "/api/media?file=" + f)[2])
        self.assertEqual(self.req("GET", "/api/media?file=.env")[0], 404, "only a media file of the project is asked about")
        self.assertEqual(self.req("GET", "/api/media?file=..%2Fx.mp4")[0], 404)
        self.assertEqual(st("reference/nobody.mp4"), {"file": "reference/nobody.mp4", "here": False, "can_bring": False, "size": None, "from": "",
                                                       "said": "It belongs at reference/nobody.mp4. Put the file there and open it again."})
        never = st("reference/never.mp4")
        self.assertEqual((never["said"], never["can_bring"]), ("Ada added it, but never sent the video.", False))
        self.assertEqual(json.loads(self.req("POST", "/api/media", {"file": "reference/never.mp4"})[2])["can_bring"], False, "nothing to bring")
        self.assertEqual(self.req("GET", "/project/reference/away.mp4")[1].get("cache-control"), "no-store", "a file not here yet: never kept")
        away = st("reference/away.mp4")
        self.assertEqual((away["can_bring"], away["size"], away["from"]), (True, 3000, "the stand-in"))
        started = json.loads(self.req("POST", "/api/media", {"file": "reference/away.mp4"})[2])
        self.assertTrue(started.get("bringing") or started["here"], started)
        seen = []
        for _ in range(100):
            now = st("reference/away.mp4")
            if now["here"]:
                break
            seen.append(now["bringing"]["done"])
            time.sleep(0.02)
        self.assertEqual(now, {"file": "reference/away.mp4", "here": True})
        self.assertTrue(all(0 <= n <= 3000 for n in seen))
        code, h, body = self.req("GET", "/project/reference/away.mp4")
        self.assertEqual((code, len(body)), (200, 3000), "served once it is here")
        self.req("POST", "/api/media", {"file": "reference/fails.mp4"})
        for _ in range(100):
            failed = st("reference/fails.mp4")
            if not failed.get("bringing"):
                break
            time.sleep(0.02)
        self.assertEqual((failed["here"], failed["problem"], failed["can_bring"]), (False, "The stand-in's store is offline.", True))
        self.assertEqual(self.req("GET", "/api/info")[0], 200, "the server is still up")

    def test_spliceds_own_routes_come_first(self):
        code, _, body = self.req("GET", "/api/state")
        self.assertEqual(code, 200)
        self.assertIn("rev", json.loads(body))

    def test_web_files_are_listed_served_and_loaded(self):
        info = json.loads(self.req("GET", "/api/info")[2])
        self.assertEqual(info["plugins"]["loaded"], ["standin"])
        self.assertEqual([w["url"] for w in info["plugins"]["web"]], ["/app/plugins/standin/web/standin.js", "/app/plugins/standin/web/standin.css"])
        said = " ".join(info["plugins"]["problems"])
        self.assertIn("'broken'", said)
        self.assertIn("plugin.py", said, "a web file that isn't .js or .css is left out, and said")
        self.assertIn("/app/standin", said, "a route outside /api/ is left out, and said")
        code, h, body = self.req("GET", "/app/plugins/standin/web/standin.js")
        self.assertEqual((code, h.get("content-type")), (200, "text/javascript"))
        self.assertEqual((h.get("cache-control"), h.get("x-content-type-options")), ("no-store", "nosniff"), "the app's own headers")
        self.assertEqual(self.req("GET", "/app/plugins/standin/web/standin.css")[1].get("content-type"), "text/css")
        for path in ("/app/plugins/standin/plugin.py", "/app/plugins/standin/hello.py", "/app/plugins/standin/web/../plugin.py",
                     "/app/plugins/standin/web/%2e%2e/plugin.py", "/app/plugins/broken/plugin.py", "/app/plugins/standin/", "/app/plugins/nobody/web/standin.js"):
            self.assertEqual(self.req("GET", path)[0], 404, path)
        self.assertEqual(self.req("GET", "/app/plugins/standin/web/standin.js", host="evil.example:80")[0], 403)
        page = self.req("GET", "/app/")[2].decode()
        self.assertLess(page.index('<script src="/app/plugins/standin/web/standin.js"></script>'), page.index('<script src="app.js"></script>'))
        self.assertLess(page.index('<link rel="stylesheet" href="/app/plugins/standin/web/standin.css">'), page.index("</head>"))


    def test_whats_new_reads_the_plugins_changelog_through_the_api(self):
        code, _, body = self.req("GET", "/api/changelogs")
        self.assertEqual(code, 200)
        logs = json.loads(body)["changelogs"]
        self.assertEqual([(c["plugin"], c["name"]) for c in logs], [("standin", "Stand-in")])
        c = logs[0]
        self.assertEqual(c["leaves_out"], ["a-new-icon-for-the-mac-app", "no-such-entry"], "a title or an id, as an id")
        self.assertIn("## The stand-in says hello", c["text"])
        self.assertIn("<!-- release 0.2.0 2026-12-01 -->", c["text"], "release marks are kept")
        pics = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", c["text"])
        self.assertEqual(pics, ["/api/changelogs/standin/pictures/0"], "only a picture beside the list, at an address of the API, never a path")
        code, h, body = self.req("GET", pics[0])
        self.assertEqual((code, h.get("content-type")), (200, "image/jpeg"))
        with open(os.path.join(GOOD, "standin_plugin", "docs", "pictures", "standin.jpg"), "rb") as f:
            self.assertEqual(body, f.read())
        for path in ("/api/changelogs/standin/pictures/1", "/api/changelogs/standin/pictures/2", "/api/changelogs/standin/pictures/9",
                     "/api/changelogs/nobody/pictures/0", "/api/changelogs/broken/pictures/0", "/api/changelogs/standin/pictures/-1",
                     "/api/changelogs/standin/docs/changelog.md", "/api/changelogs/standin/pictures/..%2fchangelog.md"):
            self.assertEqual(self.req("GET", path)[0], 404, path)
        self.assertEqual(self.req("GET", "/api/changelogs", headers={"Origin": "https://evil.example", "Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.req("GET", pics[0], headers={"Origin": "null"})[0], 403, "a film's page gets nothing")


class Changelogs(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, support.TOOLS)
        import plugins
        self.plugins = plugins

    def test_an_entrys_id_is_its_title_in_lower_case(self):
        for title, want in (("A new icon for the Mac app", "a-new-icon-for-the-mac-app"), ("HyperFrames by default", "hyperframes-by-default"),
                            ("  What's new: Spliced & Pro!  ", "what-s-new-spliced-pro"), ("a-new-icon-for-the-mac-app", "a-new-icon-for-the-mac-app")):
            self.assertEqual(self.plugins.entry_id(title), want)
        with open(os.path.join(support.TOOLS, "web", "changelog.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertIn('const entryId = (title) => String(title).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");', js,
                      "the page makes ids the same way")

    def test_a_changelog_that_isnt_there_is_said_once(self):
        class Mod:
            __file__ = os.path.join(GOOD, "standin_plugin", "plugin.py")
            CHANGELOG = {"name": "X", "file": "docs/missing.md"}
        was, failed = self.plugins._LOADED, list(self.plugins._FAILED)
        self.plugins._LOADED = [("x", Mod)]
        try:
            self.assertEqual(self.plugins.changelogs(), [])
            self.assertEqual(self.plugins.changelogs(), [])
            self.assertEqual(self.plugins.changelog_picture("x", 0), None)
            said = [w for n, w in self.plugins._FAILED if n == "x"]
            self.assertEqual(said, ["its CHANGELOG names no Markdown file that is there"])
        finally:
            self.plugins._LOADED = was
            self.plugins._FAILED[:] = failed


class NoPlugins(unittest.TestCase):
    def test_the_page_is_the_same_with_none(self):
        """With no plug-in, /app/ is index.html as it is, and /api/info says there are none."""
        sys.path.insert(0, support.TOOLS)
        import plugins
        was = plugins._LOADED
        plugins._LOADED = []
        try:
            self.assertEqual((plugins.web(), plugins.commands(), plugins.mcp_tools(), plugins.routes(), plugins.film_new()), ([], {}, [], [], {}))
            self.assertEqual(plugins.agents_md("spliced"), "")
            self.assertEqual(plugins.changelogs(), [], "What's new is Spliced's list alone")
            self.assertIsNone(plugins.missing_media("reference/away.mp4"), "nothing knows a missing file: the app says it isn't here")
        finally:
            plugins._LOADED = was


if __name__ == "__main__":
    unittest.main()

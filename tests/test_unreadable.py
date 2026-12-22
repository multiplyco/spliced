"""A file of the project that can't be read (not a plain file, nested without end, far too big) is like one with bad JSON in it: what
a chat or a film job starts with goes on without it. Each read runs in a process of its own that is stopped after a while, so a
reader that waits again fails its test and never holds up the others."""
import concurrent.futures, http.client, json, os, shutil, socket, subprocess, sys, tempfile, threading, time, unittest
import support

WAIT = 20   # seconds: a read takes well under one

CHAT = "import os, cli, sessions, toolbox_state\ncli.note_command('film', os.getcwd())\nsessions.inventory()\ntoolbox_state.load()\nassert toolbox_state.unreadable() is (sys.argv[2] == 'library/state.json')"
JOB = """import film, kit, profiles
for slug in ("demo", "plan", "page"):
    if film.production(slug):
        film.context(slug)
kit.packages()
profiles.every()
profiles.write_code()"""
FILM = "remotion/src/films/demo/"
READ_BY = [(CHAT, ["spliced.json", ".mcp.json", ".claude/settings.json", ".claude/settings.local.json", ".cache/agents-lean.json", "library/state.json"]),
           (JOB, ["spliced.json", "library/state.json", "library/uploads/uploads.json", "library/references/demo-one/breakdown.json", FILM + "storyboard.json",
                  FILM + "cues.json", FILM + "sound.json", FILM + "assets.json", FILM + "Film.tsx", "videos/plan/film.json", "videos/plan/cut.json", "videos/page/review.json",
                  "remotion/package.json", "remotion/package-lock.json", ".cache/npm-install.json", "profiles/acme/profile.json", "profiles/acme/PROFILE.md",
                  "profiles/acme/motion.json", "profiles/motions.json", "remotion/src/profiles.generated.ts"])]


class Unreadable(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.good = os.path.join(self.tmp, "good")
        shutil.copytree(support.FIXTURE, self.good)
        for name, d in {"videos/plan/film.json": {"title": "Plan", "scenes": [{"id": "a", "type": "title", "dur": 3, "title": "Hello"}]},
                        "remotion/package.json": {"dependencies": {"remotion": "4"}}, "profiles/acme/profile.json": {"name": "Acme", "default": True}}.items():
            os.makedirs(os.path.dirname(os.path.join(self.good, name)), exist_ok=True)
            with open(os.path.join(self.good, name), "w") as f:
                json.dump(d, f)
        os.makedirs(os.path.join(self.good, "videos", "page"))
        with open(os.path.join(self.good, "videos", "page", "index.html"), "w") as f:
            f.write('<div data-composition-id="main" data-width="1920" data-height="1080" data-duration="3">'
                    '<div data-composition-id="a" data-composition-src="a.html" data-start="0" data-duration="3"></div></div>')

    def start(self, code, name, root):
        """The read, in a process that is stopped if it waits: what went wrong in it, or None."""
        env = {k: v for k, v in os.environ.items() if not k.startswith("SPLICED_")}
        try:
            r = subprocess.run([sys.executable, "-c", "import sys\nsys.path.insert(0, sys.argv[1])\n" + code, support.TOOLS, name], cwd=root, timeout=WAIT,
                               env={**env, "SPLICED_PROJECT": root, "HOME": self.tmp}, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        except subprocess.TimeoutExpired:   # (from None, and only this said: its own message is the whole command)
            return "it waits"
        return None if r.returncode == 0 else (r.stderr.strip().splitlines() or ["it failed"])[-1]

    def each(self, put):
        for code, names in READ_BY:
            for name in names:
                with self.subTest(file=name, start="chat" if code is CHAT else "job"):
                    root = os.path.join(self.tmp, "p")
                    shutil.copytree(self.good, root)
                    at = os.path.join(root, name)
                    os.makedirs(os.path.dirname(at), exist_ok=True)
                    if os.path.exists(at):
                        os.remove(at)
                    put(at)
                    wrong = self.start(code, name, root)
                    shutil.rmtree(root)
                    self.assertIsNone(wrong)

    def test_whole_files_are_read(self):
        for code, _ in READ_BY:
            self.assertIsNone(self.start(code, "", self.good))

    @unittest.skipUnless(hasattr(os, "mkfifo"), "no named pipes here")
    def test_a_pipe_is_never_waited_for(self):
        self.each(os.mkfifo)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "no named pipes here")
    def test_film_status_never_waits_for_a_planned_films_page(self):
        os.mkfifo(os.path.join(self.good, "videos", "plan", "index.html"))
        self.assertIsNone(self.start("import film\nsys.argv = ['film', 'status', 'plan']\nfilm.main()", "", self.good))
        self.assertIsNone(self.start(JOB, "", self.good))

    def test_nesting_without_end(self):
        def put(at):
            with open(at, "w") as f:
                f.write('{"a":' * 200000 + "1" + "}" * 200000)
        self.each(put)

    def app(self, name, put, says):
        """The app, started on a project where `put` made `name`: what went wrong, or None. `says`: it is a list of the person's, so the
        page is told; it and the skills' record are said in the log and left as they are."""
        root = tempfile.mkdtemp(dir=self.tmp) + "/p"
        shutil.copytree(self.good, root)
        at = os.path.join(root, name)
        os.makedirs(os.path.dirname(at), exist_ok=True)
        if os.path.exists(at):
            os.remove(at)
        put(at)
        kept = not name.startswith((".cache", "library/references"))
        before = (os.stat(at).st_ino, os.stat(at).st_size, os.stat(at).st_mtime_ns)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        env = {k: v for k, v in os.environ.items() if not k.startswith("SPLICED_")}
        with open(root + ".log", "w+") as log:
            p = subprocess.Popen([sys.executable, os.path.join(support.TOOLS, "toolbox.py"), "--port", str(port), "--no-open"], cwd=root, stdin=subprocess.DEVNULL,
                                 stdout=log, stderr=log, env={**env, "SPLICED_PROJECT": root, "HOME": self.tmp, "XDG_CONFIG_HOME": self.tmp + "/config",
                                                              "SPLICED_NO_UPDATE_CHECK": "1", "DO_NOT_TRACK": "1"})
            stop = threading.Timer(2 * WAIT, p.kill)   # (the stream is kept open with blank lines: only this ends a wait on it)
            stop.start()
            try:
                hello, until = None, time.monotonic() + 2 * WAIT
                while hello is None and p.poll() is None and time.monotonic() < until:
                    c = http.client.HTTPConnection("127.0.0.1", port, timeout=WAIT)
                    try:
                        c.request("GET", "/api/events", headers={"Host": f"localhost:{port}"})
                        r = c.getresponse()

                        def told(kind):
                            while True:
                                line = r.readline()
                                if not line:
                                    raise OSError("cut")
                                if line.startswith(b"data:") and json.loads(line[5:])["type"] == kind:
                                    return json.loads(line[5:])
                        hello = told("hello")
                        after = (os.stat(at).st_ino, os.stat(at).st_size, os.stat(at).st_mtime_ns)
                        if says:   # taken away (or mended), the page hears it
                            os.remove(at)
                            hello["again"] = told("unread")["files"]
                    except (OSError, http.client.HTTPException):
                        time.sleep(.1)
                    finally:
                        c.close()
            finally:
                stop.cancel()
                p.kill()
                p.wait()
            log.seek(0)
            said = log.read()
        if hello is None:
            return "the app doesn't start"
        if hello["unread"] != ([name] if says else []):
            return f"the page is told {hello['unread']}"
        if says and hello.get("again") != []:
            return "the page isn't told it is right again"
        if kept and (name not in said or before != after):
            return "it isn't said in the log, or it was written over"

    def test_the_app_starts_and_names_the_file(self):
        def deep(at):
            with open(at, "w") as f:
                f.write('{"a":' * 200000 + "1" + "}" * 200000)
        jobs = [(name, put, name in ("library/state.json", "library/uploads/uploads.json"))
                for name in ("library/state.json", "library/uploads/uploads.json", ".claude/skills/.spliced.json", ".cache/server.json", ".cache/state.last.json",
                             ".cache/library.json", ".cache/port", "library/references/demo-one/breakdown.json", "library/references/demo-one/analysis.json")
                for put in ([os.mkfifo] if hasattr(os, "mkfifo") else []) + [deep]]
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            for (name, put, _), wrong in zip(jobs, pool.map(lambda j: self.app(*j), jobs)):
                with self.subTest(file=name, how=put.__name__):
                    self.assertIsNone(wrong)

    def damaged(self):
        """The boards' file, whole but for one thing: {what is wrong: its bytes}."""
        with open(os.path.join(self.good, "library", "state.json"), "rb") as f:
            whole = f.read()
        cut = whole.index(b"\n") + 1
        return {"a stray byte": whole.replace(b'"note": "', b'"note": "\xe9', 1), "a merge's marks": whole[:cut] + b"<<<<<<< ours\n" + whole[cut:]}

    def test_boards_that_cannot_be_read_are_never_saved_over(self):
        at = os.path.join(self.good, "library", "state.json")
        env = {**{k: v for k, v in os.environ.items() if not k.startswith("SPLICED_")}, "SPLICED_PROJECT": self.good, "SPLICED_OFFLINE": "1"}
        for what, raw in self.damaged().items():
            with self.subTest(what):
                self.assertIn(b"\xe9" if "byte" in what else b"<<<<", raw)
                with open(at, "wb") as f:
                    f.write(raw)
                r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "board.py"), "new", "Fresh"], cwd=self.good, env=env, timeout=60,
                                   stdin=subprocess.DEVNULL, capture_output=True, text=True)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("library/state.json can't be understood", r.stderr)
                self.assertNotIn("Traceback", r.stderr)
                r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1])\nimport film, paths\n"
                                    "try: film.delete_film('demo', film.load_json('none', {}), person=True)\nexcept paths.Unreadable: print('refused')", support.TOOLS],
                                   cwd=self.good, env=env, timeout=60, stdin=subprocess.DEVNULL, capture_output=True, text=True)
                self.assertEqual(r.stdout.strip(), "refused", "a film isn't deleted while its places can't be read")
                with open(at, "rb") as f:
                    self.assertEqual(f.read(), raw, "every byte is as it was")

    def test_a_films_files_that_cannot_be_read_are_never_saved_over(self):
        """A scene's status, a take, a note or a title, given while the file it goes into can't be read."""
        page = "videos/page"
        os.makedirs(os.path.join(self.good, "videos", "station"))
        with open(os.path.join(self.good, "videos", "station", "cut.json"), "w") as f:
            json.dump({"format": "32x18", "fps": 24, "scenes": [{"id": "a", "title": "A"}]}, f)
        with open(os.path.join(self.good, page, "song.wav"), "wb") as f:
            f.write(b"RIFF")
        review = b'{\n  "beats": {"a": {"review": "Keep this", "status": "changes"}},\n  "pins": []\n}\n'
        takes = b'{\n  "tracks": {"music": {"label": "Keep this", "chosen": "", "takes": []}},\n  "scenes": {"a": {"takes": []}}\n}\n'
        describe = "cut.describe = lambda *a: {'kind': 'clip', 'dur': 1.0}\n"   # (no ffprobe needed)
        cases = [(page + "/review.json", review, ["mark", "page", "a", "wip"]),
                 (page + "/takes.json", takes, ["take", "page", "music", page + "/song.wav"]),
                 (page + "/review.json", review, "film.add_pin('page', 1, 'A note')"),
                 (page + "/review.json", review, "film.update_sound_note('page', 'music', {'note': 'Louder'})"),
                 (page + "/review.json", review, "film.set_notes_mode('page', 'manual')"),
                 (page + "/review.json", review, "film.rename_film('page', 'Another title')"),
                 ("videos/station/takes.json", takes, describe + "cut.add_take(os.path.join(paths.ROOT, 'videos', 'station'), 'a', 'videos/page/song.wav')")]
        env = {**{k: v for k, v in os.environ.items() if not k.startswith("SPLICED_")}, "SPLICED_PROJECT": self.good, "SPLICED_OFFLINE": "1", "HOME": self.tmp}
        for name, whole, do in cases:
            at, n = os.path.join(self.good, name), whole.index(b"\n") + 1
            argv = [os.path.join(support.TOOLS, "film.py"), *do] if isinstance(do, list) else \
                ["-c", "import os, sys\nsys.path.insert(0, sys.argv[1])\nimport film, cut, paths\ntry:\n    " + do.replace("\n", "\n    ") + "\nexcept paths.Unreadable as e: sys.exit(str(e))", support.TOOLS]

            def run():
                return subprocess.run([sys.executable, *argv], cwd=self.good, env=env, timeout=60, stdin=subprocess.DEVNULL, capture_output=True, text=True)
            for what, raw in {"a stray byte": whole[:n] + b"\xe9" + whole[n:], "a merge's marks": whole[:n] + b"<<<<<<< ours\n" + whole[n:]}.items():
                with self.subTest(file=name, what=what, do=do):
                    with open(at, "wb") as f:
                        f.write(raw)
                    r = run()
                    self.assertNotEqual(r.returncode, 0)
                    self.assertIn(f"{name} can't be understood", r.stderr)
                    self.assertNotIn("Traceback", r.stderr)
                    with open(at, "rb") as f:
                        self.assertEqual(f.read(), raw, "every byte is as it was")
            with self.subTest(file=name, what="whole", do=do):
                with open(at, "wb") as f:
                    f.write(whole)
                r = run()
                self.assertEqual(r.returncode, 0, r.stderr)
                with open(at, "rb") as f:
                    now = f.read()
                self.assertNotEqual(now, whole)
                self.assertIn(b"Keep this", now)

    def test_the_reader(self):
        import readfile
        at = os.path.join(self.tmp, "a.json")
        with open(at, "wb") as f:
            f.write(b'{"a":\r\n "b"}')
        self.assertEqual(readfile.read_json(at), {"a": "b"})
        self.assertEqual(readfile.read_text(at), '{"a":\n "b"}')
        with self.assertRaisesRegex(ValueError, "bigger"):
            readfile.read_text(at, 5)
        with self.assertRaisesRegex(ValueError, "plain file"):
            readfile.read_text(self.tmp)
        with tempfile.TemporaryDirectory(dir="/tmp") as short, socket.socket(socket.AF_UNIX) as s:   # (a socket's path has to be short; gone however this ends)
            s.bind(os.path.join(short, "s"))
            with self.assertRaisesRegex(ValueError, "plain file"):
                readfile.read_text(os.path.join(short, "s"))
        with self.assertRaises(FileNotFoundError):
            readfile.read_json(at + ".none")


if __name__ == "__main__":
    unittest.main()

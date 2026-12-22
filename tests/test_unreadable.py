"""A file of the project that can't be read (not a plain file, nested without end, far too big) is like one with bad JSON in it: what
a chat or a film job starts with goes on without it. Each read runs in a process of its own that is stopped after a while, so a
reader that waits again fails its test and never holds up the others."""
import json, os, shutil, subprocess, sys, tempfile, unittest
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
        import socket
        sock = os.path.join(tempfile.mkdtemp(dir="/tmp"), "s")   # (a socket's path has to be short)
        self.addCleanup(shutil.rmtree, os.path.dirname(sock), ignore_errors=True)
        with socket.socket(socket.AF_UNIX) as s:
            s.bind(sock)
            with self.assertRaisesRegex(ValueError, "plain file"):
                readfile.read_text(sock)
        with self.assertRaises(FileNotFoundError):
            readfile.read_json(at + ".none")


if __name__ == "__main__":
    unittest.main()

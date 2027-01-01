"""A film's sound_events.py runs in a process of its own (spliced/soundevents.py): the documented script and the ways people vary it work
unedited, its answer is looked at before it is used, and on a Mac it runs inside a lock. A stand-in for macOS's sandbox says what the lock
is given; the lock itself is tried on a Mac."""
import json, math, os, shutil, stat, subprocess, sys, tempfile, unittest

import support

sys.path.insert(0, support.TOOLS)
import maclock, soundevents  # noqa: E402

KINDS = {"click", "key", "space", "tick", "pop"}
# the example in the kit's SOUND.md, section 5, with the cues it reads
CUES = {"scenes": {"workspace": [0.0, 2.0], "project": {"start": 2.0}}, "beat": {"workspace": {"save": 0.5, "name": [0.2, 10]}, "project": {"ticks": [0.25, 0.75]}}}
NOTE = "remotion/public/films/demo/audio/fx/note-B5.wav"
DOCUMENTED = f"""
def events(C, E):
    B = C["beat"]
    E.one("save", "click Save", "click", "workspace", B["workspace"]["save"])
    E.typing("name", "A b", "workspace", *B["workspace"]["name"])
    E.many("ticks", "deliverables ticked", "project", [(x, "tick") for x in B["project"]["ticks"]])
    E.file("joy", "a note as joy paints in", "{NOTE}", None, 24.54, gain=0.3)
"""
# asks for the film's sounds as soundkit does, and says what came back. `lock`: a folder with a stand-in for macOS's sandbox, or "real"
ASKS = """
import json, os, sys
tools, folder, lock, home = sys.argv[1:5]
sys.argv = sys.argv[:1]; sys.path.insert(0, tools)
import maclock, soundevents, writefile
maclock.here = lambda: bool(lock)
if home: writefile.rooms = lambda: home
if lock and lock != "real":
    maclock.SANDBOX, maclock.spelled = os.path.join(lock, "sandbox-exec"), os.path.realpath
    maclock.inside = lambda: os.path.exists(os.path.join(lock, "nested"))
try:
    with open(os.path.join(folder, "cues.json")) as f: cues = json.load(f)
    print("ANSWER " + json.dumps(soundevents.checked(soundevents.ask(folder, cues), {'click', 'key', 'space', 'tick', 'pop'})))
except soundevents.No as e:
    print("NO " + str(e))
"""
SANDBOX = """#!{python}
import json, os, sys
a, at = sys.argv[1:], {at!r}
if a[-1] == "/usr/bin/true":   # (the lock tried on nothing: nested or broken, none can be put on; old, not this one)
    sys.exit(1 if os.path.exists(at + "/nested") or os.path.exists(at + "/broken") or os.path.exists(at + "/old") and "-f" in a else 0)
i = a.index("-f")
with open(at + "/ran.json", "w") as f:
    json.dump({{"params": dict(x.split("=", 1) for x in a[1:i:2]), "profile": a[i + 1], "env": dict(os.environ)}}, f)
os.execv(a[i + 2], a[i + 2:])
"""


class Asked(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(support.project(self))
        self.film = os.path.join(self.root, "remotion", "src", "films", "demo")
        self.at = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.at, ignore_errors=True)
        os.mkdir(os.path.join(self.at, "rooms"), 0o700)
        with open(os.path.join(self.film, "cues.json"), "w") as f:
            json.dump(CUES, f)

    def standin(self):
        p = os.path.join(self.at, "sandbox-exec")
        with open(p, "w") as f:
            f.write(SANDBOX.format(python=sys.executable, at=self.at))
        os.chmod(p, stat.S_IRWXU)
        return self.at

    def ask(self, script, lock="", before=(), **more):
        if script is not None:
            with open(os.path.join(self.film, "sound_events.py"), "w") as f:
                f.write(script)
        env = {**{k: v for k, v in os.environ.items() if not k.startswith("SPLICED_")}, "SPLICED_PROJECT": self.root, "ACME_KEY": "words", **more}
        env["PYTHONDONTWRITEBYTECODE"] = "1"   # (two scripts of one length, written in the same second, would pass for one another)
        r = subprocess.run([*before, sys.executable, "-c", ASKS, support.TOOLS, self.film, lock, os.path.join(self.at, "rooms") if lock else ""],
                           env=env, cwd=self.root, capture_output=True, text=True, timeout=100)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        last = r.stdout.rstrip().splitlines()[-1]
        kind, _, said = last.partition(" ")
        return (json.loads(said) if kind == "ANSWER" else said), r.stdout + r.stderr


class Script(Asked):
    WANT = [["save", "click Save", [[0.5, "click"]]], ["name", "typing: A b", [[0.2, "key"], [0.3, "space"], [0.4, "key"]]],
            ["ticks", "deliverables ticked", [[2.25, "tick"], [2.75, "tick"]]]]

    def same(self, got, want):
        self.assertEqual([[i, n, [k for _, k in h]] for i, n, h in got], [[i, n, [k for _, k in h]] for i, n, h in want])
        for (_, _, a), (_, _, b) in zip(got, want):
            for (x, _), (y, _) in zip(a, b):
                self.assertAlmostEqual(x, y)

    def test_the_documented_script_works_with_the_lock_and_without(self):
        for lock in ("", self.standin()):
            with self.subTest(lock=bool(lock)):
                (events, files, levels), _ = self.ask(DOCUMENTED, lock)
                self.same(events, self.WANT)
                self.assertEqual(files, [{"id": "sfx-joy", "lane": "sfx", "name": "a note as joy paints in", "file": NOTE, "start": 24.54, "offset": 0.0, "gain": 0.3}])
                self.assertEqual(levels, {})

    def test_what_it_prints_is_shown_and_is_not_its_answer(self):
        (events, _, levels), out = self.ask("""
import os, sys
print('{"events": [], "files": [], "levels": {}}')
print("to the other one", file=sys.stderr)
LEVELS = {"click": (-20, 4000)}
def events(C, E):
    os.write(1, b"ANSWER no\\n")
    E.one("click Save", "with a space", "click", None, 1)
    E.one(7, "a number", "tick", None, 2)
""")
        self.assertEqual(([e[0] for e in events], levels), (["click Save", "7"], {"click": [-20, 4000]}))
        self.assertIn("to the other one", out)

    def test_it_may_read_its_own_film_and_import_what_spliced_has(self):
        (events, _, _), _ = self.ask("""
import json, os
import soundevents
HERE = os.path.dirname(os.path.abspath(__file__))
def events(C, E):
    n = len(json.load(open(os.path.join(HERE, "storyboard.json")))["beats"])
    E.many("beats", "one a beat", None, [(x, "pop") for x in range(n)])
""")
        self.assertEqual(len(events[0][2]), 3)

    def test_one_that_stops_or_says_nothing_of_use(self):
        for script, said in ((None, "has no sound_events.py"), ("def events(C, E):\n    raise ValueError('words')\n", "stopped before it was done"), ("import sys; sys.exit(3)", "stopped before it was done"),
                             ("import os; os._exit(0)", "couldn't be read"), ("def events(C, E):\n    E.ev.append(('a', 'b', object()))\n", "stopped before it was done"),
                             ("def events(C, E):\n    E.ev.append(('a', 'b', [(1, 2, 3)]))\n", "isn't a number of seconds")):
            with self.subTest(script=script):
                got, _ = self.ask(script)
                self.assertIn(said, got)
                self.assertIn("Nothing was changed", got)

    def test_it_names_what_the_script_lacked(self):
        away = "def events(C, E):\n    raise PermissionError(1, 'Operation not permitted', '/Volumes/Acme/\\nbell.wav')\n"
        for script, said in (("import acme_sounds", "needs the package acme_sounds"), ("import acme.sounds", "needs the package acme,"), (away, "can't open /Volumes/Acme/ bell.wav. "),
                             ("def events(C, E):\n    raise ValueError('no such note')\n", "(ValueError: no such note)"), ("raise ValueError('x' * 9000)", "x" * 200)):
            for lock in (None, self.standin()):
                with self.subTest(script=script[:60], lock=bool(lock)):
                    got, _ = self.ask(script, lock) if lock else self.ask(script)
                    self.assertIn(said, got)
                    self.assertIn("Nothing was changed", got)
                    self.assertLess(len(got), 700)
                    self.assertEqual("On a Mac" in got, bool(lock) and "package" not in got)

    def test_what_the_lock_is_given(self):
        self.ask(DOCUMENTED, self.standin())
        with open(os.path.join(self.at, "ran.json")) as f:
            ran = json.load(f)
        room = ran["params"].pop("ROOM")
        self.assertEqual(os.path.dirname(room), os.path.join(self.at, "rooms"))
        self.assertFalse(os.path.exists(room), "gone when it has ended")
        py = os.path.realpath(sys.base_prefix)
        self.assertEqual({k: ran["params"][k] for k in ("PROJECT", "TOOLS", "PACKAGES", "PYTHON", "RUNS")},
                         {"PROJECT": self.root, "TOOLS": os.path.realpath(support.TOOLS), "PACKAGES": os.path.realpath(sys.prefix), "PYTHON": py, "RUNS": os.path.realpath(sys.executable)})
        self.assertIn(ran["params"]["RUNS_APP"], (ran["params"]["RUNS"], os.path.join(py, "Resources", "Python.app", "Contents", "MacOS", "Python")))
        self.assertEqual(ran["profile"], soundevents.PROFILE)
        self.assertNotIn("ACME_KEY", ran["env"], "nothing of the person's environment goes along")
        self.assertTrue(all(ran["env"][k].startswith(room + os.sep) for k in ("HOME", "TMPDIR", "XDG_CACHE_HOME", "NUMBA_CACHE_DIR")))

    def test_no_lock_no_run(self):
        lock, ran = self.standin(), os.path.join(self.at, "ran.json")
        for name, said in (("broken", soundevents.NO_LOCK), ("old", soundevents.OLD_MAC)):
            with self.subTest(name):
                open(os.path.join(self.at, name), "w").close()
                got, _ = self.ask(DOCUMENTED, lock)
                os.remove(os.path.join(self.at, name))
                self.assertEqual((got, os.path.exists(ran)), (said, False))

    def test_in_a_sandbox_already_it_runs_in_place_and_says_so(self):
        lock = self.standin()
        open(os.path.join(lock, "nested"), "w").close()
        got, out = self.ask(DOCUMENTED, lock)
        self.assertEqual(got, self.ask(DOCUMENTED)[0])
        self.assertIn(soundevents.IN_PLACE, out)
        self.assertFalse(os.path.exists(os.path.join(lock, "ran.json")), "no lock was put on")
        got, out = self.ask("raise ValueError", lock)
        self.assertNotIn("it can read this project only", got, "never said to be locked in")

    def test_what_a_tool_or_the_app_starts_never_runs_in_place(self):
        lock = self.standin()
        for by in ("tool", "app"):
            with self.subTest(by):
                self.assertIsInstance(self.ask(DOCUMENTED, lock, SPLICED_STARTED_BY=by)[0], list, "locked in, as ever")
                open(os.path.join(lock, "nested"), "w").close()
                got, out = self.ask("print('it ran')", lock, SPLICED_STARTED_BY=by)
                os.remove(os.path.join(lock, "nested"))
                self.assertEqual(got, soundevents.FOR_ANOTHER)
                self.assertNotIn("it ran", out)

    def test_the_tools_and_the_app_say_that_they_started_it(self):
        r = subprocess.run([sys.executable, "-c", """
import json, os, subprocess, sys
sys.path.insert(0, sys.argv.pop())
import mcp_server, runners, toolbox
seen, real = [], subprocess.run
def run(*a, env=None, **k):
    seen.append(env.get("SPLICED_STARTED_BY"))
    return subprocess.CompletedProcess(a, 0, "", "")
subprocess.run = run
mcp_server.run("soundkit", "sfx", "demo"); toolbox.cli("soundkit", "sfx", "demo")
os.environ["SPLICED_STARTED_BY"] = "app"
print(json.dumps([seen, runners.environment().get("SPLICED_STARTED_BY")]))
""", support.TOOLS], env={**{k: v for k, v in os.environ.items() if not k.startswith("SPLICED_")}, "SPLICED_PROJECT": self.root}, cwd=self.root, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout.splitlines()[-1]), [["tool", "app"], None], "a session's own commands are its own")


class Answer(unittest.TestCase):
    def given(self, **more):
        return {"events": [["a", "b", [[1, "click"]]]], "files": [], "levels": {}, **more}

    def no(self, said, **more):
        with self.assertRaises(soundevents.No) as e:
            soundevents.checked(self.given(**more), KINDS)
        self.assertIn(said, str(e.exception))
        self.assertIn("Nothing was changed", str(e.exception))

    def test_an_id_is_a_files_name(self):
        for ok in ("click Save", "höger", "a:b", "x" * 200, 7):
            soundevents.checked(self.given(events=[[ok, "b", [[1, "click"]]]]), KINDS)
        for bad in ("../a", "a/b", "a\\b", "", ".a", "..", "a\nb", "a\0b", "x" * 201, None, 1.5, ["a"]):
            with self.subTest(bad):
                self.no("whose id can't be a file's name", events=[[bad, "b", [[1, "click"]]]])

    def test_times_kinds_and_levels(self):
        for t in (math.nan, math.inf, "1", None, True, 1e9):
            with self.subTest(t):
                self.no("isn't a number of seconds", events=[["a", "b", [[t, "click"]]]])
        self.no("a kind the kit doesn't have", events=[["a", "b", [[1, "gong"]]]])
        self.no("with no hits", events=[["a", "b", []]])
        self.no("longer than", events=[["a", "b", [[0, "click"], [9000, "click"]]]])
        for v in ([1], [math.nan, 400], ["loud", 400], [-20, 0], 3):
            with self.subTest(v):
                self.no("has a level", levels={"click": v})

    def test_how_much_it_may_say(self):
        self.no("more than 5000 events", events=[["a", "b", [[1, "click"]]]] * 5001)
        self.no("more than 200000 hits", events=[["a", "b", [[1, "click"]] * 200001]])

    def test_what_is_no_list_of_sounds(self):
        for said in (None, [], {}, {"events": {}, "files": [], "levels": {}}):
            with self.subTest(said), self.assertRaises(soundevents.No):
                soundevents.checked(said, KINDS)


class OwnSounds(Asked):
    def places(self, path, out="ANSWER"):
        got, _ = self.ask(f"def events(C, E):\n    E.file('a', 'b', {path!r}, None, 1)\n")
        return isinstance(got, list)

    def test_a_sound_in_the_project_and_in_a_folder_the_person_linked_in(self):
        os.symlink(self.at, os.path.join(self.root, "linked"))
        for path, yes in ((NOTE, True), ("linked/a.wav", True), ("../a.wav", False), (os.path.join(self.at, "a.wav"), False), (".cache/a.wav", False), (".env", False), ("spliced.json", False), ("", False)):
            with self.subTest(path):
                self.assertEqual(self.places(path), yes)


@unittest.skipUnless(maclock.here(), "the lock is macOS's own")
class Lock(Asked):
    """The real lock, with the Python the tests run on."""
    TRY = """
import os, socket, subprocess
def can(f):
    try: f(); return True
    except Exception: return False
HERE = os.path.dirname(os.path.abspath(__file__))
def events(C, E):
    for name, f in (("project", lambda: open(os.path.join(HERE, "cues.json")).read()), ("room", lambda: open(os.path.join(os.environ["TMPDIR"], "a"), "w").write("a")),
                    ("env", lambda: open({env!r}).read()), ("other", lambda: open({other!r}).read()), ("beside", lambda: open(os.path.join(HERE, "new"), "w").close()),
                    ("itself", lambda: open(__file__, "a").close()), ("program", lambda: subprocess.run(["/bin/ls"], check=True)),
                    ("web", lambda: socket.create_connection(("127.0.0.1", {port}), 2).close()), ("link", lambda: os.symlink(HERE, os.path.join(os.environ["TMPDIR"], "l")))):
        E.one(name, "yes" if can(f) else "no", "tick", None, 1)
"""

    def test_what_it_may_do(self):
        import socket
        with open(os.path.join(self.at, "secret"), "w") as f:
            f.write("x")
        with socket.create_server(("127.0.0.1", 0)) as s:
            got, out = self.ask(self.TRY.format(env=os.path.join(self.root, ".env"), other=os.path.join(self.at, "secret"), port=s.getsockname()[1]), "real")
        self.assertIsInstance(got, list, out)
        self.assertEqual({i: n for i, n, _ in got[0]}, {"project": "yes", "room": "yes", "env": "no", "other": "no", "beside": "no", "itself": "no", "program": "no", "web": "no", "link": "no"})
        self.assertFalse(os.path.exists(os.path.join(self.film, "new")))

    def test_a_file_outside_the_project_is_named(self):
        secret = os.path.join(self.at, "secret")
        with open(secret, "w") as f:
            f.write("x")
        got, _ = self.ask(f"def events(C, E):\n    open({secret!r})\n", "real")
        self.assertIn(f"can't open {secret}. On a Mac it reads this project only", got)

    def test_the_documented_script_says_the_same_as_without(self):
        self.assertEqual(self.ask(DOCUMENTED, "real")[0], self.ask(DOCUMENTED)[0])

    def test_inside_another_sandbox_it_has_that_ones_limits(self):
        """macOS says where a process is; what the caller may not do, the script may not do either."""
        self.assertFalse(maclock.inside())
        beside = os.path.join(self.film, "new")
        rules = f'(version 1)(allow default)(deny file-write* (literal "{beside}"))'
        got, out = self.ask(self.TRY.format(env=os.path.join(self.root, ".env"), other="/none", port=9), "real", before=(maclock.SANDBOX, "-p", rules), TMPDIR=self.at)
        self.assertIsInstance(got, list, out)
        self.assertIn(soundevents.IN_PLACE, out)
        said = {i: n for i, n, _ in got[0]}
        self.assertEqual((said["beside"], said["program"]), ("no", "yes"))
        got, _ = self.ask(DOCUMENTED, "real", before=(maclock.SANDBOX, "-p", rules), SPLICED_STARTED_BY="tool")
        self.assertEqual(got, soundevents.FOR_ANOTHER)


if __name__ == "__main__":
    unittest.main()

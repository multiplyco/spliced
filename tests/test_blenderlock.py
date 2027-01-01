"""Blender is started inside a lock on a Mac, and for an AI only when the person's switch is on (spliced/blenderlock.py). Blender is never
started here, nor looked for: a stand-in is, by stand-ins for macOS's own programs. What the lock's text lets a program do to files is
tried on a Mac with macOS's own small ones (cat, touch, ln, mkdir)."""
import http.client, json, os, shutil, socket, stat, subprocess, sys, tempfile, time, unittest

import support

sys.path.insert(0, support.TOOLS)
import blenderlock, person  # noqa: E402

STANDIN = os.path.join(support.HERE, "blender_standin", "blender")
SEAM = os.path.join(support.HERE, "blender_locked")
# Writes down what it was given, then starts the stand-in for Blender with what comes after the lock's own arguments
SANDBOX = f"""#!{sys.executable}
import json, os, sys
a = sys.argv[1:]
is_ = lambda n: os.path.exists(os.path.join({{at!r}}, n))
if a[-1] == "/usr/bin/true":   # (the lock tried on nothing: nested, none can be put on; old, not this one)
    sys.exit(1 if is_("nested") or is_("old") and "-f" in a else 0)
i = a.index("-f")
with open(os.path.join({{at!r}}, "ran.json"), "w") as f:
    json.dump({{{{"params": dict(x.split("=", 1) for x in a[1:i:2]), "profile": a[i + 1], "program": a[i + 2], "args": a[i + 3:], "env": dict(os.environ)}}}}, f)
os.execv(sys.executable, [sys.executable, {STANDIN!r}, *a[i + 3:]])
"""


def program(path, text):
    with open(path, "w") as f:
        f.write(text)
    os.chmod(path, stat.S_IRWXU)


class Render(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(support.project(self))
        self.at = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.at)
        os.makedirs(os.path.join(self.at, "Blender.app", "Contents", "MacOS"))
        program(os.path.join(self.at, "Blender.app", "Contents", "MacOS", "Blender"), "#!/bin/sh\nexit 9\n")
        program(os.path.join(self.at, "sandbox-exec"), SANDBOX.format(at=self.at))
        program(os.path.join(self.at, "codesign"), f"#!/bin/sh\necho \"$@\" >> '{self.at}/checked'\ntest ! -e '{self.at}/changed'\n")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_", "STANDIN_"))}
        self.env.update(SPLICED_PROJECT=self.root, SPLICED_BLENDER="/not/this/one", SPLICED_NO_CAFFEINATE="1",
                        SPLICED_NO_UPDATE_CHECK="1", STANDIN_LOCK=self.at, HOME=self.at, XDG_CONFIG_HOME=os.path.join(self.at, ".config"))
        self.env.pop("XDG_CACHE_HOME", None)
        self.env.update(TESTS_RUN=str(os.getpid()), TESTS_ACCOUNT=self.at, PYTHONPATH=os.pathsep.join((support.TOOLS, SEAM)))
        self.ai = os.path.join(self.at, "claude")
        program(self.ai, support.AN_AI)
        self.film("new", "station", "--cut", "--title", "The station", "--format", "32x18", "--fps", "24")
        self.film("cut", "station", "hall", "--title", "Hall")
        os.makedirs(os.path.join(self.root, "assets"))
        with open(os.path.join(self.root, "assets", "hall.blend"), "w") as f:
            f.write("one")
        self.film("cut", "station", "hall", "--blend", "assets/hall.blend", "--frames", "1-2")

    def film(self, *args, ok=True, env=None, under=(), **kw):
        r = subprocess.run([*under, sys.executable, os.path.join(support.TOOLS, "cli.py"), "film", *args], env={**self.env, **(env or {})}, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=60, **kw)
        if ok:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def render(self, env=None, ok=True, **kw):
        return self.film("render", "station", "--no-assemble", ok=ok, env=env, **kw)

    def ran(self):
        try:
            with open(os.path.join(self.at, "ran.json")) as f:
                return json.load(f)
        except OSError:
            return None

    def refused(self, said, env=None, **kw):
        r = self.render(env, ok=False, **kw)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(said, r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIsNone(self.ran(), "Blender was never started")

    ON = {"STANDIN_SWITCH": "blender"}

    def test_an_ai_needs_the_persons_switch(self):
        self.refused(blenderlock.OFF)
        self.refused(blenderlock.OFF, {"STANDIN_SWITCH": "another"})
        r = self.film("render", "station", "--no-assemble", "--background", ok=False)
        self.assertIn(blenderlock.OFF, r.stderr, "said at once, not in a log")
        self.assertIn("hall: take t1, 2 frames", self.render(self.ON).stdout)
        self.assertNotIn("Blender is off", self.render().stdout, "and with nothing left to render nobody asks")

    def limit(self, name, off):
        """The person's own limits, as Settings, AI models keeps them."""
        r = subprocess.run([sys.executable, "-c", f"import limits; limits.choose({name!r}, {off})"], env=self.env, cwd=self.root, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_an_ai_that_may_run_any_program_needs_no_switch_and_has_the_same_lock(self):
        self.limit("web", True)
        self.refused(blenderlock.OFF)
        self.limit("fence", True)
        self.render()
        ran = self.ran()
        self.assertEqual((ran["profile"], ran["params"]["PROJECT"], "--closed" in ran["args"]), (blenderlock.PROFILE, self.root, True))
        os.remove(os.path.join(self.at, "ran.json"))
        with open(os.path.join(self.root, "assets", "hall.blend"), "a") as f:
            f.write("more")
        self.limit("fence", False)
        self.refused(blenderlock.OFF)

    def test_the_lock_it_is_started_in(self):
        self.render(self.ON)
        ran, take = self.ran(), os.path.join(self.root, "videos", "station", "takes", "hall", "t1")
        p = ran["params"]
        self.assertEqual((ran["profile"], ran["program"]), (blenderlock.PROFILE, os.path.join(self.at, "Blender.app", "Contents", "MacOS", "Blender")))
        self.assertEqual({k: p[k] for k in ("PROJECT", "TAKE", "TOOLS", "BLENDER", "GPU")},
                         {"PROJECT": self.root, "TAKE": take, "TOOLS": os.path.realpath(support.TOOLS), "BLENDER": ran["program"], "GPU": os.path.join(self.at, "gpu")})
        self.assertFalse(os.path.exists(p["ROOM"]), "the room is gone with the render")
        self.assertFalse(p["ROOM"].startswith(self.root))
        self.assertIn("--closed", ran["args"])
        self.assertLess(ran["args"].index("--disable-autoexec"), ran["args"].index(os.path.join(self.root, "assets", "hall.blend")))
        self.assertEqual({k for k in ran["env"] if k.startswith(("SPLICED_", "STANDIN_", "XDG_", "PYTHONPATH"))}, set(), "nothing of whoever asked goes in")
        for k in ("HOME", "TMPDIR", "BLENDER_USER_CONFIG", "BLENDER_USER_SCRIPTS"):
            self.assertTrue(ran["env"][k].startswith(p["ROOM"] + os.sep), k)

    def test_no_lock_and_no_official_blender_is_no_render(self):
        for name, said in (("nested", blenderlock.NO_LOCK), ("changed", blenderlock.UNSIGNED)):
            open(os.path.join(self.at, name), "w").close()
            self.refused(said, self.ON)
            os.remove(os.path.join(self.at, name))
        os.rename(os.path.join(self.at, "Blender.app"), os.path.join(self.at, "Gone.app"))
        self.refused(blenderlock.MISSING, self.ON)

    def test_its_signature_is_checked_each_time(self):
        for n in (1, 2):
            self.render(self.ON)
            with open(os.path.join(self.root, "assets", "hall.blend"), "a") as f:
                f.write("more")
            with open(os.path.join(self.at, "checked")) as f:
                checks = f.read().splitlines()
            self.assertEqual(len(checks), n)
        self.assertIn("--verify --strict -R=" + blenderlock.SIGNED, checks[0])

    def test_the_persons_own_render_needs_no_switch_and_has_the_same_lock(self):
        with person.passing("station") as how:
            self.render(how["env"], pass_fds=how["pass_fds"])
        self.assertIn("--closed", self.ran()["args"])

    def test_the_persons_word_reaches_a_render_in_the_background(self):
        with person.passing("station") as how:
            self.film("render", "station", "--no-assemble", "--background", env={**how["env"], "SPLICED_RENDER_HERE": "1"}, pass_fds=how["pass_fds"])
        until = time.time() + 40
        while "exit" not in (self.job() or {}) and time.time() < until:
            time.sleep(0.1)
        self.assertEqual((self.job() or {}).get("exit"), 0)
        self.assertIsNotNone(self.ran())

    def app(self, **env):
        """This project's app, running: its port."""
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        p = subprocess.Popen([*support.as_person("toolbox.py"), "--port", str(port), "--no-open"], env={**self.env, **env}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(p.wait, 15)
        self.addCleanup(p.terminate)
        until = time.time() + 30
        while time.time() < until:
            try:
                socket.create_connection(("127.0.0.1", port), 1).close()
                if os.path.isfile(os.path.join(self.root, ".cache", "server.json")):
                    return port
            except OSError:
                pass
            time.sleep(0.1)
        self.fail("the app didn't start")

    def args(self):
        return (self.job() or {}).get("args")

    def test_an_ais_test_frames_are_rendered_by_the_app_and_waited_for(self):
        self.app(**self.ON)
        # (nothing in the command's own environment says yes: what renders is the app's)
        r = self.film("render", "station", "--test", "--beat", "hall", env=self.ON, under=[self.ai])
        self.assertIn("the app started the render", r.stdout)
        self.assertIn("s a frame on the test frames", r.stdout, "what the render said is said here")
        self.assertEqual((self.job()["exit"], self.args()[self.args().index("--beat"):]), (0, ["--beat", "hall", "--test"]))
        self.assertEqual(self.ran()["params"]["PROJECT"], self.root, "in the same lock")
        self.assertFalse(os.path.isdir(os.path.join(self.root, "videos", "station", "renders")), "and no film is put together")
        seen = subprocess.run([sys.executable, "-c", "import cut, film; print(bool(cut.test_take(film._hf_known('station'), 'hall')))"], env=self.env, cwd=self.root, capture_output=True, text=True, timeout=30)
        self.assertEqual(seen.stdout.strip(), "True", "and `film sheet` has them to show: " + seen.stderr[-300:])
        os.remove(os.path.join(self.at, "ran.json"))
        r = self.film("render", "station", "--no-assemble", "--note", "--a try", env=self.ON, under=[self.ai])
        self.assertIn("now in the cut", r.stdout)
        self.assertEqual([self.args()[self.args().index("--note") + 1], "--no-assemble" in self.args()], ["--a try", True])

    def test_a_render_that_fails_in_the_app_fails_here(self):
        self.app(**self.ON)
        open(os.path.join(self.at, "changed"), "w").close()
        r = self.film("render", "station", "--test", ok=False, env=self.ON, under=[self.ai])
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(blenderlock.UNSIGNED, r.stdout)
        self.assertIn("the render failed", r.stderr)
        self.assertNotIn("Traceback", r.stdout + r.stderr)

    def test_the_app_asks_for_the_switch_itself(self):
        self.app()   # (off there, whatever the command thinks)
        for more in ((), ("--background",)):
            r = self.film("render", "station", "--test", *more, ok=False, env=self.ON, under=[self.ai])
            self.assertNotEqual(r.returncode, 0)
            self.assertIn(blenderlock.OFF, r.stderr)
        self.assertIsNone(self.ran())

    def test_what_the_app_takes_of_a_part(self):
        port = self.app(**self.ON)
        for body in ({"test": "yes"}, {"beat": "hall,nope"}, {"beat": ["hall"]}, {"beat": "--shape"}, {"test": True, "format": "gif"}, {"assemble": False, "resolution": "720p"}, {"note": 3}):
            with self.subTest(body=body):
                c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
                c.request("POST", "/api/productions/station/render", body=json.dumps(body), headers={"Host": f"localhost:{port}"})
                self.assertEqual(c.getresponse().status, 400)
                c.close()
        self.assertIsNone(self.job())

    @unittest.skipUnless(sys.platform == "darwin", "macOS's own sandbox")
    def test_a_command_in_a_sandbox_finds_the_app(self):
        self.app(**self.ON)
        box = ["/usr/bin/sandbox-exec", "-p", "(version 1)(allow default)(deny signal)(allow signal (target same-sandbox))"]
        r = self.film("render", "station", "--test", env=self.ON, under=[*box, self.ai])
        self.assertIn("the app started the render", r.stdout)
        self.assertIn("s a frame on the test frames", r.stdout)

    def test_the_apps_export_is_the_persons_only_from_their_own_page(self):
        port = self.app()

        def export(**headers):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
            try:
                c.request("POST", "/api/productions/station/render", body="{}", headers={"Host": f"localhost:{port}", **headers})
                r = c.getresponse()
                return r.status, json.loads(r.read())
            finally:
                c.close()
        until = time.time() + 30
        while True:
            try:
                status, said = export()   # (a command's: no page sent it)
                break
            except OSError:
                if time.time() > until:
                    raise
                time.sleep(0.1)
        self.assertEqual((status, blenderlock.OFF in said.get("error", "")), (409, True), said)
        self.assertIsNone(self.ran())
        status, said = export(Origin=f"http://localhost:{port}")
        self.assertEqual(status, 200, said)
        until = time.time() + 30
        while not self.ran() and time.time() < until:
            time.sleep(0.1)
        self.assertIsNotNone(self.ran())
        while "exit" not in (self.job() or {}) and time.time() < until:
            time.sleep(0.1)

    def job(self):
        try:
            with open(os.path.join(self.root, ".cache", "renders", "station.json")) as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def test_what_isnt_the_persons_word(self):
        self.refused(blenderlock.OFF, {person.ASKED: "1"})
        self.refused(blenderlock.OFF, {person.ASKED: "yes"})
        with person.passing("another") as how:
            self.refused(blenderlock.OFF, how["env"], pass_fds=how["pass_fds"])
        with tempfile.TemporaryFile() as f:
            f.write(b"person:station")
            f.seek(0)
            self.refused(blenderlock.OFF, {person.ASKED: str(f.fileno())}, pass_fds=(f.fileno(),))
        r, w = os.pipe()   # (a pipe nobody writes in keeps no render waiting)
        self.addCleanup(os.close, r)
        self.addCleanup(os.close, w)
        self.refused(blenderlock.OFF, {person.ASKED: str(r)}, pass_fds=(r,))

    # An AI's own word: whatever it is said through, it says who made it
    PIPE = "r, w = os.pipe(); os.write(w, b'person:station')"
    PAIR = "w, s = socket.socketpair(); w.sendall(b'person:station'); r = s.detach()"

    def forged(self, how, said, under, then="sys.exit(subprocess.call(cmd, env=env, pass_fds=[r]))"):
        code = f"import os, socket, subprocess, sys\n{how}\nenv = {{**os.environ, {person.ASKED!r}: str(r)}}\ncmd = sys.argv[1:]\n{then}"
        r = self.film("render", "station", "--no-assemble", ok=False, under=[*under, sys.executable, "-c", code])
        self.assertNotIn("Traceback", r.stderr)
        self.assertIsNone(self.ran(), "Blender was never started")
        self.assertIn(said, r.stderr)

    def test_an_ai_cant_say_it_is_the_person(self):
        self.forged(self.PIPE, blenderlock.OFF, [self.ai])
        self.forged(self.PAIR, blenderlock.OFF, [self.ai])
        self.forged(self.PIPE, blenderlock.OFF, [])

    def test_the_word_of_one_who_is_gone_doesnt_count(self):
        out = os.path.join(self.at, "said")
        code = (f"import os, socket, subprocess, sys\nif os.fork():\n    os.wait()\n    os._exit(0)\n{self.PAIR}\nif os.fork():\n    os._exit(0)\n"   # (the one who made it ends, and is cleared away; the other goes on)
                f"import time; time.sleep(0.5)\nsubprocess.call(sys.argv[1:], env={{**os.environ, {person.ASKED!r}: str(r)}}, pass_fds=[r], stderr=open({out + '.part'!r}, 'w'))\nos.rename({out + '.part'!r}, {out!r})")
        self.film("render", "station", "--no-assemble", under=[sys.executable, "-c", code])
        until = time.time() + 40
        while not os.path.exists(out) and time.time() < until:
            time.sleep(0.1)
        with open(out) as f:
            self.assertIn(blenderlock.OFF, f.read())
        self.assertIsNone(self.ran())

    def test_an_ai_cant_open_the_lock_with_a_link(self):
        away = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, away)
        os.makedirs(os.path.join(self.root, "videos", "station", "takes"))
        os.symlink(away, os.path.join(self.root, "videos", "station", "takes", "hall"))
        for how in (self.PIPE, self.PAIR):
            self.forged(how, blenderlock.OFF, [self.ai])
        self.env.update(self.ON)
        for how in (self.PIPE, self.PAIR):
            self.forged(how, blenderlock.PLACE, [self.ai])
        self.assertEqual(os.listdir(away), [])

    def test_no_variable_chooses_whose_settings_count(self):
        """A settings file made for it turns nothing on, whichever variable points there, with an AI above the command or none to be seen."""
        account, own = os.path.join(self.at, "account"), os.path.join(self.at, "own")
        os.makedirs(account)
        there = ({"XDG_CONFIG_HOME": os.path.join(own, ".config")}, {"XDG_CONFIG_HOME": "", "HOME": own})
        for what in ("limits.choose_tool('blender', True)", "limits.choose('fence', True)"):
            shutil.rmtree(own, ignore_errors=True)
            made = subprocess.run([sys.executable, "-c", f"import limits; {what}"], env={**self.env, **there[1], "TESTS_ACCOUNT": own}, cwd=self.root, capture_output=True, text=True, timeout=30)
            self.assertEqual(made.returncode, 0, made.stderr)
            for env in there:
                for under in ([self.ai], []):
                    self.refused(blenderlock.OFF, {**env, "TESTS_ACCOUNT": account}, under=under)
            r = self.film("render", "station", "--no-assemble", "--background", ok=False, env={**env, "TESTS_ACCOUNT": account, "SPLICED_RENDER_HERE": "1"}, under=[self.ai])
            self.assertIn(blenderlock.OFF, r.stderr)
        shutil.copytree(os.path.join(own, ".config"), os.path.join(account, ".config"))   # (the same choice where the person keeps it does count)
        self.render({**there[1], "HOME": account, "TESTS_ACCOUNT": account}, under=[self.ai])
        self.assertIsNotNone(self.ran())

    def test_a_macos_that_cant_hold_it_is_said(self):
        program(os.path.join(self.at, "old"), "")
        self.refused(blenderlock.OLD_MAC, self.ON)

    def test_hosted_there_is_none(self):
        with person.passing("station") as how:
            self.refused(blenderlock.NOT_HERE, {**how["env"], **self.ON, "SPLICED_HOSTED": "1"}, pass_fds=how["pass_fds"])

    def test_a_take_kept_elsewhere_by_a_link_is_the_persons_alone(self):
        away = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, away)
        os.makedirs(os.path.join(self.root, "videos", "station", "takes"))
        os.symlink(away, os.path.join(self.root, "videos", "station", "takes", "hall"))
        self.refused(blenderlock.PLACE, self.ON)
        with person.passing("station") as how:
            self.render(how["env"], pass_fds=how["pass_fds"])
        self.assertEqual(self.ran()["params"]["TAKE"], os.path.join(away, "t1"))


class Places(unittest.TestCase):
    def setUp(self):
        self.d = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        was = blenderlock.spelled   # (its own copy of maclock's: changing maclock.spelled wouldn't reach it)
        blenderlock.spelled = os.path.realpath
        self.addCleanup(setattr, blenderlock, "spelled", was)

    def made(self, *p):
        at = os.path.join(self.d, *p)
        os.makedirs(at, exist_ok=True)
        return at

    def test_a_place_the_lock_cant_hold_is_refused(self):
        project, room = self.made("films"), self.made("room")
        take = self.made("films", "videos", "a", "takes", "s", "t1")
        self.assertEqual(blenderlock.places(project, take, room, False)["TAKE"], take)
        for p, t, r in ((project, self.made("films", ".git", "t1"), room), (project, self.made("films", ".Cache", "t1"), room), (project, take, self.made("films", "room")),
                        (project, take, project), (project, project, room), (self.made("a\nb"), self.made("a\nb", "t1"), room), (project, self.made("other"), room),
                        ("/", take, room), (os.path.expanduser("~"), take, room), (os.path.dirname(os.path.realpath(os.path.expanduser("~"))), take, room)):
            with self.subTest(project=p, take=t, room=r):
                with self.assertRaises(blenderlock.No):
                    blenderlock.places(p, t, r, False)

    @unittest.skipUnless(sys.platform == "darwin", "macOS's own per-user folder")
    def test_the_graphics_folder_is_macoss_own_for_this_person(self):
        os.environ["DIRHELPER_USER_DIR_SUFFIX"] = "elsewhere"
        self.addCleanup(os.environ.pop, "DIRHELPER_USER_DIR_SUFFIX")
        self.assertRegex(blenderlock.cache(), r"^/private/var/folders/[^/]+/[^/]+/C/org\.blenderfoundation\.blender$")

    @unittest.skipUnless(sys.platform == "darwin", "macOS's own check")
    def test_a_program_by_that_name_isnt_blender(self):
        app = self.made("Blender.app", "Contents", "MacOS")
        shutil.copy("/usr/bin/true", os.path.join(app, "Blender"))
        for whole in (True, False):
            self.assertFalse(blenderlock.signed(os.path.join(self.d, "Blender.app"), whole))


@unittest.skipUnless(sys.platform == "darwin", "macOS's own sandbox")
class Profile(unittest.TestCase):
    """The lock's text, as macOS reads it."""

    def setUp(self):
        self.d = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        self.p = {k: os.path.join(self.d, v) for k, v in (("PROJECT", 'films "å)(;'), ("ROOM", "room"), ("GPU", "gpu"), ("APP", "app"), ("TOOLS", "tools"))}
        self.p["TAKE"] = os.path.join(self.p["PROJECT"], "takes", "t1")
        for v in (*self.p.values(), os.path.join(self.p["GPU"], "com.apple.metal"), os.path.join(self.d, "other"), os.path.join(self.p["PROJECT"], ".git")):
            os.makedirs(v, exist_ok=True)
        for f in (("PROJECT", "a.png"), ("PROJECT", ".env"), ("PROJECT", ".ENV.local"), ("PROJECT", ".git/config"), ("ROOM", "mine"), ("GPU", "code")):
            with open(os.path.join(self.p[f[0]], f[1]), "w") as out:
                out.write("x")
        with open(os.path.join(self.d, "other", "secret"), "w") as out:
            out.write("x")

    def does(self, *cmd):
        lock = ["/usr/bin/sandbox-exec", *(x for k, v in {**self.p, "BLENDER": cmd[0]}.items() for x in ("-D", f"{k}={v}")), "-f", blenderlock.PROFILE]
        return subprocess.run([*lock, *cmd], capture_output=True, timeout=20).returncode == 0

    def test_what_may_be_read(self):
        P, R, O = self.p["PROJECT"], self.p["ROOM"], os.path.join(self.d, "other")
        os.symlink(os.path.join(O, "secret"), os.path.join(P, "link"))
        for path, yes in ((f"{P}/a.png", True), (f"{R}/mine", True), (f"{P}/.env", False), (f"{P}/.ENV.local", False), (f"{P}/.git/config", False), (f"{O}/secret", False),
                          (f"/System/Volumes/Data{O}/secret", False), (f"{P}/link", False)):
            with self.subTest(path=path):
                self.assertEqual(self.does("/bin/cat", path), yes)

    def test_what_may_be_written(self):
        P, R, G, O = self.p["PROJECT"], self.p["ROOM"], self.p["GPU"], os.path.join(self.d, "other")
        for path, yes in ((f"{self.p['TAKE']}/0001.png", True), (f"{R}/new", True), (f"{G}/com.apple.metal/new", True), (f"{G}/new", False), (f"{P}/new", False), (f"{O}/new", False)):
            with self.subTest(path=path):
                self.assertEqual((self.does("/usr/bin/touch", path), os.path.exists(path)), (yes, yes))

    def test_no_links_are_made(self):
        for where in (self.p["TAKE"], self.p["ROOM"], os.path.join(self.p["GPU"], "com.apple.metal")):
            for how in (["-s"], []):
                with self.subTest(where=where, how=how):
                    self.assertFalse(self.does("/bin/ln", *how, os.path.join(self.p["PROJECT"], "a.png"), os.path.join(where, "l")))
                    self.assertFalse(os.path.lexists(os.path.join(where, "l")))


if __name__ == "__main__":
    unittest.main()

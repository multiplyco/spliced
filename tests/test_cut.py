"""A film made as a cut (cut.py): scenes that each play a take (a clip or a frame folder), takes kept with what made
them, the cut in film time, the check, putting it together, and Blender scenes rendered by the queue. Blender here is
always the stand-in in tests/blender_standin (no GPU, no window), and ffmpeg runs only where it is installed."""
import json, os, shutil, struct, subprocess, sys, tempfile, unittest, zlib

import support
from test_making import HELD, HOSTED

STANDIN = os.path.join(support.HERE, "blender_standin", "blender")
SEAM = os.path.join(support.HERE, "blender_locked")   # (as off a Mac: the stand-in is started, with no lock. test_blenderlock.py has the lock)
HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def png(path, w=32, h=18):
    raw = b"".join(b"\x00" + b"\x30\x60\x90" * w for _ in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class Cut(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_", "STANDIN_"))}
        self.env.update(SPLICED_PROJECT=self.root, PYTHONPATH=os.pathsep.join((support.TOOLS, SEAM)), SPLICED_BLENDER=STANDIN, SPLICED_NO_CAFFEINATE="1",
                        SPLICED_NO_UPDATE_CHECK="1", STANDIN_SPF="0.01")
        self.d = os.path.join(self.root, "videos", "station")

    def cli(self, *args, ok=True, env=None, timeout=120):
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "film", *map(str, args)],
                           env={**self.env, **(env or {})}, capture_output=True, text=True, timeout=timeout)
        if ok:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def frames(self, rel, n, first=1, w=32, h=18):
        d = os.path.join(self.root, rel)
        os.makedirs(d, exist_ok=True)
        for k in range(first, first + n):
            png(os.path.join(d, f"{k:04d}.png"), w, h)
        return rel

    def doc(self, name="cut.json"):
        with open(os.path.join(self.d, name)) as f:
            return json.load(f)

    def py(self, code):
        r = subprocess.run([sys.executable, "-c", "import json, os, film, cut\n" + code], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout.strip().splitlines()[-1])

    def start(self):
        self.cli("new", "station", "--cut", "--title", "The station", "--format", "32x18", "--fps", "24")
        self.cli("cut", "station", "street", "--title", "Street")
        self.cli("cut", "station", "hall", "--title", "Hall", "--after", "street")

    def test_scenes_takes_and_the_cut_in_film_time(self):
        self.start()
        self.cli("take", "station", "street", self.frames("videos/station/shots/street", 48), "--model", "model-a", "--via", "codex",
                 "--tokens", "412000", "--brief", "briefs/round-1.md")
        self.cli("take", "station", "hall", self.frames("videos/station/shots/hall-1", 24), "--name", "Pass 1")
        self.cli("take", "station", "hall", self.frames("videos/station/shots/hall-2", 72), "--name", "Pass 2")
        self.assertEqual(self.doc()["scenes"][1]["take"], "t1", "a scene plays its first take until another is chosen")
        self.cli("take-use", "station", "hall", "t2")
        self.cli("cut", "station", "hall", "--out", "60f")
        self.cli("cut", "station", "arcade", "--after", "street", "--len", "2", "--prompt", "the arcade, between the street and the hall")
        tk = self.doc("takes.json")["scenes"]["street"]["takes"][0]
        self.assertEqual({k: tk[k] for k in ("id", "kind", "fps", "first", "count", "dur", "size", "brief", "by", "tokens")},
                         {"id": "t1", "kind": "frames", "fps": 24, "first": 1, "count": 48, "dur": 2.0, "size": "32x18",
                          "brief": "briefs/round-1.md", "by": {"model": "model-a", "via": "codex"}, "tokens": 412000})
        got = self.py("p = film.production('station'); print(json.dumps([p['engine'], p['duration'], [[b['id'], b['start'], b['end'], b['take'], b['gap']] for b in p['beats']],"
                      " [[x['id'], x['in'], x['out'], x['gap']] for x in p['play']]]))")
        self.assertEqual(got, ["cut", 6.5, [["street", 0.0, 2.0, "t1", False], ["arcade", 2.0, 4.0, None, True], ["hall", 4.0, 6.5, "t2", False]],
                               [["street", 0.0, 2.0, False], ["arcade", 0.0, 2.0, True], ["hall", 0.0, 2.5, False]]])
        out = self.cli("cut", "station").stdout
        self.assertIn("2. arcade  0:02.00-0:04.00  GAP (2 s): the arcade", out)
        self.assertIn("3. hall  0:04.00-0:06.50  take t2 \"Pass 2\" of 2 (frames, 0-2.5 s of 3)", out)
        listed = self.cli("takes", "station").stdout
        self.assertIn("by model-a codex  412,000 tokens", listed)
        self.cli("cut", "station", "arcade", "--drop")
        self.assertEqual([s["id"] for s in self.doc()["scenes"]], ["street", "hall"])

    def test_what_a_scene_and_a_take_may_be(self):
        self.start()
        bad = [self.cli("cut", "station", "No Spaces", ok=False), self.cli("take", "station", "street", "/etc", ok=False),
               self.cli("take", "station", "street", "videos/station", ok=False), self.cli("cut", "station", "street", "--in", "3", "--out", "2", ok=False),
               self.cli("cut", "station", "street", "--blend", "nothing.blend", ok=False)]
        for r in bad:
            self.assertNotEqual(r.returncode, 0)
            self.assertNotIn("Traceback", r.stderr, "said in a sentence")
        self.assertIn("outside the project", bad[1].stderr)
        self.assertIn("no numbered pictures", bad[2].stderr)

    def test_the_check_says_what_stops_the_cut(self):
        self.start()
        r = self.cli("check", "station", ok=False)
        self.assertIn("error street: a gap: no take yet", r.stdout)
        rel = self.frames("videos/station/shots/street", 10)
        self.cli("take", "station", "street", rel)
        self.cli("take", "station", "hall", self.frames("videos/station/shots/hall", 10, w=64, h=18))
        os.remove(os.path.join(self.root, rel, "0005.png"))
        with open(os.path.join(self.root, rel, "0010.png"), "r+b") as f:
            f.truncate(20)
        r = self.cli("check", "station", ok=False)
        self.assertIn("1 frame missing in videos/station/shots/street (first 5)", r.stdout)
        self.assertIn("the last frame (0010.png) is cut off", r.stdout)
        self.assertIn("take t1 is 64x18, the film 32x18: scaled and cropped to fill", r.stdout)

    def test_a_blender_scene_renders_goes_on_after_a_stop_and_never_twice(self):
        self.start()
        os.makedirs(os.path.join(self.root, "assets"))
        blend = os.path.join(self.root, "assets", "hall.blend")
        with open(blend, "w") as f:
            f.write("one")
        self.cli("cut", "station", "hall", "--blend", "assets/hall.blend", "--frames", "1-12")
        r = self.cli("render", "station", "--no-assemble", ok=False, env={"STANDIN_STOP_AT": "5", "STANDIN_CUT_LAST": "1"})
        self.assertIn("Blender stopped (exit 1) with 5 of 12 frames", r.stderr)
        with open(os.path.join(self.root, ".cache", "renders", "station-queue.json")) as f:
            q = json.load(f)
        self.assertEqual(q["state"], "stopped")
        r = self.cli("render", "station", "--no-assemble")
        self.assertIn("1 frame cut off by the last stop, made again", r.stdout)
        self.assertIn("hall: take t1, 12 frames", r.stdout)
        takes = self.doc("takes.json")["scenes"]["hall"]["takes"]
        self.assertEqual(len(takes), 1, "the stopped take was finished, not started again")
        self.assertNotIn("partial", takes[0])
        self.assertEqual(takes[0]["deps"], ["assets/hall.blend"], "the files the .blend links, as the render listed them")
        self.assertEqual(self.doc()["scenes"][1]["take"], "t1")
        r = self.cli("render", "station", "--no-assemble")
        self.assertIn("hall: unchanged since take t1, not rendered again", r.stdout)
        with open(blend, "w") as f:
            f.write("two")
        r = self.cli("render", "station", "--no-assemble")
        self.assertIn("hall: take t2, 12 frames", r.stdout)
        self.assertEqual(self.doc()["scenes"][1]["take"], "t2", "a new render of a scene is what it plays")
        r = self.cli("render", "station", "--beat", "hall", "--test")
        self.assertIn("hall: 0.01 s a frame on the test frames", r.stdout)
        self.assertEqual(self.doc()["scenes"][1]["take"], "t2", "test frames never become what the film plays")
        status = self.cli("render-status", "station").stdout
        self.assertIn("hall: done, take t3", status)

    def blender_scene(self):
        """The hall is made in Blender. Gives back where the stand-in writes down its arguments: no file, never started."""
        self.start()
        os.makedirs(os.path.join(self.root, "assets"))
        with open(os.path.join(self.root, "assets", "hall.blend"), "w") as f:
            f.write("one")
        self.cli("cut", "station", "hall", "--blend", "assets/hall.blend", "--frames", "1-2", timeout=30)
        return os.path.join(self.root, "standin-args.json")

    def change(self, name, fn):
        """cut.json or takes.json, changed as a file."""
        doc = self.doc(name)
        fn(doc)
        with open(os.path.join(self.d, name), "w") as f:
            json.dump(doc, f)

    def test_blender_is_told_to_run_no_script_of_the_files_and_where_to_write(self):
        args = self.blender_scene()
        self.cli("render", "station", "--no-assemble", env={"STANDIN_ARGS": args}, timeout=30)
        with open(args) as f:
            given = json.load(f)
        blend = os.path.join(os.path.realpath(self.root), "assets", "hall.blend")
        self.assertLess(given.index("--disable-autoexec"), given.index(blend), "said before the file is opened")
        self.assertFalse({"-y", "--enable-autoexec"} & set(given))
        self.assertEqual(os.path.realpath(given[given.index("--out") + 1]), os.path.join(os.path.realpath(self.d), "takes", "hall", "t1"))
        self.assertEqual(os.path.realpath(given[given.index("--project") + 1]), os.path.realpath(self.root))

    def test_a_blend_is_looked_at_again_when_it_is_rendered(self):
        args = self.blender_scene()
        away = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, away)
        other = os.path.join(away, "other.blend")
        with open(other, "w") as f:
            f.write("not the project's")
        os.symlink(other, os.path.join(self.root, "assets", "linked.blend"))
        for file, said in ((other, "outside the project"), (os.path.relpath(os.path.realpath(other), os.path.realpath(self.root)), "outside the project"),
                           ("assets/linked.blend", "outside the project"), ("assets/gone.blend", "not a .blend file in the project"),
                           ("spliced.json", "not a .blend file in the project"), (None, "names no .blend file"), (["x"], "names no .blend file"), ("a\0.blend", "names no .blend file")):
            with self.subTest(file=file):
                self.change("cut.json", lambda doc: doc["scenes"][1]["source"].update(file=file))
                r = self.cli("render", "station", "--no-assemble", ok=False, env={"STANDIN_ARGS": args}, timeout=30)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(said, r.stderr)
                self.assertNotIn("Traceback", r.stderr, "said in a sentence")
                self.assertFalse(os.path.exists(args), "Blender isn't started")

    def test_a_stopped_render_goes_on_only_in_the_films_folder(self):
        args = self.blender_scene()
        self.cli("render", "station", "--no-assemble", ok=False, env={"STANDIN_STOP_AT": "1"}, timeout=30)
        away = os.path.join(self.root, "assets", "elsewhere")
        for file in (away, "assets/elsewhere", "videos/station/../../assets/elsewhere", "videos/station"):
            with self.subTest(file=file):
                self.change("takes.json", lambda doc: doc["scenes"]["hall"]["takes"][0].update(file=file))
                r = self.cli("render", "station", "--no-assemble", ok=False, env={"STANDIN_ARGS": args}, timeout=30)
                self.assertIn("outside the film's folder", r.stderr)
                self.assertNotIn("Traceback", r.stderr, "said in a sentence")
                self.assertFalse(os.path.exists(args), "Blender isn't started")
                self.assertFalse(os.path.exists(away))

    def ffmpeg(self):
        """A stand-in for ffmpeg, first on the PATH: it writes down that it was started, and a few bytes where it was told to write.
        Gives back (the environment, the file it writes down in: no file, never started)."""
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        ran = os.path.join(d, "ran.txt")
        with open(os.path.join(d, "ffmpeg"), "w") as f:
            f.write(f"#!{sys.executable}\nimport sys\nopen({ran!r}, 'a').write(repr(sys.argv[1:]) + '\\n')\nopen(sys.argv[-1], 'wb').write(b'clip')\n")
        os.chmod(os.path.join(d, "ffmpeg"), 0o755)
        return {"PATH": d + os.pathsep + self.env.get("PATH", "")}, ran

    def refused(self, r, said, *never):
        self.assertIn(said, r.stderr + r.stdout)
        self.assertNotIn("Traceback", r.stderr, "said in a sentence")
        for p in never:
            self.assertFalse(os.path.lexists(p), p)

    def renamed(self, scene, new_scene, new_take):
        """The scene's id, and its first take's, changed in both files."""
        def cut(doc):
            s = next(x for x in doc["scenes"] if x["id"] == scene)
            s.update(id=new_scene, take=new_take)

        def takes(doc):
            doc["scenes"][new_scene] = doc["scenes"].pop(scene)
            doc["scenes"][new_scene]["takes"][0]["id"] = new_take
        self.change("cut.json", cut)
        self.change("takes.json", takes)

    def odd_ids(self, scene):
        """[(scene id, take id, what is said)] that aren't Spliced's own, and where a clip of each would go."""
        away = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, away)
        out = os.path.join(away, "x")
        up = os.path.relpath(out, os.path.join(os.path.realpath(self.d), "takes", scene))
        up_scene = os.path.relpath(out, os.path.join(os.path.realpath(self.d), "takes"))
        return [(scene, out, "is not a take id"), (scene, up, "is not a take id"), (scene, "t1/../t2", "is not a take id"), (scene, "T1", "is not a take id"),
                (scene, 1, "is not a take id"), (out, "t1", "is not a scene id"), (up_scene, "t1", "is not a scene id")], out

    def test_a_stopped_render_goes_on_only_under_spliceds_own_ids(self):
        args = self.blender_scene()
        env, ran = self.ffmpeg()
        self.cli("render", "station", "--no-assemble", ok=False, env={"STANDIN_STOP_AT": "1", **env}, timeout=30)
        was = self.doc(), self.doc("takes.json")
        cases, out = self.odd_ids("hall")
        for scene, take, said in cases:
            with self.subTest(scene=scene, take=take):
                self.change("cut.json", lambda doc: doc.update(was[0]))
                self.change("takes.json", lambda doc: doc.update(was[1]))
                self.renamed("hall", scene, take)
                r = self.cli("render", "station", "--no-assemble", ok=False, env={"STANDIN_ARGS": args, **env}, timeout=30)
                self.assertNotEqual(r.returncode, 0)
                self.refused(r, said, args, ran, out, out + ".mp4")

    def test_a_clip_for_the_app_is_made_only_under_spliceds_own_ids(self):
        self.start()
        env, ran = self.ffmpeg()
        self.cli("take", "station", "street", self.frames("videos/station/shots/street", 3), env=env, timeout=30)
        self.assertTrue(os.path.isfile(os.path.join(self.d, "takes", "street", "t1.mp4")))
        os.remove(ran)
        was = self.doc(), self.doc("takes.json")
        cases, out = self.odd_ids("street")
        for scene, take, said in cases:
            with self.subTest(scene=scene, take=take):
                self.change("cut.json", lambda doc: doc.update(was[0]))
                self.change("takes.json", lambda doc: doc.update(was[1]))
                self.renamed("street", scene, take)
                self.refused(self.cli("proxies", "station", env=env, timeout=30), said, ran, out, out + ".mp4")
                self.refused(self.cli("check", "station", ok=False, env=env, timeout=30), said, ran)
                self.assertEqual(self.py("print(json.dumps(cut.stale_proxies(os.path.join(cut.ROOT, 'videos', 'station'))))"), [], "the app starts nothing for it")

    def test_a_take_is_read_only_from_the_project(self):
        self.start()
        env, ran = self.ffmpeg()
        self.cli("take", "station", "street", self.frames("videos/station/shots/street", 3), env=env, timeout=30)
        self.cli("cut", "station", "hall", "--drop")
        os.remove(ran)
        away = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, away)
        png(os.path.join(away, "0001.png"))
        with open(os.path.join(away, "clip.mp4"), "w") as f:
            f.write("not the project's")
        os.symlink(away, os.path.join(self.root, "assets-elsewhere"))
        up = os.path.relpath(os.path.realpath(away), os.path.realpath(self.root))
        for kind, file, said in (("frames", away, "outside the project"), ("frames", up, "outside the project"), ("frames", "assets-elsewhere", "outside the project"),
                                 ("frames", None, "names no file"), ("clip", os.path.join(away, "clip.mp4"), "outside the project")):
            with self.subTest(kind=kind, file=file):
                self.change("takes.json", lambda doc: doc["scenes"]["street"]["takes"][0].update(kind=kind, file=file))
                r = self.cli("proxies", "station", env=env, timeout=30)
                if kind == "frames":
                    self.refused(r, said, ran)
                self.refused(self.cli("render", "station", ok=False, env=env, timeout=30), said, ran)

    def test_a_file_where_the_frames_go_is_said(self):
        args = self.blender_scene()
        self.cli("render", "station", "--no-assemble", ok=False, env={"STANDIN_STOP_AT": "1"}, timeout=30)
        for file in ("videos/station/cut.json", "videos/station/cut.json/t1"):
            with self.subTest(file=file):
                self.change("takes.json", lambda doc: doc["scenes"]["hall"]["takes"][0].update(file=file))
                r = self.cli("render", "station", "--no-assemble", ok=False, env={"STANDIN_ARGS": args}, timeout=30)
                self.refused(r, "there is a file in the way", args)
                self.assertNotIn("Errno", r.stderr)
                self.assertNotIn(self.root, r.stderr)

    def test_a_link_out_of_the_film_is_followed_only_where_links_may_lead_out(self):
        args = self.blender_scene()
        env, ran = self.ffmpeg()
        away = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, away)
        os.makedirs(os.path.join(self.d, "takes"))
        os.symlink(away, os.path.join(self.d, "takes", "hall"))
        for held in HELD:
            with self.subTest(held=sorted(held)):
                r = self.cli("render", "station", "--no-assemble", ok=False, env={"STANDIN_ARGS": args, **env, **held, "PYTHONPATH": os.pathsep.join((held.get("PYTHONPATH", support.TOOLS), SEAM))}, timeout=30)
                self.assertNotEqual(r.returncode, 0)
                self.refused(r, "isn't available for this film" if held is HOSTED else "outside the film's folder", args, ran)
                self.assertEqual(os.listdir(away), [])
        self.cli("render", "station", "--no-assemble", env={"STANDIN_ARGS": args, **env}, timeout=30)
        self.assertEqual(sorted(os.listdir(os.path.join(away, "t1")))[-2:], ["0001.png", "0002.png"], "a person's own link is followed")
        self.assertTrue(os.path.isfile(os.path.join(away, "t1.mp4")), "and its clip is made")

    def test_a_picture_that_leads_out_goes_into_no_clip_where_links_are_held(self):
        self.start()
        env, ran = self.ffmpeg()
        self.cli("take", "station", "street", self.frames("videos/station/shots/street", 3), env=env, timeout=30)
        os.remove(ran)
        away = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, away)
        png(os.path.join(away, "a.png"))
        os.symlink(os.path.join(away, "a.png"), os.path.join(self.d, "shots", "street", "0004.png"))
        self.refused(self.cli("proxies", "station", env={**env, **HOSTED}, timeout=30), "leads outside this project", ran)

    def test_a_blend_that_isnt_rendered_is_said_in_its_own_sentence(self):
        self.blender_scene()
        r = self.cli("render", "station", "--no-assemble", ok=False, env={"STANDIN_REFUSED": "the File Output node\n is somewhere else"}, timeout=30)
        self.assertIn("hall wasn't rendered: the File Output node is somewhere else", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertNotIn("Blender stopped", r.stderr)
        self.assertNotEqual(self.doc()["scenes"][1].get("take"), "t1", "the film doesn't play a take that was never made")
        r = self.cli("render", "station", "--no-assemble", timeout=30)
        self.assertIn("hall: take t1, 2 frames", r.stdout, "asked again, it is looked at again")

    def test_blender_starts_beside_the_blend_and_loads_no_module_from_there(self):
        self.blender_scene()
        where = os.path.join(self.root, "standin-cwd.txt")
        self.cli("render", "station", "--no-assemble", env={"STANDIN_CWD": where}, timeout=30)
        beside = os.path.join(os.path.realpath(self.root), "assets")
        with open(where) as f:
            self.assertEqual(os.path.realpath(f.read()), beside, "a file the .blend names without // is looked for from there")
        for n in ("json", "writefile", "time"):   # render.py itself, with a stand-in for Blender's own module, started there
            with open(os.path.join(beside, n + ".py"), "w") as f:
                f.write(f"open('loaded-{n}', 'w').close()\n")
        code = """
import sys, types
for n in ("json", "writefile"):
    sys.modules.pop(n, None)
sys.path[:0] = ["", ".", sys.argv[2]]
class Stop(Exception): pass
class Bpy(types.ModuleType):
    def __getattr__(self, name):
        raise Stop(name)
sys.modules["bpy"] = Bpy("bpy")
script, tools = sys.argv[1], sys.argv[3]
sys.argv = ["blender", "--", "--out", "out", "--deps", "deps", "--tools", tools]
try:
    exec(compile(open(script).read(), script, "exec"), {"__name__": "__main__"})
except Stop as e:
    assert str(e) == "context", e
    import json, writefile
    print(json.__file__, writefile.__file__, sep="\\n")
"""
        r = subprocess.run([sys.executable, "-c", code, os.path.join(support.TOOLS, "blender", "render.py"), beside, support.TOOLS],
                           cwd=beside, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([n for n in os.listdir(beside) if n.startswith("loaded-")], [])
        self.assertEqual(r.stdout.splitlines()[1], os.path.join(support.TOOLS, "writefile.py"))

    def kept(self, name):
        """What was kept with a strip of the station."""
        with open(os.path.join(self.root, ".cache", "strips", "station", name + ".json")) as f:
            return json.load(f)

    def tool(self, name, **args):
        """What an AI with no shell gets from a tool of the station's: the words, and a picture with film_sheet."""
        ask = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": {"film": "station", **args}}}) + "\n"
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "mcp"], input=ask, env=self.env, capture_output=True, text=True, timeout=120)
        got = json.loads(r.stdout.splitlines()[-1])["result"]
        self.assertEqual([c["type"] for c in got["content"]], ["text", "image"] if name == "film_sheet" else ["text"], r.stdout + r.stderr)
        return got["content"][0]["text"]

    def tested_since(self):
        """The hall in a render, station-v1, and tested again after a change."""
        self.blender_scene()
        self.cli("cut", "station", "hall", "--frames", "1-12")
        self.cli("cut", "station", "street", "--drop")
        self.cli("refs", "station", "hall", "--set", "demo-one/s01")
        self.cli("render", "station")
        with open(os.path.join(self.root, "assets", "hall.blend"), "w") as f:
            f.write("two")
        self.cli("render", "station", "--beat", "hall", "--test")
        later = os.path.getmtime(os.path.join(self.d, "renders", "station-v1.mp4")) + 10
        folder = os.path.join(self.d, "takes", "hall", "t2")
        for n in os.listdir(folder):
            os.utime(os.path.join(folder, n), (later, later))

    def seen(self, *more, scene="hall"):
        return self.cli("sheet", "station", "--beat", scene, *more).stdout

    @unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg")
    def test_test_frames_are_shown_and_said_to_be_a_test(self):
        self.blender_scene()
        self.cli("cut", "station", "hall", "--frames", "1-12")
        self.assertNotIn("Test frames", self.seen(), "nothing was tested yet")
        r = self.cli("render", "station", "--beat", "hall", "--test")
        self.assertRegex(r.stdout, r"hall: look at them before you go on: .*film sheet station --beat hall")
        said = self.seen()
        self.assertIn("Test frames, not the final render: frames 1, 6, 12 (take t1). How the scene moves can't be judged from them.", said)
        self.assertNotIn("changed since", said)
        self.assertIn(".cache/strips/station/test-t1-hall.jpg", said)
        out = os.path.join(self.root, "mine.jpg")
        self.assertIn("mine.jpg", self.seen("--out", out))
        self.assertGreater(os.path.getsize(out), 1000)
        self.cli("refs", "station", "hall", "--set", "demo-one/s01")
        self.assertRegex(self.seen(), r"Test frames, not the final[^\n]*\nreference 2\.0 s, still \d+%")
        self.assertEqual(self.kept("test-t1-hall")["refs"], ["demo-one/s01"], "under the scene it borrows")
        r = self.cli("mark", "station", "hall", "wip", "--gaps", "none", ok=False)
        self.assertIn("hall isn't rendered yet", r.stdout + r.stderr, "looking at a test is not comparing the scene")

    @unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg")
    def test_an_ai_without_a_shell_sees_its_test_frames(self):
        self.blender_scene()
        self.cli("render", "station", "--beat", "hall", "--test")
        self.assertIn("Test frames, not the final render", self.tool("film_sheet", beat="hall"))

    @unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg")
    def test_which_test_frames_count(self):
        self.blender_scene()
        self.cli("cut", "station", "hall", "--frames", "1-12")
        self.cli("render", "station", "--beat", "hall", "--test")
        self.cli("render", "station", "--beat", "hall", "--test", ok=False, env={"STANDIN_STOP_AT": "6"})
        self.assertIn("(take t1)", self.seen(), "a test that was stopped is not the one to look at")
        with open(os.path.join(self.root, "assets", "hall.blend"), "w") as f:
            f.write("two")
        self.assertIn("changed since they were made: test again", self.seen())
        self.cli("render", "station", "--beat", "hall", "--test")
        said = self.seen()
        self.assertIn("(take t3)", said)
        self.assertNotIn("changed since", said)
        self.cli("render", "station", "--no-assemble", "--beat", "hall")
        self.assertIn("rendered after them (take t4): put the film together", self.seen())
        shutil.rmtree(os.path.join(self.d, "takes", "hall", "t3"))
        self.assertIn("(take t1)", self.seen(), "a take whose frames are gone is passed over")
        self.change("takes.json", lambda doc: doc["scenes"]["hall"]["takes"][0].update(file="/etc"))
        r = self.cli("sheet", "station", "--beat", "hall", ok=False)
        self.assertNotIn("Traceback", r.stderr)

    @unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg")
    def test_the_newer_of_a_render_and_a_test_is_shown(self):
        self.blender_scene()
        self.cli("cut", "station", "street", "--drop")
        self.cli("render", "station", "--beat", "hall", "--test")
        self.cli("render", "station")
        said = self.seen()
        self.assertNotIn("Test frames", said, "it is rendered since")
        self.assertIn("station-v1-hall.jpg", said)
        with open(os.path.join(self.root, "assets", "hall.blend"), "w") as f:
            f.write("two")
        self.cli("render", "station", "--beat", "hall", "--test")
        later = os.path.getmtime(os.path.join(self.d, "renders", "station-v1.mp4")) + 10
        folder = os.path.join(self.d, "takes", "hall", "t3")
        for n in os.listdir(folder):
            os.utime(os.path.join(folder, n), (later, later))
        said = self.seen()
        self.assertIn("Test frames, not the final render", said)
        self.assertIn("newer than station-v1.mp4: add --render station-v1.mp4", said)
        self.assertNotIn("Test frames", self.seen("--render", "station-v1.mp4"))

    @unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg")
    def test_the_render_is_still_there_to_see_and_compare_after_a_newer_test(self):
        self.tested_since()
        said = self.tool("film_sheet", beat="hall")
        self.assertIn('newer than station-v1.mp4: ask again with `render`: "station-v1.mp4"', said)
        self.assertNotIn("--render", said, "a tool has no flags")
        for name in ("station-v1.mp4", "station-v1"):
            said = self.tool("film_sheet", beat="hall", render=name)
            self.assertNotIn("Test frames", said)
            self.assertIn("ours ", said)
        for said in (self.tool("film_mark", beat="hall", status="wip", gaps=["The wall is flat"]),
                     self.cli("mark", "station", "hall", "wip", "--gaps", "The wall is flat", ok=False).stderr):
            self.assertIn("hall has test frames newer than station-v1.mp4", said)
            self.assertIn("--render station-v1 (`render` in film_sheet and film_mark)", said)
        said = self.tool("film_mark", beat="hall", status="review")
        self.assertRegex(said, r"film sheet station --beat hall --render station-v1\.mp4, then: .*wip --render station-v1\.mp4 --gaps")
        shutil.rmtree(os.path.join(self.root, ".cache", "strips", "station"))
        self.assertRegex(self.tool("film_mark", beat="hall", status="wip", gaps=["none"], render="station-v1"), r"Make one.*film sheet station --beat hall --render station-v1")
        self.tool("film_sheet", beat="hall", render="station-v1")
        self.assertIn("1 gap kept for station-v1.mp4", self.tool("film_mark", beat="hall", status="wip", gaps=["The wall is flat"], render="station-v1"))

    @unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg")
    def test_a_take_that_cant_be_read_is_left_out_and_said(self):
        self.tested_since()
        self.cli("render", "station", "--beat", "hall", "--test")
        good = self.doc("takes.json")
        for change, why in (({"n": None}, "it has no number (n)"), ({"fps": "many"}, "its fps isn't a number"), ({"deps": 3}, "its deps aren't a list of files"),
                            ({"file": None}, "names no file"), ({"id": "../t3"}, "its id isn't one of Spliced's")):
            with self.subTest(change=change):
                self.change("takes.json", lambda doc: doc.update(scenes=json.loads(json.dumps(good["scenes"]))))
                self.change("takes.json", lambda doc: doc["scenes"]["hall"]["takes"][2].update(change))
                r = self.cli("sheet", "station", "--beat", "hall")
                self.assertIn("(take t2)", r.stdout, "the test before it is shown")
                self.assertIn(f"Left out: take {change.get('id', 't3')} of hall in takes.json can't be read: ", r.stderr)
                self.assertIn(why, r.stderr)
                self.assertNotIn("Traceback", r.stderr)
        self.change("takes.json", lambda doc: doc.update(scenes=json.loads(json.dumps(good["scenes"]))))
        self.change("takes.json", lambda doc: doc["scenes"]["hall"]["takes"][0].pop("n"))   # (the whole scene's own render)
        r = self.cli("sheet", "station", "--beat", "hall")
        self.assertIn("(take t3)", r.stdout)
        self.assertIn("take t1 of hall", r.stderr)

    @unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg")
    def test_test_frames_are_read_only_from_the_project(self):
        self.blender_scene()
        self.cli("render", "station", "--beat", "hall", "--test")
        away = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, away)
        png(os.path.join(away, "0001.png"))
        os.symlink(away, os.path.join(self.root, "assets-elsewhere"))
        os.symlink(away, os.path.join(self.d, "linked"))
        up = os.path.relpath(os.path.realpath(away), os.path.realpath(self.root))
        self.cli("refs", "station", "hall", "--set", "demo-one/s01")   # (so there is a picture without them)
        for file, held in ((away, {}), (up, {}), ("videos/station/../../" + up, {}), ("assets-elsewhere", {}), *(("videos/station/linked", h) for h in HELD)):
            with self.subTest(file=file, held=sorted(held)):
                self.change("takes.json", lambda doc: doc["scenes"]["hall"]["takes"][0].update(file=file))
                r = self.cli("sheet", "station", "--beat", "hall", env=held)
                self.assertNotIn("Test frames", r.stdout)
                self.assertIn("Left out: take t1 of hall", r.stderr)
                self.assertIn("outside the project", r.stderr)

    @unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg")
    def test_the_film_is_put_together_from_the_chosen_takes(self):
        self.start()
        self.cli("take", "station", "street", self.frames("videos/station/shots/street", 48))
        clip = os.path.join(self.d, "hall.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=64x36:r=24:d=3", "-pix_fmt", "yuv420p", clip], check=True)
        self.cli("take", "station", "hall", "videos/station/hall.mp4")
        self.cli("cut", "station", "hall", "--in", "0.5", "--out", "2")
        self.assertTrue(os.path.isfile(os.path.join(self.d, "takes", "street", "t1.mp4")), "a frame folder gets a clip the app can play")
        r = self.cli("render", "station")
        self.assertIn("(v1, 2 scenes, 3.50 s)", r.stdout)
        out = os.path.join(self.d, "renders", "station-v1.mp4")
        n = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames,width,height",
                            "-of", "csv=p=0", out], capture_output=True, text=True).stdout.strip()
        self.assertEqual(n, "32,18,84", "48 frames of the street and 36 of the hall, at the film's size")
        with open(os.path.join(self.d, "renders", "station-v1.json")) as f:
            side = json.load(f)
        self.assertEqual((side["beats"], side["takes"]), ({"street": [0.0, 2.0], "hall": [2.0, 3.5]}, {"street": "t1", "hall": "t1"}))
        got = self.py("p = film.production('station'); print(json.dumps([len(p['renders']), p['renders'][0]['code_newer']]))")
        self.assertEqual(got, [1, False])


    def test_one_render_of_a_film_at_a_time(self):
        # a second render of the same film is refused while the first is alive; a lock whose process is gone is taken over
        got = self.py("""
import subprocess, sys
lock = cut._hold_queue('station')
held = open(lock).read().strip() == str(os.getpid())
other = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])
cut._let_go(lock)
with open(lock, 'w') as f: f.write(str(other.pid))
try:
    cut._hold_queue('station'); refused = False
except cut.CutError as e:
    refused = 'already rendering' in str(e)
other.kill(); other.wait()
taken = cut._hold_queue('station') == lock and open(lock).read().strip() == str(os.getpid())
cut._let_go(lock)
print(json.dumps([held, refused, taken, os.path.exists(lock)]))""")
        self.assertEqual(got, [True, True, True, False])

    def test_the_app_starting_a_render_never_hands_it_back_to_itself(self):
        # the app's Export runs `film render --background` with SPLICED_RENDER_HERE, so it renders instead of asking the app again
        with open(os.path.join(support.TOOLS, "toolbox.py")) as f:
            src = f.read()
        self.assertIn('cli(*args, root=ROOT, timeout=60, env={"SPLICED_RENDER_HERE": "1", **how["env"]}, pass_fds=how["pass_fds"])', src)

if __name__ == "__main__":
    unittest.main()

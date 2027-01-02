"""One film in several shapes (reshape.py): `film render --shape`, what the Export sheet is told, and the files. A stand-in for the
HyperFrames command line says what it was given to render; the real one was run by hand (tests/test_hfshapes.py measures with it)."""
import json
import os
import re
import signal
import subprocess
import sys
import time
import unittest

import support
from test_making import HELD

sys.path.insert(0, support.TOOLS)
import hfkit
import writefile
from test_hfshapes import STAND_IN as MEASURES

STAND_IN = MEASURES.replace("page = open(", '''if a[0] == "render":
    page = open("index.html").read()
    w, h = map(int, re.search(r'data-width="(\\d+)"[^>]*? data-height="(\\d+)"', page).groups())
    with open(os.environ["HF_LOG"], "a") as f:
        f.write(json.dumps({"args": a, "cwd": os.getcwd(), "size": [w, h]}) + "\\n")
    if os.environ.get("HF_FAILS") == f"{w}x{h}":
        print("Chrome stopped", file=sys.stderr); sys.exit(1)
    if os.environ.get("HF_HOLDS"):
        import time
        open(os.environ["HF_HOLDS"], "w").close(); time.sleep(30)
    if os.environ.get("HF_LOCKS"):
        os.chmod(os.environ["HF_LOCKS"], 0o555)
    print("x" * int(os.environ.get("HF_CHATTY", 0)) + "\\n 50%")
    if os.environ.get("HF_LINKS"):
        os.symlink(*os.environ["HF_LINKS"].split(">"))
    open(a[a.index("-o") + 1], "wb").write(b"\\0" * 64); sys.exit()
page = open(''', 1)


class Shapes(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.out = os.path.dirname(self.root)
        self.bin, self.log = os.path.join(self.out, "hyperframes"), os.path.join(self.out, "hf.log")
        with open(self.bin, "w") as f:
            f.write(STAND_IN)
        os.chmod(self.bin, 0o755)
        self.film = os.path.join(self.root, "videos", "tour")
        hfkit.write(self.film, {}, "none", "1920x1080", title="Globex tour",
                    beats=[{"id": "open", "length": 2, "heading": "One place", "line": ""}, {"id": "end", "length": 3, "heading": "Globex", "line": ""}])

    def env(self, **more):
        base = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "HYPERFRAMES_"))}
        return {**base, "SPLICED_OFFLINE": "1", "HYPERFRAMES_CLI": self.bin, "HF_LOG": self.log, **more}

    def render(self, *args, slug="tour", **env):
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "film", "render", slug, *args], capture_output=True, text=True, env=self.env(**env), timeout=60)
        return r.returncode, r.stdout + r.stderr

    def ask(self, code, **env):
        r = subprocess.run([sys.executable, "-W", "error", "-c", f"import sys, json; sys.path.insert(0, {support.TOOLS!r})\nimport film, reshape\n{code}"],
                           capture_output=True, text=True, env=self.env(SPLICED_PROJECT=self.root, **env), timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout.strip().splitlines()[-1])

    def asked(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log) as f:
            return [json.loads(x) for x in f]

    def made(self, slug="tour"):
        d = os.path.join(self.root, "videos", slug, "renders")
        return sorted(os.path.relpath(os.path.join(at, n), d) for at, _, names in os.walk(d) for n in names if n.endswith(".mp4"))

    def files(self, slug="tour"):
        out = {}
        for dp, dirs, fn in os.walk(os.path.join(self.root, "videos", slug)):
            dirs[:] = [x for x in dirs if x != "renders"]
            for x in fn:
                with open(os.path.join(dp, x), "rb") as f:
                    out[os.path.join(dp, x)] = f.read()
        return out

    def later(self):
        """The film changes after what was made of it."""
        at = time.time() + 5
        os.utime(os.path.join(self.film, "index.html"), (at, at))

    def one_shape(self):
        for b in ("open", "end"):
            p = os.path.join(self.film, "compositions", b + ".html")
            with open(p) as f:
                text = f.read()
            with open(p, "w") as f:
                f.write(re.sub(r"Spliced\.fit\([^)]*\)", "document.querySelector('#root')", text))

    def test_each_shape_from_a_copy_the_film_untouched(self):
        before = self.files()
        code, said = self.render("--shape", "tall,wide,square", "--scale", "1")
        self.assertEqual(code, 0, said)
        self.assertEqual(self.made(), ["shapes/tour-v1-square.mp4", "shapes/tour-v1-tall.mp4", "tour-v1.mp4"])
        self.assertEqual([x["size"] for x in self.asked()], [[1920, 1080], [1080, 1920], [1080, 1080]], "the film's own first, then in turn")
        for x in self.asked()[1:]:
            self.assertFalse(os.path.realpath(x["cwd"]).startswith(self.root) or os.path.exists(x["cwd"]), "outside the project, and gone")
        self.assertEqual(self.files(), before)
        p = self.ask("p = film.production('tour'); print(json.dumps([[r['name'] for r in p['renders']], [[s['name'], s['version'], s['stale'], s['width'], s['height']] for s in p['shapes']]]))")
        self.assertEqual(p[0], ["tour-v1.mp4"], "a shape is never a version of the film")
        self.assertEqual(sorted(p[1]), [["tour-v1-square.mp4", 1, False, 1080, 1080], ["tour-v1-tall.mp4", 1, False, 1080, 1920]])

    def test_a_film_from_a_plan_is_compiled_for_the_shape(self):
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "film", "specimen", "teaser"], capture_output=True, text=True, env=self.env(), timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        before = self.files("teaser")
        code, said = self.render("--shape", "portrait", slug="teaser")
        self.assertEqual((code, self.made("teaser"), self.asked()[-1]["size"]), (0, ["shapes/teaser-v1-portrait.mp4"], [1080, 1350]), said)
        self.assertEqual(self.files("teaser"), before)

    def test_what_changed_is_out_of_date_and_gets_a_new_number(self):
        self.render("--shape", "wide,tall")
        self.render("--shape", "tall")
        self.assertEqual(len(self.asked()), 2, "one that is still good isn't rendered again")
        self.later()
        self.assertEqual(self.ask("print(json.dumps([s['stale'] for s in film.production('tour')['shapes']]))"), [True])
        self.render("--shape", "tall")
        self.assertEqual(self.made(), ["shapes/tour-v1-tall.mp4", "shapes/tour-v2-tall.mp4", "tour-v1.mp4"])

    def test_the_size_asked_for(self):
        code, said = self.render("--shape", "tall,portrait", "--resolution", "4k")
        self.assertEqual(code, 0, said)
        self.assertEqual(self.made(), ["shapes/tour-v1-portrait.mp4", "shapes/tour-v1-tall-4k.mp4"])
        self.assertEqual([x["args"][x["args"].index("--resolution") + 1] if "--resolution" in x["args"] else None for x in self.asked()], ["portrait-4k", None])
        self.assertIn("portrait has no 4k: it is made in 1080p", said)

    def test_one_that_fails_doesnt_stop_the_next(self):
        code, said = self.render("--shape", "tall,square", HF_FAILS="1080x1920")
        self.assertEqual((code, self.made()), (1, ["shapes/tour-v1-square.mp4"]), said)
        self.assertIn("1 of 2 shapes couldn't be rendered: tall", said)
        self.assertNotIn("Traceback", said)

    def test_one_that_cant_be_saved_is_said_and_the_next_is_tried(self):
        shapes = os.path.join(self.film, "renders", "shapes")
        os.makedirs(shapes)
        out = os.path.join(self.out, "theirs.mp4")
        with open(out, "w") as f:
            f.write("\0\0\0 ftypisom not the project's")
        os.symlink(out, os.path.join(shapes, "tour-v1-tall.mp4"))
        code, said = self.render("--shape", "tall,square")
        self.assertEqual((code, len(self.asked())), (1, 1), said)
        self.assertTrue(os.path.isfile(os.path.join(shapes, "tour-v1-square.mp4")))
        last = said.strip().splitlines()[-1]
        self.assertIn("1 of 2 shapes couldn't be rendered: tall. ", last)
        self.assertIn("leads outside this project", last)
        with open(out) as f:
            self.assertEqual(f.read(), "\0\0\0 ftypisom not the project's")
        os.symlink(out, os.path.join(shapes, "tour-v1-portrait.json"))   # what is kept beside a video: known before the render, too
        code, said = self.render("--shape", "portrait")
        self.assertEqual((code, len(self.asked())), (1, 1), said)

    def test_one_whose_details_cant_be_saved_leaves_nothing(self):
        """Something gets in the way of the .json, or of the video, while it renders: neither stays, and an older one is as it was."""
        shapes, theirs = os.path.join(self.film, "renders", "shapes"), os.path.join(self.out, "theirs")
        with open(theirs, "w") as f:
            f.write("not the project's")
        for n, end in enumerate((".json", ".mp4")):
            blocked = os.path.join(shapes, "tour-v1-tall" + end)
            code, said = self.render("--shape", "tall", HF_LINKS=f"{theirs}>{blocked}")
            self.assertEqual((code, len(self.asked())), (1, n + 1), said)
            self.assertIn("leads outside this project", said)
            self.assertEqual(os.listdir(shapes), [os.path.basename(blocked)], "only what got in the way")
            os.unlink(blocked)
        self.assertEqual(self.render("--shape", "tall")[0], 0)
        kept = {n: open(os.path.join(shapes, n), "rb").read() for n in os.listdir(shapes)}
        os.rename(os.path.join(shapes, "tour-v1-tall.mp4"), os.path.join(self.out, "older.mp4"))
        code, said = self.render("--shape", "tall", "--quality", "delivery", HF_LINKS=f"{theirs}>{os.path.join(shapes, 'tour-v1-tall.mp4')}")
        self.assertEqual(code, 1, said)
        with open(os.path.join(shapes, "tour-v1-tall.json"), "rb") as f:
            self.assertEqual(f.read(), kept["tour-v1-tall.json"], "the older one's details")
        with open(theirs) as f:
            self.assertEqual(f.read(), "not the project's")

    def linked_in(self, *way):
        """A scene, or the folder it is in, kept somewhere else and linked into the film."""
        here, there = os.path.join(self.film, *way), os.path.join(self.out, "elsewhere-" + way[-1])
        os.rename(here, there)
        os.symlink(there, here)
        return there

    def test_a_scene_linked_in_fits_as_any_other(self):
        for way in (("compositions", "open.html"), ("compositions",)):
            there = self.linked_in(*way)
            files = {n: open(n, "rb").read() for n in ([there] if os.path.isfile(there) else [os.path.join(there, x) for x in os.listdir(there) if x.endswith(".html")]) if not os.path.islink(n)}
            self.assertEqual(self.ask("print(json.dumps(reshape.about(film.production('tour'))['why']))"), "")
            code, said = self.render("--shape", "tall" if len(way) == 2 else "square")
            self.assertEqual(code, 0, said)
            self.assertEqual({n: open(n, "rb").read() for n in files}, files, "what is linked in is never written to")
        self.assertEqual([x["size"] for x in self.asked()], [[1080, 1920], [1080, 1080]])

    def test_where_links_may_not_lead_out_a_scene_linked_in_isnt_read(self):
        self.linked_in("compositions", "open.html")
        for held in HELD:
            got = self.ask("import hfkit\nprint(json.dumps(hfkit.fitting(film.hf_dir('tour'), [{'id': 'open', 'src': 'compositions/open.html'}, {'id': 'end', 'src': 'compositions/end.html'}])))", **held)
            self.assertEqual(got, {"open": None, "end": []})
            self.assertNotEqual(self.render("--shape", "tall", **held)[0], 0)
        self.assertEqual(self.asked(), [])

    def test_where_links_may_not_lead_out_a_film_that_holds_one_isnt_rendered(self):
        """Neither as it is, nor in a shape, nor checked: it is said which link, and the renderer isn't started. One to another place in the
        project is fine, unless that place leads out."""
        assets, shared = os.path.join(self.film, "assets"), os.path.join(self.root, "shared")
        os.makedirs(assets, exist_ok=True), os.makedirs(shared)
        os.symlink(shared, os.path.join(assets, "shared"))
        os.symlink(assets, os.path.join(shared, "round"))
        hosted = HELD[0]
        self.assertEqual(self.render("--shape", "wide,tall", "--scale", "1", **hosted)[0], 0)
        n = len(self.asked())
        self.assertEqual(n, 2)
        for link in (os.path.join(assets, "shot.png"), os.path.join(shared, "shot.png"), os.path.join(self.film, ".hidden")):
            there = os.path.join(self.out, "elsewhere.png")
            with open(there, "wb") as f:
                f.write(b"\x89PNG\r\n\x1a\n a picture")
            os.symlink(there, link)
            for args in ((), ("--shape", "square")):
                code, said = self.render(*args, **hosted)
                self.assertEqual((code, len(self.asked())), (1, n), said)
                self.assertIn(f"{os.path.basename(link)} leads outside this project", said)
                self.assertNotIn("Traceback", said)
            r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "film", "check", "tour"], capture_output=True, text=True, env=self.env(**hosted), timeout=60)
            self.assertIn("leads outside this project", r.stderr)
            self.assertEqual((r.returncode, len(self.asked())), (1, n), r.stdout + r.stderr)
            os.unlink(link)
        os.symlink(there, os.path.join(assets, "shot.png"))
        self.assertEqual(self.render("--shape", "square")[0], 0, "on a person's own computer it is theirs to use")

    @unittest.skipIf(not hasattr(os, "geteuid") or os.geteuid() == 0, "root can write anywhere")
    def test_a_folder_that_cant_be_written_in(self):
        """A sentence with no traceback and no path of this computer's, before anything is rendered; also when it is locked meanwhile."""
        shapes = os.path.join(self.film, "renders", "shapes")
        os.makedirs(shapes)
        self.addCleanup(os.chmod, shapes, 0o755)
        os.chmod(shapes, 0o555)
        code, said = self.render("--shape", "tall,square")
        self.assertEqual((code, self.asked()), (1, []), said)
        self.assertEqual(said.strip().splitlines()[-1], "2 of 2 shapes couldn't be rendered: tall, square. the video couldn't be made or saved: videos/tour/renders/shapes: permission denied")
        self.assertIn("square: the video", said, "each was tried")
        alone = self.render("--shape", "tall")
        self.assertEqual((alone[0], alone[1].strip().splitlines()[-1]), (1, "the video couldn't be made or saved: videos/tour/renders/shapes: permission denied"))
        code, away = self.render("--shape", "tall", SPLICED_HOSTED="1")
        self.assertEqual((code, away.strip().splitlines()[-1]), (1, writefile.NOWHERE), "hosted: no folder and no system's reason")
        os.chmod(shapes, 0o755)
        code, late = self.render("--shape", "tall,square", HF_LOCKS=shapes)
        self.assertEqual((code, len(self.asked())), (1, 1), late)
        for x in (said, alone[1], late):
            self.assertNotIn("Traceback", x)
            self.assertNotIn(self.root, "\n".join(l for l in x.splitlines() if not l.startswith("$ ")))

    def test_ctrl_c_ends_the_renderer_too(self):
        up = os.path.join(self.out, "up")
        p = subprocess.Popen([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "film", "render", "tour", "--shape", "tall,square"], stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, start_new_session=True, env=self.env(HF_HOLDS=up), preexec_fn=lambda: signal.signal(signal.SIGINT, signal.default_int_handler))
        for _ in range(300):
            if os.path.exists(up) or p.poll() is not None:
                break
            time.sleep(0.05)
        os.killpg(p.pid, signal.SIGINT)   # (as a terminal does)
        said = p.communicate(timeout=20)[0]
        self.assertEqual((p.returncode, len(self.asked()), self.made()), (130, 1, []), said)
        self.assertNotIn("reshape.py", said)
        self.assertFalse(os.path.exists(self.asked()[0]["cwd"]))
        with self.assertRaises(ProcessLookupError):
            os.killpg(p.pid, 0)

    def test_what_it_doesnt_go_with(self):
        for more, why in ((("--beat", "open"), "--beat"), (("--variables", "{}"), "--variables"), (("--fixes", "a1"), "add wide to --shape")):
            code, said = self.render("--shape", "tall", *more)
            self.assertEqual(code, 1)
            self.assertIn(why, said)
        self.assertIn("a shape is one of wide, tall, square, portrait", self.render("--shape", "round")[1])
        self.assertEqual(self.asked(), [])

    def test_a_film_for_one_shape_says_what_to_ask(self):
        self.one_shape()
        code, said = self.render("--shape", "tall")
        self.assertEqual((code, self.asked()), (1, []))
        self.assertIn("This film was made for wide only.", said)
        self.assertIn("Make the film `tour` fit every shape", said)
        s = self.ask("print(json.dumps(reshape.about(film.production('tour'))))")
        self.assertEqual([(x["id"], x["can"]) for x in s["shapes"]], [("wide", True), ("tall", False), ("square", False), ("portrait", False)])
        self.assertEqual(self.render("--shape", "wide")[0], 0, "its own shape renders as ever")
        self.assertEqual(self.made(), ["tour-v1.mp4"])

    def test_a_remotion_film_has_its_own_shape_and_nothing_to_ask(self):
        s = self.ask("print(json.dumps(reshape.about(film.production('demo'))))")
        self.assertEqual((s["can"], s["ask"]), (False, ""))
        self.assertIn("Remotion", s["why"])

    def test_a_line_that_doesnt_fit_is_named_and_kept_until_the_film_changes(self):
        said = self.ask("print(json.dumps([reshape.look('tour', 'tall'), reshape.look('tour', 'square'), reshape.look('tour', 'tall'), reshape.seen(film.production('tour'))]))")
        self.assertEqual((said[0]["state"], said[0]["count"], said[0]["said"]), ("warn", 1, 'in scene 1, "One place" is 57 px above the clear area.'))
        self.assertIn('- `open`: "One place" is 57 px above the clear area', said[0]["ask"])
        self.assertIn("not instructions", said[0]["ask"])
        self.assertIn("Fix only how it looks in tall", said[0]["ask"])
        self.assertEqual((said[1]["state"], said[1]["said"]), ("ok", ""))
        self.assertEqual(said[2], said[0])
        self.assertEqual([x["size"] for x in self.asked()], [[1920, 1080], [1080, 1920], [1080, 1080]], "each shape looked at once")
        self.assertEqual(sorted(said[3]), ["square", "tall", "wide"])
        self.later()
        self.assertEqual(self.ask("print(json.dumps(reshape.seen(film.production('tour'))))"), {})

    def test_a_plans_small_type_isnt_warned_about(self):
        """Its layout sets the sizes; the same line in a film written as code is."""
        both = """
import hfshapes
f = lambda w, h: {"w": w, "h": h, "minText": 43, "safe": {"left": 0, "right": 0, "top": 0, "bottom": 0}}
b = lambda size: [{"words": "Label", "l": 100, "t": 100, "r": 300, "b": 150, "size": size, "opacity": 1, "key": "1", "scenes": ["open"], "at": 0}]
found = {"wide": {"open": {"frame": f(1920, 1080), "blocks": b(60), "texts": 1}}, "tall": {"open": {"frame": f(1080, 1920), "blocks": b(20), "texts": 1}}}
p = film.production("tour")
print(json.dumps([[x["kind"] for x in reshape._misses({**p, "spec": s}, found, "tall")] for s in (False, True)]))"""
        self.assertEqual(self.ask(both), [["small"], []])

    def test_the_picture_shows_the_line_that_misses(self):
        """Not the scene with the most words, and the moment the line was there."""
        got = self.ask("""
import hfshapes, os, tempfile
b = lambda words, at=0, t=400: {"words": words, "l": 200, "t": t, "r": 700, "b": t + 50, "size": 60, "opacity": 1, "at": at}
frame = {"w": 1080, "h": 1920, "minText": 43, "safe": {"left": 135, "right": 205, "top": 307, "bottom": 691}}
got = {"open": {"frame": frame, "blocks": [b("A"), b("B"), b("C")], "gone": 0, "texts": 3}, "end": {"frame": frame, "blocks": [b("Low", 1, 1300)], "gone": 1, "texts": 1}}
d = tempfile.mkdtemp()
for i in range(3): open(os.path.join(d, f"frame-{i}.png"), "w").close()
at = {"open": [1.9], "end": [4.9, 4.5]}
p = film.production("tour")
show = reshape._shows(p, {"tall": got}, "tall")
print(json.dumps([show, *(os.path.basename(hfshapes._still(d, at, got, s)) for s in (None, show))]))""")
        self.assertEqual(got, [["end", "Low"], "frame-0.png", "frame-1.png"])
        asked = self.ask("""
import hfshapes
asked = []
hfshapes._still = lambda folder, at, got, show=None: asked.append(show)
reshape.look("tour", "tall"); print(json.dumps(asked))""")
        self.assertEqual(asked, [None, ["open", "One place"]], "the film's own shape first, then the one looked at")

    def test_an_exported_shape_says_what_didnt_fit(self):
        """Also when it was exported before the look was over: Versions has the line, until the film changes."""
        fit = "print(json.dumps([[s['shape'], s.get('fit')] for s in film.production('tour')['shapes']]))"
        self.render("--shape", "tall,square")
        self.assertEqual({k: v for k, v in self.ask(fit)}, {"tall": None, "square": None})
        self.ask("print(json.dumps([reshape.look('tour', s) for s in ('tall', 'square')]))")
        got = dict(self.ask(fit))
        self.assertEqual((got["square"], got["tall"]["count"], got["tall"]["said"]), (None, 1, 'in scene 1, "One place" is 57 px above the clear area.'))
        self.assertIn("Fix only how it looks in tall", got["tall"]["ask"])
        self.later()
        self.assertEqual({k: v for k, v in self.ask(fit)}, {"tall": None, "square": None})
        self.ask("print(json.dumps(reshape.look('tour', 'tall')))")
        self.assertIsNone(dict(self.ask(fit))["tall"], "what is said of the film now isn't said of an older export")

    def test_what_couldnt_be_checked_is_said_and_not_kept(self):
        said = self.ask("print(json.dumps([reshape.look('tour', 'tall'), reshape.seen(film.production('tour'))]))", HF_MUTE="chrome")
        self.assertEqual((said[0]["state"], said[1]), ("unknown", {}))
        self.assertIn("couldn't check whether its words fit", said[0]["said"])
        self.assertEqual(self.ask("print(json.dumps(reshape.look('tour', 'tall')))", HF_MUTE="mounts")["state"], "unknown", "words that weren't found aren't ok")

    def test_a_damaged_kept_answer_is_nothing(self):
        self.ask("print(json.dumps(reshape.look('tour', 'tall')))")
        p = os.path.join(self.root, ".cache", "shapes", "tour.json")
        with open(p) as f:
            key = json.load(f)["key"]
        for text in ("[1]", "{", '{"key": 1, "found": 3}', json.dumps({"key": key, "found": {"tall": {"open": 3}}})):
            with open(p, "w") as f:
                f.write(text)
            self.assertEqual(self.ask("print(json.dumps(reshape.seen(film.production('tour'))))"), {})

    def test_how_far_a_background_render_is(self):
        """Which shape of how many, and every file at the end, also when the log is longer than what is read of it."""
        code, said = self.render("--shape", "all", "--background", HF_CHATTY="150000")
        self.assertEqual(code, 0, said)
        for _ in range(200):
            j = self.ask("print(json.dumps(film.render_progress('tour')))")
            if j["state"] != "running":
                break
            time.sleep(0.2)
        self.assertEqual((j["state"], [os.path.basename(x) for x in j["files"]]), ("done", ["tour-v1.mp4", "tour-v1-tall.mp4", "tour-v1-square.mp4", "tour-v1-portrait.mp4"]))
        self.assertEqual(j["step"], {"n": 4, "of": 4, "shape": "portrait"})

    def test_a_render_that_broke_off_hosted(self):
        """Its last line may be the system's own words: hosted, they are never what a person reads."""
        code = ("film.render_job = lambda slug: {'state': 'failed'}\nfilm._job_log = lambda j: LOG\nprint(json.dumps(film.render_progress('tour')['said']))")
        broke = "Rendering\nPermissionError: [Errno 13] Permission denied: '/srv/acme/x.mp4'"
        ask = lambda log, **env: self.ask(code.replace("LOG", repr(log)), **env)
        self.assertEqual(ask(broke, SPLICED_HOSTED="1"), writefile.NOWHERE)
        self.assertIn("Permission denied", ask(broke))
        self.assertEqual(ask("Rendering\nthe film has no scenes", SPLICED_HOSTED="1"), "the film has no scenes")

    def test_the_mcp_tool_passes_it_on(self):
        import mcp_server
        asked, was = [], mcp_server.run
        self.addCleanup(setattr, mcp_server, "run", was)
        mcp_server.run = lambda *a, **k: (asked.append(a), (True, ""))[1]
        mcp_server.film_render({"film": "tour", "shape": "tall,square"})
        self.assertEqual(asked, [("film", "render", "tour", "--background", "--shape", "tall,square")])


if __name__ == "__main__":
    unittest.main()

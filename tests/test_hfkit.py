"""HyperFrames films written as code (hfkit.py, `spliced film kit`): the film kit in the film's own kit/, its profile as
code, a block in the page's <head> Spliced keeps current, and the plan's 3D running on the same kit."""
import json, math, os, re, shutil, subprocess, sys, unittest

import support
import hf
import hfkit
import hfmotion


class FilmKit(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)

    def cli(self, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, *args],
                           env={**env, "SPLICED_OFFLINE": "1"}, capture_output=True, text=True, cwd=self.root)
        self.assertNotIn("Traceback", r.stderr)
        return r.returncode, r.stdout + r.stderr

    def path(self, *p):
        return os.path.join(self.root, "videos", "teaser", *p)

    def read(self, *p):
        with open(self.path(*p), encoding="utf-8") as f:
            return f.read()

    def test_a_film_starts_with_the_kit_a_beat_and_a_storyboard_that_build_reads(self):
        code, out = self.cli("film", "kit", "teaser", "--profile", "none", "--format", "1080x1920")
        self.assertEqual(code, 0, out)
        self.assertIn("Started videos/teaser/", out)
        for rel in ("index.html", "STORYBOARD.md", "compositions/open.html", "kit/motion.js", "kit/3d.js", "kit/profile.js", "kit/.spliced-kit.json"):
            self.assertTrue(os.path.isfile(self.path(*rel.split("/"))), rel)
        page = self.read("index.html")
        block = re.search(r"<!-- spliced:kit.*?<!-- /spliced:kit -->", page, re.S).group(0)
        for want in (hf.GSAP, hf.GSAP_SRI, 'src="kit/profile.js"', 'src="kit/motion.js"', '"spliced/":"./kit/"'):
            self.assertIn(want, block)
        imap = json.loads(re.search(r'<script type="importmap">(.*?)</script>', block).group(1))
        self.assertEqual(set(imap["integrity"]), {hf.THREE_CDN + f for f in hf.THREE_FILES}, "three.js only as pinned, every file by its hash")
        self.assertIn('data-width="1080" data-height="1920"', page)
        self.assertIn("profile: none", self.read("STORYBOARD.md"))
        code, out = self.cli("film", "status", "teaser")
        self.assertEqual(code, 0, out)
        self.assertIn("open", out)
        self.assertIn("Opening", out, "Build reads the storyboard's frame for the beat")
        code, out = self.cli("film", "kit", "teaser")
        self.assertIn("the film kit is current", out, "a second run changes nothing")

    def test_the_kit_is_the_packages_own_with_the_shared_look(self):
        self.cli("film", "kit", "teaser")
        kit3d = self.read("kit", "3d.js")
        self.assertNotIn("/*LOOK*/", kit3d)
        look = hfkit.look()
        self.assertIn(json.dumps(look, separators=(",", ":")), kit3d, "the finishes and lights both engines read")
        self.assertEqual(set(look["finishes"]), {"clay", "matte", "gloss", "metal", "brushed", "glass", "frosted", "glow"})
        motion = self.read("kit", "motion.js")
        for api in ("words(", "enter(", "exit(", "tween(", "count(", "camera(", "change(", "idle(", "at(", "S.three ="):
            self.assertIn(api, motion)

    def test_a_profiles_look_and_motion_become_code(self):
        code, out = self.cli("profile", "new", "Acme", "--motion", "apple")
        self.assertEqual(code, 0, out)
        code, out = self.cli("profile", "set", "acme", "--palette", "#101820 ink, #FF5A1F flame, #F4EFE6 paper")
        self.assertEqual(code, 0, out)
        self.cli("film", "kit", "teaser", "--profile", "acme")
        pj = self.read("kit", "profile.js")
        self.assertTrue(pj.lstrip().startswith("//") and "(() => {" in pj, "its own scope: a page may have an E of its own")
        data = json.loads(re.search(r"Object\.assign\((\{.*?\}), \{ roles:", pj, re.S).group(1))
        self.assertEqual((data["name"], data["motion"]), ("acme", "apple"))
        self.assertEqual(data["look"]["colors"], {"ink": "#101820", "flame": "#FF5A1F", "paper": "#F4EFE6"})
        derived = hfmotion.derive({"base": "apple"})
        for role, spec in derived["roles"].items():
            ease, secs = hfmotion.ease(spec)
            self.assertIn(f'"{role}":{{ease:{ease},seconds:{secs:g}}}', pj, f"{role}: the plan compiler's own curve")
        self.assertIn("profile: acme", self.read("STORYBOARD.md"))

    def test_a_kit_file_changed_by_hand_is_kept_and_named(self):
        self.cli("film", "kit", "teaser")
        with open(self.path("kit", "motion.js"), "a") as f:
            f.write("\n// mine\n")
        manifest = json.loads(self.read("kit", ".spliced-kit.json"))
        manifest["files"]["3d.js"] = "an older version"   # as a kit from an older Spliced would be
        with open(self.path("kit", ".spliced-kit.json"), "w") as f:
            json.dump(manifest, f)
        with open(self.path("kit", "3d.js"), "w") as f:
            f.write("// an older version\n")
        code, out = self.cli("film", "kit", "teaser")
        self.assertIn("changed by hand, so left as they are", out)
        self.assertIn("kit/motion.js", out)
        self.assertTrue(self.read("kit", "motion.js").endswith("// mine\n"))
        code, out = self.cli("film", "kit", "teaser", "--force")
        self.assertFalse(self.read("kit", "motion.js").endswith("// mine\n"), "--force replaces it")

    def test_the_block_goes_into_a_page_someone_wrote_and_is_kept_current(self):
        os.makedirs(self.path())
        with open(self.path("index.html"), "w") as f:
            f.write('<!doctype html><html><head><meta charset="UTF-8"><link rel="stylesheet" href="mine.css"></head><body>'
                    '<div id="main" data-composition-id="main" data-start="0" data-width="1920" data-height="1080" data-duration="3"></div></body></html>')
        code, out = self.cli("film", "kit", "teaser")
        self.assertEqual(code, 0, out)
        page = self.read("index.html")
        self.assertLess(page.index("<!-- spliced:kit"), page.index("mine.css"), "the kit loads first, before the film's own tags")
        self.assertIn('href="mine.css"', page)
        self.assertFalse(os.path.isfile(self.path("compositions", "open.html")), "a film that was there gets no starter")
        stale = page.replace('src="kit/motion.js"', 'src="kit/old.js"')
        with open(self.path("index.html"), "w") as f:
            f.write(stale)
        self.cli("film", "kit", "teaser")
        page = self.read("index.html")
        self.assertEqual(page.count("<!-- spliced:kit"), 1, "replaced, never added twice")
        self.assertIn('src="kit/motion.js"', page)

    def test_a_plan_with_3d_or_its_own_scenes_runs_on_the_kit(self):
        d = self.path()
        os.makedirs(os.path.join(d, "assets"))
        shutil.copy(os.path.join(support.TOOLS, "kit", "managed", "public", "3d", "kit", "mark.svg"), os.path.join(d, "assets"))
        with open(os.path.join(d, "film.json"), "w") as f:
            json.dump({"profile": "none", "scenes": [{"id": "mark", "type": "model", "dur": 3, "src": "assets/mark.svg"}]}, f)
        code, out = self.cli("film", "compile", "teaser")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(os.path.join(d, "kit", "3d.js")), "compile writes the kit the 3D runs on")
        page = self.read("index.html")
        self.assertIn('<script src="kit/motion.js"></script>', page, "so a hand-written scene in the plan has the kit too")
        self.assertIn('from "spliced/3d.js"', page)

    def test_the_mcp_tool_starts_a_film_in_code(self):
        import mcp_server
        self.assertIn("film", next(t for t in mcp_server.TOOLS if t[0] == "film_kit")[3]["properties"]["action"]["enum"])


@unittest.skipUnless(shutil.which("node"), "needs node")
class MotionInNode(unittest.TestCase):
    """kit/motion.js's at() gives the curve the plan compiler gives the same role (one set of formulas)."""

    def test_at_follows_the_profile(self):
        d = support.tempdir(self) if hasattr(support, "tempdir") else __import__("tempfile").mkdtemp()
        with open(os.path.join(d, "profile.js"), "w") as f:
            f.write(hfkit.profile_js({"motion": {"base": "soft"}}, "none"))
        with open(os.path.join(hfkit.SRC, "motion.js")) as f:
            motion = f.read()
        with open(os.path.join(d, "motion.js"), "w") as f:
            f.write(motion)
        script = ("globalThis.window = globalThis; globalThis.document = { querySelector: () => null };"
                  f"require({json.dumps(os.path.join(d, 'profile.js'))}); require({json.dumps(os.path.join(d, 'motion.js'))});"
                  "const M = window.Spliced.motion, s = M.seconds('enter');"
                  "console.log(JSON.stringify({start: M.at('enter', 0, 0.5), end: M.at('enter', 0.5 + s, 0.5), mid: M.at('enter', 0.5 + s / 2, 0.5),"
                  " camera: M.at('camera', 2, 0, 4), secs: s, stagger: M.stagger, look: window.Spliced.look.bg}));")
        r = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        v = json.loads(r.stdout)
        soft = hfmotion.derive({"base": "soft"})
        self.assertEqual((v["start"], v["end"]), (0, 1))
        self.assertTrue(0 < v["mid"] < 1 and 0 < v["camera"] < 1)
        self.assertAlmostEqual(v["secs"], hfmotion.ease(soft["roles"]["enter"])[1], places=3)
        self.assertEqual(v["stagger"], soft["stagger"])
        self.assertEqual(v["look"], hf.DEFAULT_THEME["bg"])


@unittest.skipUnless(shutil.which("node"), "needs node")
class FrameInNode(unittest.TestCase):
    """Spliced.frame() in a code film gives the safe area the plan compiler lays words in (hf.safe_area)."""

    def test_the_safe_area_is_the_compilers(self):
        import tempfile
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        with open(os.path.join(d, "profile.js"), "w") as f:
            f.write(hfkit.profile_js({}, "none"))
        shutil.copy(os.path.join(hfkit.SRC, "motion.js"), os.path.join(d, "motion.js"))
        for w, h in ((1080, 1920), (1080, 1350), (1920, 1080)):
            script = ("globalThis.window = globalThis; const size = {'data-width': '%d', 'data-height': '%d'};"
                      "globalThis.document = { querySelector: () => ({ getAttribute: (k) => size[k] }) };" % (w, h)
                      + f"require({json.dumps(os.path.join(d, 'profile.js'))}); require({json.dumps(os.path.join(d, 'motion.js'))});"
                      "console.log(JSON.stringify(window.Spliced.frame()));")
            r = subprocess.run(["node", "-e", script], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            f = json.loads(r.stdout)
            self.assertEqual((f["w"], f["h"], f["vertical"]), (w, h, h > w))
            self.assertEqual(f["safe"], hf.safe_area(w, h), f"{w}x{h}")
            self.assertEqual(f["minText"], round(min(w, h) * 0.04), "the type floor a phone reads at a glance")
        self.assertEqual(hf.safe_area(1080, 1920), {"top": 307, "right": 205, "bottom": 691, "left": 135}, "9:16 keeps words off the app's bar, buttons and caption")


    def test_an_arrival_at_the_cut_starts_half_there(self):
        import tempfile
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        with open(os.path.join(d, "profile.js"), "w") as f:
            f.write(hfkit.profile_js({}, "none"))
        shutil.copy(os.path.join(hfkit.SRC, "motion.js"), os.path.join(d, "motion.js"))
        script = ("globalThis.window = globalThis; globalThis.document = { querySelector: () => null };"
                  f"require({json.dumps(os.path.join(d, 'profile.js'))}); require({json.dumps(os.path.join(d, 'motion.js'))});"
                  "const seen = []; const tl = { fromTo: (t, a, b, at) => seen.push([t, a.opacity, at]) };"
                  "const M = window.Spliced.motion;"
                  "M.enter(tl, 'cut', 0); M.enter(tl, 'soon', 0.1, { move: 'pop' }); M.enter(tl, 'later', 0.6);"
                  "M.enter(tl, 'black', 0, { build: true }); M.tween(tl, 'bar', { scaleX: 0 }, { scaleX: 1 }, 0);"
                  "console.log(JSON.stringify(seen));")
        r = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = {t: op for t, op, _ in json.loads(r.stdout)}
        self.assertEqual((got["cut"], got["soon"]), (0.5, 0.5), "the first frame after a cut is never an empty stage")
        self.assertEqual(got["later"], 0, "an arrival later in the beat comes from nothing, as asked")
        self.assertEqual(got["black"], 0, "build: true builds from nothing on purpose")
        self.assertIsNone(got["bar"], "a move without opacity is left as it is")


@unittest.skipUnless(shutil.which("node"), "needs node")
class MovesInNode(unittest.TestCase):
    """The Remotion kit's symbol effects, hold and container transform, in kit/motion.js: same formulas."""

    def run_js(self, body):
        import tempfile
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        with open(os.path.join(d, "profile.js"), "w") as f:
            f.write(hfkit.profile_js({}, "none"))
        shutil.copy(os.path.join(hfkit.SRC, "motion.js"), os.path.join(d, "motion.js"))
        script = ("globalThis.window = globalThis; globalThis.document = { querySelector: () => null, querySelectorAll: () => [] };"
                  f"require({json.dumps(os.path.join(d, 'profile.js'))}); require({json.dumps(os.path.join(d, 'motion.js'))});"
                  "const M = window.Spliced.motion; const calls = [];"
                  "const tl = { to: (t, v, at) => calls.push(['to', t, v, at]), set: (t, v, at) => { calls.push(['set', t, v, at]); return tl; },"
                  " fromTo: (t, a, b, at) => calls.push(['fromTo', t, a, b, at]) };" + body)
        r = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_a_symbol_effect_is_its_spring_over_time(self):
        out = self.run_js("const el = { style: {} }; M.symbol(tl, el, 1, 'bounce'); const tw = calls.find((c) => c[0] === 'to');"
                          "const v = tw[1]; const seen = []; for (const s of [0.05, 0.2, 0.69]) { v.s = s; tw[2].onUpdate(); seen.push(el.style.transform); }"
                          "const hidden = { style: {} }; M.symbol(tl, hidden, 2, 'appear'); const set = calls.find((c) => c[0] === 'set');"
                          "console.log(JSON.stringify({ at: tw[3], dur: tw[2].duration, seen, before: set[2] }));")
        self.assertEqual((out["at"], out["dur"]), (1, 0.7))
        squash = float(re.search(r"scale\(([\d.]+)\)", out["seen"][0]).group(1))
        self.assertAlmostEqual(squash, 1 - 0.18 * math.sin((0.05 / 0.09) * math.pi / 2), places=6, msg="squashed at first, as apple.ts")
        self.assertNotEqual(out["seen"][1], out["seen"][2], "then it springs back")
        self.assertEqual(out["before"]["opacity"], 0, "appear: hidden until its moment")

    def test_hold_and_morph(self):
        out = self.run_js("M.hold(tl, 'pic', 0, 4); const h = calls[0];"
                          "const box = { style: {} }, a = { style: {} }, b = { style: {} };"
                          "M.morph(tl, box, a, b, 0.5, { fromBox: { x: 0, y: 0, w: 100, h: 50, r: 10 }, toBox: { x: 50, y: 20, w: 400, h: 300, r: 30 } });"
                          "const start = { ...box.style }, aStart = a.style.opacity, bStart = b.style.opacity;"
                          "const tw = calls.filter((c) => c[0] === 'to').pop(); tw[1].p = 1; tw[2].onUpdate();"
                          "console.log(JSON.stringify({ hold: [h[2].scale, h[3].scale, h[3].duration], start, end: box.style, aStart, bStart, aEnd: a.style.opacity, bEnd: b.style.opacity }));")
        self.assertEqual(out["hold"][0], 1)
        self.assertAlmostEqual(out["hold"][1], 1.0025 ** 120, places=6, msg="the kit's holdPush: 0.25% a frame for 4 s")
        self.assertEqual((out["start"]["width"], out["start"]["borderRadius"]), ("100px", "10px"))
        self.assertEqual((out["end"]["left"], out["end"]["width"], out["end"]["height"], out["end"]["borderRadius"]), ("50px", "400px", "300px", "30px"))
        self.assertEqual((out["aStart"], out["bStart"], out["aEnd"], out["bEnd"]), (1, 0, 0, 1), "its contents fade through")


if __name__ == "__main__":
    unittest.main()

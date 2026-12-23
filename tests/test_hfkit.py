"""HyperFrames films written as code (hfkit.py, `spliced film kit`): the film kit in the film's own kit/, its profile as
code, a block in the page's <head> Spliced keeps current, and the plan's 3D running on the same kit."""
import json, os, re, shutil, subprocess, sys, unittest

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

    def test_a_film_from_a_board_pairs_every_beat_with_the_scene_it_borrows(self):
        """`film kit --board`, as a reference's build brief starts a HyperFrames film: one frame per beat, each naming
        its composition, the first beat built, and Build pairing each beat with its scene (review.json refs)."""
        code, out = self.cli("board", "new", "Study: Demo one", "--from-film", "demo-one")
        self.assertEqual(code, 0, out)
        code, out = self.cli("film", "kit", "teaser", "--board", "Study: Demo one", "--profile", "none")
        self.assertEqual(code, 0, out)
        self.assertIn("beats from the board 'Study: Demo one'", out)
        with open(os.path.join(self.root, "library", "state.json")) as f:
            items = json.load(f)["boards"]["Study: Demo one"]["items"]
        sb = self.read("STORYBOARD.md")
        self.assertIn("board: Study: Demo one", sb)
        ids = re.findall(r"^## Frame \d+: .* \(compositions/([\w-]+)\.html\)$", sb, re.M)
        self.assertEqual(len(ids), len(items))
        self.assertIn(f"Borrows {items[0]['id']}", sb)
        self.assertTrue(os.path.isfile(self.path("compositions", ids[0] + ".html")), "the first beat is built, under its own id")
        self.assertIn(f'data-composition-id="{ids[0]}"', self.read("index.html"))
        with open(self.path("review.json")) as f:
            self.assertEqual(json.load(f)["beats"][ids[0]]["refs"], [items[0]["id"]])
        r = subprocess.run([sys.executable, "-c", "import json, sys; sys.path.insert(0, sys.argv[1]); import film; p = film.production('teaser'); "
                            "print(json.dumps([p['board'], [(b['id'], b['refs']) for b in p['beats']]]))", support.TOOLS],
                           capture_output=True, text=True, env={**os.environ, "SPLICED_PROJECT": self.root})
        board, beats = json.loads(r.stdout or "null") or [None, None]
        self.assertEqual((board, beats), ("Study: Demo one", [[ids[0], [items[0]["id"]]]]), r.stderr[-300:])
        code, out = self.cli("film", "kit", "teaser", "--board", "Study: Demo one")
        self.assertNotEqual(code, 0)
        self.assertIn("already started", out)
        code, out = self.cli("film", "kit", "other", "--board", "No such board")
        self.assertNotEqual(code, 0)
        self.assertIn("no board called", out)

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

    def test_a_new_film_is_measured_from_its_frame_and_says_so(self):
        self.cli("film", "kit", "teaser")
        beat = self.read("compositions", "open.html")
        self.assertIn('root = Spliced.fit("open")', beat)
        self.assertIn("padding: var(--safe)", beat)
        self.assertEqual(hfkit.fitting(self.path(), [{"id": "open", "src": "compositions/open.html"}]), {"open": []}, "no size in it is typed in pixels")

    def test_sizes_typed_for_one_frame_are_named_only_where_the_beat_says_it_fits(self):
        os.makedirs(self.path("compositions"))
        fit = 'const root = Spliced.fit("a");'
        cases = {'<style>h1 { font-size: 104px; margin: 0 }</style>' + fit: ["font-size: 104px"],
                 '<style>h1 { font-size: 104px }</style>': None,
                 '<style>h1 { font-size: 104px }</style>/* ' + fit + ' */': None,
                 '<style>h1 { font-size: 104px }</style>' + fit.replace('"a"', '"b"'): None,
                 '<style>/* was 104px: font-size: 104px */ h1 { font-size: calc(104 * var(--u)); border: 2px solid; filter: blur(20px); gap: 4px }</style>' + fit: [],
                 '<div style="width: 760px"></div><style>#root { grid-template-columns: 1fr 640px; padding: calc(4 * var(--u)) 90.5px }</style>' + fit: ["width: 760px", "grid-template-columns: 1fr 640px", "padding: calc(4 * var(--u)) 90.5px"]}
        for code, want in cases.items():
            with open(self.path("compositions", "a.html"), "w") as f:
                f.write(code)
            self.assertEqual(hfkit.fitting(self.path(), [{"id": "a", "src": "compositions/a.html"}]), {"a": want}, code)
        with open(os.path.join(os.path.dirname(self.path()), "outside.html"), "w") as f:
            f.write(fit)
        self.assertEqual(hfkit.fitting(self.path(), [{"id": "a", "src": "../outside.html"}]), {"a": None}, "only the film's own files are read")
        self.assertEqual(hfkit.fitting(self.path(), [{"id": "a", "src": "../../spliced.json"}, {"id": "b", "src": "compositions/none.html"}]), {"a": None, "b": None})
        lines = hfkit.typed_lines({"a": ["font-size: 104px"], "b": None, "c": []})
        self.assertEqual(len(lines), 1)
        self.assertIn("note a: it calls Spliced.fit but has sizes in px (font-size: 104px)", lines[0])

    def test_the_check_says_it(self):
        self.cli("film", "kit", "teaser")
        p = self.path("compositions", "open.html")
        text = self.read("compositions", "open.html").replace("calc(108 * var(--u))", "108px")
        with open(p, "w") as f:
            f.write(text)
        import argparse, contextlib, io
        from unittest import mock
        import film, hfcli
        done = mock.Mock(stdout='{"ok": true}', stderr="")
        out = io.StringIO()
        with mock.patch.object(hfcli, "available", return_value=True), mock.patch.object(hfcli, "argv", return_value=["x"]), mock.patch.object(film.subprocess, "run", return_value=done), \
                mock.patch.object(film, "hf_dir", return_value=self.path()), contextlib.redirect_stdout(out):
            film.cmd_check(argparse.Namespace(slug="teaser", timeout=5, limit=10, all=False, shapes=False))
        self.assertIn("note open: it calls Spliced.fit but has sizes in px (font-size: 108px)", out.getvalue())

    def test_a_first_beat_an_older_spliced_wrote_still_counts_as_not_written_yet(self):
        import film
        os.makedirs(self.path("compositions"))
        for fit in (True, False):
            text = hfkit.starter_beat("1920x1080", "open", "One place", "For every client", fit)
            with open(self.path("compositions", "open.html"), "w") as f:
                f.write(text)
            self.assertTrue(film._untouched_starter(self.path("compositions", "open.html"), "open"))
        self.assertIn("font-size: 108px", text)
        self.assertIn("padding: 0 9%", text)
        self.assertNotIn("--u", text)

    def test_the_guide_asks_for_what_a_render_can_find(self):
        import hfguide
        self.assertIn('Spliced.fit("<id>")', hfguide.CODE)
        self.assertNotIn("querySelector('#root", hfguide.CODE, "a render takes the id off a beat's root")
        with open(os.path.join(hfkit.SRC, "motion.js")) as f:
            self.assertNotRegex(f.read(), r"querySelector(All)?\(`", "HyperFrames' check calls that an error, in every film")

    def test_the_mcp_tool_starts_a_film_in_code(self):
        import mcp_server
        self.assertIn("film", next(t for t in mcp_server.TOOLS if t[0] == "film_kit")[3]["properties"]["action"]["enum"])


@unittest.skipUnless(shutil.which("node"), "needs node")
class MotionInNode(unittest.TestCase):
    """kit/motion.js's at() gives the curve the plan compiler gives the same role (one set of formulas)."""

    def test_a_beat_gets_its_frame(self):
        d = __import__("tempfile").mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        with open(os.path.join(hfkit.SRC, "motion.js")) as f:
            code = hfkit.profile_js({}, "none") + f.read()
        script = """globalThis.window = globalThis;
const el = (a) => ({ a, set: {}, style: { setProperty(k, v) { this[k] = v; } }, getAttribute: (k) => a[k], setAttribute(k, v) { a[k] = v; }, querySelectorAll: () => a.inner || [] });
const inner = el({}), main = el({}), host = el({ "data-composition-id": "open", inner: [inner] });
globalThis.document = { querySelector: () => main, querySelectorAll: () => [main, host] };
""" + code + """
const out = {};
for (const [w, h] of [[1920, 1080], [1080, 1920], [1080, 1080], [1080, 1350], [3840, 2160], [1080, 1440]]) {
  main.a["data-width"] = w; main.a["data-height"] = h;
  const r = Spliced.fit("open"); out[w + "x" + h] = [r === host, host.a["data-shape"], inner.a["data-shape"], host.style["--u"], host.style["--safe"], host.style["--safe-bottom"], Spliced.frame().shape];
}
let said = ""; try { Spliced.fit("nope"); } catch (e) { said = e.message; }
main.a["data-width"] = 3840; main.a["data-height"] = 2160;
let to; Spliced.motion.tween({ fromTo: (e, a) => { to = a; } }, host, { y: ["u", 40] }, { y: 0 }, 1);
console.log(JSON.stringify({ out, said, to }));"""
        with open(os.path.join(d, "t.cjs"), "w") as f:
            f.write(script)
        r = subprocess.run(["node", os.path.join(d, "t.cjs")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout)
        self.assertEqual(got["out"], {
            "1920x1080": [True, "wide", "wide", "1px", "97px 97px 97px 97px", "97px", "wide"],
            "1080x1920": [True, "tall", "tall", "1px", "307px 205px 691px 135px", "691px", "tall"],
            "1080x1080": [True, "square", "square", "1px", "97px 97px 97px 97px", "97px", "square"],
            "1080x1350": [True, "portrait", "portrait", "1px", "108px 97px 108px 97px", "108px", "portrait"],
            "3840x2160": [True, "wide", "wide", "2px", "194px 194px 194px 194px", "194px", "wide"],
            "1080x1440": [True, "portrait", "portrait", "1px", "115px 97px 115px 97px", "115px", "portrait"]})
        self.assertIn('Spliced.fit("nope")', got["said"])
        self.assertEqual(got["to"], {"y": 80}, "a move's distance in units")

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


if __name__ == "__main__":
    unittest.main()

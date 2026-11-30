"""HyperFrames films from a scene spec (spliced/hf.py): film.json in, index.html and one composition per scene out."""
import json, os, re, shutil, subprocess, sys, tempfile, unittest

import support
import hf

SPEC = {
    "title": "Acme Pay in 20 seconds", "format": "1920x1080",
    "theme": {"bg": "#0B0F14", "fg": "#F4F4F0", "accent": "#DFFF1A"},
    "scenes": [
        {"id": "open", "type": "title", "dur": 3.5, "kicker": "Introducing", "title": "Acme Pay", "subtitle": "Checkout that gets out of the way"},
        {"id": "fast", "type": "stat", "dur": 3, "value": 42, "suffix": "%", "label": "faster checkout for Globex shoppers"},
        {"id": "how", "type": "list", "dur": 4, "heading": "Three taps to paid", "items": ["Scan", "Confirm", "Done"], "bg": "#1B2330"},
        {"id": "say", "type": "quote", "dur": 3.5, "quote": "Our queue disappeared overnight.", "by": "Head of Retail, Globex"},
        {"id": "pic", "type": "media", "dur": 2, "src": "assets/shot.png", "caption": "In the store", "fit": "framed"},
        {"id": "own", "type": "html", "dur": 2, "src": "compositions/own.html"},
        {"id": "end", "type": "endcard", "dur": 3, "title": "Acme Pay", "cta": "Start free", "url": "acme.example", "out": "fade"},
    ],
}
OWN = "<!doctype html><html><body><template><div id=\"root\" data-composition-id=\"own\"></div></template></body></html>\n"


class Spec(unittest.TestCase):
    def test_a_good_spec_has_no_problems(self):
        self.assertEqual(hf.validate(SPEC), [])

    def test_problems_are_short_sentences_that_say_what_to_do(self):
        bad = {"format": "wide", "scenes": [
            {"id": "Open", "type": "title", "dur": 3},
            {"id": "x", "type": "chart", "dur": 2},
            {"id": "y", "type": "stat", "dur": 500, "value": "lots", "label": "a" * 90, "colour": "red"},
            {"id": "y", "type": "list", "dur": 2, "items": ["1", "2", "3", "4", "5", "6"], "in": "spin"},
            {"id": "z", "type": "media", "dur": 2, "src": "../../secret.png"},
        ]}
        out = "\n".join(hf.validate(bad))
        for want in ["format 'wide'", "id must be lowercase", "title needs title", "type 'chart' is not one of",
                     "dur must be seconds", "value must be a number", "keep it under 70", "has no field 'colour'",
                     "id 'y' is used twice", "at most 5", "in 'spin' is not one of", "inside the film folder"]:
            self.assertIn(want, out)
        self.assertEqual(hf.validate({"scenes": []}), ["scenes: a list of at least one scene"])

    def test_nothing_from_the_spec_reaches_css_js_or_a_url_unchecked(self):
        attempts = [
            ({"theme": {"bg": "#000; } </style><script>alert(1)</script>"}}, "theme.bg must be a colour"),
            ({"theme": {"font": "Inter'; } body { background: url(https://x.example/a"}}, "theme.font must be a typeface name"),
            ({"motion": {"ease": "power3.out\"});alert(1);//"}}, "motion.ease must be a GSAP ease"),
            ({"motion": {"pace": "1; alert(1)"}}, "motion.pace must be a number"),
            ({"scenes": [{"id": "a", "type": "title", "dur": 2, "title": "x", "accent": "red;}*{x:url(//e)"}]}, "accent must be a colour"),
            ({"scenes": [{"id": "a", "type": "title", "dur": 2, "title": "x", "bg": "https://x.example/a.jpg"}]}, "bg must be a colour or a picture in the film folder"),
            ({"scenes": [{"id": "a", "type": "media", "dur": 2, "src": "https://x.example/a.jpg"}]}, "inside the film folder"),
            ({"scenes": [{"id": "a", "type": "media", "dur": 2, "src": "/etc/passwd"}]}, "inside the film folder"),
            ({"scenes": [{"id": "a", "type": "html", "dur": 2, "src": "//x.example/evil.html"}]}, "inside the film folder"),
            ({"audio": [{"id": "m", "src": "https://x.example/a.mp3"}]}, "a src inside the film folder"),
            ({"audio": [{"id": "m", "src": "a.mp3", "volume": "1\"><script>"}]}, "start, dur and volume are numbers"),
        ]
        for patch, want in attempts:
            spec = {**json.loads(json.dumps(SPEC)), **patch}
            self.assertIn(want, "\n".join(hf.validate(spec)), patch)

    def test_scenes_follow_one_another(self):
        starts = [t for _, t in hf.timeline(SPEC)]
        self.assertEqual(starts, [0, 3.5, 6.5, 10.5, 14.0, 16.0, 18.0])

    def test_describe_names_every_type_and_move(self):
        d = hf.describe()
        for k in list(hf.SCENES) + list(hf.ENTER) + list(hf.EXIT):
            self.assertIn(k, d)
        self.assertLess(len(d), 2500, "the whole vocabulary stays a few hundred tokens")


class Compile(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="hf-")
        self.addCleanup(shutil.rmtree, self.d, ignore_errors=True)
        os.makedirs(os.path.join(self.d, "compositions"))
        with open(os.path.join(self.d, "compositions", "own.html"), "w") as f:
            f.write(OWN)
        self.write(SPEC)

    def write(self, spec):
        with open(os.path.join(self.d, "film.json"), "w") as f:
            json.dump(spec, f)

    def read(self, rel):
        with open(os.path.join(self.d, rel)) as f:
            return f.read()

    def test_writes_the_root_and_one_composition_per_kit_scene(self):
        r = hf.compile_film(self.d)
        self.assertEqual(r["scenes"], 7)
        self.assertEqual(r["duration"], 21)
        self.assertEqual(sorted(r["written"]), sorted(["index.html"] + [f"compositions/{i}.html" for i in ("open", "fast", "how", "say", "pic", "end")]))
        self.assertEqual(r["missing"], ["assets/shot.png"], "media the spec names but the folder lacks is reported")
        idx = self.read("index.html")
        self.assertIn('data-composition-id="main"', idx)
        self.assertIn('data-duration="21"', idx)
        hosts = re.findall(r'data-composition-id="([a-z-]+)" data-composition-src="([^"]+)" data-start="([\d.]+)" data-duration="([\d.]+)"', idx)
        self.assertEqual([h[0] for h in hosts], ["open", "fast", "how", "say", "pic", "own", "end"])
        self.assertEqual(hosts[5][1], "compositions/own.html", "a hand-written scene is mounted from where it is")
        self.assertEqual((hosts[1][2], hosts[1][3]), ("3.5", "3"))
        self.assertIn('window.__timelines["main"]', idx)
        self.assertIn(f'integrity="{hf.GSAP_SRI}" crossorigin="anonymous"', idx, "GSAP runs only as the exact file pinned")
        self.assertNotIn("<template>", idx.split("<body>")[1].split("</body>")[0], "the root is standalone, never templated")

    def test_each_composition_keeps_the_contract(self):
        hf.compile_film(self.d)
        for sid in ("open", "fast", "how", "say", "pic", "end"):
            html = self.read(f"compositions/{sid}.html")
            tpl = html.split("<template>")[1].split("</template>")[0]
            self.assertIn("<style>", tpl, "styles go inside the template")
            self.assertIn(f'data-composition-id="{sid}"', tpl)
            self.assertIn(f'window.__timelines["{sid}"] = tl;', tpl)
            self.assertEqual(tpl.count("gsap.timeline("), 1, "exactly one paused timeline")
            self.assertIn("paused: true", tpl)
            # every rule and every tween is scoped to its scene, so scenes never touch each other in the assembled page
            for sel in re.findall(r"(?m)^([^{}\n]+?)\s*\{", tpl.split("<style>")[1].split("</style>")[0]):
                for part in sel.split(","):
                    self.assertIn(f'[data-composition-id="{sid}"]', part, sel)
            targets = re.findall(r"tl\.(?:fromTo|to)\(\"((?:[^\"\\]|\\.)*)\"", tpl)
            self.assertTrue(targets, sid)
            for target in targets:
                self.assertIn(f'[data-composition-id=\\"{sid}\\"]', target)
            self.assertNotIn("crossorigin", tpl)
            self.assertNotIn("Math.random", tpl)
        stat = self.read("compositions/fast.html")
        self.assertIn("innerText:42", stat, "the number counts up without callbacks, so any frame can be rendered on its own")
        self.assertNotIn(">42<", stat)

    def test_text_is_escaped(self):
        spec = json.loads(json.dumps(SPEC))
        spec["scenes"][0]["title"] = "<script>alert(1)</script>"
        self.write(spec)
        hf.compile_film(self.d)
        html = self.read("compositions/open.html")
        self.assertNotIn("<script>alert", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html.replace('<span class="w">', "").replace("</span>", ""))

    def test_compiling_twice_writes_the_same_files(self):
        hf.compile_film(self.d)
        first = {f: self.read(f) for f in ("index.html", "compositions/how.html")}
        hf.compile_film(self.d)
        self.assertEqual(first, {f: self.read(f) for f in first})

    def test_a_file_written_by_hand_is_never_replaced(self):
        hf.compile_film(self.d)
        with open(os.path.join(self.d, "compositions", "how.html"), "w") as f:
            f.write("<!-- mine -->\n")
        r = hf.compile_film(self.d)
        self.assertEqual(r["kept"], ["compositions/how.html"])
        self.assertEqual(self.read("compositions/how.html"), "<!-- mine -->\n")
        self.assertEqual(self.read("compositions/own.html"), OWN, "the escape hatch is never written")
        with open(os.path.join(self.d, "index.html"), "w") as f:
            f.write("<html>mine</html>")
        with self.assertRaises(hf.SpecError):
            hf.compile_film(self.d)

    def test_a_bad_spec_writes_nothing(self):
        spec = json.loads(json.dumps(SPEC))
        spec["scenes"][1]["value"] = "lots"
        self.write(spec)
        with self.assertRaises(hf.SpecError) as e:
            hf.compile_film(self.d)
        self.assertIn("value must be a number", str(e.exception))
        self.assertFalse(os.path.exists(os.path.join(self.d, "index.html")))

    def test_vertical_and_audio(self):
        spec = json.loads(json.dumps(SPEC))
        spec["format"] = "1080x1920"
        spec["audio"] = [{"id": "music", "src": "assets/bed.mp3", "volume": 0.4}]
        self.write(spec)
        hf.compile_film(self.d)
        idx = self.read("index.html")
        self.assertIn('data-width="1080" data-height="1920"', idx)
        self.assertRegex(idx, r'<audio id="music" src="assets/bed.mp3" data-start="0" data-duration="21" [^>]*data-volume="0.4">')


class Cli(unittest.TestCase):
    """`spliced film compile` and the film commands that read a film built from film.json."""

    def setUp(self):
        self.root = support.project(self)
        self.film = os.path.join(self.root, "videos", "teaser")
        os.makedirs(self.film)
        spec = json.loads(json.dumps(SPEC))
        spec["scenes"] = [s for s in spec["scenes"] if s["type"] != "html"]
        with open(os.path.join(self.film, "film.json"), "w") as f:
            json.dump(spec, f)

    def run_cli(self, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        return subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, *args],
                              capture_output=True, text=True, env={**env, "SPLICED_OFFLINE": "1"}, timeout=60)

    def test_compile_status_and_context(self):
        r = self.run_cli("film", "status", "teaser")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("film.json is newer than index.html: run film compile", r.stdout)
        r = self.run_cli("film", "compile", "teaser")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("teaser: 6 scenes, 19s, 1920x1080: wrote 7 files", r.stdout)
        st = self.run_cli("film", "status", "teaser").stdout
        self.assertIn("(hyperframes, videos/teaser)", st)
        self.assertIn("Plan: videos/teaser/film.json", st)
        self.assertNotIn("run film compile", st)
        self.assertRegex(st, r"2\. \[todo +\] fast +0:03\.50-0:06\.50  42%")
        ctx = self.run_cli("film", "context", "teaser").stdout
        self.assertIn("Built from film.json", ctx)
        self.assertIn('"stat: 42% | faster checkout for Globex shoppers"', ctx)
        self.assertIn("teaser", self.run_cli("film", "list").stdout)

    def test_scenes_and_errors(self):
        self.assertIn("in: none, fade, rise", self.run_cli("film", "scenes").stdout)
        with open(os.path.join(self.film, "film.json"), "w") as f:
            json.dump({"scenes": [{"id": "a", "type": "title", "dur": 2}]}, f)
        r = self.run_cli("film", "compile", "teaser")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("title needs title", r.stderr)
        r = self.run_cli("film", "compile", "nothing-here")
        self.assertIn("no film.json for nothing-here", r.stderr)
        for bad in ("../../etc", "a/b", ".."):
            r = self.run_cli("film", "compile", bad)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("is not a film name", r.stderr)


HFCLI = os.environ.get("HYPERFRAMES_CLI") or shutil.which("hyperframes")


@unittest.skipUnless(HFCLI, "set HYPERFRAMES_CLI to a hyperframes binary (npm i hyperframes@0.10.0) to lint the output")
class Lint(unittest.TestCase):
    """What the compiler writes passes HyperFrames' own lint, for every scene type."""

    def test_hyperframes_lint_passes(self):
        d = tempfile.mkdtemp(prefix="hf-lint-")
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        os.makedirs(os.path.join(d, "compositions"))
        os.makedirs(os.path.join(d, "assets"))
        shutil.copy(os.path.join(support.FIXTURE, "remotion", "public", "films", "demo", "plate.png"), os.path.join(d, "assets", "shot.png"))
        with open(os.path.join(d, "compositions", "own.html"), "w") as f:
            f.write(OWN.replace('data-composition-id="own"', 'data-composition-id="own" data-width="1920" data-height="1080"'))
        with open(os.path.join(d, "film.json"), "w") as f:
            json.dump(SPEC, f)
        hf.compile_film(d)
        env = {**os.environ, "HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1", "HYPERFRAMES_NO_UPDATE_CHECK": "1"}
        r = subprocess.run([HFCLI, "lint", "--json"], cwd=d, capture_output=True, text=True, env=env, timeout=180)
        out = json.loads(r.stdout[r.stdout.index("{"):])
        self.assertEqual(out.get("errorCount"), 0, r.stdout[:2000])


if __name__ == "__main__":
    unittest.main()

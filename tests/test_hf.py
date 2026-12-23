"""HyperFrames films from a scene spec (spliced/hf.py, hfmotion.py): film.json in, one index.html out."""
import html, json, os, re, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

import support
import hf
import hfmotion

SPEC = {
    "title": "Acme Pay in 20 seconds", "format": "1920x1080",
    "theme": {"bg": "#0B0F14", "fg": "#F4F4F0", "accent": "#DFFF1A"},
    "variables": [{"id": "merchant", "type": "text", "default": "Globex"}, {"id": "saving", "type": "number", "default": 42},
                  {"id": "brand", "type": "color", "default": "#7DD3FC"}, {"id": "shot", "type": "image", "default": "assets/shot.png"}],
    "scenes": [
        {"id": "open", "type": "title", "dur": 3.5, "kicker": "For {{merchant}}", "title": "Acme Pay", "subtitle": "Checkout that gets out of the way"},
        {"id": "fast", "type": "stat", "dur": 3, "value": "{{saving}}", "suffix": "%", "label": "faster checkout for {{merchant}}", "accent": "{{brand}}"},
        {"id": "how", "type": "list", "dur": 4, "heading": "Three taps to paid", "items": ["Scan", "Confirm", "Done"], "bg": "#1B2330"},
        {"id": "say", "type": "quote", "dur": 3.5, "quote": "Our queue disappeared overnight.", "by": "Head of Retail, Globex"},
        {"id": "pic", "type": "media", "dur": 2, "src": "{{shot}}", "caption": "In the store", "fit": "framed"},
        {"id": "side", "type": "split", "dur": 2, "heading": "Built for counters", "src": "assets/shot.png", "side": "left"},
        {"id": "app", "type": "device", "dur": 2, "src": "assets/shot.png", "frame": "browser", "url": "pay.acme.example"},
        {"id": "mark", "type": "logo", "dur": 2, "src": "assets/logo.svg", "name": "Acme"},
        {"id": "vs", "type": "compare", "dur": 2, "left_title": "Before", "left": ["Queues"], "right_title": "After", "right": ["None"]},
        {"id": "bars", "type": "chart", "dur": 2, "bars": [{"label": "Cash", "value": 40}, {"label": "Acme", "value": "{{saving}}"}]},
        {"id": "own", "type": "html", "dur": 2, "src": "compositions/own.html"},
        {"id": "end", "type": "endcard", "dur": 3, "title": "Try it at {{merchant}}", "cta": "Start free", "url": "acme.example", "out": "fade"},
    ],
}
OWN = ('<!doctype html><html><body><template><div id="root" data-composition-id="own" data-width="1920" data-height="1080"></div>'
       '<script>window.__timelines["own"] = gsap.timeline({ paused: true });</script></template></body></html>\n')
PLATE = os.path.join(support.FIXTURE, "remotion", "public", "films", "demo", "plate.png")


def copy(spec):
    return json.loads(json.dumps(spec))


class Spec(unittest.TestCase):
    def test_a_good_spec_has_no_problems(self):
        self.assertEqual(hf.validate(SPEC), [])
        self.assertEqual(hf.validate(hf.specimen()), [])

    def test_problems_are_short_sentences_that_say_what_to_do(self):
        bad = {"format": "wide", "scenes": [
            {"id": "Open", "type": "title", "dur": 3},
            {"id": "x", "type": "chart", "dur": 2, "bars": [{"label": "a"}]},
            {"id": "y", "type": "stat", "dur": 500, "value": "lots", "label": "a" * 90, "colour": "red"},
            {"id": "y", "type": "list", "dur": 2, "items": ["1", "2", "3", "4", "5", "6"], "in": "spin"},
            {"id": "z", "type": "media", "dur": 2, "src": "../../secret.png"},
            {"id": "w", "type": "device", "dur": 2, "src": "a.png", "frame": "tablet"},
            {"id": "v", "type": "title", "dur": 2, "title": "Hi {{nobody}}", "change": "spin"},
        ]}
        out = "\n".join(hf.validate(bad))
        for want in ["format 'wide'", "id must be lowercase", "title needs title", "needs a number value",
                     "dur must be seconds", "value must be a number", "keep it under 70", "has no field 'colour'",
                     "id 'y' is used twice", "at most 5", "in 'spin' is not one of", "inside the film folder",
                     "frame is one of laptop, phone, browser", "uses {{nobody}}, which isn't in variables", "change 'spin' is not one of"]:
            self.assertIn(want, out)
        self.assertEqual(hf.validate({"scenes": []}), ["scenes: a list of at least one scene"])

    def test_variables_are_checked_by_type(self):
        spec = copy(SPEC)
        spec["scenes"][1]["value"] = "{{merchant}}"
        spec["scenes"][1]["accent"] = "{{saving}}"
        spec["scenes"][4]["src"] = "{{brand}}"
        spec["variables"].append({"id": "bad", "type": "image", "default": "https://x.example/a.png"})
        out = "\n".join(hf.validate(spec))
        for want in ["{{merchant}} is not a number variable", "{{saving}} is not a colour variable", "{{brand}} is not an image variable",
                     "variable bad: its default must be a picture in the film folder"]:
            self.assertIn(want, out)

    def test_nothing_from_the_spec_reaches_css_js_or_a_url_unchecked(self):
        attempts = [
            ({"theme": {"bg": "#000; } </style><script>alert(1)</script>"}}, "theme.bg must be a colour"),
            ({"theme": {"font": "Inter'; } body { background: url(https://x.example/a"}}, "theme.font must be a typeface name"),
            ({"motion": {"base": "spin"}}, "motion.base is one of"),
            ({"motion": {"pace": "1; alert(1)"}}, "motion.pace must be a number"),
            ({"motion": {"transition": ["</script>"]}}, "motion.transition is a list of"),
            ({"scenes": [{"id": "a", "type": "title", "dur": 2, "title": "x", "accent": "red;}*{x:url(//e)"}]}, "accent must be a colour"),
            ({"scenes": [{"id": "a", "type": "title", "dur": 2, "title": "x", "bg": "https://x.example/a.jpg"}]}, "bg must be a colour"),
            ({"scenes": [{"id": "a", "type": "media", "dur": 2, "src": "https://x.example/a.jpg"}]}, "inside the film folder"),
            ({"scenes": [{"id": "a", "type": "media", "dur": 2, "src": "/etc/passwd"}]}, "inside the film folder"),
            ({"scenes": [{"id": "a", "type": "html", "dur": 2, "src": "//x.example/evil.html"}]}, "inside the film folder"),
            ({"audio": [{"id": "m", "src": "https://x.example/a.mp3"}]}, "a src inside the film folder"),
            ({"audio": [{"id": "m", "src": "a.mp3", "volume": "1\"><script>"}]}, "start, dur and volume are numbers"),
            ({"variables": [{"id": "x\"><script>", "type": "text", "default": "a"}]}, "variables: each needs an id"),
        ]
        for patch, want in attempts:
            spec = {**copy(SPEC), **patch}
            self.assertIn(want, "\n".join(hf.validate(spec)), patch)

    def test_scenes_follow_one_another(self):
        self.assertEqual([t for _, t in hf.timeline(SPEC)][:4], [0, 3.5, 6.5, 10.5])

    def test_describe_names_every_type_and_move_in_a_few_hundred_tokens(self):
        d = hf.describe()
        for k in list(hf.SCENES) + list(hf.ENTER) + list(hf.EXIT) + list(hf.CHANGES) + list(hfmotion.BASES):
            self.assertIn(k, d)
        self.assertLess(len(d), 3600)

    def test_the_specimen_shows_every_scene_and_move(self):
        sp = hf.specimen()
        self.assertEqual({s["type"] for s in sp["scenes"]} | {"html"}, set(hf.SCENES))
        self.assertTrue(set(hf.ENTER) - {"none", "words"} <= {s.get("in") for s in sp["scenes"]})
        self.assertTrue(set(hf.EXIT) - {"none"} <= {s.get("out") for s in sp["scenes"]})
        self.assertTrue(set(hf.CHANGES) <= {s.get("change") for s in sp["scenes"]})


class Look(unittest.TestCase):
    def test_a_palette_is_read_by_name_then_by_light(self):
        named = [{"hex": "#E4572E", "name": "signal"}, {"hex": "#FFF8EE", "name": "paper"}, {"hex": "#1B1B1F", "name": "ink"}]
        self.assertEqual(hf.pick_theme(named), {"bg": "#FFF8EE", "fg": "#1B1B1F", "accent": "#E4572E"})
        t = hf.pick_theme([{"hex": "#0A0A12"}, {"hex": "#3355FF"}, {"hex": "#F2F2F2"}])
        self.assertEqual((t["bg"], t["accent"]), ("#0A0A12", "#3355FF"))
        self.assertGreater(hf.contrast(t["fg"], t["bg"]), 7)
        self.assertEqual(hf.pick_theme([]), {})

    def test_the_film_changes_the_profile_and_typefaces_load(self):
        prof = {"palette": [{"hex": "#FFF8EE", "name": "paper"}, {"hex": "#1B1B1F", "name": "ink"}],
                "fonts": {"headline": {"family": "Space Grotesk", "source": "google"}, "text": {"family": "Corp Sans", "source": "local"}}}
        look = hf.Look({"theme": {"accent": "#E4572E"}}, prof)
        self.assertEqual((look.bg, look.fg, look.accent, look.head, look.body), ("#FFF8EE", "#1B1B1F", "#E4572E", "Space Grotesk", "Corp Sans"))
        links, faces = look.font_head()
        self.assertEqual(len(links), 1)
        self.assertIn("family=Space+Grotesk", links[0])
        self.assertIn("@font-face { font-family: 'Corp Sans'; src: local('Corp Sans'); }", faces)
        one = hf.Look({}, {"fonts": {"headline": {"family": "Space Grotesk", "source": "google"}}})
        self.assertEqual((one.font_head()[1], len(one.font_head()[0])), ("", 1), "one Google face for headings and text")
        self.assertEqual(hf.Look({}, {"fonts": {"headline": {"family": "Bad'; }", "source": "google"}}}).head, "", "an odd name never reaches CSS")


class Motion(unittest.TestCase):
    def test_derive_follows_the_kit(self):
        self.assertEqual(hfmotion.derive({"base": "soft"})["roles"]["enter"], {**hfmotion.BASES["soft"]["roles"]["enter"]})
        slow = hfmotion.derive({"base": "soft", "pace": 1.5, "bounce": 0.2, "stagger": 0.2, "transition": ["whip", "blur"], "text": ["grey-to-ink"]})
        self.assertEqual(slow["roles"]["enter"]["seconds"], 0.9)
        self.assertEqual(slow["roles"]["ui"]["kind"], "spring", "a bounce turns a UI tween into a spring of the same length")
        self.assertAlmostEqual(slow["roles"]["ui"]["zeta"], 0.8)
        self.assertEqual(slow["roles"]["enter"]["kind"], "tween", "bounce only touches ui and emphasis")
        self.assertEqual((slow["stagger"], slow["viewChange"]["kind"], slow["text"]), (0.2, "blurThrough", "greyToInk"))
        self.assertEqual(hfmotion.derive({"base": "nope"})["name"], "soft")
        self.assertEqual(hfmotion.derive({"base": "nope"})["unknown_base"], "nope")
        self.assertNotIn("unknown_base", hfmotion.derive({"base": "apple"}))
        apple = hfmotion.derive({"base": "apple", "pace": 2})
        self.assertAlmostEqual(apple["roles"]["enter"]["omega"], hfmotion.BASES["apple"]["roles"]["enter"]["omega"] / 2, 3)

    def test_springs_settle_and_eases_are_expressions(self):
        w, z = hfmotion.apple(0.5, 0.3)
        self.assertGreater(max(hfmotion.spring_step(t / 100, w, z) for t in range(100)), 1.0, "a bouncy spring overshoots")
        self.assertLess(abs(1 - hfmotion.spring_step(hfmotion.settle(w, z), w, z)), 0.003)
        for name in hfmotion.BASES:
            for r, spec in hfmotion.derive({"base": name})["roles"].items():
                expr, secs = hfmotion.ease(spec)
                self.assertRegex(expr, r"^E\.(bz|path|land|sp)\([-\d.,\[\]e]+\)$", (name, r))
                self.assertGreater(secs, 0)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_spring_ends_on_its_target_without_a_step(self):
        w, z = hfmotion.apple(0.55, 0)   # a smooth UI spring: it is still 0.2% short when its tween ends
        d = hfmotion.settle(w, z)
        xs = [i / 1000 for i in range(1001)]
        js = hfmotion.RUNTIME_JS + f"\nconst f = E.sp({w},{z},{d}); console.log(JSON.stringify({xs}.map(f)));"
        got = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30).stdout)
        self.assertEqual(got[-1], 1)
        self.assertLess(1 - got[-2], 0.0005, "the frame before the end is already at the target, not 0.2% short of it")
        self.assertTrue(all(b >= a for a, b in zip(got, got[1:])), "it never turns back")
        kit = [hfmotion.spring_step(x * d, w, z) for x in xs]
        self.assertLess(max(abs(a - b) for a, b in zip(got, kit)), 0.0021, "and it stays within 0.2% of the kit's spring")

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_javascript_eases_match_the_kit(self):
        ts = (0, 0.1, 0.3, 0.5, 0.8, 1)
        exprs = ["E.bz(0.05,0.7,0.1,1)", "E.land(0.2)", f"E.path({hfmotion.PATHS['emphasized']})".replace(" ", ""), "E.sp(10.47,0.7,1.2)"]
        js = hfmotion.RUNTIME_JS + "\nconsole.log(JSON.stringify([" + ",".join(f"({e})({t})" for e in exprs for t in ts) + "]));"
        got = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30).stdout)
        land = [0 if t <= 0 else 1 if t >= 1 else (1 - 0.8 ** (t * 30)) / (1 - 0.8 ** 30) for t in ts]
        spring = [hfmotion.spring_step(t * 1.2, 10.47, 0.7) / hfmotion.spring_step(1.2, 10.47, 0.7) if t < 1 else 1 for t in ts]
        for a, b in zip(got[6:12] + got[18:], land + spring):
            self.assertAlmostEqual(a, b, 4)
        self.assertEqual((got[0], got[5], got[12], got[17]), (0, 1, 0, 1))
        self.assertTrue(all(0 <= x <= 1.0001 for x in got[:18]), "curves stay within 0..1")


class Compile(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="hf-")
        self.addCleanup(shutil.rmtree, self.d, ignore_errors=True)
        os.makedirs(os.path.join(self.d, "compositions"))
        os.makedirs(os.path.join(self.d, "assets"))
        with open(os.path.join(self.d, "compositions", "own.html"), "w") as f:
            f.write(OWN)
        for name in ("shot.png", "logo.svg"):
            shutil.copy(PLATE, os.path.join(self.d, "assets", name))
        self.write(SPEC)

    def write(self, spec):
        with open(os.path.join(self.d, "film.json"), "w") as f:
            json.dump(spec, f)

    def read(self, rel):
        with open(os.path.join(self.d, rel)) as f:
            return f.read()

    def test_one_root_with_a_section_per_kit_scene(self):
        r = hf.compile_film(self.d)
        self.assertEqual((r["scenes"], r["duration"], r["written"], r["missing"]), (12, 31, ["index.html"], []))
        idx = self.read("index.html")
        self.assertIn('data-composition-id="main"', idx)
        self.assertIn('data-duration="31"', idx)
        sections = re.findall(r'<section id="scene-([a-z-]+)" class="clip scene" data-scene="\1" data-start="([\d.]+)" data-duration="([\d.]+)"', idx)
        self.assertEqual([s[0] for s in sections], ["open", "fast", "how", "say", "pic", "side", "app", "mark", "vs", "bars", "end"])
        self.assertEqual(sections[1][1:], ("3.5", "3"))
        self.assertIn('data-composition-id="own" data-composition-src="compositions/own.html" data-start="26"', idx, "a hand-written scene is mounted as is")
        self.assertEqual(idx.count("gsap.timeline("), 1, "one paused timeline")
        self.assertIn('window.__timelines["main"] = tl;', idx)
        self.assertIn(f'integrity="{hf.GSAP_SRI}" crossorigin="anonymous"', idx, "GSAP runs only as the exact file pinned")
        self.assertNotIn("<template>", idx)
        self.assertNotIn("Math.random", idx)
        self.assertEqual(idx.count("crossorigin"), 1, "never on media")
        style = idx.split("<style>")[1].split("</style>")[0]   # every rule and tween is scoped to its scene
        rules = re.findall(r"(?m)^\s*(\[data-scene[^{]+)\{", style)
        self.assertGreater(len(rules), 100)
        for sel in rules:
            for part in sel.split(","):
                self.assertRegex(part.strip(), r'^\[data-scene="[a-z-]+"\]')
        targets = re.findall(r'tl\.(?:fromTo|to)\("((?:[^"\\]|\\.)*)"', idx)
        self.assertGreater(len(targets), 30)
        for t in targets:
            self.assertTrue(t.startswith('[data-scene=\\"'), t)

    def test_variables_are_declared_and_bound(self):
        hf.compile_film(self.d)
        idx = self.read("index.html")
        decl = json.loads(html.unescape(re.search(r'data-composition-variables="([^"]+)"', idx).group(1)))
        self.assertEqual([(v["id"], v["type"]) for v in decl], [("merchant", "string"), ("saving", "number"), ("brand", "color"), ("shot", "string")])
        self.assertIn('<span data-var-text="merchant">Globex</span>', idx)
        self.assertIn('data-var-src="shot"', idx)
        self.assertIn("var(--brand)", idx)
        self.assertIn('innerText:(+V["saving"] || 42)', idx, "a number variable is read once, when the film starts")

    def test_the_profile_sets_look_motion_and_logo(self):
        spec = copy(SPEC)
        del spec["theme"]
        spec["scenes"] = spec["scenes"][:-1] + [{"id": "end", "type": "endcard", "dur": 2, "title": "Bye"}]
        self.write(spec)
        prof = {"palette": [{"hex": "#FFF8EE", "name": "paper"}, {"hex": "#1B1B1F", "name": "ink"}, {"hex": "#E4572E", "name": "accent"}],
                "fonts": {"headline": {"family": "Space Grotesk", "source": "google"}},
                "motion": {"base": "apple", "transition": ["blur"]}, "logo": "assets/logo.svg"}
        r = hf.compile_film(self.d, prof)
        self.assertEqual((r["look"], r["motion"]), ({"bg": "#FFF8EE", "fg": "#1B1B1F", "accent": "#E4572E", "font": "Space Grotesk"}, "apple"))
        idx = self.read("index.html")
        self.assertIn("fonts.googleapis.com/css2?family=Space+Grotesk", idx)
        self.assertIn("E.sp(", idx, "apple's springs")
        self.assertIn('"filter":"blur(16px)"', idx, "the profile's scene change")
        end = idx.split('<section id="scene-end"')[1].split("</section>")[0]
        self.assertIn('src="assets/logo.svg"', end, "an end card with no logo takes the profile's")
        self.assertEqual(r["motion_note"], "", "a kit base moves as itself, with nothing to say")

    def test_a_profile_whose_motion_is_the_projects_own_says_it_moves_as_soft(self):
        self.write(SPEC)
        r = hf.compile_film(self.d, {"motion": {"base": "acme"}})   # a hand-tuned profile in the project's profiles.ts
        self.assertEqual(r["motion"], "soft")
        self.assertIn("'acme' isn't one HyperFrames films have", r["motion_note"])
        self.assertIn(r["motion_note"], hf.summary(r))
        self.assertIn("moves as soft", hfmotion.describe(hfmotion.derive({"base": "acme"})))

    def test_the_rules_for_less_room_never_reach_a_wide_film(self):
        def page(fmt, rules):
            with tempfile.TemporaryDirectory() as d, mock.patch.object(hf, "narrow_css", rules):
                spec = {**hf.write_specimen(d), "format": fmt}
                with open(os.path.join(d, "film.json"), "w") as f:
                    json.dump(spec, f)
                hf.compile_film(d)
                with open(os.path.join(d, "index.html"), encoding="utf-8") as f:
                    return f.read()
        real, none = hf.narrow_css, lambda sc: None
        for fmt in ("1920x1080", "1280x720", "1440x1080"):
            self.assertTrue(page(fmt, real) == page(fmt, none), f"{fmt} changed")
        for fmt in ("1080x1920", "1080x1080", "1080x1350"):
            self.assertFalse(page(fmt, real) == page(fmt, none), fmt)

    def test_a_long_word_makes_a_headline_smaller_and_a_short_one_never_does(self):
        self.assertEqual(hf.fit_words("One place for it", 162, 739), 162)
        self.assertLess(hf.fit_words("Internationalization", 162, 739), 90)
        self.assertLess(hf.fit_words("reconciled", 162, 739, caps=True), hf.fit_words("reconciled", 162, 739))
        self.assertEqual(hf.fit_words("", 162, 739), 162)

    def test_a_headline_never_gets_smaller_than_the_text_under_it(self):
        def compiled(film):
            with tempfile.TemporaryDirectory() as d:
                with open(os.path.join(d, "film.json"), "w") as f:
                    json.dump(film, f)
                hf.compile_film(d)
                with open(os.path.join(d, "index.html"), encoding="utf-8") as f:
                    return f.read()
        for fmt, least in (("1080x1920", 58), ("1080x1350", 58), ("1080x1080", 50)):
            film = {"format": fmt, "scenes": [{"id": f"{kind}-{i}", "type": kind, "dur": 2, key: words} for kind, key in (("title", "title"), ("endcard", "title"), ("quote", "quote"))
                                              for i, words in enumerate(("Rechtsschutzversicherungsgesellschaften", "See acme.example.com/pricing-and-plans today"))]}
            page = compiled(film)
            sizes = [int(n) for n in re.findall(r"\.(?:title|heading|quote) \{ font-size:(\d+)px; overflow-wrap:anywhere;", page)]
            self.assertEqual(sizes, [least] * 6, fmt)
            self.assertIn("acme.<wbr>example.<wbr>com/<wbr>pricing-<wbr>and-<wbr>plans", page)
        self.assertNotIn("<wbr>", compiled({**film, "format": "1920x1080"}))
        film["scenes"] = [{"id": "a", "type": "illustration", "dur": 2, "src": "assets/a.svg", "side": "left", "heading": "Rechtsschutzversicherungsgesellschaften"}]
        self.assertRegex(compiled(film), r"\.illo \{ order:-1;")   # no room beside the picture: under it, the picture still first

    def test_words_without_spaces_wrap_and_stay_large(self):
        for words in ("すべてのクライアントを一つの場所で管理する", "在一个地方管理所有客户和项目", "Acmeで請求書をまとめて管理"):
            self.assertEqual(hf.fit_words(words, 162, 739), 162, words)
        self.assertEqual(hf.word_width("e\u0301"), hf.word_width("e"))   # a mark over a letter takes no room
        self.assertEqual(hf.fit_words("จัดการลูกค้าทั้งหมดของคุณในที่เดียว", 162, 739), 100)   # its words, not the whole line
        korean = "모든 클라이언트를 한곳에서 관리하세요"
        self.assertEqual(hf.fit_words(korean, 162, 739), hf.fit_words("클라이언트를", 162, 739))   # by the word: six letters, each a full width
        self.assertEqual(hf.fit_words(korean, 162, 739), int(739 * 0.95 / 6))

    def test_a_tall_scene_grows_while_it_fits(self):
        def grow(size="1080x1920", **scene):
            film = hf.Film({"format": size, "scenes": []}, None)
            return hf.grown(film, scene).grow
        stat = {"type": "stat", "value": 40, "suffix": "%", "label": "less time at the till"}
        bars = {"type": "chart", "heading": "Orders", "bars": [{"label": f"Week {i}", "value": i} for i in range(1, 5)]}
        self.assertEqual(grow(**stat), hf.MOST)
        self.assertEqual(grow(**bars), hf.MOST)
        for size in ("1920x1080", "1080x1080", "1080x1350"):   # only 9:16
            self.assertEqual(grow(size, **stat), 1, size)
        self.assertEqual(grow(type="media", src="a.png"), 1)   # a picture has its area already
        self.assertEqual(grow(type="title", title="Internationalization"), 1)   # no word is cut in two for it
        self.assertEqual(grow(type="text", heading="One place", body="Everything your accountants reconcile. " * 6), 1)
        self.assertEqual(grow(type="title", title="Subscriptions", subtitle="All of them, in one place"), 1)   # its text never catches up with it
        few, many = (grow(type="list", heading="Points", items=["Scan", "Confirm", "Done"][:n] * m) for n, m in ((2, 1), (3, 2)))
        self.assertGreater(few, many)
        long = {**bars, "bars": [{"label": "Subscriptions and cards", "value": 1}]}
        self.assertLess(grow(**long), hf.MOST)   # its bars keep their length beside a name on one line

    def test_a_grown_charts_names_keep_to_one_line(self):
        film = hf.Film({"format": "1080x1920", "scenes": []}, None)
        sc = hf.build_scene(film, {"id": "a", "type": "chart", "dur": 3, "bars": [{"label": "Week 12", "value": 1}]}, 0, 0, None, None)
        self.assertGreater(sc.f.grow, 1)
        width = int(re.findall(r"grid-template-columns:(\d+)px", "".join(sc.css))[-1])
        self.assertGreater(width, hf.word_width("Week 12") * sc.f.unit * 0.034 * 0.95)

    def test_what_lies_behind_a_tall_scene_does_not_grow_with_it(self):
        film = hf.Film({"format": "1080x1920", "theme": {"backdrop": ["shapes"]}, "scenes": []}, None)
        one, two = ("\n".join(hf.build_scene(film, {"id": "a", "dur": 3, **s}, 0, 0, None, None).css) for s in
                    ({"type": "stat", "value": 4, "label": "less"}, {"type": "title", "title": "Internationalization"}))
        shape = [x for x in one.splitlines() if ".bd.shape.a" in x]
        self.assertTrue(shape)
        self.assertEqual(shape, [x for x in two.splitlines() if ".bd.shape.a" in x])

    def test_a_vertical_film_keeps_to_the_social_safe_area_and_numbers_fit(self):
        spec = {"format": "1080x1920", "theme": {"font": "Archivo Black"}, "scenes": [
            {"id": "a", "type": "title", "dur": 2, "title": "Your 3pm slump, solved."},
            {"id": "b", "type": "stat", "dur": 2, "value": 18, "suffix": " hours", "label": "brewed slow"},
            {"id": "c", "type": "stat", "dur": 2, "value": 7, "suffix": "%", "label": "short"}]}
        self.write(spec)
        hf.compile_film(self.d)
        idx = self.read("index.html")
        # TikTok, Reels and Shorts all leave 16%..64% of the height and, at the top of that, 12.5%..81% of the width
        self.assertIn("padding:307px 205px 691px 135px", idx)
        self.assertIn("justify-content:safe center; align-items:flex-start; text-align:left", idx, "9:16 words sit left, in the middle of the area for words")
        sizes = [int(x) for x in re.findall(r'\[data-scene="[bc]"\] \.stat \{ font-size:(\d+)px; max-width:100%; white-space:nowrap', idx)]
        self.assertEqual(len(sizes), 2)
        self.assertLess(sizes[0], sizes[1], "a longer number is set smaller, on one line")
        self.assertLessEqual(sizes[0] * 0.62 * len("18 hours"), 1080 * (1 - 0.19 - 0.125) + 1)
        self.assertIn("fonts.googleapis.com/css2?family=Archivo+Black", idx, "a typeface the film names is a Google font")
        self.assertNotIn("src: local(", idx)

    def test_a_change_between_scenes_overlaps_so_the_screen_is_never_empty(self):
        self.write({"motion": {"base": "splice"}, "scenes": [{"id": "a", "type": "title", "dur": 3, "title": "One"},
                                                             {"id": "b", "type": "title", "dur": 3, "title": "Two"}]})
        r = hf.compile_film(self.d)
        idx = self.read("index.html")
        secs = hfmotion.derive({"base": "splice"})["viewChange"]["seconds"]
        self.assertIn(f'data-scene="a" data-start="0" data-duration="{3 + secs:g}"', idx, "the old scene stays for the change")
        self.assertIn('data-scene="b" data-start="3" data-duration="3"', idx)
        self.assertEqual(r["duration"], 6, "the film is no longer")
        self.assertNotRegex(idx, r'tl\.to\("\[data-scene=\\"a\\"\] > \.stage"', "under a blur the old scene isn't faded too")

    def test_a_clip_in_a_scene_is_timed_on_the_video_and_starts_with_its_scene(self):
        open(os.path.join(self.d, "assets", "clip.mp4"), "wb").close()
        self.write({"scenes": [{"id": "a", "type": "media", "dur": 2, "src": "assets/shot.png", "change": "cut"},
                               {"id": "b", "type": "media", "dur": 3, "src": "assets/clip.mp4", "change": "cut"},
                               {"id": "c", "type": "media", "dur": 2, "src": "assets/clip.mp4", "fit": "framed", "change": "cut"}]})
        hf.compile_film(self.d)
        idx = self.read("index.html")
        self.assertIn('<section id="scene-a" class="clip scene" data-scene="a" data-start="0" data-duration="2"', idx, "a picture's scene is timed as before")
        videos = re.findall(r'<video id="([a-z0-9-]+)" data-start="([\d.]+)" data-duration="([\d.]+)"[^>]* src="assets/clip.mp4"[^>]* muted', idx)
        self.assertEqual(videos, [("b-clip1", "2", "3"), ("c-clip1", "5", "2")], "each clip has an id and plays from the top of its scene")
        self.assertIn('<section id="scene-b" class="scene" data-scene="b" style="visibility:hidden">', idx,
                      "never timed twice: HyperFrames rejects a timed <video> inside a timed element")
        self.assertIn('tl.set("[data-scene=\\"b\\"]",{visibility:"visible"},2);', idx)
        self.assertIn('tl.set("[data-scene=\\"b\\"]",{visibility:"hidden"},5);', idx)
        self.assertNotIn("<video class=", idx, "no clip left untimed")

    def test_a_full_frame_picture_fills_the_frame(self):
        hf.compile_film(self.d)
        style = self.read("index.html").split("<style>")[1]
        self.assertIn(":not(.gl3d):not(.cover) {", style, "the rule for the stage's children leaves a full-frame picture alone")
        self.assertRegex(style, r"\.stage > \.frame\.cover \{ position:absolute; inset:0;")

    def test_an_emphasis_waits_for_the_arrival(self):
        spec = {"scenes": [{"id": "s", "type": "stat", "dur": 3, "value": 5, "label": "x", "in": "pop"}]}
        self.write(spec)
        hf.compile_film(self.d)
        idx = self.read("index.html")
        scales = re.findall(r'tl\.fromTo\("\[data-scene=\\"s\\"\] \.stat",\{"[^}]*scale[^}]*\},\{[^}]*\},([\d.]+)\)', idx)
        self.assertEqual(len(scales), 2)
        _, arrive = hf.Film({"scenes": []}, self.d).role("enter")
        self.assertGreaterEqual(float(scales[1]) - float(scales[0]), arrive, "the two scale moves never overlap")

    def test_text_is_escaped(self):
        spec = copy(SPEC)
        spec["scenes"][0]["title"] = "<script>alert(1)</script>"
        self.write(spec)
        hf.compile_film(self.d)
        idx = self.read("index.html")
        self.assertNotIn("<script>alert", idx)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", idx)

    def test_compiling_twice_writes_the_same_file(self):
        hf.compile_film(self.d)
        first = self.read("index.html")
        hf.compile_film(self.d)
        self.assertEqual(first, self.read("index.html"))

    def test_hand_written_files_are_kept_and_old_scene_files_go(self):
        with open(os.path.join(self.d, "compositions", "old.html"), "w") as f:
            f.write(f"<!-- {hf.GENERATED}: an older compile -->\n")
        r = hf.compile_film(self.d)
        self.assertEqual(r["removed"], ["compositions/old.html"])
        self.assertEqual(self.read("compositions/own.html"), OWN, "the escape hatch is never written")
        with open(os.path.join(self.d, "index.html"), "w") as f:
            f.write("<html>mine</html>")
        with self.assertRaises(hf.SpecError):
            hf.compile_film(self.d)

    def test_a_bad_spec_writes_nothing(self):
        spec = copy(SPEC)
        spec["scenes"][1]["value"] = "lots"
        self.write(spec)
        with self.assertRaises(hf.SpecError) as e:
            hf.compile_film(self.d)
        self.assertIn("value must be a number", str(e.exception))
        self.assertFalse(os.path.exists(os.path.join(self.d, "index.html")))

    def test_vertical_audio_and_missing_media(self):
        spec = copy(SPEC)
        spec["format"] = "1080x1920"
        spec["audio"] = [{"id": "music", "src": "assets/bed.mp3", "volume": 0.4}]
        self.write(spec)
        r = hf.compile_film(self.d)
        self.assertEqual(r["missing"], ["assets/bed.mp3"])
        idx = self.read("index.html")
        self.assertIn('data-width="1080" data-height="1920"', idx)
        self.assertRegex(idx, r'<audio id="music" src="assets/bed.mp3" data-start="0" data-duration="31" [^>]*data-volume="0.4">')


class Craft(unittest.TestCase):
    """What makes a film from a plan look designed: emphasis, type styles, backdrops, drawn screens, illustrations."""

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="hf-craft-")
        self.addCleanup(shutil.rmtree, self.d, ignore_errors=True)
        os.makedirs(os.path.join(self.d, "assets"))

    def build(self, scenes, **film):
        spec = {"variables": [{"id": "merchant", "type": "text", "default": "Globex"}], "scenes": scenes, **film}
        self.assertEqual(hf.validate(spec), [])
        with open(os.path.join(self.d, "film.json"), "w") as f:
            json.dump(spec, f)
        hf.compile_film(self.d)
        with open(os.path.join(self.d, "index.html")) as f:
            return f.read()

    def test_accent_and_boxed_words(self):
        film = hf.Film({"variables": [{"id": "merchant", "type": "text", "default": "Globex"}], "scenes": []}, self.d)
        out = hf.rich(film, "Chasing takes [two hours] for *{{merchant}}* now")
        self.assertIn('<span class="box"><span class="w">two</span> <span class="w">hours</span></span>', out)
        self.assertIn('<span class="hl"><span class="w"><span data-var-text="merchant">Globex</span></span></span>', out)
        self.assertEqual(hf.plain("Takes [two] *hours*"), "Takes two hours")
        idx = self.build([{"id": "a", "type": "text", "dur": 3, "heading": "Chasing takes [hours] every *month*"}])
        self.assertIn('[data-scene="a"] .box {', idx)
        self.assertRegex(idx, r'tl\.fromTo\("\[data-scene=\\"a\\"\] \.heading \.box",\{"backgroundSize":"0% 100%"\}', "the box wipes in")
        self.assertIn('[data-scene="a"] .hl {', idx)

    def test_styles_and_backdrops(self):
        idx = self.build([{"id": "a", "type": "title", "dur": 2, "title": "Big words", "style": "stacked"},
                          {"id": "b", "type": "title", "dur": 2, "title": "Quiet", "backdrop": "none"},
                          {"id": "c", "type": "title", "dur": 2, "title": "Grid", "backdrop": ["grid", "shapes"]}],
                         theme={"type": "display"})
        self.assertIn('[data-scene="a"] .title .w, [data-scene="a"] .heading .w { display:block; }', idx)
        self.assertIn('[data-scene="b"] .title, [data-scene="b"] .heading, [data-scene="b"] .stat, [data-scene="b"] .name { text-transform:uppercase', idx, "the film's type style")
        self.assertNotIn('data-scene="b"] .bd', idx, "no backdrop when a scene says none")
        sec = idx.split('<section id="scene-c"')[1].split("</section>")[0]
        self.assertIn('class="bd shape a"', sec)
        self.assertIn('class="bd grid"', sec)
        self.assertIn('class="bd glow"', idx.split('<section id="scene-a"')[1].split("</section>")[0], "glow and grain by default")
        bad = {"scenes": [{"id": "a", "type": "title", "dur": 2, "title": "x", "style": "loud", "backdrop": "neon"}], "theme": {"type": "x", "backdrop": ["glow", "x"]}}
        out = "\n".join(hf.validate(bad))
        for want in ("style is one of", "backdrop is one or a list of", "theme.type is one of", "theme.backdrop is one or a list of"):
            self.assertIn(want, out)

    def test_a_screen_drawn_from_data(self):
        idx = self.build([{"id": "p", "type": "device", "dur": 4, "frame": "phone", "ui": {"title": "Invoice", "rows": [["Design", "$1,800"]], "total": ["Total", "$1,800"], "button": "Send", "note": "Paid by {{merchant}}"}},
                          {"id": "d", "type": "device", "dur": 4, "frame": "browser", "ui": {"title": "Month", "rows": [["Sent", "12"], ["Paid", "11"]]}}])
        phone = idx.split('<section id="scene-p"')[1].split("</section>")[0]
        for want in ('class="ui has-note"', 'class="toast" data-layout-allow-overlap', '<div class="uit">Invoice</div>', 'class="row total"', '<div class="btn">Send</div>',
                     'data-var-text="merchant"'):
            self.assertIn(want, phone)
        self.assertNotIn("fill-chart", phone, "a phone screen has no dashboard chart")
        self.assertEqual(idx.split('<section id="scene-d"')[1].split("</section>")[0].count("<i style=\"height:"), 12, "a dashboard gets a trend")
        self.assertIn("device needs src (a screenshot) or ui", "\n".join(hf.validate({"scenes": [{"id": "x", "type": "device", "dur": 2}]})))
        self.assertIn("ui.rows is up to 5 pairs", "\n".join(hf.validate({"scenes": [{"id": "x", "type": "device", "dur": 2, "ui": {"rows": [["a"]]}}]})))

    def test_an_illustration_is_made_safe_and_drawn_on(self):
        with open(os.path.join(self.d, "assets", "art.svg"), "w") as f:
            f.write('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 100 100" onload="alert(1)">'
                    '<script>alert(2)</script><style>@import url(https://x.example/a.css)</style>'
                    '<defs><linearGradient id="g"><stop offset="0" stop-color="#fff"/></linearGradient></defs>'
                    '<g data-part="2"><rect id="box" x="1" y="1" width="9" height="9" fill="url(#g)" onclick="alert(3)"/></g>'
                    '<g data-part="1"><path d="M0 0 L10 10" stroke="accent" fill="none"/></g>'
                    '<a xlink:href="javascript:alert(4)"><circle r="3"/></a><image href="https://x.example/p.png"/>'
                    '<foreignObject><div xmlns="http://www.w3.org/1999/xhtml">x</div></foreignObject>'
                    '<use href="#box"/><use href="https://x.example/s.svg#a"/><rect style="fill:url(https://x.example/a)" width="1" height="1"/>'
                    '<text x="1" y="9">For {{merchant}}</text></svg>')
        idx = self.build([{"id": "art", "type": "illustration", "dur": 3, "src": "assets/art.svg", "heading": "Drawn"}])
        sec = idx.split('<section id="scene-art"')[1].split("</section>")[0]
        for gone in ("alert", "onload", "onclick", "<script", "@import", "javascript:", "x.example", "foreignObject", "<image", "<a "):
            self.assertNotIn(gone, sec, gone)
        self.assertIn('id="art-box"', sec, "ids take the scene's name")
        self.assertIn('fill="url(#art-g)"', sec)
        self.assertIn('href="#art-box"', sec)
        self.assertIn('style="stroke:var(--accent)"', sec, "a paint named accent takes the film's accent")
        self.assertRegex(sec, r'<g data-part="1" class="part p0"><path [^>]*class="stroke"', "a stroke with no fill draws in; data-part orders the parts")
        self.assertIn('<g data-part="2" class="part p1">', sec)
        self.assertIn('<tspan data-var-text="merchant">Globex</tspan>', sec)
        self.assertIn("getTotalLength", idx)
        with open(os.path.join(self.d, "assets", "bad.svg"), "w") as f:
            f.write('<!DOCTYPE svg [<!ENTITY x SYSTEM "file:///etc/passwd">]><svg xmlns="http://www.w3.org/2000/svg"><text>&x;</text></svg>')
        self.assertIsNone(hf.svg_inline(hf.Film({"scenes": []}, self.d), "x", os.path.join(self.d, "assets", "bad.svg")), "no entities, ever")


class Edit(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="hf-edit-")
        self.addCleanup(shutil.rmtree, self.d, ignore_errors=True)
        os.makedirs(os.path.join(self.d, "assets"))
        for name in ("shot.png", "logo.svg"):
            shutil.copy(PLATE, os.path.join(self.d, "assets", name))
        spec = copy(SPEC)
        spec["scenes"] = [s for s in spec["scenes"] if s["type"] != "html"]
        with open(os.path.join(self.d, "film.json"), "w") as f:
            json.dump(spec, f)

    def spec(self):
        with open(os.path.join(self.d, "film.json")) as f:
            return json.load(f)

    def read(self, rel):
        with open(os.path.join(self.d, rel)) as f:
            return f.read()

    def ids(self):
        return [s["id"] for s in self.spec()["scenes"]]

    def test_each_op(self):
        done, r = hf.edit_film(self.d, {"op": "set", "scene": "fast", "set": {"value": 17, "prefix": "+", "accent": None}})
        self.assertEqual(done, ["fast: value=17, prefix='+', accent=null"])
        fast = self.spec()["scenes"][1]
        self.assertEqual((fast["value"], fast["prefix"], "accent" in fast), (17, "+", False))
        self.assertIn("innerText:17", self.read("index.html"), "the film is rebuilt")
        hf.edit_film(self.d, {"op": "retime", "scene": "fast", "dur": 2.5})
        self.assertEqual(self.spec()["scenes"][1]["dur"], 2.5)
        hf.edit_film(self.d, {"op": "move", "scene": "end", "after": "open"})
        self.assertEqual(self.ids()[:2], ["open", "end"])
        hf.edit_film(self.d, {"op": "move", "scene": "end", "to": 99})
        self.assertEqual(self.ids()[-1], "end")
        hf.edit_film(self.d, {"op": "move", "scene": "end", "before": "open"})
        self.assertEqual(self.ids()[0], "end")
        hf.edit_film(self.d, {"op": "add", "scene": {"id": "extra", "type": "text", "dur": 2, "heading": "More"}, "after": "fast"})
        self.assertEqual(self.ids()[self.ids().index("fast") + 1], "extra")
        hf.edit_film(self.d, {"op": "remove", "scene": "extra"})
        self.assertNotIn("extra", self.ids())
        done, r = hf.edit_film(self.d, {"op": "film", "set": {"motion": {"base": "apple"}, "title": "New"}})
        self.assertEqual((self.spec()["title"], r["motion"]), ("New", "apple"))

    def test_the_same_edit_twice_gives_the_same_film(self):
        op = [{"op": "set", "scene": "how", "set": {"heading": "Two taps"}}, {"op": "retime", "scene": "how", "dur": 3}]
        hf.edit_film(self.d, op)
        first = (self.read("film.json"), self.read("index.html"))
        hf.edit_film(self.d, op)
        self.assertEqual(first, (self.read("film.json"), self.read("index.html")))

    def test_id_is_taken_for_scene(self):
        done, _ = hf.edit_film(self.d, {"op": "remove", "id": "vs"})
        self.assertEqual(done, ["removed vs"])

    def test_edits_are_all_or_none(self):
        before = self.read("film.json")
        for ops, want in [
            ([{"op": "retime", "scene": "how", "dur": 3}, {"op": "set", "scene": "fast", "set": {"value": "lots"}}], "value must be a number"),
            ({"op": "remove", "scene": "ghost"}, "no scene 'ghost'"),
            ({"op": "add", "scene": {"id": "open", "type": "text", "dur": 1, "heading": "x"}}, "already a scene 'open'"),
            ({"op": "move", "scene": "how"}, "move needs before, after or to"),
            ({"op": "film", "set": {"scenes": []}}, "the film has no field 'scenes'"),
            ({"op": "spin"}, "an edit is"),
            ([], "give one edit or a list"),
        ]:
            with self.assertRaises(hf.SpecError) as e:
                hf.edit_film(self.d, ops)
            self.assertIn(want, str(e.exception))
        self.assertEqual(self.read("film.json"), before, "a refused edit changes nothing")


class CheckSummary(unittest.TestCase):
    REPORT = {"ok": False, "lint": {"findings": [
        {"code": "nested_structure_needs_subcomposition", "severity": "warning", "message": "A long note about structure.", "selector": "section"},
        {"code": "gsap_css_transform_conflict", "severity": "error", "message": "Transform fights the tween. More detail here.",
         "selector": '[data-scene="fast"] .stat', "fixHint": "Use fromTo. Longer advice."}]},
        "craft": {"findings": [
            {"code": "line_unread", "severity": "warning", "time": 7.2, "message": "A line is on screen too short; see references/review.md.", "selector": "h2"},
            {"code": "film_silent", "severity": "warning", "time": 0, "message": "No sound.", "selector": "[data-composition-id]"}] + [
            {"code": "text_below_floor", "severity": "info", "time": i, "message": "x " * 200, "selector": "p"} for i in range(20)]},
        "saved": {"report": "/nowhere.json"}}

    def test_a_report_becomes_a_few_lines_to_act_on(self):
        out = hf.summarize_check(self.REPORT, SPEC)
        lines = out.splitlines()
        self.assertEqual(lines[0], "NOT OK: 1 errors, 2 warnings, 20 notes (1 about how a compiled film is built, not shown)")
        self.assertEqual(lines[1], "  error gsap_css_transform_conflict fast: Transform fights the tween. Fix: Use fromTo.")
        self.assertIn("warning line_unread @7.2s how: A line is on screen too short.", out, "a time names its scene")
        self.assertIn("  warning film_silent: No sound.", out, "a film-wide finding names no scene")
        self.assertIn("... and 15 more (film check --all)", out)
        self.assertLess(len(out), 1400)
        self.assertIn("nested_structure", hf.summarize_check(self.REPORT, SPEC, everything=True))


class Guide(unittest.TestCase):
    def test_every_topic_is_a_short_section(self):
        import hfguide
        listing = hfguide.guide()
        for topic in ("scenes", "edits", "motion", "variables", "check", "craft", "sound"):
            self.assertIn(topic, listing)
            out = hfguide.guide(topic)
            self.assertTrue(out.strip(), topic)
            self.assertLess(len(out), 4000, topic)
        for kind in hf.SCENES:
            out = hfguide.guide("scene", kind)
            self.assertIn("Example: {", out)
            self.assertEqual(hf.validate({"scenes": [hfguide.EXAMPLES[kind]], "variables": [{"id": "merchant", "type": "text", "default": "Globex"}]}),
                             [], f"{kind}'s example is a good scene")
        self.assertIn("## 2. Copy", hfguide.guide("craft", "2"))
        self.assertLess(len(hfguide.guide("craft", "copy")), 3000)
        self.assertIn("apple:", hfguide.guide("motion", "apple"))
        self.assertIn('"in": "none"', hfguide.guide("check", "first_frame_empty"))
        self.assertIn("no topic 'nope'", hfguide.guide("nope"))
        self.assertIn("One axis per pass", hfguide.guide("revise"))

    def test_the_skill_is_short_and_names_only_real_commands(self):
        path = os.path.join(support.TOOLS, "skills", "make-film-hf", "SKILL.md")
        with open(path) as f:
            text = f.read()
        self.assertLess(len(text), 12000, "the skill stays a few thousand tokens")
        subs = set(re.findall(r"(?:spliced )?film ([a-z][a-z-]+)(?= <slug>| scenes| guide)", text)) | set(re.findall(r"spliced film ([a-z][a-z-]+)", text))
        self.assertTrue({"compile", "edit", "check", "render", "guide", "notes"} <= subs, subs)
        for sub in sorted(subs):
            r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "film.py"), sub, "--help"], capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 0, f"film {sub} is a command: {r.stderr[-200:]}")


class Cli(unittest.TestCase):
    """`spliced film compile` / `specimen` and the film commands that read a film built from film.json."""

    def setUp(self):
        self.root = support.project(self)
        self.film = os.path.join(self.root, "videos", "teaser")
        os.makedirs(os.path.join(self.film, "assets"))
        for name in ("shot.png", "logo.svg"):
            shutil.copy(PLATE, os.path.join(self.film, "assets", name))
        spec = copy(SPEC)
        spec["scenes"] = [s for s in spec["scenes"] if s["type"] != "html"]
        self.write(spec)

    def write(self, spec):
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
        self.assertIn("teaser: 11 scenes, 29s, 1920x1080: wrote index.html", r.stdout)
        self.assertIn("variables: merchant, saving, brand, shot", r.stdout)
        st = self.run_cli("film", "status", "teaser").stdout
        self.assertIn("(hyperframes, videos/teaser)", st)
        self.assertIn("Plan: videos/teaser/film.json", st)
        self.assertNotIn("run film compile", st)
        self.assertRegex(st, r"2\. \[todo +\] fast +0:03\.50-0:06\.50")
        self.assertIn("Built from film.json", self.run_cli("film", "context", "teaser").stdout)
        self.assertIn("teaser", self.run_cli("film", "list").stdout)

    def test_edit_from_the_command_line(self):
        r = self.run_cli("film", "edit", "teaser", "set", "fast", "value=17", "suffix=x")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("teaser: fast: value=17, suffix='x'", r.stdout)
        self.assertIn("11 scenes", r.stdout)
        self.assertEqual(self.run_cli("film", "edit", "teaser", "retime", "fast", "2").returncode, 0)
        self.assertIn("moved fast to 1", self.run_cli("film", "edit", "teaser", "move", "fast", "to", "1").stdout)
        self.assertIn("removed vs", self.run_cli("film", "edit", "teaser", '[{"op": "remove", "scene": "vs"}]').stdout)
        r = self.run_cli("film", "edit", "teaser", "spin", "fast")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("edits: set:", r.stderr)
        with open(os.path.join(self.film, "film.json")) as f:
            spec = json.load(f)
        self.assertEqual([s["id"] for s in spec["scenes"]][:2], ["fast", "open"])

    def test_a_profile_is_used_and_its_name_checked(self):
        self.assertEqual(self.run_cli("profile", "new", "Acme", "--motion", "material").returncode, 0)
        self.run_cli("profile", "set", "acme", "--palette", "#FFF8EE paper, #1B1B1F ink, #E4572E accent")
        spec = copy(SPEC)
        spec["scenes"] = [s for s in spec["scenes"] if s["type"] != "html"]
        del spec["theme"]
        spec["profile"] = "acme"
        self.write(spec)
        r = self.run_cli("film", "compile", "teaser")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("look: #FFF8EE / #1B1B1F / accent #E4572E; motion material", r.stdout)
        spec["profile"] = "nobody"
        self.write(spec)
        self.assertIn("no profile called 'nobody'", self.run_cli("film", "compile", "teaser").stderr)

    def test_specimen_scenes_and_errors(self):
        r = self.run_cli("film", "specimen")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"kit-specimen: {len(hf.specimen()['scenes'])} scenes", r.stdout)
        self.assertTrue(os.path.isfile(os.path.join(self.root, "videos", "kit-specimen", "assets", "specimen", "screen.png")))
        self.assertIn("already has a film.json", self.run_cli("film", "specimen").stderr)
        self.assertIn("in: none, fade, rise", self.run_cli("film", "scenes").stdout)
        self.write({"scenes": [{"id": "a", "type": "title", "dur": 2}]})
        r = self.run_cli("film", "compile", "teaser")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("title needs title", r.stderr)
        self.assertIn("no film.json for nothing-here", self.run_cli("film", "compile", "nothing-here").stderr)
        for bad in ("../../etc", "a/b", ".."):
            r = self.run_cli("film", "compile", bad)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("is not a film name", r.stderr)


HFCLI = os.environ.get("HYPERFRAMES_CLI") or shutil.which("hyperframes")


KIT_3D = os.path.join(support.TOOLS, "kit", "managed", "public", "3d", "kit")


class ThreeD(unittest.TestCase):
    """A "model" scene: a .glb from Blender or an SVG made solid, drawn by three.js on the film's clock."""

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="hf-3d-")
        self.addCleanup(shutil.rmtree, self.d, ignore_errors=True)
        os.makedirs(os.path.join(self.d, "assets"))
        for name in ("device.glb", "screen.png", "mark.svg"):
            shutil.copy(os.path.join(KIT_3D, name), os.path.join(self.d, "assets", name))
        self.spec = {"format": "1920x1080", "theme": {"bg": "#0B0F14", "fg": "#F4F4F0", "accent": "#DFFF1A"}, "scenes": [
            {"id": "phone", "type": "model", "dur": 4, "src": "assets/device.glb", "clip": "Turn", "screen": {"part": "Screen", "src": "assets/screen.png"},
             "heading": "Your inbox, anywhere", "side": "right"},
            {"id": "mark", "type": "model", "dur": 3, "src": "assets/mark.svg", "shot": "turntable", "finish": "glass"}]}

    def compile(self, spec=None):
        with open(os.path.join(self.d, "film.json"), "w") as f:
            json.dump(spec or self.spec, f)
        hf.compile_film(self.d)
        with open(os.path.join(self.d, "index.html")) as f:
            return f.read()

    def test_the_page_loads_only_the_pinned_three_each_file_by_its_hash(self):
        page = self.compile()
        imap = json.loads(re.search(r'<script type="importmap">(.*?)</script>', page).group(1))
        self.assertEqual(imap["imports"]["three"], hf.THREE_CDN + "build/three.module.js")
        self.assertEqual(set(imap["integrity"]), {hf.THREE_CDN + f for f in hf.THREE_FILES}, "every module three.js loads is checked")
        self.assertTrue(all(h.startswith("sha384-") for h in imap["integrity"].values()))
        self.assertLess(page.index('type="importmap"'), page.index('type="module"'), "the map comes before the module")
        self.assertEqual(imap["imports"]["spliced/"], "./kit/")
        self.assertIn('import { stage, shots } from "spliced/3d.js"', page, "the scenes run on the film kit's 3D")
        with open(os.path.join(self.d, "kit", "3d.js")) as f:
            kit3d = f.read()
        self.assertIn('import * as THREE from "three"', kit3d, "compile wrote the kit's 3D into the film")
        self.assertNotIn("/*LOOK*/", kit3d, "with the film kit's look (finishes, lights) in it")
        self.assertIn('"glass"', kit3d)
        self.assertIn('addEventListener("hf-seek"', kit3d, "a render seeks with callbacks off, so the 3D listens for the seek")
        self.assertTrue(os.path.isfile(os.path.join(self.d, "kit", "profile.js")))
        self.assertNotIn("querySelector(`", page, "HyperFrames' lint refuses a selector built from a template")
        self.assertIn('<canvas class="gl3d" id="gl3d-phone"></canvas>', page)
        state = json.loads(re.search(r"window.__spliced3d = \{ scenes: (\{.*?\}), ease:", page).group(1))
        self.assertEqual(state["phone"]["screen"], {"part": "Screen", "src": "assets/screen.png"})
        self.assertEqual((state["phone"]["offset"], state["phone"]["start"]), ([0.23, 0], 0), "the model sits right of the words")
        self.assertEqual((state["mark"]["kind"], state["mark"]["shot"], state["mark"]["start"]), ("svg", "turntable", 4))
        self.assertEqual(state["mark"]["background"], "#0B0F14", "glass needs something on the stage to bend")
        self.assertIsNone(state["phone"]["color"], "a model keeps its own materials unless a finish dresses it")
        self.assertIn('window.__hf.buildReady["spliced-3d"]', page, "a render waits for the models")

    def test_a_film_without_3d_loads_no_three(self):
        page = self.compile({"scenes": [{"id": "open", "type": "title", "dur": 2, "title": "Hello"}]})
        self.assertNotIn("importmap", page)
        self.assertNotIn("three", page.lower().replace("three taps", ""))

    def test_what_a_model_scene_takes(self):
        bad = {"scenes": [
            {"id": "a", "type": "model", "dur": 2, "src": "assets/x.obj"},
            {"id": "b", "type": "model", "dur": 2, "src": "assets/mark.svg", "screen": {"part": "Screen", "src": "assets/s.png"}, "clip": "Spin"},
            {"id": "c", "type": "model", "dur": 2, "src": "assets/d.glb", "finish": "chrome", "color": "red", "shot": "dolly",
             "screen": {"part": "Screen", "src": "https://example.com/s.png"}}]}
        out = "\n".join(hf.validate(bad))
        for want in ["src must be a .glb (a model) or an .svg", "screen goes on a part of a .glb model", "an SVG has none",
                     "finish is one of clay", "color must be a colour", "shot is one of orbit", "screen is {"]:
            self.assertIn(want, out)
        many = {"scenes": [{"id": f"m{i}", "type": "model", "dur": 1, "src": "assets/mark.svg"} for i in range(hf.MAX_3D + 1)]}
        self.assertIn("a film holds at most", "\n".join(hf.validate(many)))

    def test_compile_refuses_what_the_model_does_not_have(self):
        spec = copy(self.spec)
        spec["scenes"][0].update(clip="Open", screen={"part": "Display", "src": "assets/screen.png"})
        with self.assertRaises(hf.SpecError) as e:
            self.compile(spec)
        self.assertIn("has no clip 'Open'; its clips are Turn, Lift", str(e.exception))
        self.assertIn("has no part 'Display'; its parts are Body, Screen", str(e.exception))
        spec["scenes"][0].update(clip="all", screen={"part": "Screen", "src": "assets/screen.png"})
        self.compile(spec)

    def test_the_guide_says_how(self):
        import hfguide
        self.assertIn("film guide 3d", hfguide.scene("model"))
        self.assertIn("Compression off", hfguide.guide("3d"))
        self.assertIn('"type": "model"', hfguide.scene("model"))


@unittest.skipUnless(HFCLI, "set HYPERFRAMES_CLI to a hyperframes binary (npm i hyperframes@<hfcli.VERSION>) to lint the output")
class Lint(unittest.TestCase):
    """What the compiler writes passes HyperFrames' own lint: the specimen holds every scene type and move."""

    def test_hyperframes_lint_has_no_errors(self):
        d = tempfile.mkdtemp(prefix="hf-lint-")
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        hf.write_specimen(d)
        hf.compile_film(d, {"palette": [{"hex": "#FFF8EE", "name": "paper"}, {"hex": "#1B1B1F", "name": "ink"}],
                            "fonts": {"headline": {"family": "Space Grotesk", "source": "google"}}, "motion": {"base": "apple"}})
        env = {**os.environ, "HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1", "HYPERFRAMES_NO_UPDATE_CHECK": "1"}
        r = subprocess.run([HFCLI, "lint", "--json"], cwd=d, capture_output=True, text=True, env=env, timeout=180)
        out = json.loads(r.stdout[r.stdout.index("{"):])
        self.assertEqual(out.get("errorCount"), 0, r.stdout[:3000])


class Words(unittest.TestCase):
    def test_a_films_words_are_its_compositions_text_variables(self):
        """The Words track of a hand-written film: each scene's string variables, under what its host sets."""
        import film
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "compositions"))
            with open(os.path.join(d, "compositions", "a.html"), "w") as f:
                f.write('<html data-composition-variables=\'[{"id": "one", "type": "string", "default": "Hello"}, {"id": "two", "type": "string", "default": "there"}, '
                        '{"id": "n", "type": "number", "default": 3}]\'><body></body></html>')
            index = ('<div id="a" data-composition-id="a" data-composition-src="compositions/a.html" data-variable-values=\'{"two": "you > me"}\'></div>'
                     '<div data-composition-id="b" data-composition-src="../outside.html"></div>')
            self.assertEqual(film.hf_words(d, index), {"a": "Hello / you > me"})


if __name__ == "__main__":
    unittest.main()

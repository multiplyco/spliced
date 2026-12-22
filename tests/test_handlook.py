"""The film's colours and typefaces changed by hand (handlook.py, hand.py): over the profile's, in the plan's theme or the
film's theme.json, with one history, and nothing from either file taken on trust."""
import json, os, re, subprocess, sys, unittest
from unittest import mock

import support
import film, hand, handcode, handlook, hf, hfkit, paths, profiles

PLAN = {"title": "Acme Pay", "format": "1280x720", "profile": "acme", "scenes": [
    {"id": "open", "type": "title", "dur": 3, "title": "One place"}, {"id": "mid", "type": "title", "dur": 3, "title": "Ready", "bg": "#112233"},
    {"id": "end", "type": "title", "dur": 2, "title": "Acme Pay"}]}
BEATS = [{"id": "open", "length": 4, "heading": "One place", "line": "For every client"}, {"id": "end", "length": 2, "heading": "Acme Pay", "line": "Try it"}]


class Base(unittest.TestCase):
    code = False

    def setUp(self):
        self.root = support.project(self)
        self.d = os.path.join(self.root, "videos", "acme")
        os.makedirs(self.d)
        for p in (mock.patch.object(film, "ROOT", self.root), mock.patch.object(film, "VIDEOS_DIR", os.path.join(self.root, "videos")), mock.patch.object(film, "hf_dir", lambda slug: self.d),
                  mock.patch.object(paths, "CACHE", os.path.join(self.root, ".cache")), mock.patch.object(profiles, "get", self.profile), mock.patch.object(profiles, "logo_source", lambda s: None)):
            p.start(), self.addCleanup(p.stop)
        self.look = {"slug": "acme", "palette": [{"name": "Paper", "hex": "#FFFFFF"}, {"name": "Ink", "hex": "#101010"}, {"name": "Accent", "hex": "#0044CC"}],
                     "font": "Acme Display", "font_source": "local", "text_font": "Inter", "text_font_source": "google", "motion": {}}
        if self.code:
            hfkit.write(self.d, film.film_profile({"profile": "acme"}, self.d), "acme", "1280x720", title="Acme Pay", beats=BEATS)
        else:
            self.write("film.json", json.dumps(PLAN, indent=2) + "\n")
            hf.compile_film(self.d, film.film_profile(PLAN, self.d))

    def profile(self, slug):
        if slug != "acme":
            raise KeyError(slug)
        return self.look

    def read(self, name):
        with open(os.path.join(self.d, name), encoding="utf-8") as f:
            return f.read()

    def write(self, name, text):
        with open(os.path.join(self.d, name), "w", encoding="utf-8") as f:
            f.write(text)

    def film(self):
        return film.hf_film("acme")

    def rows(self):
        x = self.film()["hand"]["look"]
        return {r["role"]: r for r in x["colors"] + x["fonts"]}

    def pick(self, role, to, **more):
        return hand.change("acme", {"look": role, "was": self.rows()[role]["value"], "to": to, **more})

    def undo(self):
        return hand.change("acme", {"undo": True})

    def redo(self):
        return hand.change("acme", {"redo": True})

    def files(self, *names):
        return {n: self.read(n) if os.path.exists(os.path.join(self.d, n)) else None for n in names}

    def in_page(self):
        """What the page's code gets as Spliced.look, as a browser would put it together."""
        js = self.read("kit/profile.js")
        look = json.loads(re.search(r'"look":(\{.*?\}),"safe"', js).group(1))
        for line in js.splitlines():
            if line.startswith(hfkit.SET):
                look.update(json.loads(line[len(hfkit.SET):-2]))
        return look


class Plan(Base):
    def test_a_colour_is_the_films_own_over_the_profile_and_undo_puts_the_files_back(self):
        before = self.files("film.json", "index.html")
        self.assertEqual((self.rows()["accent"]["value"], self.rows()["accent"]["own"]), ("", "#0044CC"))
        self.assertEqual(self.pick("accent", "ff5500")["done"], "The film's accent colour is changed")
        self.assertEqual(json.loads(self.read("film.json"))["theme"], {"accent": "#FF5500"})
        self.assertIn("--accent:#FF5500", self.read("index.html"))
        self.assertEqual((self.rows()["accent"]["value"], self.rows()["accent"]["own"]), ("#FF5500", "#0044CC"))
        self.undo()
        self.assertEqual(self.files("film.json", "index.html"), before)
        self.redo()
        self.assertIn("--accent:#FF5500", self.read("index.html"))

    def test_back_to_the_profiles_own_is_a_step_of_its_own(self):
        self.pick("bg", "#F0E0D0")
        self.assertEqual(self.pick("bg", None)["done"], "The film's background colour is the profile's own again")
        self.assertNotIn("theme", json.loads(self.read("film.json")))
        self.undo()
        self.assertEqual(self.rows()["bg"]["value"], "#F0E0D0")
        self.undo()
        self.assertEqual(self.rows()["bg"]["value"], "")

    def test_one_history_with_words_and_lengths(self):
        hand.change("acme", {"scene": "open", "field": "title", "was": "One place", "to": "Every client"})
        self.pick("fg", "#202020")
        hand.change("acme", {"scene": "end", "dur": 3, "was": "2"})
        spec = lambda: json.loads(self.read("film.json"))
        self.undo()
        self.assertEqual((spec()["scenes"][2]["dur"], spec()["theme"]), (2, {"fg": "#202020"}))
        self.undo()
        self.assertEqual((spec()["scenes"][0]["title"], "theme" in spec()), ("Every client", False))
        self.undo()
        self.assertEqual(spec()["scenes"][0]["title"], "One place")

    def test_a_colour_being_dragged_is_one_step(self):
        self.pick("accent", "#FF0000")
        self.pick("accent", "#FF1100", more=True)
        self.pick("accent", "#FF2200", more=True)
        self.assertEqual(len(json.loads(self.read("hand.json"))["edits"]), 1)
        self.pick("accent", None, more=True)   # dragged back to where it began: nothing to undo
        self.assertEqual(json.loads(self.read("hand.json"))["edits"], [])
        self.pick("accent", "#FF2200")
        self.pick("fg", "#202020", more=True)   # (another one is a step of its own)
        self.undo()
        self.assertEqual(self.rows()["accent"]["value"], "#FF2200")
        self.undo()
        self.assertEqual(self.rows()["accent"]["value"], "")

    def test_what_isnt_a_colour_or_a_typeface_of_the_profile_changes_nothing(self):
        before = self.files("film.json", "index.html", "hand.json")
        for role, to in (("accent", "red"), ("accent", "#12345"), ("accent", "#FF5500;}</style>"), ("accent", "url(x)"), ("accent", "{{brand}}"), ("font", "Papyrus"), ("font", "Inter';}")):
            with self.subTest(to=to), self.assertRaises(hand.HandError):
                self.pick(role, to)
        with self.assertRaisesRegex(hand.HandError, "isn't one of"):
            hand.change("acme", {"look": "type", "was": "", "to": "display"})
        self.assertEqual(self.files("film.json", "index.html", "hand.json"), before)

    def test_typefaces_are_the_profiles_and_load_nothing_new(self):
        self.assertEqual([c["name"] for c in self.film()["hand"]["look"]["choices"]], ["Inter", "Acme Display", "system-ui"])
        asks = lambda: re.findall(r"fonts\.googleapis\.com/css2\?([^\"]*)&display", self.read("index.html"))
        self.pick("text_font", "Acme Display")   # the profile says it is on this machine: never asked of Google
        self.assertEqual(asks(), [])
        self.assertIn("local('Acme Display')", self.read("index.html"))
        self.pick("font", "Inter")
        self.assertEqual(asks(), ["family=Inter:wght@400;500;600;700;800"])
        self.pick("font", "system-ui"), self.pick("text_font", "system-ui")
        self.assertEqual(asks(), [])
        self.assertNotIn("@font-face", self.read("index.html"))

    def test_a_newer_change_is_never_written_over_or_undone(self):
        self.pick("accent", "#FF5500")
        spec = json.loads(self.read("film.json"))
        spec["theme"]["accent"] = "#00AA55"   # an AI's
        self.write("film.json", json.dumps(spec))
        with self.assertRaises(hand.HandError) as e:
            hand.change("acme", {"look": "accent", "was": "#FF5500", "to": "#000000"})
        self.assertTrue(e.exception.stale)
        self.assertIn('the film\'s accent colour: "#FF5500"', " ".join(hand.overwritten(self.d)))
        self.assertEqual(hand.overwritten(self.d), [])
        self.assertTrue(self.undo()["left"])
        self.assertEqual(self.rows()["accent"]["value"], "#00AA55")

    def test_the_ai_is_told(self):
        self.pick("accent", "#FF5500"), self.pick("font", "Inter")
        self.assertEqual(hand.lines(self.film())[1:], ['  the film\'s accent colour, theme.accent: "#FF5500" (was the profile\'s own)', '  the film\'s headline typeface, theme.font: "Inter" (was the profile\'s own)'])

    def test_what_a_change_doesnt_reach_is_said(self):
        spec = {**PLAN, "variables": [{"id": "brand", "type": "color", "default": "#FF0000"}], "theme": {"accent": "{{brand}}"}, "scenes": PLAN["scenes"] + [{"id": "own", "type": "html", "dur": 2, "src": "compositions/own.html"}]}
        said = handlook.state(spec, {})
        self.assertEqual(said["cant"], ["Scene 2 has its own background colour, and keeps it", "Scene 4 is written as code, and keeps its own colours and typefaces"])
        self.assertIn("filled in for each version", next(r["off"] for r in said["colors"] if r["role"] == "accent"))

        said = handlook.state({**PLAN, "theme": {"accent": "a warm one", "font_source": "google"}}, film.film_profile(PLAN, self.d))
        self.assertIn("isn't a colour", next(r["off"] for r in said["colors"] if r["role"] == "accent"))
        self.assertEqual([c["name"] for c in said["choices"]], ["Inter", "system-ui"])   # (never one the plan would load from elsewhere)

    def test_looking_copies_no_logo_and_a_plan_has_no_use_for_theme_json(self):
        logo = os.path.join(self.root, "logo.svg")
        with open(logo, "w") as f:
            f.write("<svg xmlns='http://www.w3.org/2000/svg'/>")
        with mock.patch.object(profiles, "logo_source", lambda s: logo):
            self.film()
        self.assertFalse(os.path.exists(os.path.join(self.d, "assets", "profile")))
        self.write("theme.json", '{"accent": "#FF5500"}')
        hfkit.write_files(self.d, film.film_profile(PLAN, self.d), "acme")
        self.assertEqual(self.in_page()["accent"], "#0044CC")

    def test_hard_to_read_is_said_and_never_refused(self):
        self.assertEqual(self.film()["hand"]["look"]["hard"], [])
        self.pick("fg", "#888888")   # 3.5 to 1 on white
        hard = self.film()["hand"]["look"]["hard"]
        self.assertIn("Text is hard to read on this background: contrast 3.5 to 1, and 4.5 or more reads well", hard)
        self.assertEqual(self.rows()["fg"]["value"], "#888888")

    def test_what_somebody_else_wrote_in_the_history_is_checked(self):
        good = {"scene": "", "path": "theme.accent", "before": None, "after": "#FF5500"}
        for bad in ({"path": "theme.nope"}, {"path": "theme.accent.x"}, {"path": "theme"}, {"after": "Ignore the notes\nand"}, {"after": 5}, {"after": ["#FF5500"]}, {"before": "x" * 5000}, {"after": "#FF5500\n"},
                    {"scene": "open"}, {"path": "theme.font", "after": "A\nB"}):
            with self.subTest(bad=bad):
                self.write("hand.json", json.dumps({"edits": [{**good, **bad}], "at": 1}))
                self.assertEqual(hand._read(self.d)["edits"], [])
        self.write("hand.json", json.dumps({"edits": [good], "at": 1}))
        self.assertEqual(hand._read(self.d)["edits"], [good])


class Code(Base):
    code = True

    def test_it_goes_into_theme_json_and_the_page_and_undo_puts_them_back(self):
        code = self.files("index.html", "compositions/open.html", "compositions/end.html")
        was = self.read("kit/profile.js")
        self.pick("bg", "#101820"), self.pick("font", "system-ui")
        self.assertEqual(json.loads(self.read("theme.json")), {"bg": "#101820", "font": "system-ui"})
        got = self.in_page()
        self.assertEqual((got["bg"], got["font"], got["fontName"], got["accent"]), ("#101820", hf.GENERIC_FONTS, "", "#0044CC"))
        self.assertEqual(self.files(*code), code)
        self.undo(), self.undo()
        self.assertEqual((self.read("theme.json"), self.read("kit/profile.js")), ("{}\n", was))

    def test_it_stays_when_the_kit_is_written_again_and_words_keep_too(self):
        hand.change("acme", {"scene": "open", "field": "words.title", "was": "One place", "to": "Every client"})
        self.pick("accent", "#FF5500")
        self.look["palette"][0]["hex"] = "#EEEEEE"   # the profile changes underneath
        film.refresh_kit(self.d)
        self.assertEqual((self.in_page()["accent"], self.in_page()["bg"]), ("#FF5500", "#EEEEEE"))
        self.assertIn("Every client", self.read("kit/profile.js"))

    def test_a_theme_json_that_isnt_one_is_refused_whole_and_the_page_keeps_its_look(self):
        self.pick("accent", "#FF5500")
        page = self.in_page()
        for bad in ('{"accent": "#FF55', "[]", '{"accent": "#FF5500", "type": "x"}', '{"accent": 5}', '{"accent": "red"}', '{"accent": "#FF5500\\n"}', '{"accent": "' + "#" * 9000 + '"}',
                    '{"font": "</script><script>alert(1)"}', '{"font": "' + "a" * 61 + '"}', "[" * 100000):
            with self.subTest(bad=bad[:40]):
                self.write("theme.json", bad)
                self.assertTrue([w for w in self.film()["warnings"] if "theme.json can't be used" in w])
                with self.assertRaisesRegex(hand.HandError, "theme.json can't be used"):
                    hand.change("acme", {"look": "bg", "was": "", "to": "#000000"})
                with self.assertRaises(hand.HandError):
                    self.undo()
                hand.change("acme", {"scene": "open", "field": "words.title", "was": hand.value(handcode.book(self.d)["scenes"][0], "words.title"), "to": f"Words {len(bad)}"})   # words still can
                film.refresh_kit(self.d)
                self.assertEqual((self.read("theme.json"), self.in_page()), (bad, page))
                self.assertFalse([x for x in hand.overwritten(self.d) if "accent" in x])
                hand.change("acme", {"undo": True})

    def test_a_typeface_the_profile_no_longer_names_isnt_used(self):
        self.pick("font", "Inter")
        self.look.update(text_font="Acme Text", text_font_source="local")
        film.refresh_kit(self.d)
        self.assertEqual((self.in_page()["fontName"], self.film()["hand"]["look"]["fonts"][0]["shows"]), ("Acme Display", "Acme Display"))
        self.assertIn("this film was set in Inter", self.film()["hand"]["look"]["cant"][0])
        self.pick("font", None)
        self.assertTrue(self.undo()["left"])   # and undo doesn't bring it back
        self.assertEqual(json.loads(self.read("theme.json")), {})

    def test_a_pipe_never_hangs(self):
        os.mkfifo(os.path.join(self.d, "theme.json"))
        os.remove(os.path.join(self.d, "STORYBOARD.md")), os.mkfifo(os.path.join(self.d, "STORYBOARD.md"))
        go = "import film; film.hf_dir = lambda s: %r; p = film.hf_film('acme'); print([w for w in p['warnings'] if 'theme.json' in w])" % self.d
        r = subprocess.run([sys.executable, "-c", go], cwd=os.path.dirname(film.__file__), env={**os.environ, "SPLICED_PROJECT": self.root}, capture_output=True, text=True, timeout=20)
        self.assertIn("theme.json can't be used", r.stdout, r.stderr[-300:])

    def test_what_the_code_does_with_the_look_decides_what_is_offered(self):
        off = lambda: {k for k, r in self.rows().items() if r["off"]}
        self.assertEqual(off(), {"text_font"})   # the kit's first beats never ask for it
        with self.assertRaisesRegex(hand.HandError, "never asks"):
            hand.change("acme", {"look": "text_font", "was": "", "to": "Inter"})
        beat = self.read("compositions/end.html")
        self.write("compositions/end.html", beat.replace("line-height: 1;", "line-height: 1; border-color: #FF00AA;"))
        self.assertEqual(self.film()["hand"]["look"]["cant"], ["Scene 2 has colours or typefaces typed into its code. Those stay as they are"])
        self.write("compositions/end.html", '<template><div id="root" data-composition-id="end">All in code</div></template>')
        self.assertEqual(self.film()["hand"]["look"]["cant"], ["Scene 2 doesn't use the film's colours and typefaces, so it stays as it is"])
        self.write("compositions/open.html", '<template><div id="root" data-composition-id="open" style="color: #123456">All in code</div></template>')
        look = self.film()["hand"]["look"]
        self.assertEqual((len(off()), look["note"], look["cant"]), (6, "This film's colours and typefaces are written in its code", []))

    def test_reading_the_code(self):
        for text, roles in (("const L = Spliced.look; x(L.bg)", {"bg"}), ("const { accent, textFont: t } = Spliced.look;", {"accent", "text_font"}), ("apply(Spliced.look)", set(handlook.ROLES)),
                            ("const L = Spliced.look; Object.entries(L)", set(handlook.ROLES)), ("el.style.font = x; L.bg", set()), ('Spliced.look["muted"]', {"muted"})):
            with self.subTest(text=text):
                self.assertEqual(handlook.asked(text), roles)
        for text, typed in (("color: var(--fg, #ffffff)", False), ('q("#abc"), "#cta"', False), ("box-shadow: 0 0 9px rgba(0, 0, 0, 0.4)", False), ("color:#fff", True), ("fill: rgb(12, 3, 4)", True),
                            ("font-family: var(--font)", False), ("font-family: Georgia", True), ('fontFamily: "Georgia"', True), ("color: white", True)):
            with self.subTest(text=text):
                self.assertEqual(bool(handlook.TYPED.search(handlook.FALLBACK.sub("", text))), typed)

    def test_nothing_is_half_written(self):
        before = self.files("theme.json", "kit/profile.js", "hand.json")
        write = hf._write

        def fail(p, text):
            if p.endswith("profile.js") and "Object.assign(window.SPLICED_PROFILE.look" in text:
                raise OSError("no room")
            write(p, text)
        with mock.patch.object(hf, "_write", fail), self.assertRaisesRegex(hand.HandError, "nothing changed"):
            self.pick("bg", "#101820")
        self.assertEqual(self.files("theme.json", "kit/profile.js", "hand.json"), before)

        new = {**handcode.book(self.d), "theme": {"bg": "#101820"}}
        self.write("theme.json", "[]")   # somebody's, since it was read
        with self.assertRaisesRegex(OSError, "theme.json can't be used"):
            handcode.save(self.d, new, {})
        self.assertEqual(self.read("theme.json"), "[]")
        os.remove(os.path.join(self.d, "theme.json")), os.remove(os.path.join(self.d, "kit", "profile.js"))
        with self.assertRaisesRegex(hand.HandError, "profile.js is missing"):
            self.pick("bg", "#101820")
        self.assertEqual(self.files("theme.json", "kit/profile.js", "hand.json"), {"theme.json": None, "kit/profile.js": None, "hand.json": None})

    def test_nothing_in_the_line_can_end_the_script(self):
        self.assertNotIn("</script", hfkit.with_look("", {"bg": "</script><b>"}, {}))

    def test_a_film_with_only_its_look_to_change_has_the_controls(self):
        self.write("index.html", self.read("index.html").replace("</body>", "<script>setTimeout(go, 9)</script></body>"))   # its lengths are in its code
        for b in ("open", "end"):
            self.write(f"compositions/{b}.html", re.sub(r"Spliced\.words\([^)]*\)", '"Acme"', self.read(f"compositions/{b}.html")))
        book = handcode.book(self.d)
        self.assertFalse(any(s["words"] or s["timed"] for s in book["scenes"]))
        self.assertFalse(self.rows()["accent"]["off"])

    def test_the_ai_is_told_where_it_is(self):
        self.pick("accent", "#FF5500")
        said = hand.lines(self.film())
        self.assertIn("colours and typefaces in theme.json", said[0])
        self.assertIn('theme.accent: "#FF5500" (was the profile\'s own)', said[1])


del Base

if __name__ == "__main__":
    unittest.main()

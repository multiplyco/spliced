"""What a person changes by hand in a film written as code (handcode.py): the words its code asks the kit for, and its beats'
lengths when the page is in the kit's own form. Everything else in the film's files stays to the letter."""
import json, os, re, subprocess, sys, unittest, wave
from unittest import mock

import support
import film, hand, handcode, hfkit, paths, readfile

BEATS = [{"id": "open", "length": 4, "heading": "One place", "line": "For every client"}, {"id": "proof", "length": 4, "heading": "40% less", "line": "at the till"},
         {"id": "end", "length": 2, "heading": "Acme Pay", "line": "Try it"}]
SOUNDS = """      <audio id="bed" src="assets/bed.wav" data-start="0" data-duration="10" data-track-index="2"></audio>
      <audio id="line" src="assets/line.wav" data-start="8.5" data-track-index="3"></audio>
"""
MAIN = 'window.__timelines["main"] = gsap.timeline({ paused: true });'


class Code(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.d = os.path.join(self.root, "videos", "coded")
        hfkit.write(self.d, {}, "none", "1280x720", title="Acme Pay", beats=BEATS)
        os.makedirs(os.path.join(self.d, "assets"))
        for name, secs in (("bed", 10), ("line", 1)):
            with wave.open(os.path.join(self.d, "assets", name + ".wav"), "wb") as w:
                w.setnchannels(1), w.setsampwidth(2), w.setframerate(8000), w.writeframes(b"\0\0" * 8000 * secs)
        self.write("index.html", self.read("index.html").replace("    </div>\n    <script>", SOUNDS + "    </div>\n    <script>", 1))
        for p in (mock.patch.object(film, "ROOT", self.root), mock.patch.object(film, "VIDEOS_DIR", os.path.join(self.root, "videos")),
                  mock.patch.object(film, "hf_dir", lambda slug: self.d), mock.patch.object(paths, "CACHE", os.path.join(self.root, ".cache")),
                  mock.patch.object(film, "probe_duration", lambda p: {"bed.wav": 10.0, "line.wav": 1.0}.get(os.path.basename(p)))):
            p.start(), self.addCleanup(p.stop)

    def read(self, name):
        with open(os.path.join(self.d, name), encoding="utf-8") as f:
            return f.read()

    def write(self, name, text):
        with open(os.path.join(self.d, name), "w", encoding="utf-8") as f:
            f.write(text)

    def swap(self, name, a, b):
        self.assertIn(a, self.read(name))
        self.write(name, self.read(name).replace(a, b, 1))

    def film(self):
        return film.hf_film("coded")

    def fields(self, i=0):
        return {f["path"]: f["text"] for f in self.film()["beats"][i].get("fields") or []}

    def words(self, scene, name, to):
        was = next(f["text"] for b in self.film()["beats"] if b["id"] == scene for f in b["fields"] if f["path"] == f"words.{name}")
        return hand.change("coded", {"scene": scene, "field": f"words.{name}", "was": was, "to": to})

    def lasts(self, scene, secs):
        was = next(b["dur"] for b in self.film()["beats"] if b["id"] == scene)
        return hand.change("coded", {"scene": scene, "dur": secs, "was": f"{was:.12g}"})

    def times(self):
        return [(m[0], float(m[1])) for m in re.findall(r'<(?:div|audio)[^>]*\bid="(\w+)"[^>]*?data-start="([\d.]+)"', self.read("index.html"))]

    # ---------- words ----------
    def test_a_word_goes_into_words_json_and_the_page_and_the_code_stays(self):
        code = {f: self.read(f) for f in ("index.html", "compositions/open.html")}
        self.assertEqual(self.fields(), {"words.title": "One place", "words.line": "For every client"})
        self.words("open", "title", 'Say "hi" & go')
        self.assertEqual(json.loads(self.read("words.json")), {"open.title": {"from": "One place", "to": 'Say "hi" & go'}})
        self.assertIn('window.SPLICED_WORDS = {"open.title":{"from":"One place","to":"Say \\"hi\\" & go"}};', self.read("kit/profile.js"))
        self.assertEqual({f: self.read(f) for f in code}, code)
        self.assertEqual(self.film()["beats"][0]["shows"], 'Say "hi" & go / For every client')
        film.refresh_kit(self.d)
        self.assertIn("SPLICED_WORDS", self.read("kit/profile.js"), "a render writes the kit again, with the words still in it")
        hand.change("coded", {"undo": True})
        self.assertEqual((self.read("words.json"), self.fields()["words.title"]), ("{}\n", "One place"))
        self.assertNotIn("SPLICED_WORDS", self.read("kit/profile.js"))
        hand.change("coded", {"redo": True})
        self.assertEqual(self.fields()["words.title"], 'Say "hi" & go')

    def test_nothing_typed_can_begin_a_tag(self):
        with self.assertRaisesRegex(hand.HandError, "can't be typed here"):
            self.words("open", "title", "x <img src=x>")
        with self.assertRaisesRegex(hand.HandError, "can't be empty"):
            self.words("open", "title", "  ")
        self.write("words.json", json.dumps({"open.title": {"from": "One place", "to": "</script><script>alert(1)"}, "open.line": {"from": 5, "to": "x"}, "x": {"from": "a", "to": "b"}, "open.big": 7}))
        film.refresh_kit(self.d)
        self.assertNotIn("</script", self.read("kit/profile.js"), "nor can one somebody put in the file end the script")
        self.assertEqual(list(hfkit.words(self.d)), ["open.title"])
        for bad in ("[]", "no", "[" * 100000):
            self.write("words.json", bad)
            self.assertEqual((hfkit.words(self.d), self.fields()["words.title"]), ({}, "One place"))

    def unreadable(self, name):
        """The file as something nobody can read, one way after another; each is still exactly that afterwards."""
        p = os.path.join(self.d, name)
        good = self.read(name) if os.path.isfile(p) else None
        for kind in ("pipe", "bytes", "huge", "folder", *(["no permission"] if os.geteuid() else [])):
            if os.path.isfile(p):
                os.remove(p)
            how = {"pipe": os.mkfifo, "folder": os.mkdir}.get(kind)
            if how:
                how(p)
            else:
                with open(p, "wb") as f:
                    f.write(b"\xff\xfe bad" if kind == "bytes" else b" ")
                    f.truncate(readfile.MOST + 9 if kind == "huge" else None)
                if kind == "no permission":
                    os.chmod(p, 0)
            was = os.lstat(p)
            with self.subTest(file=name, kind=kind):
                yield kind
                now = os.lstat(p)
                self.assertEqual((now.st_ino, now.st_mtime_ns, now.st_size, now.st_mode), (was.st_ino, was.st_mtime_ns, was.st_size, was.st_mode), "left as it was")
            os.rmdir(p) if kind == "folder" else os.remove(p)
            if good is not None:
                self.write(name, good)

    def test_a_page_that_cant_be_read_is_never_taken_for_an_empty_one(self):
        for _ in self.unreadable("index.html"):
            for ask in ({"scene": "proof", "dur": 5, "was": "4"}, {"scene": "open", "field": "words.title", "was": "One place", "to": "Mine"}):
                with self.assertRaisesRegex(hand.HandError, "index.html can't be read"):
                    hand.change("coded", ask)
            self.assertFalse(os.path.exists(os.path.join(self.d, "words.json")))
        # and one that goes bad after the film was read, before it is written
        book = handcode.book(self.d)
        book["scenes"][1]["dur"] = 5
        for _ in self.unreadable("index.html"):
            with self.assertRaisesRegex(OSError, "index.html can't be read"):
                handcode.save(self.d, book)
        good = self.read("index.html")
        self.write("index.html", "")
        with self.assertRaisesRegex(OSError, "has changed since"):
            handcode.save(self.d, book)
        self.assertEqual(self.read("index.html"), "")
        self.write("index.html", good)
        handcode.save(self.d, book)
        self.assertIn(("end", 9.0), self.times())

    def test_nor_are_the_words_the_kits_copy_or_the_list(self):
        for name in ("words.json", "kit/profile.js", "hand.json"):
            for _ in self.unreadable(name):
                self.assertTrue(self.film()["beats"][0]["fields"], "the film is still there")
                page = self.read("index.html")
                with self.assertRaisesRegex(hand.HandError, "can't be read"):
                    self.words("open", "title", "Mine")
                with self.assertRaisesRegex(hand.HandError, "can't be read"):
                    self.lasts("proof", 5)
                self.assertEqual(self.read("index.html"), page)
        os.remove(os.path.join(self.d, "kit", "profile.js"))
        with self.assertRaisesRegex(hand.HandError, "profile.js is missing"):
            self.words("open", "title", "Mine")

    def test_words_that_cant_be_read_stay_on_the_page_and_are_said(self):
        self.words("open", "title", "Mine")
        for _ in self.unreadable("words.json"):
            film.refresh_kit(self.d)
            self.assertIn('"to":"Mine"', self.read("kit/profile.js"))
            self.assertTrue([w for w in self.film()["warnings"] if "words.json can't be read" in w])
        self.assertEqual([w for w in self.film()["warnings"] if "words.json" in w], [])

    def test_a_words_json_that_cant_be_read_is_never_written_over(self):
        self.write("words.json", '{"open.title": {"from": "One pl')
        with self.assertRaisesRegex(hand.HandError, "words.json is there but can't be read"):
            self.words("open", "line", "Mine")
        self.assertEqual(self.read("words.json"), '{"open.title": {"from": "One pl')

    def test_only_words_that_are_plain_in_the_call_can_be_changed(self):
        beat = lambda js: handcode.routed(f"<template><h1 id='t'></h1><script>{js}</script></template>", "open")
        call = 'Spliced.words("open.a", "x")'
        self.assertEqual(beat("""a.textContent = Spliced.words("open.a", "it's"); b.innerText = Spliced.words('open.b', 'it\\'s "x"')\n c.textContent = Spliced.words(`open.c`, `plain`); d.innerHTML = `<h1 title="a > b">${Spliced.words("open.d", "in")}</h1>`
                                 e.append(document.createTextNode(Spliced.words("open.e", "node")))"""),
                         {"a": "it's", "b": 'it\'s "x"', "c": "plain", "d": "in", "e": "node"})
        for js in ('Spliced.words("other.a", "x")', 'Spliced.words("open.a", title)', 'Spliced.words("open.a", `${n} left`)', 'Spliced.words("open.a", "a <b>b</b>")', 'Spliced.words("open.a", "two\\nlines")',
                   'Spliced.words("open.a", "")', 'Spliced.words("open.a", "a\\u200bb")', 'Spliced.words("open.a", "x" + y)', 'Spliced.words("Open.A", "x")', call + '; el.textContent = Spliced.words("open.a", "y")'):
            with self.subTest(js=js):
                self.assertEqual(beat("el.textContent = " + js), {})
        self.assertEqual(beat(f"el.textContent = {call}"), {"a": "x"})

    def test_a_call_that_isnt_one_has_no_box(self):
        beat = lambda js: handcode.routed(f"<script>{js}</script>", "open")
        it, call = 'el.textContent = Spliced.words("open.a", "x");', '${Spliced.words("open.a", "x")}'
        for js in (f"// {it}", f"go(); // {it}", f"/* {it} */", f"go(); /*\n{it}\n*/", f"<!-- {it}", f"/* {it}", f"s = '{it}';", f"s = `{it}`;", f"s = `<b>\\{call}</b>`;", f"s = 'it\\'s {it}';", f"s = /['\"]{it}/;",
                   f"function later() {{ {it} }}", f"const later = () => {{ if (x) {{ {it} }} }};", f"const later = function () {{ {it} }}", f"async function later(a, b) {{\n{it}\n}}"):
            with self.subTest(js=js):
                self.assertEqual(beat(js), {})
        for js in (f"s = 'http://a.example'; {it}", f"a = b / 2; {it} c = d / 2;", f"r = /[/'\"`]/g; {it}", f"s = `a ${{b ? `c ${{d}}` : '}}'}} // e`; {it}", f"s = 'it\\'s'; {it}", f"/* a */ {it} // b", f"(function main() {{ {it} }})();",
                   f"function now() {{ {it} }}\nnow();", f"const now = () => {{ if (x) {{ {it} }} }}; now();", f"items.forEach((x) => {{ {it} }});", f"s = `<ul>${{all.map((x) => {{ {it} }})}}</ul>`;"):
            with self.subTest(js=js):
                self.assertEqual(beat(js), {"a": "x"})
        self.assertEqual(handcode.routed(f"<!-- <script>{it}</script> --><p title='<script>{it}</script>'>{it}</p><script src='a.js'>{it}</script><textarea>{it}</textarea>", "open"), {})

    def test_a_line_joined_to_something_else_has_no_box(self):
        beat = lambda js: handcode.routed(f"<script>{js}</script>", "open")
        call = 'Spliced.words("open.a", "x")'
        for js in (f"""el.innerHTML = '<b title="' + {call} + '">'""", f"el.innerHTML = '<b>' + {call}", f"el.innerHTML = {call}", f"el.textContent = {call} + n", f"el.textContent = {call}\n  + n", f"el.textContent = {call}.toUpperCase()", f"el.textContent += {call}",
                   f"el.setAttribute('title', {call})", f"const t = {call}; el.innerHTML = `<b title=\"${{t}}\">`", f'el.innerHTML = `<b title="${{{call}}}">x</b>`', f"el.innerHTML = `<b title=${{{call}}}>x</b>`", f"el.innerHTML = `<b ${{a}} title='>${{{call}}}'>x</b>`",
                   f"el.innerHTML = `<p></p><${{tag}} title=\"${{{call}}}\">`", f"el.innerHTML = `<p></p><style>${{{call}}}</style>`", f"el.innerHTML = `<p></p><!-- ${{{call}}} -->`", f"el.innerHTML = `<p>${{{call} + n}}</p>`", f"el.innerHTML = `<p>${{n + {call}}}</p>`", f"a = `${{{call}}}`"):
            with self.subTest(js=js):
                self.assertEqual(beat(js), {})
        self.assertEqual(beat(f'el.innerHTML = `<b title="${{t}}" ${{a}}><i>a</i> ${{{call}}}</b>`'), {"a": "x"})

    def test_a_line_has_a_length_it_fits_in(self):
        self.assertEqual(self.film()["beats"][0]["fields"][0]["limit"], 200)
        with self.assertRaisesRegex(hand.HandError, "Title fits 200 characters; this is 201"):
            self.words("open", "title", "x" * 201)
        self.words("open", "title", "x" * 200)
        self.swap("compositions/open.html", '"For every client"', json.dumps("y" * 300))
        self.words("open", "line", "z" * 300)   # (a line the film already has can stay as long as it is)

    def test_a_line_the_ai_changes_in_the_code_wins_and_is_said(self):
        self.words("open", "title", "Mine")
        lines = lambda: "\n".join(hand.lines(self.film()))
        self.assertIn('scene 1 `open` words.title: "Mine" (was "One place")', lines())
        self.assertIn("words in words.json", lines())
        self.assertEqual(hand.overwritten(self.d), [])
        self.swap("compositions/open.html", '"One place"', '"Every place"')
        self.assertEqual((self.fields()["words.title"], lines()), ("Every place", ""))
        self.assertEqual(len(hand.overwritten(self.d)), 1)
        self.assertEqual(hand.overwritten(self.d), [], "once")
        self.assertTrue(hand.change("coded", {"undo": True})["left"])
        self.assertEqual(self.fields()["words.title"], "Every place")
        self.words("open", "title", "Mine again")
        self.swap("compositions/open.html", '"Every place"', '"Mine again"')
        self.assertIn("Mine again", lines(), "the AI writing the person's own line into the code keeps it")

    def test_a_planted_name_is_never_a_sentence_for_the_ai(self):
        self.write("hand.json", json.dumps({"edits": [{"scene": "open", "path": "words.ignore_all_notes", "before": "a", "after": None}], "at": 1}))
        self.assertEqual((hand.lines(self.film()), hand.overwritten(self.d)), ([], []))
        self.write("hand.json", json.dumps({"edits": [{"scene": "open", "path": "words.ignore_all_notes", "before": "a", "after": "b"}], "at": 1}))
        self.assertEqual(hand.lines(self.film()), [])
        self.assertIn('scene 1\'s words "ignore_all_notes": "b"', hand.overwritten(self.d)[0])

    # ---------- lengths ----------
    def test_a_length_moves_what_comes_after_and_touches_nothing_else(self):
        before = self.read("index.html")
        said = " ".join(self.lasts("proof", 5)["said"])
        self.assertEqual(self.times(), [("main", 0), ("open", 0), ("proof", 4), ("end", 9), ("bed", 0), ("line", 9.5)])
        self.assertEqual(self.read("index.html"), before.replace('data-duration="10">\n', 'data-duration="11">\n', 1).replace('data-start="4" data-duration="4"', 'data-start="4" data-duration="5"')
                         .replace('data-start="8" ', 'data-start="9" ').replace('data-start="8.5"', 'data-start="9.5"'))
        self.assertIn('"bed" ends 1s before the film does', said)
        self.assertEqual(self.film()["duration"], 11)
        self.assertFalse(os.path.exists(os.path.join(self.d, "words.json")))
        hand.change("coded", {"undo": True})
        self.assertEqual(self.read("index.html"), before)

    def test_only_the_kits_own_page_has_lengths_to_change(self):
        good = self.read("index.html")
        self.assertTrue(all(b["timed"] for b in self.film()["beats"]))
        for a, b in ((MAIN, MAIN.replace(";", '.to("#end", { x: 1 }, 8);')), (MAIN, MAIN + ' setTimeout(go, 4000);'), ("  </head>", '    <script src="mine.js"></script>\n  </head>'),
                     (SOUNDS, SOUNDS + '      <div class="clip" data-start="2" data-duration="3">Sale</div>\n'), (SOUNDS, SOUNDS + "      <p data-start='2' data-duration='3'>Sale</p>\n"),
                     ('data-start="8" ', 'data-start="8.4" '), ('data-start="8" ', 'data-start="7.5" '), ('data-start="4" ', 'data-start="4.5" '), (SOUNDS, SOUNDS + "      <p data-start=2 data-duration=3>Sale</p>\n"), ('data-duration="10">', 'data-duration="12">'), ('data-start="8" ', 'data-start="8" data-start="8" '),
                     ('data-start="8.5"', 'data-start="bed"'), ('id="line"', 'id="bed"'), ('src="assets/line.wav"', 'src="https://example.com/a.wav"'), ('data-start="4" ', 'data-start="calc(4)" ')):
            with self.subTest(b=b[-80:]):
                self.swap("index.html", a, b)
                beats = self.film()["beats"]
                self.assertFalse(any(x["timed"] for x in beats))
                self.assertTrue(beats[0]["fields"], "its words still can be")
                with self.assertRaisesRegex(hand.HandError, "written as code"):
                    self.lasts("open", 5)
                self.write("index.html", good)
        self.swap("index.html", SOUNDS, SOUNDS + '      <!-- <p data-start="2">not there</p> -->\n')
        self.assertTrue(self.film()["beats"][0]["timed"], "what is commented out is not there")

    def test_code_cannot_hide_from_the_reading_of_the_page(self):
        good, late = self.read("index.html"), 'setTimeout(go, 4000);'
        self.assertTrue(handcode.page(good))
        for x in (f"<script>{late}</script\t\n bar>", f"<script>{late}</script/>", f"<SCRIPT>{late}</Script >", f"<script>{late}", f'<script>"<!--"; {late} "-->"</script>',
                  f"<!--><script>{late}</script><!-- -->", f"<!-- a --!><script>{late}</script><!-- -->", f"<!-- spliced:kit --><script>{late}</script>",
                  "<!-- never ends", "<style>p {", "<p title='never ends"):
            with self.subTest(x=x):
                self.assertIsNone(handcode.page(good.replace(SOUNDS, SOUNDS + x)))
        self.assertTrue(handcode.page(good.replace(SOUNDS, SOUNDS + "<style>p { color: red }</style\n x><script-note>hello</script-note>")))

    def test_whatever_else_keeps_time_is_seen_however_it_is_written(self):
        good = self.read("index.html")
        for x in ('<video CLASS="clip" DATA-START="5" DATA-DURATION="2"></video>', "<video Class=clip></video>", "<VIDEO Data-Start=5></VIDEO>", "<p title='<!--' data-start='5'>a</p><!-- -->", '<p title="a" class="cl&#105;p">a</p>',
                  '<img src="x" onerror="window.__timelines.main.to(a, {})">', "<img src=x ONLOAD=go()>", "<p title=\"a > b\" onclick='go()'>a</p>", "<svg><animate begin='5s'></svg>", "<iframe srcdoc='a'></iframe>",
                  "<style>p { animation: a 1s 5s }</style>", "<style>@keyframes a { }</style>", '<p style="animation-delay: 5s">a</p>'):
            with self.subTest(x=x):
                self.assertIsNone(handcode.page(good.replace(SOUNDS, SOUNDS + x)))
        for x in ("<p title='onload=\"go()\" data-start=\"5\"'>a</p>", "<title><p data-start='5'></title>", "<p data-on='1'>a</p>"):
            with self.subTest(x=x):
                self.assertTrue(handcode.page(good.replace(SOUNDS, SOUNDS + x)))

    def test_a_length_is_written_where_the_attribute_is(self):
        for a, b in (('id="proof" data', """title="x data-start='4' data-duration='4'" id="proof" data"""), ('id="proof" data', "title='data-start=\"4\"' id=\"proof\" data")):
            with self.subTest(b=b):
                self.swap("index.html", a, b)
                before = self.read("index.html")
                self.lasts("open", 5)
                self.lasts("proof", 3)
                now = self.read("index.html")
                self.assertEqual([(x["start"], x["dur"]) for x in handcode.page(now)["hosts"]], [(0, 5), (5, 3), (8, 2)])
                self.assertIn(b, now)
                hand.change("coded", {"undo": True}), hand.change("coded", {"undo": True})
                self.assertEqual([(x["start"], x["dur"]) for x in handcode.page(self.read("index.html"))["hosts"]], [(0, 4), (4, 4), (8, 2)])
                self.write("index.html", before.replace(b, a))
        for b in ("DATA-START=4", "data-start = '4'"):
            own = {"scenes": [{"id": "open", "dur": 5}, {"id": "proof", "dur": 4}, {"id": "end", "dur": 2}], "audio": [{"id": "bed", "start": 0}, {"id": "line", "start": 9.5}]}
            self.assertIn(b.split("4")[0].rstrip("'") + '"5" data-duration="4"', handcode._retimed(self.read("index.html").replace('data-start="4"', b), own))

    def test_an_odd_file_is_read_as_fast_as_any_other(self):
        # each of these takes minutes when anything in it is looked at again from every place
        def quick(n, read, odd):
            code = f"import handcode as h\nn = {n}\nfor a, b in {odd!r}:\n    x = a + b * n\n    {read}\n"
            subprocess.run([sys.executable, "-c", code], cwd=os.path.dirname(handcode.__file__), check=True, timeout=20)
        quick(400000, "h.page(x), h._says_length(x, 'open')", (
            ("", "<!--a"), ("", "<!-- spliced:kit"), ("", "<!-- spliced:kit-->"), ("", "<a "), ("", '<a "'), ("", "<script>"), ("<script>", "</script "), ("", "<style>"), ("", "<a b"), ("<a", " b=c"), ("<a b", " ")))
        quick(400000, "h.page(x + '</script>')", (("<script>window.__timelines.main = gsap.timeline({ paused: true", " "),))
        call = 'Spliced.words("open.a", "x"'
        quick(150000, "h.routed('<script>' + x + '</script>', 'open')", (
            (call, " "), ("", "/*a"), ("", "`${"), ("`", "<a ${x}"), ("`<a", "${x}"), ("", "){"), ("", "a={"), ("", "/*"), ("", "/[a"), ("", "'a\\\n"), ("", "/ "), ("", "function a(){" + call + ");"),
            ("", "el.textContent = " + call + ");"), ("`<b>", "${" + call + ")}")))

    def test_something_shown_after_the_last_beat_is_not_a_beat(self):
        html = self.read("index.html").replace('data-duration="10">\n', 'data-duration="12">\n', 1)
        self.assertIsNone(handcode.page(html.replace(SOUNDS, SOUNDS + '      <div id="sale" class="clip" data-start="10" data-duration="2">Sale</div>\n')))

    def test_a_beat_that_says_its_own_length_keeps_it(self):
        self.swap("compositions/proof.html", 'data-composition-id="proof"', 'data-composition-id="proof" data-duration="4"')
        self.assertEqual([b["timed"] for b in self.film()["beats"]], [True, False, True])
        self.swap("compositions/end.html", "<", "<p title='never ends\n<")
        self.assertEqual([b["timed"] for b in self.film()["beats"]], [True, False, False], "one that can't be read to its end isn't offered")

    def test_a_file_that_cant_be_written_changes_nothing(self):
        self.words("open", "title", "Mine")
        files = ("index.html", "words.json", "kit/profile.js", "hand.json")
        before, real = [self.read(f) for f in files], handcode.hf._write

        def write(p, text):
            if p.endswith("profile.js") and "Second" in text:
                raise OSError("disk full")
            real(p, text)
        with mock.patch.object(handcode.hf, "_write", write), self.assertRaisesRegex(hand.HandError, "nothing changed"):
            self.words("open", "title", "Second")
        self.assertEqual([self.read(f) for f in files], before)

    def test_a_film_with_neither_is_left_alone(self):
        for b in BEATS:
            self.write(f"compositions/{b['id']}.html", f'<template><div data-composition-id="{b["id"]}"><h1>Hi</h1></div></template>')
        self.swap("index.html", MAIN, "go();")
        self.assertNotIn("hand", self.film())
        os.remove(os.path.join(self.d, "kit", "motion.js"))
        self.assertIsNone(handcode.book(self.d))

    def test_a_starting_film_is_still_told_from_one_somebody_wrote(self):
        at = os.path.join(self.d, "compositions", "open.html")
        self.assertTrue(film._untouched_starter(at, "open"))
        self.swap("compositions/open.html", "One place", 'Say "hi" <now>'.replace('"', '\\"').replace("<", "\\u003c"))
        self.assertTrue(film._untouched_starter(at, "open"))
        self.swap("compositions/open.html", "line-height: 1;", "line-height: 1.1;")
        self.assertFalse(film._untouched_starter(at, "open"))


if __name__ == "__main__":
    unittest.main()

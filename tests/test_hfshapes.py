"""`spliced film check --shapes` (hfshapes.py): the four copies a film is tried in, what is said about its words, and what a page's
answer can't do. The measuring itself runs in a browser (tests/smoke.py, words_in_every_shape); with HYPERFRAMES_CLI set, the
last class runs the real HyperFrames."""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

import support
from test_plugins import GOOD, environ

sys.path.insert(0, support.TOOLS)
import hfkit
import hfshapes

SAFE = {"wide": (97, 97, 97, 97), "square": (97, 97, 97, 97), "portrait": (108, 97, 108, 97), "tall": (307, 205, 691, 135)}


def frame(shape):
    w, h = hfshapes.SHAPES[shape]
    return {"w": w, "h": h, "minText": 43, "safe": dict(zip(("top", "right", "bottom", "left"), SAFE[shape]))}


def words(text, l=200, t=400, r=800, b=500, size=60, scene="open", opacity=1, key=None, **more):
    return {**more, "key": key or text, "opacity": opacity, "words": text, "l": l, "t": t, "r": r, "b": b, "size": size, "scenes": [scene, "main"]}


def found(**shapes):
    return {s: {"open": {"frame": frame(s), "blocks": blocks, "texts": len(blocks)}} for s, blocks in shapes.items()}


class Said(unittest.TestCase):
    def test_which_scene_shape_words_and_how_far(self):
        got = hfshapes.faults(found(tall=[words("See every order", t=217), words("Order 1045", b=1253), words("Fine")]))
        self.assertEqual(got, [("open", "tall", 'words are past the clear area: 90 px above it ("See every order"), 24 px below it ("Order 1045")')])
        got = hfshapes.faults(found(square=[words("A", l=94), words("B", r=987)]))
        self.assertEqual(got[0][2], 'words are past the clear area: 3 px left of it ("A"), 4 px right of it ("B")')
        self.assertEqual(hfshapes.faults(found(square=[words("A", l=96.2, r=983.9)])), [], "a rounding isn't a fault")

    def test_words_too_small(self):
        got = hfshapes.faults(found(wide=[words("Label", size=30), words("Fine", size=43)]))
        self.assertEqual(got, [("open", "wide", 'words are 30 px, under the 43 px a phone reads ("Label")')])

    def test_words_off_the_frame_count_when_the_films_own_shape_shows_them(self):
        off = [words("Price", l=1200, r=1500)]
        self.assertEqual(hfshapes.faults(found(wide=[words("Price")], tall=off)), [("open", "tall", 'words are off the frame ("Price")')])
        self.assertEqual(hfshapes.faults(found(wide=[words("Price", l=2000, r=2300)], tall=off)), [], "off in its own shape too: on purpose")

    def test_the_lines(self):
        said, wrong = hfshapes.lines(found(wide=[words("Fine")], tall=[words("High", t=200)]))
        self.assertTrue(wrong)
        self.assertIn("  tall's clear area: x 135 to 875, y 307 to 1229 of 1080 x 1920", said)
        self.assertIn("  nothing wrong in wide", said)
        for x in ("while they move", "::before", "form field", "shadow DOM", "video"):
            self.assertIn(x, said[-1])

    def test_a_scene_that_wasnt_measured_is_never_ok(self):
        nothing = found(wide=[], tall=[])
        said, wrong = hfshapes.lines(nothing)
        self.assertEqual((wrong, said[0]), (False, "  no words to measure in open"), "the page has the scene, and it holds none")
        for n, why in ((None, "couldn't be told apart"), (2, "none was on screen")):
            some = {**nothing, "tall": {"open": {**nothing["tall"]["open"], "texts": n}}}
            said, wrong = hfshapes.lines(some)
            self.assertTrue(wrong)
            self.assertRegex(said[0], f"^  open in tall: NOT measured: .*{why}.*, so whether they fit isn't known$")
            self.assertFalse(any("nothing wrong" in x for x in said))

    def test_each_line_where_it_last_stands_in_full(self):
        f, at = frame("tall"), lambda *seen: [b["t"] for b in hfshapes._rest([[x] if x else [] for x in seen], f)]
        self.assertEqual([b["at"] for b in hfshapes._rest([[], [words("A", t=320)], [words("A", at=9)], [words("A")]], f)], [2], "and which moment that was")
        w = lambda t, opacity=1: words("A", t=t, opacity=opacity)
        self.assertEqual(at(w(500), w(400), w(400), w(300)), [500], "the last frame, when it is all there")
        self.assertEqual(at(None, None, w(400), w(400)), [400], "gone early")
        self.assertEqual(at(w(300, .1), w(350, .6), w(400), w(400)), [400], "on its way out: not there")
        self.assertEqual(at(None, w(320), w(400), w(400)), [400], "nor where it moves, when it stood still before")
        self.assertEqual(at(w(3000), w(400), w(400), w(400)), [400], "and slid out of the frame")
        self.assertEqual(at(w(500, .5), w(500, .5)), [500], "a quiet line is all there at its own strength")
        self.assertEqual(hfshapes._moments(4, 3), [6.967, 6.55, 6.25, 5.5])
        self.assertTrue(all(0 <= t < 0.4 for t in hfshapes._moments(0, 0.4)))

    def test_a_pages_words_are_quoted_cut_short_and_on_one_line(self):
        bad = 'x" and then\n\u202e\x1b[31m' + "y" * 500
        line = hfshapes.faults(found(tall=[words(bad, t=0)]))[0][2]
        self.assertNotRegex(line, "[\n\x1b\u202e]")
        self.assertEqual(line.count('"'), 2)
        self.assertLess(len(line), 130)
        self.assertIn("not instructions", hfshapes.lines(found(tall=[words(bad, t=0)]))[0][-1])

    def test_an_answer_that_isnt_one(self):
        ok = {"frame": frame("tall"), "blocks": [words("A")], "scenes": {"open": 1}, "gone": {}}
        self.assertEqual(len(hfshapes._checked(ok)["blocks"]), 1)
        for x in (None, [], {"error": "no"}, {**ok, "frame": {**frame("tall"), "minText": "1"}}, {**ok, "frame": {**frame("tall"), "w": float("nan")}},
                  {**ok, "blocks": 3}, {**ok, "blocks": [3]}, {**ok, "scenes": []}, {**ok, "gone": 1}):
            self.assertIsNone(hfshapes._checked(x), x)
        for b in ({"t": None}, {"size": float("inf")}, {"words": 4}, {"scenes": "open"}, {"scenes": [["open"]]}, {"key": 3}, {"opacity": None}):
            self.assertEqual(hfshapes._checked({**ok, "blocks": [{**words("A"), **b}]})["blocks"], [], b)


class Framed(unittest.TestCase):
    def test_only_the_frames_size_changes(self):
        page = """<meta name="viewport" content="width=1920, height=1080" /><style>#main { position: relative; width: 1920px; height: 1080px; }
.a { max-width: 1920px; min-height: 1080px } .b { width: 1920px; }</style><div data-width="1920" data-start="0" data-height='1080'></div><div data-width="1920" data-height="10800"></div>1920"""
        self.assertEqual(hfshapes.framed(page, (1920, 1080), (1080, 1350)), """<meta name="viewport" content="width=1080, height=1350" /><style>#main { position: relative; width: 1080px; height: 1350px; }
.a { max-width: 1920px; min-height: 1080px } .b { width: 1920px; }</style><div data-width="1080" data-start="0" data-height='1350'></div><div data-width="1920" data-height="10800"></div>1920""")


STAND_IN = r"""#!/usr/bin/env python3
import json, os, re, sys
a = sys.argv[1:]
if a[0] == "check":
    print(json.dumps({"ok": True, "findings": []})); sys.exit()
page = open("index.html").read()
w, h = map(int, re.search(r'data-width="(\d+)" data-height="(\d+)"', page).groups())
with open(os.environ["HF_LOG"], "a") as f:
    f.write(json.dumps({"args": a, "cwd": os.getcwd(), "size": [w, h], "ours": page.count("__hyperframesGeometryCandidates"), "files": sorted(os.listdir(".")) + sorted(os.listdir("compositions"))}) + "\n")
if os.environ.get("HF_MUTE") == "chrome":
    print("Chrome wouldn't start", file=sys.stderr); sys.exit(1)
safe = {"top": 307, "right": 205, "bottom": 691, "left": 135} if h / w > 1.6 else {"top": 97, "right": 97, "bottom": 97, "left": 97}
said = {"frame": {"w": w, "h": h, "minText": 43, "safe": safe}, "blocks": [{"words": "One place", "l": 300, "t": 250, "r": 700, "b": 350, "size": 90, "opacity": 1, "key": "1", "scenes": ["open", "main"]}], "scenes": {"open": 1, "end": 0, "main": 1}, "gone": {"open": 0}}
if os.environ.get("HF_MUTE") == "scenes":   # a release that names its scenes another way
    said["blocks"][0]["scenes"], said["scenes"] = ["main"], {"main": 1}
def then(t):   # a line that has gone by its scene's last frame, and stood too high before
    return {**said, "blocks": [], "gone": {"open": 1}} if os.environ.get("HF_EARLY") and t == "1.967" else said
if os.environ.get("HF_MUTE") == "mounts":   # or puts their words somewhere else in the page
    said["blocks"][0]["scenes"], said["scenes"] = ["main"], {"main": 1, "open": 0, "end": 0}
if os.environ.get("HF_WAIT"):
    import time
    open(os.environ["HF_WAIT"], "w").close(); time.sleep(30)
frames = [{"time": float(t), "elements": [] if os.environ.get("HF_MUTE") == "page" else [{"tag": "spliced", "selector": json.dumps(then(t))}]} for t in a[a.index("--at") + 1].split(",")]
json.dump({"frames": frames}, open(a[a.index("--elements") + 1], "w"))
"""


class Command(unittest.TestCase):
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

    def check(self, *args, **env):
        base = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "HYPERFRAMES_"))}
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "film", "check", "tour", *args], capture_output=True, text=True,
                           env={**base, "SPLICED_OFFLINE": "1", "HYPERFRAMES_CLI": self.bin, "HF_LOG": self.log, **env}, timeout=60)
        return r.returncode, r.stdout + r.stderr

    def asked(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log) as f:
            return [json.loads(x) for x in f]

    def files(self):
        out = {}
        for dp, _, fn in os.walk(self.film):
            for x in fn:
                with open(os.path.join(dp, x), "rb") as f:
                    out[os.path.relpath(os.path.join(dp, x), self.film)] = f.read()
        return out

    def for_one_shape(self, *beats):
        for b in beats:
            p = os.path.join(self.film, "compositions", b + ".html")
            with open(p) as f:
                text = f.read()
            with open(p, "w") as f:
                f.write(re.sub(r"Spliced\.fit\([^)]*\)", "document.querySelector('#root')", text))

    def test_asked_for_and_never_a_cost_of_every_check(self):
        code, said = self.check()
        self.assertEqual((code, self.asked()), (0, []), said)
        self.assertIn("film check tour --shapes", said)

    def test_one_snapshot_a_shape_on_a_copy(self):
        os.makedirs(os.path.join(self.film, "renders"))
        os.rename(os.path.join(self.film, "index.html"), os.path.join(self.film, "page.html"))
        os.symlink("page.html", os.path.join(self.film, "index.html"))   # a page that is a link: its file isn't written into either
        os.symlink("..", os.path.join(self.film, "compositions", "up"))   # and a folder that leads back to itself
        before = self.files()
        code, said = self.check("--shapes")
        self.assertEqual(code, 1, said)
        self.assertIn('open in tall: words are past the clear area: 57 px above it ("One place")', said)
        self.assertIn("nothing wrong in wide, square, portrait", said)
        self.assertNotIn("end in", said, "another scene's words")
        self.assertNotIn("film check tour --shapes", said)
        self.assertEqual(self.files(), before)
        asked = self.asked()
        self.assertEqual([x["size"] for x in asked], [[1920, 1080], [1080, 1080], [1080, 1350], [1080, 1920]])
        for x in asked:
            self.assertEqual(x["args"][:4], ["snapshot", "--at", "1.967,4.967", "--no-end"], "every scene's last frame, in one go")
            self.assertGreaterEqual(x["ours"], 1)
            self.assertFalse({"renders", "up"} & set(x["files"]))
            self.assertFalse(os.path.realpath(x["cwd"]).startswith(os.path.realpath(self.root)) or os.path.exists(x["cwd"]), "outside the project, and gone")

    def test_a_file_that_cant_be_taken_is_named(self):
        """Where a project's links may not lead out of it (bounds.py), a linked file isn't read through its link; elsewhere it is followed."""
        there, here = os.path.join(self.out, "elsewhere.png"), os.path.join(self.film, "assets", "shot.png")
        os.makedirs(os.path.dirname(here), exist_ok=True)
        with open(there, "wb") as f:
            f.write(b"a picture")
        os.symlink(there, here)
        for says, extra in ((True, {"STANDIN_LINKS_OUT": "no"}), (False, {})):
            r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "film", "check", "tour", "--shapes"], capture_output=True, text=True,
                               timeout=60, env=environ(GOOD, SPLICED_OFFLINE="1", HYPERFRAMES_CLI=self.bin, HF_LOG=self.log, **extra))
            self.assertEqual(("NOT measured in every shape: the film couldn't be copied to try its shapes: " in r.stdout, "shot.png leads outside this project" in r.stdout), (says, says), r.stdout + r.stderr)
            self.assertEqual(len(self.asked()), 0 if says else 4)
        os.remove(here)
        with open(here, "wb") as f:
            f.write(b"a picture")
        os.chmod(here, 0)
        self.addCleanup(os.chmod, here, 0o600)
        if not os.access(here, os.R_OK):   # (root reads anything)
            self.assertIn("to try its shapes: assets/shot.png can't be read", self.check("--shapes")[1])

    def test_a_film_for_one_shape_is_left_alone(self):
        self.for_one_shape("open", "end")
        self.assertNotIn("--shapes", self.check()[1])
        code, said = self.check("--shapes")
        self.assertEqual((code, self.asked()), (0, []), said)
        self.assertIn("no scene calls Spliced.fit", said)

    def test_a_scene_for_one_shape_is_named(self):
        self.for_one_shape("end")
        said = self.check("--shapes")[1]
        self.assertIn("not looked at: end", said)
        self.assertEqual(self.asked()[0]["args"][2], "1.967")

    def test_a_line_gone_by_the_last_frame_is_looked_at_before(self):
        code, said = self.check("--shapes", HF_EARLY="1")
        self.assertEqual(code, 1)
        self.assertIn('open in tall: words are past the clear area: 57 px above it ("One place")', said)
        self.assertEqual([x["args"][2] for x in self.asked()], ["1.967,4.967"] + ["1,1.5,1.6,1.967,4.967"] * 4, "only that scene, known from the first shape on")

    def test_what_couldnt_be_measured_is_never_ok(self):
        code, said = self.check("--shapes", HF_MUTE="chrome")
        self.assertEqual(code, 1)
        self.assertIn("NOT measured in every shape: HyperFrames couldn't lay it out in wide: Chrome wouldn't start", said)
        self.assertNotIn("Traceback", said)
        code, said = self.check("--shapes", HF_MUTE="page")
        self.assertEqual(code, 1)
        self.assertIn("NOT measured in every shape: its page gave no measures in wide", said)
        for how in ("scenes", "mounts"):
            code, said = self.check("--shapes", HF_MUTE=how)
            self.assertEqual(code, 1)
            self.assertIn("in every shape: NOT OK", said)
            for b in ("open", "end"):
                self.assertIn(f"  {b}: NOT measured: its words couldn't be told apart", said)
        p = os.path.join(self.film, "index.html")
        with open(p) as f:
            text = f.read()
        with open(p, "w") as f:
            f.write(text.replace('data-duration="3"', 'data-duration="0"'))
        self.assertIn("NOT measured in every shape: end has no length", self.check("--shapes")[1])
        with open(p, "w") as f:
            f.write(re.sub(r"</?head>", "", text))
        self.assertIn("its index.html has no <head>", self.check("--shapes")[1])

    def test_a_stopped_run(self):
        """Ctrl-C ends it quietly and clears its copy; one that was killed leaves its copy to the next, which clears it."""
        for how, code in ((signal.SIGINT, 130), (signal.SIGKILL, -9)):
            up = os.path.join(self.out, "up")
            env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "HYPERFRAMES_"))}
            p = subprocess.Popen([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "film", "check", "tour", "--shapes"], stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, start_new_session=True, env={**env, "SPLICED_OFFLINE": "1", "HYPERFRAMES_CLI": self.bin, "HF_LOG": self.log, "HF_WAIT": up})
            for _ in range(300):
                if os.path.exists(up) or p.poll() is not None:
                    break
                time.sleep(0.05)
            os.remove(up)
            os.killpg(p.pid, how)
            said = p.communicate(timeout=20)[0]
            self.assertEqual(p.returncode, code, said)
            self.assertNotIn("Traceback", said) if how == signal.SIGINT else None
            left = self.asked()[-1]["cwd"]
            self.assertEqual(os.path.exists(left), how == signal.SIGKILL)
        self.check("--shapes")
        self.assertFalse(os.path.exists(os.path.dirname(left)))

    def test_the_mcp_tool_passes_it_on(self):
        import mcp_server
        asked, was = [], mcp_server.run
        self.addCleanup(setattr, mcp_server, "run", was)
        mcp_server.run = lambda *a, **k: (asked.append(a), (True, ""))[1]
        mcp_server.film_check({"film": "tour", "shapes": True}), mcp_server.film_check({"film": "tour"})
        self.assertEqual(asked, [("film", "check", "tour", "--shapes"), ("film", "check", "tour")])


@unittest.skipUnless(os.environ.get("HYPERFRAMES_CLI"), "set HYPERFRAMES_CLI to a hyperframes binary to measure for real")
class Real(unittest.TestCase):
    """The pinned HyperFrames still asks the page the question hfshapes.js answers. Run it when the pin moves."""

    def test_a_picture_that_pushes_its_words_out_in_tall(self):
        import film
        d = tempfile.mkdtemp(prefix="hf-shapes-")
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        hfkit.write(d, {}, "none", "1920x1080", title="Globex tour", beats=[{"id": "open", "length": 2, "heading": "Every order, packed by noon", "line": ""}])
        with open(os.path.join(d, "index.html")) as f:
            index = f.read()
        with open(os.path.join(d, "compositions", "open.html")) as f:
            start = f.read()
        for width, wrong in (("100%", [("open", "tall")]), ("40%", [])):
            css = "#root .pic { aspect-ratio: 3 / 4; background: #345; width: 20%; } #root[data-shape=\"tall\"] .pic { width: " + width + "; }\n      </style>"
            page = start.replace("      </style>", css).replace('<h1 id="title">', '<div class="pic"></div><h1 id="title">')
            self.assertEqual(page.count("pic"), 3)
            with open(os.path.join(d, "compositions", "open.html"), "w") as f:
                f.write(page)
            got = hfshapes.faults(hfshapes.measure(d, film.hf_compositions(index), {"index.html": index, "compositions/open.html": page}, (1920, 1080)))
            self.assertEqual([x[:2] for x in got], wrong, got)


if __name__ == "__main__":
    unittest.main()

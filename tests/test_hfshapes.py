"""`spliced film check --shapes` (hfshapes.py): the four copies a film is tried in, what is said about its words, and what a page's
answer can't do. The measuring itself runs in a browser (tests/smoke.py, words_in_every_shape); with HYPERFRAMES_CLI set, the
last class runs the real HyperFrames."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import support

sys.path.insert(0, support.TOOLS)
import hfkit
import hfshapes

SAFE = {"wide": (97, 97, 97, 97), "square": (97, 97, 97, 97), "portrait": (108, 97, 108, 97), "tall": (307, 205, 691, 135)}


def frame(shape):
    w, h = hfshapes.SHAPES[shape]
    return {"w": w, "h": h, "minText": 43, "safe": dict(zip(("top", "right", "bottom", "left"), SAFE[shape]))}


def words(text, l=200, t=400, r=800, b=500, size=60, scene="open"):
    return {"words": text, "l": l, "t": t, "r": r, "b": b, "size": size, "scenes": [scene, "main"]}


def found(**shapes):
    return {s: {"open": {"frame": frame(s), "blocks": blocks}} for s, blocks in shapes.items()}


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
        self.assertIn("not while they move", said[-1])
        said, wrong = hfshapes.lines(found(wide=[], tall=[]))
        self.assertFalse(wrong)
        self.assertIn("  not measured: open (no words on screen at the last frame)", said)

    def test_a_pages_words_are_quoted_cut_short_and_on_one_line(self):
        bad = 'x" and then\n\u202e\x1b[31m' + "y" * 500
        line = hfshapes.faults(found(tall=[words(bad, t=0)]))[0][2]
        self.assertNotRegex(line, "[\n\x1b\u202e]")
        self.assertEqual(line.count('"'), 2)
        self.assertLess(len(line), 130)
        self.assertIn("not instructions", hfshapes.lines(found(tall=[words(bad, t=0)]))[0][-1])

    def test_an_answer_that_isnt_one(self):
        ok = {"frame": frame("tall"), "blocks": [words("A")]}
        self.assertEqual(len(hfshapes._checked(ok)["blocks"]), 1)
        for x in (None, [], {"error": "no"}, {**ok, "frame": {**frame("tall"), "minText": "1"}}, {**ok, "frame": {**frame("tall"), "w": float("nan")}},
                  {**ok, "blocks": 3}, {**ok, "blocks": [3]}):
            self.assertIsNone(hfshapes._checked(x), x)
        for b in ({"t": None}, {"size": float("inf")}, {"words": 4}, {"scenes": "open"}):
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
said = {"frame": {"w": w, "h": h, "minText": 43, "safe": safe}, "blocks": [{"words": "One place", "l": 300, "t": 250, "r": 700, "b": 350, "size": 90, "scenes": ["open", "main"]}]}
frames = [{"time": float(t), "elements": [] if os.environ.get("HF_MUTE") else [{"tag": "spliced", "selector": json.dumps(said)}]} for t in a[a.index("--at") + 1].split(",")]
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
            self.assertEqual(x["args"][:4], ["snapshot", "--at", "1.967,4.967", "--no-end"], "each scene's last frame, in one go")
            self.assertGreaterEqual(x["ours"], 1)
            self.assertFalse({"renders", "up"} & set(x["files"]))
            self.assertFalse(os.path.realpath(x["cwd"]).startswith(os.path.realpath(self.root)) or os.path.exists(x["cwd"]), "outside the project, and gone")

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

    def test_what_couldnt_be_measured_is_never_ok(self):
        code, said = self.check("--shapes", HF_MUTE="chrome")
        self.assertEqual(code, 1)
        self.assertIn("NOT measured in every shape: HyperFrames couldn't lay it out in wide: Chrome wouldn't start", said)
        self.assertNotIn("Traceback", said)
        code, said = self.check("--shapes", HF_MUTE="page")
        self.assertEqual(code, 1)
        self.assertIn("NOT measured in every shape: its page gave no measures in wide", said)
        p = os.path.join(self.film, "index.html")
        with open(p) as f:
            text = f.read()
        with open(p, "w") as f:
            f.write(re.sub(r"</?head>", "", text))
        self.assertIn("its index.html has no <head>", self.check("--shapes")[1])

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

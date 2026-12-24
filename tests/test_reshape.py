"""One film in several shapes (reshape.py): `film render --shape`, what the Export sheet is told, and the files. A stand-in for the
HyperFrames command line says what it was given to render; the real one was run by hand (tests/test_hfshapes.py measures with it)."""
import json
import os
import re
import subprocess
import sys
import time
import unittest

import support

sys.path.insert(0, support.TOOLS)
import hfkit
from test_hfshapes import STAND_IN as MEASURES

STAND_IN = MEASURES.replace("page = open(", '''if a[0] == "render":
    page = open("index.html").read()
    w, h = map(int, re.search(r'data-width="(\\d+)"[^>]*? data-height="(\\d+)"', page).groups())
    with open(os.environ["HF_LOG"], "a") as f:
        f.write(json.dumps({"args": a, "cwd": os.getcwd(), "size": [w, h]}) + "\\n")
    if os.environ.get("HF_FAILS") == f"{w}x{h}":
        print("Chrome stopped", file=sys.stderr); sys.exit(1)
    print("x" * int(os.environ.get("HF_CHATTY", 0)) + "\\n 50%")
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

    def test_what_couldnt_be_checked_is_said_and_not_kept(self):
        said = self.ask("print(json.dumps([reshape.look('tour', 'tall'), reshape.seen(film.production('tour'))]))", HF_MUTE="chrome")
        self.assertEqual((said[0]["state"], said[1]), ("unknown", {}))
        self.assertIn("couldn't check whether its words fit", said[0]["said"])
        self.assertEqual(self.ask("print(json.dumps(reshape.look('tour', 'tall')))", HF_MUTE="mounts")["state"], "unknown", "words that weren't found aren't ok")

    def test_a_damaged_kept_answer_is_nothing(self):
        self.ask("print(json.dumps(reshape.look('tour', 'tall')))")
        p = os.path.join(self.root, ".cache", "shapes", "tour.json")
        for text in ("[1]", "{", '{"key": 1, "found": 3}'):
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

    def test_the_mcp_tool_passes_it_on(self):
        import mcp_server
        asked, was = [], mcp_server.run
        self.addCleanup(setattr, mcp_server, "run", was)
        mcp_server.run = lambda *a, **k: (asked.append(a), (True, ""))[1]
        mcp_server.film_render({"film": "tour", "shape": "tall,square"})
        self.assertEqual(asked, [("film", "render", "tour", "--background", "--shape", "tall,square")])


if __name__ == "__main__":
    unittest.main()

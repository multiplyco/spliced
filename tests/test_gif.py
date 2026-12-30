"""A film saved as a GIF (gif.py): `film render --format gif`, its sizes, what it is made from, and what is said about how large it is.
The stand-in HyperFrames makes a real, small video, and ffmpeg makes the GIFs."""
import json
import os
import shutil
import struct
import subprocess
import sys
import unittest

import support

sys.path.insert(0, support.TOOLS)
import gif
import test_reshape

STAND_IN = test_reshape.STAND_IN.replace('''open(a[a.index("-o") + 1], "wb").write(b"\\0" * 64); sys.exit()''', '''import subprocess
    sys.exit(subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s={w}x{h}:r=30:d=1", "-pix_fmt", "yuv420p", a[a.index("-o") + 1]]).returncode)''')
assert "testsrc2" in STAND_IN


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg makes the GIFs")
class Gifs(unittest.TestCase):
    env, render, ask, asked, later = (getattr(test_reshape.Shapes, x) for x in ("env", "render", "ask", "asked", "later"))   # (not its tests)

    def setUp(self):
        test_reshape.Shapes.setUp(self)
        with open(self.bin, "w") as f:
            f.write(STAND_IN)

    def made(self):
        d = os.path.join(self.film, "renders")
        return sorted(os.path.relpath(os.path.join(at, n), d) for at, _, names in os.walk(d) for n in names if n.endswith((".mp4", ".gif")))

    def look(self, name):
        """(width, height, does it loop for ever, its bytes)"""
        with open(os.path.join(self.film, "renders", name), "rb") as f:
            b = f.read()
        self.assertEqual(b[:6], b"GIF89a")
        return (*struct.unpack("<HH", b[6:10]), b"NETSCAPE2.0\x03\x01\x00\x00" in b, len(b))

    def test_from_the_render_there_is(self):
        self.assertEqual(self.render("--scale", "1")[0], 0)
        code, said = self.render("--format", "gif")
        self.assertEqual(code, 0, said)
        self.assertEqual(len(self.asked()), 1, "nothing was rendered for it")
        self.assertEqual(self.made(), ["shapes/tour-v1-wide-480p.gif", "tour-v1.mp4"])
        self.assertEqual(self.look("shapes/tour-v1-wide-480p.gif")[:3], (853, 480, True))
        self.assertRegex(said, r"videos/tour/renders/shapes/tour-v1-wide-480p\.gif  \(v1, wide, 480p GIF, [\d.]+ MB\)")
        p = self.ask("p = film.production('tour'); print(json.dumps([[r['name'] for r in p['renders']], [[s['name'], s['format'], s['stale']] for s in p['shapes']]]))")
        self.assertEqual(p, [["tour-v1.mp4"], [["tour-v1-wide-480p.gif", "gif", False]]], "never a version of the film")
        # once the film has changed, that GIF is out of date and the next is made from a new render
        self.later()
        self.assertTrue(self.ask("print(json.dumps(film.production('tour')['shapes'][0]['stale']))"))
        code, said = self.render("--format", "gif", "--resolution", "360p")
        self.assertEqual((code, len(self.asked())), (0, 2), said)
        self.assertIn("shapes/tour-v2-wide-360p.gif", self.made())

    def test_a_draft_isnt_used_unless_it_is_named(self):
        self.assertEqual(self.render()[0], 0)
        self.assertEqual((self.render("--format", "gif", "--of", "tour-v1.mp4")[0], len(self.asked())), (0, 1))
        self.assertEqual((self.render("--format", "gif")[0], len(self.asked())), (0, 2))
        self.assertIn("shapes/tour-v2-wide-480p.gif", self.made())

    def test_with_nothing_rendered_yet(self):
        code, said = self.render("--format", "gif", "--resolution", "720p")
        self.assertEqual(code, 0, said)
        self.assertEqual(self.made(), ["shapes/tour-v1-wide-720p.gif", "tour-v1.mp4"], "the video it was made from is a version like any other")
        self.assertEqual(self.asked()[0]["size"], [1920, 1080], "rendered in full: the size asked for is the GIF's")

    def test_each_shape(self):
        code, said = self.render("--format", "gif", "--shape", "wide,tall,square", "--resolution", "360p")
        self.assertEqual(code, 0, said)
        gifs = [x for x in self.made() if x.endswith(".gif")]
        self.assertEqual([self.look(x)[:2] for x in gifs], [(360, 360), (360, 640), (640, 360)], gifs)

    def test_one_named(self):
        self.assertEqual(self.render("--scale", "1")[0], 0)
        self.later()
        code, said = self.render("--format", "gif", "--of", "tour-v1.mp4")
        self.assertEqual((code, len(self.asked())), (0, 1), said)
        self.assertIn("shapes/tour-v1-wide-480p.gif", self.made())
        code, said = self.render("--format", "gif", "--of", "tour-v9.mp4")
        self.assertNotEqual(code, 0)
        self.assertIn("tour-v9.mp4 isn't one", said)
        self.assertNotIn("Traceback", said)

    def test_of_means_one_thing(self):
        """--of names the film's own video for a GIF: with a video asked for, or another shape, it is refused, never passed over."""
        self.assertEqual(self.render("--scale", "1")[0], 0)
        for args, why in ((("--of", "tour-v1.mp4"), "goes with --format gif"), (("--of", "tour-v1.mp4", "--format", "mp4"), "goes with --format gif"),
                          (("--of", "tour-v1.mp4", "--format", "gif", "--shape", "wide,tall"), "goes with wide alone"), (("--of", "tour-v1.mp4", "--format", "gif", "--shape", "tall"), "goes with wide alone")):
            code, said = self.render(*args)
            self.assertNotEqual(code, 0, args)
            self.assertIn(why, said)
        self.assertEqual((len(self.asked()), self.made()), (1, ["tour-v1.mp4"]), "nothing was started")

    def test_the_app_is_told_which_render(self):
        """A cut the running app renders instead: it gets the whole request, the render named with --of too."""
        sent = self.ask("""import argparse, contextlib, cut, projects, urllib.request
sent = []
cut.is_cut = lambda d: True
cut.plan = lambda d: [(None, "changed", None, None)]
projects.running = lambda root, unsure=False: {"port": 9, "pid": 1}
urllib.request.urlopen = lambda q, timeout=0: (sent.append(json.loads(q.data)), contextlib.closing(__import__("io").BytesIO()))[1]
film._hand_to_app(argparse.Namespace(slug="tour", beat=None, format="gif", resolution="360p", of="tour-v1.mp4"))
print(json.dumps(sent))""")
        self.assertEqual(sent, [{"format": "gif", "resolution": "360p", "of": "tour-v1.mp4"}])

    def test_a_plug_ins_choice_renders_the_film_again(self):
        self.assertEqual(self.render("--scale", "1")[0], 0)
        code, said = self.render("--format", "gif", "--export-options", json.dumps({"watermark": "marked"}))
        self.assertEqual((code, len(self.asked())), (0, 2), said)
        self.assertEqual(self.made(), ["shapes/tour-v2-wide-480p.gif", "tour-v1.mp4", "tour-v2.mp4"])

    def plug_in(self, answer):
        """A stand-in plug-in whose may_reuse does `answer`: the environment that has it, and what it was asked and told."""
        lib, heard = os.path.join(self.out, "lib"), os.path.join(self.out, "heard")
        for name, text in (("acme_reuse.py", f"import json, sys\ndef hear(what, path, info):\n    with open({heard!r}, 'a') as f:\n        f.write(json.dumps([what, path, info]) + '\\n')\n"
                                             f"def may_reuse(path, info):\n    hear('asked', path, info)\n    {answer}\ndef rendered(path, info):\n    hear('rendered', path, info)\n"),
                           ("acme_reuse-0.0.0.dist-info/METADATA", "Metadata-Version: 2.1\nName: acme-reuse\nVersion: 0.0.0\n"),
                           ("acme_reuse-0.0.0.dist-info/entry_points.txt", "[spliced.plugins]\nacme = acme_reuse\n")):
            os.makedirs(os.path.dirname(os.path.join(lib, name)), exist_ok=True)
            with open(os.path.join(lib, name), "w") as f:
                f.write(text)

        def said():
            with open(heard) as f:
                got = [json.loads(line) for line in f]
            os.remove(heard)
            return got
        return {"PYTHONPATH": lib, "PYTHONDONTWRITEBYTECODE": "1"}, said

    NO = "This render can't be used again here."

    def test_a_plug_in_lets_a_render_be_used(self):
        self.assertEqual(self.render("--scale", "1")[0], 0)
        for answer in ("return None", "return True"):
            plug, heard = self.plug_in(answer)
            code, said = self.render("--format", "gif", **plug)
            self.assertEqual((code, len(self.asked())), (0, 1), said)
            [(what, path, info)] = heard()
            self.assertEqual((what, os.path.realpath(path)), ("asked", os.path.realpath(os.path.join(self.film, "renders", "tour-v1.mp4"))))
            self.assertEqual({k: v for k, v in info.items() if k != "project"}, {"slug": "tour", "engine": "hyperframes", "version": 1, "file": "videos/tour/renders/tour-v1.mp4",
                                                                                 "sidecar": "videos/tour/renders/tour-v1.json", "format": "gif"})
            self.assertEqual(self.render("--format", "gif", "--of", "tour-v1.mp4", **plug)[0], 0)
            self.assertEqual({x[0] for x in heard()}, {"asked"})

    def test_a_plug_in_keeps_a_render_from_being_used(self):
        """The film is rendered afresh, by the ordinary render, which tells the plug-in; the render that is there stays as it was."""
        self.assertEqual(self.render("--scale", "1")[0], 0)
        at = os.path.join(self.film, "renders", "tour-v1.mp4")
        with open(at, "rb") as f:
            before = f.read()
        n = 1
        for answer, why in ((f"return {self.NO!r}", self.NO), ("raise RuntimeError('no')", "couldn't be told, so it wasn't"), ("sys.exit()", "couldn't be told, so it wasn't"),
                            ("return False", "couldn't be told, so it wasn't"), ("return {'said': 1}", "couldn't be told, so it wasn't")):
            with self.subTest(answer):
                plug, heard = self.plug_in(answer)
                code, said = self.render("--format", "gif", "--of", "tour-v1.mp4", **plug)
                self.assertNotEqual(code, 0)
                self.assertIn(why, said)
                self.assertNotIn("Traceback", said)
                self.assertEqual((len(self.asked()), {x[0] for x in heard()}), (n, {"asked"}), "one that is named is refused, and nothing is rendered")
                code, said = self.render("--format", "gif", **plug)
                n += 1
                self.assertEqual((code, len(self.asked())), (0, n), said)
                self.assertIn(f"videos/tour/renders/tour-v{n - 1}.mp4 isn't used as it is: ", said)
                self.assertIn(why, said)
                told = heard()
                self.assertEqual([x[0] for x in told], ["asked", "rendered"])
                self.assertEqual(told[1][2]["file"], f"videos/tour/renders/tour-v{n}.mp4")
                self.assertIn(f"shapes/tour-v{n}-wide-480p.gif", self.made())
        with open(at, "rb") as f:
            self.assertEqual(f.read(), before)
        self.assertNotIn("shapes/tour-v1-wide-480p.gif", self.made())

    def test_a_plug_in_that_changes_its_answer(self):
        """Yes as the command starts and no a moment later: still the sentence, and nothing made."""
        self.assertEqual(self.render("--scale", "1")[0], 0)
        plug, heard = self.plug_in(f"return {self.NO!r} if sum(1 for _ in open({os.path.join(self.out, 'heard')!r})) > 1 else None")
        code, said = self.render("--format", "gif", "--of", "tour-v1.mp4", **plug)
        self.assertEqual((code, said.strip().splitlines()[-1], len(heard())), (1, self.NO, 2), said)
        self.assertEqual((len(self.asked()), self.made()), (1, ["tour-v1.mp4"]))

    def test_a_plug_in_that_is_stopped_in_a_request(self):
        """A KeyboardInterrupt is the person's only in the main thread: in a request's it is a no, and the request is answered."""
        got = self.ask("""import plugins, threading
def stops(path, info): raise KeyboardInterrupt
plugins.hooks = lambda attr: [("acme", stops)]
got = []
t = threading.Thread(target=lambda: got.append(plugins.may_reuse("x.mp4", {"file": "x.mp4"}))); t.start(); t.join()
try: plugins.may_reuse("x.mp4", {"file": "x.mp4"})
except KeyboardInterrupt: got.append("stopped")
print(json.dumps(got))""")
        self.assertEqual(got, ["Whether x.mp4 may be used as it is couldn't be told, so it wasn't.", "stopped"])

    def test_a_plug_in_is_asked_about_a_shape_too(self):
        self.assertEqual(self.render("--shape", "tall", "--scale", "1")[0], 0)
        for args, kind in ((("--format", "gif"), "gif"), ((), "mp4")):
            for answer, more, says in (("return None", 0, ["asked"]), (f"return {self.NO!r}", 1, ["asked", "rendered"])):
                plug, heard = self.plug_in(answer)
                was = len(self.asked())
                code, said = self.render("--shape", "tall", "--scale", "1", *args, **plug)
                self.assertEqual((code, len(self.asked()) - was), (0, more), said)
                told = heard()
                self.assertEqual([x[0] for x in told], says)
                self.assertEqual((told[0][2]["shape"], told[0][2]["format"]), ("tall", kind))

    def test_a_plug_in_and_the_export_sheet(self):
        """With a no the sheet is told of no render to save or to make a GIF from, so it renders the film; the app refuses one named to it with the sentence."""
        self.assertEqual(self.render("--scale", "1")[0], 0)
        ask = "x = film.export_info('tour', 'videos/tour/renders/tour-v1.mp4'); print(json.dumps([bool(x['gif']['video']), bool(x['render'])]))"
        self.assertEqual(self.ask(ask), [True, True])
        for answer, there in (("return None", True), (f"return {self.NO!r}", False), ("raise RuntimeError('no')", False), ("return None if info['format'] == 'mp4' else 'No GIFs.'", None)):
            plug, _ = self.plug_in(answer)
            self.assertEqual(self.ask(ask, **plug), [False, True] if there is None else [there, there], answer)

    def test_a_render_smaller_than_the_gif_isnt_used(self):
        self.assertEqual(self.render("--scale", "1")[0], 0)
        at = os.path.join(self.film, "renders", "tour-v1.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=1", "-pix_fmt", "yuv420p", at], check=True)
        self.assertEqual((self.render("--format", "gif", "--resolution", "360p")[0], len(self.asked())), (0, 1))
        code, said = self.render("--format", "gif", "--resolution", "480p")
        self.assertEqual((code, len(self.asked())), (0, 2), said)
        self.assertEqual(self.look("shapes/tour-v2-wide-480p.gif")[:2], (853, 480))

    def test_its_details_are_there_before_it_is(self):
        """Stopped at any moment, a GIF never stands there without what it was made from (it would be taken for the film as it is now)."""
        self.assertEqual(self.render("--scale", "1")[0], 0)
        run = """import gif, os, paths
p = film.production('tour'); real = paths.settle; seen = []
def settle(tmp, to):
    if to.endswith('.gif'):
        seen.append(os.path.isfile(to + '.json')); return False
    return real(tmp, to)
paths.settle = settle
try: gif.make(p, gif.source(p, 0)['path'], 'wide', '360p', 1, 0)
except SystemExit as e: seen.append(str(e))
print(json.dumps([seen, film.production('tour')['shapes']]))"""
        self.assertEqual(self.ask(run), [[True, "the GIF couldn't be made"], []])
        self.assertEqual([n for n in os.listdir(os.path.join(self.film, "renders", "shapes")) if n.endswith(".json")], [], "and one that never came leaves none")

    def test_where_spliced_is_hosted(self):
        """A host's limit for a file holds for a GIF too, ffmpeg has only so long, and a folder that leads out of the project isn't followed."""
        self.assertEqual(self.render("--scale", "1")[0], 0)
        make = """import gif, os
p = film.production('tour'); {}
try: gif.make(p, gif.source(p, 0)['path'], 'wide', '720p', 1, 0); said = ''
except (SystemExit, OSError) as e: said = str(e)
print(json.dumps(said))"""
        on = {"SPLICED_HOSTED": "1", "SPLICED_FILM_MAX_FILE_MB": "1"}
        self.assertRegex(self.ask(make.format("p['duration'] = 600"), **on), r"^this GIF would be about \d+ MB, and files here may be at most 1\.0 MB: pick a smaller size, or MP4$")
        self.assertEqual("this GIF is too large. Files here may be at most 1.0 MB: pick a smaller size, or MP4", self.ask(make.format("gif._try = lambda v: (1, 1)"), **on), "and one that comes to more than was thought is stopped there")
        self.assertIn("took too long", self.ask(make.format("gif.LONGEST = 0.001"), SPLICED_HOSTED="1"))
        for wrong in ("lots", "0", "-1", "100000", "1.5"):
            self.assertIn("isn't set up right", self.ask(make.format(""), SPLICED_HOSTED="1", SPLICED_FILM_MAX_FILE_MB=wrong), wrong)
        self.assertEqual(self.made(), ["tour-v1.mp4"])
        out = os.path.join(self.out, "elsewhere")
        os.makedirs(out)
        shapes = os.path.join(self.film, "renders", "shapes")
        if os.path.isdir(shapes):
            shutil.rmtree(shapes)
        os.symlink(out, shapes)
        said = self.ask(make.format(""), SPLICED_HOSTED="1")
        self.assertIn("videos/tour/renders/shapes leads outside this project", said)
        self.assertIn("Put a folder of its own in its place", said)
        self.assertNotIn(self.out, said)
        self.assertEqual(os.listdir(out), [])
        self.assertEqual(self.ask(make.format("p['duration'] = 600"), SPLICED_FILM_MAX_FILE_MB="1"), "", "on a person's own computer there is no limit, and a folder they linked in is theirs")
        self.assertEqual(sorted(os.listdir(out)), ["tour-v1-wide-720p.gif", "tour-v1-wide-720p.gif.json"])

    def test_what_it_doesnt_go_with(self):
        for args, why in ((("--resolution", "4k"), "a GIF is 360p, 480p, 720p"), (("--test",), "whole film")):
            code, said = self.render("--format", "gif", *args)
            self.assertNotEqual(code, 0)
            self.assertIn(why, said)
        self.assertEqual((self.asked(), self.made()), ([], []), "nothing was started")

    def test_one_that_cant_be_made_leaves_the_last(self):
        self.assertEqual(self.render("--scale", "1")[0], 0)
        self.assertEqual(self.render("--format", "gif")[0], 0)
        at = os.path.join(self.film, "renders", "shapes", "tour-v1-wide-480p.gif")
        with open(at, "rb") as f:
            before = f.read()
        with open(os.path.join(self.film, "renders", "tour-v1.mp4"), "r+b") as f:   # (its end is gone: the size still reads or not, the picture doesn't)
            f.truncate(3000)
        code, said = self.render("--format", "gif", "--of", "tour-v1.mp4")
        self.assertNotEqual(code, 0)
        self.assertNotIn("Traceback", said)
        with open(at, "rb") as f:
            self.assertEqual(f.read(), before)

    def test_a_large_one_is_said(self):
        self.assertEqual(self.render("--scale", "1")[0], 0)
        run = "import gif, reshape\ngif.LARGE = {}\np = film.production('tour'); gif.make(p, gif.source(p, 0)['path'], 'wide', '360p', 1, 0)\nprint(json.dumps(1))"
        for large, told in ((10, True), (10 ** 9, False)):
            r = subprocess.run([sys.executable, "-c", f"import sys, json; sys.path.insert(0, {support.TOOLS!r})\nimport film\n" + run.format(large)], capture_output=True, text=True, env=self.env(SPLICED_PROJECT=self.root), timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual("many places won't take one" in r.stdout, told)

    def test_about_how_large(self):
        """What the Export sheet says before one is made: tried on the video there is, near what it comes to."""
        self.assertFalse(self.ask("import gif; print(json.dumps(gif.about(film.production('tour'))))")["tried"])
        self.assertEqual(self.render("--scale", "1")[0], 0)
        got = self.ask("import gif; p = film.production('tour'); p['duration'] = 1; print(json.dumps(gif.about(p)))")
        self.assertTrue(got["tried"])
        self.assertEqual(list(got["bytes"]), ["360p", "480p", "720p"])
        for size in ("360p", "720p"):
            self.assertEqual(self.render("--format", "gif", "--resolution", size)[0], 0)
            real = self.look(f"shapes/tour-v1-wide-{size}.gif")[3]
            self.assertTrue(real < got["bytes"][size] < real * 1.6, f"{size}: {got['bytes'][size]} said, {real} made")

    def test_what_the_export_sheet_is_told(self):
        self.assertEqual(self.render("--scale", "1")[0], 0)
        x = self.ask("print(json.dumps(film.export_info('tour', '')['gif']))")
        self.assertEqual(([s["id"] for s in x["sizes"]], x["usual"], x["video"]["file"]), (["360p", "480p", "720p"], "480p", "videos/tour/renders/tour-v1.mp4"))
        self.later()
        self.assertIsNone(self.ask("print(json.dumps(film.export_info('tour', '')['gif']['video']))"), "it isn't the film as it is now")
        self.assertIsNone(self.ask("print(json.dumps(film.export_info('tour', 'videos/tour/renders/tour-v1.mp4')['gif']['video']))"), "nor is it for being on screen")

    def test_how_far_a_background_one_is(self):
        """The files a GIF export is done with are the GIFs, not the videos they were made from."""
        log = os.path.join(self.out, "job.log")
        with open(log, "w") as f:
            f.write("videos/tour/renders/tour-v1.mp4  (v1)\nvideos/tour/renders/shapes/tour-v1-wide-480p.gif  (v1, wide, 480p GIF, 9.4 MB)\n")
        one = "videos/tour/renders/shapes/tour-v1-wide-480p.gif"
        got = self.ask(f"film.render_job = lambda slug: {{'args': ['--format', 'gif'], 'log': {log!r}, 'state': 'done'}}; film._job_log = lambda j: open({log!r}).read(); j = film.render_progress('tour'); print(json.dumps([j['files'], j['file']]))")
        self.assertEqual(got, [[one], one])
        got = self.ask(f"film.render_job = lambda slug: {{'args': ['--note', 'gif'], 'log': {log!r}, 'state': 'done'}}; film._job_log = lambda j: 'videos/tour/renders/tour-v1.mp4  (v1)\\n'; print(json.dumps(film.render_progress('tour')['files']))")
        self.assertEqual(got, ["videos/tour/renders/tour-v1.mp4"], "a video whose note is the word")


class Sizes(unittest.TestCase):
    def test_never_larger_than_the_film(self):
        ids = lambda w, h: [(s["id"], s["width"], s["height"]) for s in gif.sizes(w, h)]
        self.assertEqual(ids(1920, 1080), [("360p", 640, 360), ("480p", 853, 480), ("720p", 1280, 720)])
        self.assertEqual(ids(1080, 1920)[1], ("480p", 480, 853))
        self.assertEqual(ids(320, 180), [("180p", 320, 180)])
        self.assertEqual(gif.size_in(640, 360)["id"], "360p", "the largest there is, when the usual one is larger")
        self.assertEqual(gif.size_in(640, 360, "720p")["id"], "360p")
        with self.assertRaises(ValueError):
            gif.size_in(1920, 1080, "4k")

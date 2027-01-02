"""Which files ffmpeg is given (spliced/reads.py), and the look at a film on this machine before it comes in (add_reference.local)."""
import json, os, shutil, subprocess, sys, unittest

import support
import reads

CLI = os.path.join(support.TOOLS, "cli.py")
WORDS = "ACME_KEY=made-up-words-for-a-test\n" * 12
HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


class Project(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.film = os.path.join(self.root, "reference", "demo-one.mp4")
        with open(os.path.join(self.root, ".env"), "w") as f:
            f.write(WORDS)
        self.env = {**{k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}, "SPLICED_OFFLINE": "1", "SPLICED_PROJECT": self.root}

    def at(self, *p):
        return os.path.join(self.root, *p)

    def link(self, name, to):
        os.symlink(to, self.at(name))
        return self.at(name)

    def run_it(self, *args):
        r = subprocess.run([sys.executable, *args], capture_output=True, text=True, timeout=280, env={**self.env, "PYTHONPATH": support.TOOLS}, cwd=self.root, stdin=subprocess.DEVNULL)
        self.assertNotIn("Traceback", r.stderr)
        return r.returncode, r.stdout + r.stderr

    def add(self, path, *more):
        return self.run_it(os.path.join(support.TOOLS, "add_reference.py"), "add", path, "--no-analyze", *more)

    def listed(self):
        with open(self.at("library", "references.tsv"), encoding="utf-8") as f:
            return f.read()


class AFilm(Project):
    def refused(self, path, why):
        was = self.listed(), sorted(os.listdir(self.at("library", "references")))
        code, said = self.add(path, "--slug", "fresh")
        self.assertEqual(code, 1, said)
        self.assertIn(why, said)
        self.assertNotIn("made-up-words", said)
        self.assertEqual((self.listed(), sorted(os.listdir(self.at("library", "references")))), was, "nothing is written down")

    def test_what_holds_no_film_is_refused_whatever_it_is_called(self):
        for name in ("look.nfo", "look.ans", "look.mp4", "look"):
            self.refused(self.link(name, self.at(".env")), "isn't a film")
        shutil.copyfile(self.at(".env"), self.at("plain.mp4"))
        self.refused(self.at("plain.mp4"), "isn't a film")
        self.refused(self.at("library", "uploads", "fixture-look-f1x7u0.png"), "isn't a film")

    def test_a_link_out_of_the_project_is_the_person_s_to_use(self):
        away = os.path.join(os.path.dirname(self.root), "away")
        os.makedirs(away)
        shutil.copyfile(self.film, os.path.join(away, "theirs.mp4"))
        for path in (self.link("out.mp4", os.path.join(away, "theirs.mp4")), os.path.join(self.link("films", away), "theirs.mp4")):
            self.refused(path, "outside this project")
        code, said = self.add(os.path.join(away, "theirs.mp4"), "--slug", "theirs")   # (named where it is)
        self.assertEqual(code, 0, said)
        # what the person picks in the app is queued with where it really is, and written down as they picked it
        ask = "import json, sys, importer\nimporter.ensure_worker = lambda: None\nout = []\nfor t in (False, True):\n    j = importer.add([sys.argv[1]], theirs=t)[0]\n    out.append(j.get('real'))\n    importer.os.remove(importer.path(j['id']))\nprint(json.dumps(out))"
        code, said = self.run_it("-c", ask, self.at("out.mp4"))
        self.assertEqual(code, 0, said)
        self.assertEqual(json.loads(said.splitlines()[-1]), [None, os.path.realpath(os.path.join(away, "theirs.mp4"))])
        code, said = self.add(self.at("out.mp4"), "--slug", "picked", "--real", os.path.realpath(os.path.join(away, "theirs.mp4")))
        self.assertEqual(code, 0, said)
        self.assertIn("picked\tout.mp4\t", self.listed())
        os.remove(self.at("out.mp4"))   # (it leads somewhere else by the time the job runs)
        self.link("out.mp4", shutil.copyfile(self.film, os.path.join(away, "another.mp4")))
        code, said = self.add(self.at("out.mp4"), "--slug", "again", "--real", os.path.realpath(os.path.join(away, "theirs.mp4")))
        self.assertEqual(code, 1, said)
        self.assertIn("leads somewhere else since you picked it", said)

    def test_a_real_film_comes_in_by_itself_or_by_a_link_in_the_project(self):
        new = shutil.copyfile(self.film, self.at("new.mp4"))   # (one the library hasn't got)
        for name, path in (("itself", new), ("linked", self.link("linked.mp4", new))):
            code, said = self.add(path, "--slug", name)
            self.assertEqual(code, 0, said)
            self.assertIn(f"{name}\t", self.listed())

    def test_a_linked_folder_of_reference_films_still_works(self):
        away = os.path.join(os.path.dirname(self.root), "disk")
        shutil.move(self.at("reference"), away)
        os.symlink(away, self.at("reference"))
        code, said = self.add(self.at("reference", "demo-one.mp4"), "--slug", "fresh")
        self.assertEqual(code, 0, said)

    def test_a_job_that_waited_gets_the_same_look(self):
        """The queue's worker takes what is in its folder: each is looked at then, however it got there."""
        link = self.link("look.nfo", self.at(".env"))
        ask = ("import json, sys, importer\nimporter.ensure_worker = lambda: None\nj = importer.add([sys.argv[1]], 'fresh', False)[0]\nimporter.work(importer.load(j['id']))\n"
               "j = importer.load(j['id'])\nprint(json.dumps([j['status'], j.get('error') or '']))")
        code, said = self.run_it("-c", ask, link)
        self.assertEqual(code, 0, said)
        status, error = json.loads(said.splitlines()[-1])
        self.assertEqual(status, "failed", error)
        self.assertIn("isn't a film", error)
        self.assertNotIn("fresh\t", self.listed())


class Brought(Project):
    """A file copied into the library or a film under a new name: by what it holds, and a link by the file's own name too."""
    ENDS = ("png", "jpg", "jpeg", "webp", "avif", "gif", "svg", "mp4", "mov", "webm", "m4v")

    def uploads(self):
        return sorted(os.listdir(self.at("library", "uploads")))

    def test_an_upload_holds_what_its_name_says(self):
        was = self.uploads()
        ask = """import json, sys, uploads
out = []
for end in sys.argv[2:]:
    try:
        uploads.add_bytes(open(sys.argv[1], "rb").read(), "look." + end); out.append("added")
    except ValueError as e:
        out.append("doesn't hold" in str(e))
print(json.dumps(out))"""
        code, said = self.run_it("-c", ask, self.at(".env"), *self.ENDS)
        self.assertEqual((code, json.loads(said.splitlines()[-1])), (0, [True] * len(self.ENDS)), said)
        self.assertEqual(self.uploads(), was)

    def test_the_command_refuses_a_link_to_a_hidden_file(self):
        was = self.uploads()
        for end in self.ENDS:
            r = subprocess.run([sys.executable, CLI, "uploads", "add", self.link("look." + end, self.at(".env"))], capture_output=True, text=True, timeout=60, env=self.env, cwd=self.root, stdin=subprocess.DEVNULL)
            self.assertNotEqual(r.returncode, 0, end)
            self.assertNotIn("made-up-words", r.stdout + r.stderr)
        self.assertEqual(self.uploads(), was)

    def test_a_link_goes_by_the_file_s_own_name(self):
        with open(self.at("page.html"), "w") as f:
            f.write("<html><svg xmlns='http://www.w3.org/2000/svg' width='4' height='4'></svg></html>")
        self.link("look.svg", self.at("page.html"))
        self.link("same.svg", shutil.copyfile(self.at("page.html"), self.at("drawing.svg")))
        ask = """import json, sys, person, uploads
out = []
for who in (False, True):
    person.at_keyboard = lambda: who
    for name in sys.argv[1:]:
        try:
            uploads.add_path(name); out.append("added")
        except ValueError as e:
            out.append("link to a file of another name" in str(e))
print(json.dumps(out))"""
        code, said = self.run_it("-c", ask, self.at("look.svg"), self.at("same.svg"))
        self.assertEqual((code, json.loads(said.splitlines()[-1])), (0, [True, "added", "added", "added"]), said)

    def test_a_folder_and_a_job_leave_it_out(self):
        was = self.uploads()
        stuff = self.at("stuff")
        os.makedirs(stuff)
        for end in self.ENDS:
            self.link(os.path.join("stuff", "look." + end), self.at(".env"))
            shutil.copyfile(self.at(".env"), os.path.join(stuff, "plain." + end))   # (by what it holds, with no link)
        ask = """import json, sys, folder, importer
importer.ensure_worker = lambda: None
first = folder.bring(sys.argv[1])
j = importer.add_folder(folder.resolve(sys.argv[1]), reading=False)
importer.work(j)
print(json.dumps([first, (importer.load(j["id"]) or j).get("brought")]))"""
        code, said = self.run_it("-c", ask, stuff)
        self.assertEqual(code, 0, said)
        for got in json.loads(said.splitlines()[-1]):
            self.assertEqual((got["pictures"], got["clips"], got["films"], len(got["left"])), (0, 0, [], 2 * len(self.ENDS)), got)
        self.assertEqual(self.uploads(), was)

    def test_a_film_s_file_too(self):
        with open(self.at("notes.json"), "w") as f:
            json.dump({"asset": {"version": "2.0"}}, f)
        ask = """import json, sys, make
out = []
for kind, path in zip(sys.argv[1::2], sys.argv[2::2]):
    try:
        make.bring(kind, {"film": ""}, path); out.append("filed")
    except make.MakeError as e:
        out.append("Nothing was filed" in str(e))
print(json.dumps(out))"""
        code, said = self.run_it("-c", ask, "image", self.link("look.png", self.at(".env")), "3d", self.link("look.gltf", self.at("notes.json")))
        self.assertEqual((code, json.loads(said.splitlines()[-1])), (0, [True, True]), said)


class Told(Project):
    def test_by_what_is_in_it(self):
        def kind(raw):
            with open(self.at("x"), "wb") as f:
                f.write(raw)
            return reads.holds(self.at("x"))
        for raw, is_ in ((b"\0\0\0 ftypisom", "film"), (b"\0\0\0 ftypavif", "picture"), (b"\x1aE\xdf\xa3", "film"), (b"RIFF\0\0\0\0AVI ", "film"), (b"RIFF\0\0\0\0WAVE", "sound"),
                         (b"RIFF\0\0\0\0WEBP", "picture"), (b"GIF89a", "film"), (b"\xff\xd8\xff\xe0", "picture"), (b"\xff\xfb\x90", "sound"), (b"ID3\4", "sound"), (b"OggS", "sound"),
                         ((b"G" + b"\0" * 187) * 3, "film"), ((b"\0" * 4 + b"G" + b"\0" * 187) * 3, "film"), (b"\x1f\x07\0\x3f", "film"), (b"\x0b\x77", "sound"), (b"#!AMR\n", "sound"),
                         (b".snd", "sound"), (b"wvpk", "sound"), (b"<?xml version='1.0'?>\n<svg xmlns='x'>", "drawing"), (WORDS.encode(), None), (b"<html>", None), (b"", None)):
            self.assertEqual(kind(raw), is_, raw[:20])
        self.assertEqual(reads.holds(self.film), "film")
        self.assertIsNone(reads.holds(self.at("nowhere")))

    def test_a_picture_by_its_name_only_when_it_is_one(self):
        png = self.at("library", "uploads", "fixture-look-f1x7u0.png")
        self.assertIn("image2", reads.only(png, reads.PICTURE)[-1].split(","))
        self.assertNotIn("image2", reads.only(png, reads.FILM)[-1].split(","))
        self.assertNotIn("image2", reads.only(self.link("look.png", self.at(".env")), reads.PICTURE)[-1].split(","))
        shutil.copyfile(png, self.at("x%d.png"))
        self.assertNotIn("image2", reads.only(self.at("x%d.png"), reads.PICTURE)[-1].split(","))

    def test_the_tools_send_a_picture_only_when_it_is_one(self):
        import mcp_server
        self.assertTrue(mcp_server.image(self.at("library", "references", "demo-one", "scenes", "s01.jpg")))
        self.assertIsNone(mcp_server.image(self.link("s01.jpg", self.at(".env"))))

    def test_the_app_is_given_no_hidden_file_by_another_name(self):
        from unittest import mock
        import paths
        self.link("look.png", self.at(".env"))
        self.link("shown.mp4", self.film)
        with mock.patch.object(paths, "ROOT", self.root):
            self.assertIsNone(paths.media("look.png"))
            self.assertEqual(paths.media("shown.mp4"), os.path.realpath(self.film))


@unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg")
class Frames(Project):
    def test_a_frame_is_made_of_films_and_pictures_only(self):
        ask = "import sys, film\nfor p in sys.argv[1:]:\n    print('yes' if film.frame_jpg(p, 0) else 'no')"
        code, said = self.run_it("-c", ask, self.film, self.at("library", "uploads", "fixture-look-f1x7u0.png"), self.at("library", "references", "demo-one", "scenes", "s01.jpg"),
                                 *(self.link(n, self.at(".env")) for n in ("look.nfo", "look.ans", "look.png")))
        self.assertEqual((code, said.split()), (0, ["yes"] * 3 + ["no"] * 3), said)

    def test_every_kind_a_film_comes_in(self):
        for name, how in (("a.mp4", []), ("a.mov", []), ("a.mkv", []), ("a.avi", []), ("a.ts", []), ("a.m2ts", ["-f", "mpegts", "-mpegts_m2ts_mode", "1"]), ("a.mpg", ["-r", "25"]), ("a.gif", ["-pix_fmt", "rgb8"])):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=160x90:r=12:d=1", *(how or ["-pix_fmt", "yuv420p"]), self.at(name)], check=True)
            self.assertEqual(reads.holds(self.at(name)), "film", name)
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width", "-of", "csv=p=0", *reads.only(self.at(name), reads.FILM), self.at(name)], capture_output=True, text=True)
            self.assertIn("160", r.stdout, (name, r.stderr))
        dv = self.at("a.dv")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=720x576:r=25:d=1", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "1", "-pix_fmt", "yuv420p", "-f", "dv", dv], check=True)
        self.assertEqual(reads.holds(dv), "film")
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width", "-of", "csv=p=0", *reads.only(dv, reads.FILM), dv], capture_output=True, text=True)
        self.assertIn("720", r.stdout, r.stderr)

    def test_every_kind_a_sound_comes_in(self):
        for name in ("a.wav", "a.flac", "a.aiff", "a.ac3", "a.eac3", "a.au", "a.wv", "a.m4a"):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=r=48000:d=1", self.at(name)], check=True)
            self.assertIn(reads.holds(self.at(name)), ("sound", "film"), name)
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=sample_rate", "-of", "csv=p=0", *reads.only(self.at(name), reads.SOUND), self.at(name)], capture_output=True, text=True)
            self.assertIn("48000", r.stdout, (name, r.stderr))

    @unittest.skipUnless(shutil.which("uv"), "needs uv")
    def test_analyze_reads_a_film_and_nothing_else(self):
        for name in ("look.nfo", "look.ans"):
            code, said = self.run_it(CLI, "--project", self.root, "analyze", "strip", self.link(name, self.at(".env")), "0", "0", "1", "library/look.jpg")
            self.assertEqual(code, 1, said)
            self.assertIn("isn't a film", said)
            self.assertFalse(os.path.exists(self.at("library", "look.jpg")))
        code, said = self.run_it(CLI, "--project", self.root, "analyze", "strip", self.film, "0", "0.2", "2", "library/look.jpg")
        self.assertEqual(code, 0, said)


if __name__ == "__main__":
    unittest.main()

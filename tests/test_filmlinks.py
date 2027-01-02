"""What a link in a HyperFrames film may lead to (filmlinks.py): what a film is made of, wherever a person keeps it, and no other file. Asked
before HyperFrames is started, whichever command starts it."""
import json
import os
import subprocess
import sys
import unittest

import support

sys.path.insert(0, support.TOOLS)
import filmlinks
import hfkit

PNG, FONT = b"\x89PNG\r\n\x1a\n a picture", b"wOF2 a typeface"
WORDS = "not for a film"
STAND_IN = f"#!{sys.executable}\n" + """import json, os, sys
a = sys.argv[1:]
with open(os.environ["HF_LOG"], "a") as f:
    f.write(json.dumps(a) + "\\n")
if a[0] == "check":
    print(json.dumps({"ok": True}))
else:
    open(a[a.index("-o") + 1], "wb").write(b"\\0" * 64)
"""
WAYS = (("check",), ("check", "--shapes"), ("render",), ("render", "--shape", "tall"))


class Links(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.out = os.path.dirname(self.root)
        self.bin, self.log = os.path.join(self.out, "hyperframes"), os.path.join(self.out, "hf.log")
        self.put(self.bin, STAND_IN.encode())
        os.chmod(self.bin, 0o755)
        self.film = os.path.join(self.root, "videos", "tour")
        hfkit.write(self.film, {}, "none", "1920x1080", title="Globex tour", beats=[{"id": "open", "length": 2, "heading": "One place", "line": ""}])
        os.makedirs(os.path.join(self.film, "assets"), exist_ok=True)

    def put(self, path, data=WORDS.encode()):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        return path

    def run_film(self, way):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "HYPERFRAMES_"))}
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "film", way[0], "tour", *way[1:]], capture_output=True, text=True,
                           env={**env, "SPLICED_OFFLINE": "1", "HYPERFRAMES_CLI": self.bin, "HF_LOG": self.log}, timeout=60)
        return r.returncode, r.stdout + r.stderr

    def asked(self):
        if not os.path.exists(self.log):
            return 0
        with open(self.log) as f:
            return len(f.readlines())

    def test_a_link_to_any_other_file_is_named_and_nothing_starts(self):
        away = os.path.join(self.out, "away")
        self.put(os.path.join(away, "set", "logo.png"), PNG), self.put(os.path.join(away, "set", "plan.txt"))
        self.put(os.path.join(away, "renders", "plan.json"))
        for name, to, said in (("../renders", os.path.join(away, "renders"), "renders/plan.json"),   # (first: a render makes the folder)
                               ("words.txt", self.put(os.path.join(self.root, ".env")), "assets/words.txt"),
                               ("shot.png", self.put(os.path.join(self.root, "shared", "shot.png")), "assets/shot.png"),
                               ("page.html", self.put(os.path.join(self.root, ".kept", "page.html")), "assets/page.html"),
                               ("set", os.path.join(away, "set"), "assets/set/plan.txt")):
            link = os.path.join(self.film, "assets", name)
            os.symlink(to, link)
            for way in WAYS:
                with self.subTest(link=name, way=way):
                    code, out = self.run_film(way)
                    self.assertEqual((code, self.asked()), (1, 0), out)
                    self.assertIn(f"{said} leads out of the film's folder", out)
                    self.assertNotIn(WORDS, out)
                    self.assertNotIn("Traceback", out)
            os.unlink(link)

    def test_what_a_person_keeps_somewhere_else_is_used(self):
        away = os.path.join(self.out, "away")
        for name, data in (("set/logo.png", PNG), ("set/type/Inter.woff2", FONT), ("set/type/OFL.txt", WORDS.encode()), ("set/README.md", WORDS.encode()),
                           ("set/.DS_Store", b"\0"), ("renders/tour-v1.mp4", b"\0" * 64), ("renders/tour-v1.json", b"{}"), ("pages/end.html", b"<p>end</p>")):
            self.put(os.path.join(away, name), data)
        self.put(os.path.join(away, "renders", "tour-v1.mp4"), b"\0\0\0\x20ftypisom a video")
        for name in ("set", "pages"):
            os.symlink(os.path.join(away, name), os.path.join(self.film, "assets", name))
        os.symlink(os.path.join(away, "renders"), os.path.join(self.film, "renders"))
        os.symlink("../index.html", os.path.join(self.film, "assets", "own.txt"))   # (its own files are its own, whatever they are called)
        os.symlink(os.path.join(away, "gone.txt"), os.path.join(self.film, "assets", "gone.txt"))   # (a link to nothing gives nothing away)
        filmlinks.look(self.film)
        code, out = self.run_film(("check",))
        self.assertEqual((code, self.asked()), (0, 1), out)

    def test_told_by_what_it_holds(self):
        for head in (PNG, FONT, b"\xff\xd8\xff\xe0", b"RIFF\0\0\0\0WAVEfmt ", b"ID3\x04", b"\xff\xfb\x90\x00", b"OggS", b"glTF\x02", b"\0\0\0\x20ftypisom", b"<svg xmlns=''/>"):
            self.assertTrue(filmlinks.media(head), head)
        for head in (b"", b"KEY=1", b"{}", b"\xff\xfeK\0E\0Y\0", b"# notes", b"RIFF\0\0\0\0text"):
            self.assertFalse(filmlinks.media(head), head)

    def test_a_shapes_copy_asks_of_each_file_it_takes(self):
        """The copy holds the files themselves, with no link left to look at: one that changed since the first look is stopped here."""
        import hfshapes
        words, to = self.put(os.path.join(self.root, ".env")), os.path.join(self.out, "copied.txt")
        link = os.path.join(self.film, "assets", "words.txt")
        os.symlink(words, link)
        with self.assertRaises(filmlinks.NotFilm):
            hfshapes._bring(link, to, os.path.realpath(self.film))
        self.assertFalse(os.path.exists(to))


if __name__ == "__main__":
    unittest.main()

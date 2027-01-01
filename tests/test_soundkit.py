"""`spliced soundkit sfx`: a film's UI sounds from its sound_events.py. The film's own sounds stay, also in the folder the made ones are
written to, and when it can't go on nothing has changed."""
import json, os, shutil, subprocess, sys, unittest

import support

KIT = os.path.join(support.TOOLS, "kit", "managed", "public", "audio", "kit")
NOTE = "remotion/public/films/demo/audio/fx/note-B5.wav"
SAVE = "def events(C, E):\n    E.one('save', 'click Save', 'click', 'hook', 0.5)\n"


@unittest.skipUnless(shutil.which("uv"), "needs uv")
class Sfx(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.film = os.path.join(self.root, "remotion", "src", "films", "demo")
        self.fx = os.path.join(self.root, "remotion", "public", "films", "demo", "audio", "fx")
        shutil.copytree(KIT, os.path.join(self.root, "remotion", "public", "audio", "kit"))
        os.makedirs(self.fx)
        self.note = b"a note the person played"
        with open(os.path.join(self.root, NOTE), "wb") as f:
            f.write(self.note)

    def sfx(self, script):
        with open(os.path.join(self.film, "sound_events.py"), "w") as f:
            f.write(script)
        env = {k: v for k, v in os.environ.items() if not k.startswith("SPLICED_")}
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "soundkit", "sfx", "demo"],
                           env=env, capture_output=True, text=True, timeout=300)
        return r.returncode, r.stdout + r.stderr

    def there(self):
        return sorted(os.listdir(self.fx))

    def kept(self):
        with open(os.path.join(self.root, NOTE), "rb") as f:
            return f.read() == self.note

    def lane(self):
        with open(os.path.join(self.film, "sound.json")) as f:
            return [t["id"] for t in json.load(f)["tracks"] if t["lane"] == "sfx"]

    def test_the_films_own_sound_stays_beside_the_made_ones(self):
        own = f"    E.file('joy', 'a note', '{NOTE}', None, 1.5, gain=0.3)\n"
        for _ in (1, 2):
            code, out = self.sfx(SAVE + own)
            self.assertEqual(code, 0, out)
            self.assertEqual((self.there(), self.kept(), self.lane()), (["note-B5.wav", "save.wav"], True, ["sfx-save", "sfx-joy"]))
        code, out = self.sfx(SAVE.replace("'save'", "'saved'"))
        self.assertEqual(code, 0, out)
        self.assertEqual((self.there(), self.kept(), self.lane()), (["note-B5.wav", "saved.wav"], True, ["sfx-saved"]),
                         "what an earlier run made goes, and the film's own stays when it isn't placed")

    def test_when_it_cannot_go_on_nothing_has_changed(self):
        code, out = self.sfx(SAVE)
        self.assertEqual(code, 0, out)
        for more, said in ((f"    E.file('joy', 'a note', '{NOTE.replace('B5', 'C5')}', None, 1)\n", "places files that don't exist"),
                           (f"    E.one('note-B5', 'a click', 'click', 'hook', 1)\n    E.file('joy', 'a note', '{NOTE}', None, 1)\n", "Nothing was changed")):
            code, out = self.sfx(SAVE.replace("'save'", "'other'") + more)
            self.assertEqual(code, 1, out)
            self.assertIn(said, out)
            self.assertNotIn("Traceback", out)
            self.assertEqual((self.there(), self.kept(), self.lane()), (["note-B5.wav", "save.wav"], True, ["sfx-save"]))

    def put(self, name, tracks=None):
        with open(os.path.join(self.fx, name), "wb") as f:
            f.write(self.note)
        if tracks is not None:
            with open(os.path.join(self.film, "sound.json"), "w") as f:
                json.dump({"tracks": tracks}, f)

    def persons(self, name):
        with open(os.path.join(self.fx, name), "rb") as f:
            return f.read() == self.note

    def test_a_file_nobody_here_made_is_never_written_over(self):
        self.put("save.wav")
        code, out = self.sfx(SAVE)
        self.assertEqual(code, 1, out)
        self.assertIn("Give the event another name. Nothing was changed.", out)
        self.assertEqual((self.there(), self.persons("save.wav"), os.path.exists(os.path.join(self.film, "sound.json"))), (["note-B5.wav", "save.wav"], True, False))

    def test_the_films_own_sound_with_an_effects_shape_stays_when_it_is_no_longer_placed(self):
        code, out = self.sfx(f"def events(C, E):\n    E.file('note-B5', 'a note', '{NOTE}', None, 1, gain=1, offset=0)\n")
        self.assertEqual(code, 0, out)
        code, out = self.sfx(SAVE)
        self.assertEqual((code, self.there(), self.kept()), (0, ["note-B5.wav", "save.wav"], True), out)
        code, out = self.sfx(SAVE.replace("'save'", "'note-B5'"))
        self.assertEqual((code, self.kept()), (1, True), out)

    def test_an_older_projects_first_run(self):
        """Its tracks don't say who made them. What was made goes or is made again; what the film plays, or was written as its own, stays."""
        track = lambda i, **more: {"id": f"sfx-{i}", "lane": "sfx", "name": i, "file": NOTE.replace("note-B5", i), "start": 1.0, "offset": 0, "gain": 1, **more}
        for name in ("save", "left"):
            self.put(f"{name}.wav")
        self.put("bell.wav", [track("save"), track("left"), track("note-B5"), track("bell", offset=0.0, gain=0.3)])
        code, out = self.sfx(SAVE.replace("'save'", "'bell'"))
        self.assertEqual((code, self.there(), self.persons("bell.wav")), (1, ["bell.wav", "left.wav", "note-B5.wav", "save.wav"], True), out)
        code, out = self.sfx(SAVE + f"    E.file('note-B5', 'a note', '{NOTE}', None, 1)\n")
        self.assertEqual(code, 0, out)
        self.assertEqual((self.there(), self.kept(), self.persons("bell.wav"), self.persons("save.wav")), (["bell.wav", "note-B5.wav", "save.wav"], True, True, False))

    def test_a_track_edited_by_hand_gives_no_leave_to_write_over_a_persons_file(self):
        """It says soundkit made it, and plays something else: neither the file of its name nor the one it plays counts as made here."""
        self.put("save.wav", [{"id": "sfx-save", "lane": "sfx", "name": "save", "file": NOTE, "start": 1.0, "offset": 0, "gain": 1, "made": "soundkit"}])
        code, out = self.sfx(SAVE)
        self.assertEqual((code, self.persons("save.wav"), self.kept()), (1, True, True), out)
        self.assertIn("Give the event another name. Nothing was changed.", out)
        code, out = self.sfx(SAVE.replace("'save'", "'other'"))
        self.assertEqual((code, self.there(), self.persons("save.wav"), self.kept()), (0, ["note-B5.wav", "other.wav", "save.wav"], True, True), out)


if __name__ == "__main__":
    unittest.main()

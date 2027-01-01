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


if __name__ == "__main__":
    unittest.main()

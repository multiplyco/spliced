"""A person's own music and sound effects, added to a film (stock.add_file's kind): filed in uploads/music/ or
uploads/sfx/, and listed by the asset library as their own, with the kind they said, whatever the file is called."""
import json, os, subprocess, sys, unittest

import support

SCRIPT = r'''
import json, os, sys
sys.path.insert(0, sys.argv[1])
import film, stock
out = {}
song = stock.add_file("demo", b"ID3 not really a song", "Whoosh Theme.mp3", kind="music")   # a name that reads as an effect
hit = stock.add_file("demo", b"RIFF not really a hit", "door.wav", kind="effect")
plain = stock.add_file("demo", b"ID3", "voice-over.mp3")                                     # no kind said: its name decides, as before
out["paths"] = [song["file"], hit["file"], plain["file"]]
for bad in ("voice", "../x"):
    try:
        stock.add_file("demo", b"x", "a.mp3", kind=bad); out[bad] = "taken"
    except ValueError as e:
        out[bad] = "refused"
by = {a["name"]: a for a in film.library_assets()["assets"]}
out["listed"] = {n: [by[n]["role"], by[n]["source"]] for n in ("whoosh-theme.mp3", "door.wav", "voice-over.mp3")}
print(json.dumps(out))
'''


class OwnSounds(unittest.TestCase):
    def test_a_sound_is_filed_and_listed_as_the_kind_the_person_said(self):
        root = support.project(self)
        r = subprocess.run([sys.executable, "-c", SCRIPT, support.TOOLS], env={**os.environ, "SPLICED_PROJECT": root}, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads(r.stdout)
        song, hit, plain = d["paths"]
        self.assertTrue(song.endswith("films/demo/uploads/music/whoosh-theme.mp3"), song)
        self.assertTrue(hit.endswith("films/demo/uploads/sfx/door.wav"), hit)
        self.assertTrue(plain.endswith("films/demo/uploads/voice-over.mp3"), plain)
        self.assertEqual((d["voice"], d["../x"]), ("refused", "refused"), "a sound is music or an effect, nothing else")
        self.assertEqual(d["listed"]["whoosh-theme.mp3"], ["music", "upload"], "the folder says music, whatever the name")
        self.assertEqual(d["listed"]["door.wav"], ["effect", "upload"])
        self.assertEqual(d["listed"]["voice-over.mp3"], ["voice", "upload"], "the person's own sound is theirs, not ElevenLabs'")


if __name__ == "__main__":
    unittest.main()

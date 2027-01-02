"""`spliced voice fit` in a project with no script of its own: the chosen reads on their beats in sound.json, the music dipped under them, what
somebody moved or made left alone, and only what is left to do said."""
import json, os, re, shutil, subprocess, sys, unittest

import support

PLAYS = "import sound from './sound.json';\nexport const Film = () => <SoundTracks sound={sound} duration={6} />;\n"


@unittest.skipUnless(shutil.which("uv") and shutil.which("ffmpeg"), "needs uv and ffmpeg")
class Fit(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(support.project(self))
        self.film = os.path.join(self.root, "remotion", "src", "films", "demo")
        self.audio = os.path.join(self.root, "remotion", "public", "films", "demo", "audio")
        os.makedirs(self.audio)
        with open(os.path.join(self.root, "spliced.json")) as f:
            cfg = json.load(f)
        with open(os.path.join(self.root, "spliced.json"), "w") as f:
            json.dump({**cfg, "voice": {"provider": "recording", "name": "Ada"}}, f)
        board = self.get("storyboard.json")
        for b in board["beats"]:
            b["vo"] = {"hook": "Look at this.", "demo": "Here it is."}.get(b["id"], "")
        self.put("storyboard.json", board)   # (beats of two seconds each: hook, demo, end-card)
        with open(os.path.join(self.film, "Film.tsx"), "w") as f:
            f.write(PLAYS)

    def get(self, name):
        with open(os.path.join(self.film, name)) as f:
            return json.load(f)

    def put(self, name, doc):
        with open(os.path.join(self.film, name), "w") as f:
            json.dump(doc, f)

    def cli(self, *args, code=0):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "ELEVENLABS_"))}
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, *args], env=env, capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        return r.stdout + r.stderr

    def tone(self, path, *parts, volume=1.0):
        """A made-up sound: (seconds, heard or not), one after the other."""
        src = [f"sine=frequency=220:duration={d}" if on else f"anullsrc=r=44100:cl=mono:d={d}" for d, on in parts]
        subprocess.run(["ffmpeg", "-v", "error", "-y", *sum((["-f", "lavfi", "-i", s] for s in src), []), "-filter_complex",
                        "".join(f"[{i}]" for i in range(len(src))) + f"concat=n={len(src)}:v=0:a=1,volume={volume}", "-ar", "44100", "-ac", "1", path], check=True)
        return path

    def read(self, line, seconds):
        return self.cli("voice", "file", "demo", line, self.tone(os.path.join(os.path.dirname(self.root), line + ".wav"), (seconds, True)), "--plain", "--source", "recording")

    def music(self, volume):
        self.tone(os.path.join(self.audio, "music.wav"), (6, True), volume=volume)
        return {"id": "music", "lane": "music", "name": "Score", "file": "remotion/public/films/demo/audio/music.wav", "start": 0, "offset": 0, "dur": 6, "gain": 1}

    def tracks(self):
        return {t["id"]: t for t in self.get("sound.json")["tracks"]}

    def test_the_boards_lines_go_on_their_beats(self):
        was = self.get("cues.json")
        self.assertNotIn("film", was)
        self.assertIn("voice fit demo", self.cli("voice", "record", "demo", "--agent"))
        self.assertIn("voice fit demo", self.read("hook", 1.2))
        self.read("demo", 2.6)
        self.assertEqual(self.get("cues.json"), was, "nothing is written in it before the reads go in")
        out = self.cli("voice", "fit", "demo")
        t = self.tracks()
        self.assertEqual([(t[i]["lane"], t[i]["start"], t[i]["file"], t[i]["name"]) for i in ("voice-hook", "voice-demo")],
                         [("voice", 0.0, "remotion/public/films/demo/audio/vo/hook/hook-1.wav", "Look at this."), ("voice", 2.0, "remotion/public/films/demo/audio/vo/demo/demo-1.wav", "Here it is.")])
        self.assertTrue(2.5 < t["voice-demo"]["dur"] < 2.9, t)
        self.assertEqual([(l["id"], l["src"], l["text"], "at" in l) for l in self.get("cues.json")["film"]["voLines"]],
                         [("hook", "films/demo/audio/vo/hook/hook-1.wav", "Look at this.", False), ("demo", "films/demo/audio/vo/demo/demo-1.wav", "Here it is.", False)])
        self.assertRegex(out, r"hook: 0\.\d\d to 1\.\d\d")
        self.assertRegex(out, r"demo: runs 0\.[5-7]\ds past its beat, which ends at 4\.00s\. Make the beat longer: its end in cues\.json `scenes`")
        self.assertNotIn("hook: runs", out)
        self.assertNotIn("SoundTracks", out, "nothing about what is fine")
        self.assertIn("past its beat", self.cli("voice", "status", "demo"))
        # a longer beat: the line after it follows, and there is nothing left to do
        self.put("cues.json", {**self.get("cues.json"), "duration": 9.0, "scenes": {"hook": [0, 3], "demo": [3, 7], "end-card": [7, 9]}})
        out = self.cli("voice", "fit", "demo")
        self.assertEqual(self.tracks()["voice-demo"]["start"], 3.0)
        self.assertNotIn("To do", out)

    def test_what_somebody_moved_stays(self):
        self.read("hook", 1.0), self.read("demo", 1.0)
        self.put("sound.json", {"tracks": [self.music(1.0)]})
        self.cli("voice", "fit", "demo")
        S = self.get("sound.json")
        t = {x["id"]: x for x in S["tracks"]}
        self.assertEqual(t["voice-hook"]["name"], "Look at this.")
        t["voice-hook"]["name"] = "The hook"
        t["voice-demo"]["start"], t["music"]["duck"]["db"] = 2.7, -3
        self.put("sound.json", S)
        self.put("cues.json", {**self.get("cues.json"), "scenes": {"hook": [0.5, 2], "demo": [2.2, 4], "end-card": [4, 6]}})
        out = self.cli("voice", "fit", "demo")
        now = self.tracks()
        self.assertEqual((now["voice-hook"]["start"], now["voice-demo"]["start"], now["music"]["duck"]), (0.5, 2.7, t["music"]["duck"]))
        self.assertIn("demo: starts at 2.70s, where somebody put it, and is kept there", out)
        self.assertNotIn("hook: starts", out)
        self.assertEqual((now["voice-hook"]["name"], now["voice-demo"]["name"]), ("The hook", "Here it is."))

    def test_a_voice_somebody_made_is_left_alone(self):
        self.read("demo", 1.0)
        self.tone(os.path.join(self.audio, "mine.wav"), (1, True))
        mine = {"id": "mine", "lane": "voice", "name": "Mine", "file": "remotion/public/films/demo/audio/mine.wav", "start": 2.5}
        self.put("sound.json", {"tracks": [mine]})
        cues = self.get("cues.json")
        out = self.cli("voice", "fit", "demo", code=1)
        self.assertIn("'mine'", out)
        self.assertIn("at the same time as demo", out)
        self.assertEqual((self.get("sound.json"), self.get("cues.json")), ({"tracks": [mine]}, cues))
        self.put("sound.json", {"tracks": [{**mine, "start": 4.5}]})
        self.cli("voice", "fit", "demo")
        self.assertEqual(self.tracks()["mine"], {**mine, "start": 4.5})

    def test_the_music_leans_back_as_far_as_it_must(self):
        self.read("demo", 1.0)
        level = {}
        for volume in (1.0, 0.7, 0.004):
            self.put("sound.json", {"tracks": [self.music(volume)]})
            self.cli("voice", "fit", "demo")
            level[volume] = self.tracks()["music"].get("duck")
        self.assertIsNone(level[0.004], "it is far enough below already")
        for volume in (1.0, 0.7):
            k = level[volume]
            self.assertEqual((k["attack"], k["release"], len(k["phrases"])), (0.2, 0.4, 1))
            self.assertTrue(-14 <= k["db"] < 0 and 1.9 < k["phrases"][0][0] < 2.3 and 2.8 < k["phrases"][0][1] < 3.3, k)
        self.assertAlmostEqual(level[0.7]["db"] - level[1.0]["db"], 3.1, delta=0.3, msg="music 3 dB quieter is dipped 3 dB less")
        loud = self.music(1.0)
        self.put("sound.json", {"tracks": [{**loud, "gain": 20}]})
        out = self.cli("voice", "fit", "demo")
        self.assertEqual(self.tracks()["music"]["duck"]["db"], -14)
        self.assertIn("dB too loud under the words when it is dipped by 14 dB", out)
        self.assertNotIn("cues.json", out, "this music isn't a score of Spliced's")
        said = re.search(r"`gain` in sound\.json from 20 to ([\d.]+)", out)
        self.put("sound.json", {"tracks": [{**loud, "gain": float(said[1])}]})
        self.assertNotIn("too loud", self.cli("voice", "fit", "demo"), "what it says to do is enough")
        quiet = {**next(t for t in self.tracks().values() if t["lane"] == "voice"), "gain": 0.001}
        self.put("sound.json", {"tracks": [{**loud, "gain": 0.01}, quiet]})
        out = self.cli("voice", "fit", "demo")
        self.assertIn("Turn the music down some other way: its `gain` is as low as it goes", out)
        self.assertNotIn("Lower its `gain`", out)
        theirs = {"db": -6, "attack": 1, "release": 1, "phrases": [[0, 1]]}
        self.put("sound.json", {"tracks": [{**loud, "duck": theirs}]})
        self.cli("voice", "fit", "demo")
        self.assertEqual(self.tracks()["music"]["duck"], theirs)

    def test_what_is_missing_is_said(self):
        out = self.cli("voice", "fit", "demo", code=1)
        self.assertIn("Nothing was changed", out)
        self.assertIn("hook: has no read yet", out)
        self.assertFalse(os.path.exists(os.path.join(self.film, "sound.json")))
        self.read("demo", 1.0)
        with open(os.path.join(self.film, "Film.tsx"), "w") as f:
            f.write("// plays sound.json one day\nexport const Film = () => null;\n")
        cues = self.get("cues.json")
        del cues["scenes"]["hook"]
        self.put("cues.json", cues)
        out = self.cli("voice", "fit", "demo")
        self.assertIn("import sound from './sound.json';", out)
        self.assertIn("<SoundTracks sound=", out)
        self.assertIn('hook: has words to say and no time in the film. Give it one in cues.json `scenes`, in seconds: "hook": [start, end]', out)

    def test_a_read_with_no_speech_in_it_is_said(self):
        self.read("hook", 1.0), self.read("demo", 1.0)
        self.tone(os.path.join(self.audio, "vo", "demo", "demo-1.wav"), (1, False))
        out = self.cli("voice", "fit", "demo")
        self.assertIn("demo: no speech found in its read (remotion/public/films/demo/audio/vo/demo/demo-1.wav)", out)
        self.assertNotIn("hook: no speech", out)

    def test_a_score_keeps_the_voices_reads_and_the_music_under_them(self):
        self.read("demo", 1.0)
        self.cli("voice", "fit", "demo")
        reads = self.get("takes.json")["tracks"]["voice-demo"]
        os.makedirs(os.path.join(self.audio, "takes"))
        wav = self.tone(os.path.join(self.audio, "a.wav"), (0.3, False), (7, True))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, os.path.join(self.audio, "takes", "a.mp3")], check=True)
        self.put("cues.json", {**self.get("cues.json"), "music": {"takes": [{"id": "a", "name": "A"}], "take": "a", "anchor": 0.2, "fade": 0.5, "rms": -14}})
        out = self.cli("soundkit", "score", "demo")
        self.assertRegex(out, r"music: still \d\.\d dB too loud")
        self.assertIn("and give `music` in cues.json the same `gain`", out)
        takes = self.get("takes.json")["tracks"]
        self.assertEqual((takes["voice-demo"], takes["music"]["chosen"]), (reads, "a"))
        t = self.tracks()
        self.assertEqual(t["voice-demo"]["start"], 2.0)
        self.assertEqual(len(t["music"]["duck"]["phrases"]), 1)


if __name__ == "__main__":
    unittest.main()

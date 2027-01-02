"""spliced voice without a key: the lines handed to the person's AI, and the reads it made filed back as takes."""
import json, os, shutil, subprocess, sys, unittest, unittest.mock

import support


@unittest.skipUnless(shutil.which("uv") and shutil.which("ffmpeg"), "needs uv and ffmpeg")
class VoiceByAgent(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        with open(os.path.join(self.root, "spliced.json")) as f:
            cfg = json.load(f)
        cfg["voice"] = {"voice_id": "v123", "name": "Test", "model_id": "eleven_v4", "tone": "calm"}
        with open(os.path.join(self.root, "spliced.json"), "w") as f:
            json.dump(cfg, f)
        self.film = os.path.join(self.root, "remotion", "src", "films", "demo")
        with open(os.path.join(self.film, "cues.json")) as f:
            cues = json.load(f)
        # "hook" matches its script; "demo" was recorded as "Here it was." and the storyboard now says "Here it is."
        cues["film"] = {"voLines": [{"id": "hook", "at": 0.1, "beat": "hook", "src": "films/demo/audio/hook.wav", "text": "Look at this."},
                                    {"id": "demo", "at": 2.1, "beat": "demo", "src": "films/demo/audio/demo.wav", "text": "Here it was."}]}
        with open(os.path.join(self.film, "cues.json"), "w") as f:
            json.dump(cues, f)

    def cli(self, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_", "ELEVENLABS_"))}
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "voice", *args],
                           env=env, capture_output=True, text=True, timeout=300)
        return r.returncode, r.stdout + r.stderr

    def read(self, name, *parts):
        """A stand-in for a read: tones for speech, silence for the pauses between."""
        out = os.path.join(os.path.dirname(self.root), name)
        src = [f"sine=frequency=220:duration={d}" if kind == "say" else f"anullsrc=r=44100:cl=mono:d={d}" for kind, d in parts]
        args = ["ffmpeg", "-v", "error", "-y"] + sum((["-f", "lavfi", "-i", s] for s in src), [])
        args += ["-filter_complex", "".join(f"[{i}]" for i in range(len(src))) + f"concat=n={len(src)}:v=0:a=1", "-ar", "44100", "-ac", "1", out]
        subprocess.run(args, check=True)
        return out

    def takes(self):
        with open(os.path.join(self.film, "takes.json")) as f:
            return json.load(f)["tracks"]

    def test_without_a_key_it_points_at_the_agent_route(self):
        code, out = self.cli("record", "demo")
        self.assertEqual(code, 1, out)
        self.assertIn("record demo --agent", out)

    def maker(self, *args, **extra):
        """The same command with the made-up plug-in (tests/plugin_maker) installed and its own voice service on."""
        self.log = os.path.join(os.path.dirname(self.root), "maker.log")
        with unittest.mock.patch.dict(os.environ, {"PYTHONPATH": os.path.join(support.HERE, "plugin_maker"), "MAKER_LOG": self.log,
                                                   "MAKER_VOICE": self.read("house.wav", ("say", 1.2)), **extra}):
            return self.cli(*args)

    def asked(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log) as f:
            return [json.loads(l) for l in f]

    def test_a_plugins_voice_service_reads_the_changed_lines(self):
        code, out = self.maker("record", "demo", "--takes", "2", MAKER_DENY="keys,prices")
        self.assertEqual(code, 0, out)
        read = [e for e in self.asked() if e["hook"] == "voice"]
        self.assertEqual([(e["prompt"], e["voice"], e["film"]) for e in read], [("Here it is.", "v123", "demo")] * 2, "the line alone, only what changed")
        self.assertEqual([e["hook"] for e in self.asked()], ["before_make", "voice", "made"] * 2)
        tr = self.takes()
        self.assertEqual(list(tr), ["voice-demo"])
        self.assertEqual([t["id"] for t in tr["voice-demo"]["takes"]], ["demo-1", "demo-2"])
        self.assertTrue(1.0 < tr["voice-demo"]["takes"][0]["dur"] < 1.5, "nothing is cut away from it")
        with open(os.path.join(self.film, "assets.json")) as f:
            a = json.load(f)["films/demo/audio/vo/demo/demo-1.wav"]
        self.assertEqual((a["source"], a["model"], a["voice"], a["prompt"]), ("acme-voice", "acme-voice-1", "v123", "Here it is."))
        self.assertNotIn("$", out)

    def test_a_plugins_voice_service_that_refuses_is_said_and_nothing_is_filed(self):
        code, out = self.maker("record", "demo", MAKER_REFUSE="Not this month.")
        self.assertNotEqual(code, 0)
        self.assertIn("Not this month.", out)
        self.assertNotIn("Traceback", out)
        self.assertFalse(os.path.exists(os.path.join(self.film, "takes.json")))

    def test_a_key_of_the_persons_own_comes_before_a_plugins_service(self):
        with open(os.path.join(self.root, ".env"), "a") as f:
            f.write("\nELEVENLABS_API_KEY=made-up-key-never-sent\n")
        code, out = self.maker("record", "demo", "--dry-run")   # (a dry run sends nothing)
        self.assertEqual(code, 0, out)
        self.assertIn("prompt: [calm] Look at this. ... [calm] Here it is.", out)
        code, out = self.maker("record", "demo", "--dry-run", MAKER_DENY="keys")   # (the key is there, and not used)
        self.assertEqual(code, 0, out)
        self.assertIn("prompt: Here it is.", out)
        self.assertEqual(self.asked(), [])

    def test_only_a_plugins_service_may_choose_the_voice_itself(self):
        with open(os.path.join(self.root, "spliced.json")) as f:
            cfg = json.load(f)
        del cfg["voice"]
        with open(os.path.join(self.root, "spliced.json"), "w") as f:
            json.dump(cfg, f)
        code, out = self.cli("record", "demo")
        self.assertEqual(code, 1)
        self.assertIn("No voice is set", out)
        code, out = self.maker("record", "demo", "--takes", "1")
        self.assertEqual(code, 0, out)
        with open(os.path.join(self.film, "assets.json")) as f:
            self.assertEqual(json.load(f)["films/demo/audio/vo/demo/demo-1.wav"]["voice"], "acme-house-voice")

    def test_the_hand_off_names_the_changed_line_with_its_lead_in(self):
        code, out = self.cli("record", "demo", "--agent", "--json", "--takes", "1")
        self.assertEqual(code, 0, out)
        d = json.loads(out)
        self.assertEqual((d["voice_id"], d["model_id"], d["takes"]), ("v123", "eleven_v4", 1))
        self.assertEqual([l["line"] for l in d["lines"]], ["demo"])          # only what changed in the script
        line = d["lines"][0]
        self.assertEqual(line["lead_in"], "Look at this.")
        self.assertEqual(line["prompt"], "[calm] Look at this. ... [calm] Here it is.")
        self.assertIn("voice file demo demo", line["then"])
        code, out = self.cli("record", "demo", "--agent", "hook")              # a named line after a flag is still a line
        self.assertEqual(code, 0, out)
        self.assertIn("hook: Look at this.", out)
        self.assertNotIn("demo: Here it is.", out)

    def test_a_read_is_filed_without_its_lead_in(self):
        f = self.read("read.wav", ("say", 0.9), ("pause", 0.6), ("say", 1.1))
        code, out = self.cli("file", "demo", "demo", f)
        self.assertEqual(code, 0, out)
        tr = self.takes()["voice-demo"]
        self.assertEqual(tr["chosen"], "demo-1")
        t = tr["takes"][0]
        self.assertTrue(1.0 < t["dur"] < 1.5, t)                               # the line, not the lead-in before it
        self.assertTrue(os.path.exists(os.path.join(self.root, t["file"])))
        with open(os.path.join(self.film, "assets.json")) as fh:
            a = json.load(fh)["films/demo/audio/vo/demo/demo-1.wav"]
        self.assertEqual((a["via"], a["prompt"]), ("your AI's ElevenLabs connector", "[calm] Look at this. ... [calm] Here it is."))
        g = self.read("plain.wav", ("say", 1.2))
        code, out = self.cli("file", "demo", "demo", g, "--plain")
        self.assertEqual(code, 0, out)
        self.assertEqual([t["id"] for t in self.takes()["voice-demo"]["takes"]], ["demo-1", "demo-2"])

    def test_another_voice_service_or_a_persons_own_recording_is_filed_the_same_way(self):
        with open(os.path.join(self.root, "spliced.json")) as f:
            cfg = json.load(f)
        cfg["voice"] = {"provider": "acme-voices", "name": "Ada", "tone": "warm"}   # no voice_id: that is ElevenLabs' own
        with open(os.path.join(self.root, "spliced.json"), "w") as f:
            json.dump(cfg, f)
        code, out = self.cli("record", "demo")                                 # Spliced can't call it: it says who can
        self.assertEqual(code, 1, out)
        self.assertIn("This project's voice is acme-voices", out)
        code, out = self.cli("record", "demo", "--agent", "--json")
        self.assertEqual(code, 0, out)
        d = json.loads(out)
        line = d["lines"][0]
        self.assertEqual((d["provider"], d["voice"], line["prompt"], line["lead_in"]), ("acme-voices", "Ada", "Here it is.", ""))
        self.assertIn("--plain --source acme-voices", line["then"])
        f = self.read("theirs.wav", ("say", 1.2))
        code, out = self.cli("file", "demo", "demo", f, "--plain", "--source", "acme-voices")
        self.assertEqual(code, 0, out)
        g = self.read("mine.wav", ("say", 1.1))
        code, out = self.cli("file", "demo", "demo", g, "--plain", "--source", "recording")
        self.assertEqual(code, 0, out)
        with open(os.path.join(self.film, "assets.json")) as fh:
            a = json.load(fh)
        self.assertEqual(a["films/demo/audio/vo/demo/demo-1.wav"]["via"], "your AI's acme-voices connector")
        self.assertEqual((a["films/demo/audio/vo/demo/demo-2.wav"]["source"], a["films/demo/audio/vo/demo/demo-2.wav"]["via"]), ("recording", "recorded by a person"))

    def everything(self):
        """Every file of the project with its size and time, but for the caches."""
        return sorted((os.path.join(d, n), os.stat(os.path.join(d, n)).st_size, os.stat(os.path.join(d, n)).st_mtime_ns)
                      for d, ds, ns in os.walk(self.root) if ".cache" not in d for n in ns)

    def test_what_is_no_sound_is_refused_and_leaves_nothing(self):
        out = os.path.dirname(self.root)
        sound = self.read("read.wav", ("say", 1.2))
        words = os.path.join(self.root, ".env")
        given = {"words.mp3": b"ACME_WORDS=words\n" * 40, "words.txt": b"words", "words": b"ACME_WORDS=words\n" * 40, "list.mp3": b"#EXTM3U\n#EXTINF:1,\nread.wav\n", "list2.mp3": b"ffconcat version 1.0\nfile read.wav\n", "headed.wav": b"RIFF\x40\0\0\0WAVEwords and more words", "headed.mp3": b"ID3" + b"words " * 50, "empty.mp3": b"",
                 ".hidden.mp3": b"words"}
        for name, data in given.items():
            with open(os.path.join(out, name), "wb") as f:
                f.write(data)
        with open(words, "wb") as f:
            f.write(given["words.mp3"])
        shutil.copy(sound, os.path.join(out, ".env.wav"))
        os.symlink(words, os.path.join(out, "link.mp3"))
        os.symlink(os.path.join(out, "words.mp3"), os.path.join(out, "link2.mp3"))
        was = self.everything()
        for name in (words, *(os.path.join(out, n) for n in (*given, ".env.wav", "link.mp3", "link2.mp3"))):
            for files in ((name,), (sound, name))[:2 if name.endswith(("headed.wav", "link.mp3")) else 1]:   # (a good one before it isn't filed either)
                with self.subTest(os.path.basename(name), files=len(files)):
                    code, said = self.cli("file", "demo", "demo", *files, "--plain")
                    self.assertEqual(code, 1, said)
                    self.assertIn("isn't a sound file, so nothing was filed. Give the read itself as a sound file", said)
                    self.assertNotIn("ACME_WORDS", said)
                    self.assertNotIn("Traceback", said)
                    self.assertEqual(self.everything(), was)

    def nothing_left(self, was):
        self.assertEqual(self.everything(), was)
        self.assertFalse(os.path.exists(os.path.join(self.root, "remotion", "public", "films", "demo", "audio", "vo", "demo")))

    def test_a_read_that_cannot_be_used_leaves_nothing(self):
        f, was = self.read("short.wav", ("say", 1.2)), self.everything()
        code, said = self.cli("file", "demo", "demo", f)
        self.assertEqual(code, 1, said)
        self.assertIn("couldn't find the line", said)
        self.nothing_left(was)
        self.assertTrue(os.path.isfile(f))
        big = os.path.join(os.path.dirname(f), "big.wav")
        with open(big, "wb") as b:
            b.truncate(300_000_001)
        code, said = self.cli("file", "demo", "demo", big, "--plain")
        self.assertEqual(code, 1, said)
        self.assertIn("too big for a line's read, so nothing was filed: under 300 MB and 30 minutes", said)
        self.nothing_left(was)
        takes = os.path.join(self.film, "takes.json")   # (it can't be listed: the levelled file is made by then)
        with open(takes, "w") as t:
            t.write('{"tracks": {}}')
        os.chmod(takes, 0o444)
        was = self.everything()
        code, said = self.cli("file", "demo", "demo", f, "--plain")
        self.assertEqual(code, 1, said)
        self.nothing_left(was)

    def test_every_kind_of_sound_is_filed_and_only_the_sound_is_kept(self):
        sound = self.read("read.wav", ("say", 1.2))
        at = lambda n: os.path.join(os.path.dirname(sound), n)
        made = [sound]
        for name, how in (("read.mp3", []), ("memo.m4a", []), ("read.aac", []), ("read.ogg", ["-ac", "2", "-c:a", "vorbis", "-strict", "-2"]), ("read.flac", []), ("read.aiff", []),
                          ("studio.flac", ["-ar", "384000", "-ac", "8"])):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", sound, "-metadata", "title=ACME_WORDS", *how, at(name)], check=True)
            made.append(at(name))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=64x64:d=1.2", "-i", sound, "-metadata", "title=ACME_WORDS", "-shortest", at("phone.mp4")], check=True)
        shutil.copy(at("read.mp3"), at("download"))
        os.symlink(sound, at("link.wav"))
        made += [at("phone.mp4"), at("download"), at("link.wav")]
        code, said = self.cli("file", "demo", "demo", *made, "--plain")
        self.assertEqual(code, 0, said)
        takes = self.takes()["voice-demo"]["takes"]
        self.assertEqual(len(takes), len(made), said)
        for t in takes:
            self.assertAlmostEqual(t["dur"], 1.2, delta=0.25)
            raw = os.path.join(self.root, t["file"].replace(".wav", "-raw.flac"))
            self.assertFalse(os.path.islink(raw))
            with open(raw, "rb") as f:
                held = f.read()
            self.assertTrue(held.startswith(b"fLaC"))
            self.assertNotIn(b"ACME_WORDS", held)
            kinds = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,sample_rate,channels", "-of", "csv=p=0", raw], capture_output=True, text=True).stdout.split()
            self.assertEqual(kinds, ["audio,44100,1"], "however fine the recording, and however many channels it has")
        self.assertTrue(all(os.path.isfile(p) for p in made), "the person's own files are where they were")

    def test_fit_without_the_projects_script_changes_nothing(self):
        code, out = self.cli("file", "demo", "demo", self.read("theirs.wav", ("say", 1.2)), "--plain")
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.exists(os.path.join(self.root, "remotion", "scripts", "score_sketch.py")))

        def held():
            got = {}
            for n in os.listdir(self.film):
                with open(os.path.join(self.film, n), "rb") as f:
                    got[n] = f.read()
            return got
        was = held()
        code, out = self.cli("fit", "demo")
        self.assertEqual(code, 1, out)
        self.assertIn("voice fit needs this project's own remotion/scripts/score_sketch.py", out)
        self.assertNotIn("Traceback", out)
        self.assertEqual(held(), was)

    def test_a_film_without_voice_lines_says_so(self):
        with open(os.path.join(self.film, "cues.json")) as f:
            cues = json.load(f)
        del cues["film"]
        with open(os.path.join(self.film, "cues.json"), "w") as f:
            json.dump(cues, f)
        code, out = self.cli("status", "demo")
        self.assertEqual(code, 1, out)
        self.assertIn("no voice lines yet", out)
        self.assertNotIn("Traceback", out)


if __name__ == "__main__":
    unittest.main()

"""`spliced soundkit score`: the music's takes are written beside the film's others, never over them."""
import json, os, shutil, subprocess, sys, unittest

import support


@unittest.skipUnless(shutil.which("uv") and shutil.which("ffmpeg"), "needs uv and ffmpeg")
class Score(unittest.TestCase):
    def test_the_voices_reads_stay_in_the_takes(self):
        root = os.path.realpath(support.project(self))
        film, audio = os.path.join(root, "remotion", "src", "films", "demo"), os.path.join(root, "remotion", "public", "films", "demo", "audio")
        os.makedirs(os.path.join(audio, "takes"))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono:d=0.3", "-f", "lavfi", "-i", "sine=frequency=220:duration=7",
                        "-filter_complex", "[0][1]concat=n=2:v=0:a=1", os.path.join(audio, "takes", "a.mp3")], check=True)
        with open(os.path.join(film, "cues.json")) as f:
            cues = json.load(f)
        with open(os.path.join(film, "cues.json"), "w") as f:
            json.dump({**cues, "music": {"takes": [{"id": "a", "name": "A"}], "take": "a", "anchor": 0.2, "fade": 0.5, "rms": -14}}, f)
        voice = {"label": "Here it is.", "chosen": "demo-1", "takes": [{"id": "demo-1", "name": "Here it is. (take 1)", "file": "remotion/public/films/demo/audio/vo/demo/demo-1.wav", "dur": 1.2}]}
        old = {"label": "Score", "chosen": "b", "takes": []}
        with open(os.path.join(film, "takes.json"), "w") as f:
            json.dump({"tracks": {"voice-demo": voice, "music": old}}, f)
        env = {k: v for k, v in os.environ.items() if not k.startswith("SPLICED_")}
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", root, "soundkit", "score", "demo"], env=env, capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(film, "takes.json")) as f:
            tracks = json.load(f)["tracks"]
        self.assertEqual((tracks["voice-demo"], tracks["music"]["chosen"], [t["id"] for t in tracks["music"]["takes"]]), (voice, "a", ["a"]))


if __name__ == "__main__":
    unittest.main()

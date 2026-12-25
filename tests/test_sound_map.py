"""A film's sound map (toolbox.sound_map) when the sound tool can't run: why, in a sentence for the Music track."""
import json, os, shutil, subprocess, sys, unittest

import support


class NoTool(unittest.TestCase):
    def why(self, uv):
        """What the page is told when `uv` does this (None: there is no uv)."""
        root = support.project(self)
        bin_ = os.path.join(os.path.dirname(root), "bin")
        os.makedirs(bin_)
        if uv is not None:
            with open(os.path.join(bin_, "uv"), "w") as f:
                f.write("#!/bin/sh\n" + uv + "\n")
            os.chmod(os.path.join(bin_, "uv"), 0o755)
        code = ("import json, toolbox\ntoolbox.film.silent_map = lambda slug: None\ntry:\n    toolbox.sound_map('demo')\n"
                "except Exception as e:\n    print(json.dumps(str(e)))")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        r = subprocess.run([sys.executable, "-c", code], env={**env, "SPLICED_PROJECT": root, "PYTHONPATH": support.TOOLS, "PATH": bin_}, capture_output=True, text=True, timeout=60)
        shutil.rmtree(bin_)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout.strip().splitlines()[-1]), r.stderr

    def test_the_tool_couldnt_be_set_up(self):
        said, log = self.why("echo 'error: Failed to fetch: `https://pypi.org/simple/numpy/`' >&2; echo '  cause: Connection refused (os error 61)' >&2; exit 2")
        self.assertIn("couldn't be set up", said)
        self.assertIn("has to be online", said)
        self.assertNotIn("os error", said)
        self.assertIn("Failed to fetch", log, "what uv said is in the server's own output")

    def test_there_is_no_uv(self):
        self.assertIn("it needs uv, which isn't on this computer", self.why(None)[0])

    def test_the_tool_ran_and_stopped(self):
        self.assertEqual(self.why("echo 'Traceback (most recent call last):' >&2; echo 'ValueError: no sound in bed.wav' >&2; exit 1")[0], "ValueError: no sound in bed.wav")
        self.assertEqual(self.why("exit 1")[0], "the sound tool stopped without saying why")


if __name__ == "__main__":
    unittest.main()

"""Build the film (New film in the app): a storyboard becomes a film with the project's engine."""

import json
import os
import subprocess
import sys
import unittest

import support

SCENES = [{"uid": "a", "note": "The app opens on a busy inbox", "copy": "Too much to read", "id": "demo-one/s01"},
          {"uid": "b", "note": "", "copy": ""}]


class Build(unittest.TestCase):
    def build(self, engine, then=""):
        root = support.project(self)
        cfg = os.path.join(root, "spliced.json")
        with open(cfg) as f:
            d = json.load(f)
        with open(cfg, "w") as f:
            json.dump({**d, "engine": engine}, f)
        code = (f"import sys, json; sys.path.insert(0, {support.TOOLS!r}); import film\n"
                f"items = {SCENES!r}\n"
                "a = film.new_from_board('inbox', 'Inbox', items, unique=True)\n"
                "b = film.new_from_board('inbox', 'Inbox', items, unique=True)\n"
                "print(json.dumps([a['slug'], b['slug'], a['engine'], [[x['title'], x['copy'], x['refs']] for x in a['beats']]]))" + (f"\n{then}" if then else ""))
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        r = subprocess.run([sys.executable, "-c", code], cwd=root, env={**env, "SPLICED_PROJECT": root, "SPLICED_OFFLINE": "1"}, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout.strip().splitlines()[-1])

    def check(self, engine):
        first, second, made, beats = self.build(engine)
        self.assertEqual((first, second, made), ("inbox", "inbox-2", engine))
        self.assertEqual(beats, [["The app opens on a busy inbox", "Too much to read", ["demo-one/s01"]], ["Scene 2", "", []]])

    def test_a_film_just_built_has_a_sound_map(self):
        for engine in ("remotion", "hyperframes"):
            with self.subTest(engine):
                got = self.build(engine, then="import toolbox\nprint(json.dumps(toolbox.sound_map('inbox')))")
                self.assertEqual((got["slug"], got["lanes"], got["tempo"]), ("inbox", [], None))

    def test_remotion(self):
        self.check("remotion")

    def test_hyperframes(self):
        self.check("hyperframes")


if __name__ == "__main__":
    unittest.main()

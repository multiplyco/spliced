"""Deleting a film (`spliced film delete`, DELETE /api/productions/<slug>): everything of it goes to the Trash (here
SPLICED_TRASH, a stand-in), it leaves the boards, collections and moments, and the other films still render."""

import json
import os
import subprocess
import sys
import unittest

import support

ROOT_TSX = """import React from 'react';
import {Composition} from 'remotion';
import {Film as Demo, DEMO_SECONDS} from './films/demo/Film';
import {Other} from './films/demo-two/Film';
// spliced:imports

export const RemotionRoot: React.FC = () => (
  <>
    {/* spliced:films */}
    <Composition id="Demo" component={Demo} durationInFrames={DEMO_SECONDS * 30} fps={30} width={1920} height={1080} />
    <Composition id="DemoTwo" component={Other} durationInFrames={60} fps={30} width={1920} height={1080} />
  </>
);
"""


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def read(path):
    with open(path) as f:
        return f.read()


class Delete(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.trash = os.path.join(os.path.dirname(self.root), "Trash")
        self.at = lambda *p: os.path.join(self.root, *p)
        write(self.at("remotion", "src", "Root.tsx"), ROOT_TSX)
        write(self.at("remotion", "src", "films", "demo", "Film.tsx"), "export const Film = () => null; export const DEMO_SECONDS = 6;\n")
        # a second film whose name begins with the first's: none of it may go
        write(self.at("remotion", "src", "films", "demo-two", "storyboard.json"), json.dumps({"title": "Two", "beats": []}))
        write(self.at("remotion", "out", "demo-two-v1.mp4"), "x")
        state = json.loads(read(self.at("library", "state.json")))
        state.setdefault("collections", {})["Keep"] = {"items": [{"uid": "m", "key": "@demo/hook"}, {"uid": "n", "key": "demo-one/s01"}]}
        state["moments"] = [{"uid": "o", "key": "@demo/hook", "t": 1}]
        write(self.at("library", "state.json"), json.dumps(state))

    def cli(self, *args, **extra):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        return subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "film", *args], capture_output=True, text=True,
                              timeout=300, env={**env, "SPLICED_OFFLINE": "1", "SPLICED_TRASH": self.trash, **extra})

    def test_a_dry_run_changes_nothing(self):
        r = self.cli("delete", "demo", "--dry-run")
        self.assertEqual(r.returncode, 0, r.stderr)
        for line in ("remotion/src/films/demo", "remotion/public/films/demo", "remotion/out/demo-v1.mp4", "Root.tsx"):
            self.assertIn(line, r.stdout)
        self.assertNotIn("demo-two", r.stdout)
        self.assertTrue(os.path.isdir(self.at("remotion", "src", "films", "demo")))
        self.assertFalse(os.path.exists(self.trash))

    def test_everything_of_it_goes_to_the_trash_and_the_rest_stays(self):
        r = self.cli("delete", "demo")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        (kept,) = os.listdir(self.trash)
        for p in ("remotion/src/films/demo/storyboard.json", "remotion/public/films/demo/plate.png", "remotion/out/demo-v1.mp4", "remotion/out/demo-v1.json"):
            self.assertFalse(os.path.exists(self.at(p)), p)
            self.assertTrue(os.path.exists(os.path.join(self.trash, kept, p)), p)
        self.assertTrue(os.path.exists(self.at("remotion", "out", "demo-two-v1.mp4")))
        tsx = read(self.at("remotion", "src", "Root.tsx"))
        self.assertNotIn("films/demo/", tsx)
        self.assertNotIn('id="Demo"', tsx)
        self.assertIn('id="DemoTwo"', tsx)
        self.assertEqual(read(os.path.join(self.trash, kept, "Root.tsx before")), ROOT_TSX)
        state = json.loads(read(self.at("library", "state.json")))
        self.assertEqual([x["key"] for x in state["collections"]["Keep"]["items"]], ["demo-one/s01"])
        self.assertEqual(state["moments"], [])
        self.assertEqual(len(json.loads(read(os.path.join(self.trash, kept, "deleted.json")))["moments"]), 1)

    def test_code_another_film_uses_stays(self):
        write(self.at("remotion", "src", "films", "demo-two", "Film.tsx"), "import {x} from '../demo/Film';\n")
        r = self.cli("delete", "demo")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("demo-two/Film.tsx uses this film's code", r.stderr)
        self.assertTrue(os.path.isdir(self.at("remotion", "src", "films", "demo")))
        self.assertFalse(os.path.exists(self.trash))

    def test_a_hyperframes_film_made_from_a_storyboard(self):
        cfg = json.loads(read(self.at("spliced.json")))
        write(self.at("spliced.json"), json.dumps({**cfg, "engine": "hyperframes"}))
        state = json.loads(read(self.at("library", "state.json")))
        state["boards"]["Made"] = {"items": [{"uid": "a", "note": "One", "beat": "", "copy": "", "vo": ""}]}
        write(self.at("library", "state.json"), json.dumps(state))
        r = self.cli("new", "mine", "--board", "Made")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        write(self.at("videos", "mine", "renders", "mine-v1.mp4"), "x")
        r = self.cli("delete", "mine")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(self.at("videos", "mine")))
        (kept,) = os.listdir(self.trash)
        self.assertTrue(os.path.exists(os.path.join(self.trash, kept, "videos", "mine", "renders", "mine-v1.mp4")))
        boards = json.loads(read(self.at("library", "state.json")))["boards"]
        self.assertNotIn("Made", boards, "its storyboard goes too, or Studio would show it as a sketch")
        self.assertIn("Fixture board", boards)
        self.assertIn("Made", json.loads(read(os.path.join(self.trash, kept, "deleted.json")))["boards"])

    def test_no_such_film_and_not_on_a_mac(self):
        for name in ("nothing", "..", "../remotion"):
            r = self.cli("delete", name)
            self.assertNotEqual(r.returncode, 0, name)
            self.assertNotIn("Traceback", r.stderr)
        code = (f"import sys; sys.path.insert(0, {support.TOOLS!r}); import film; sys.platform = 'linux'\n"
                "try: film._trash_home()\nexcept ValueError as e: print(e)")
        env = {k: v for k, v in os.environ.items() if not k.startswith("SPLICED_")}
        r = subprocess.run([sys.executable, "-c", code], env={**env, "SPLICED_PROJECT": self.root}, capture_output=True, text=True)
        self.assertIn("works on a Mac only", r.stdout, r.stderr)


if __name__ == "__main__":
    unittest.main()

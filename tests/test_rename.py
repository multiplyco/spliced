"""`spliced film rename`: another title, the same folder. Both engines, the route, and the plug-in's renamed()."""
import json, os, subprocess, sys, unittest

import support


class Rename(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        self.env.update(SPLICED_PROJECT=self.root, PYTHONPATH=os.path.join(support.HERE, "plugin_standin"))

    def cli(self, *a):
        return subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "film", *a], env=self.env, capture_output=True, text=True)

    def title(self, slug):
        r = subprocess.run([sys.executable, "-c", "import sys, film; print(film.production(sys.argv[1])['title'])", slug],
                           env={**self.env, "PYTHONPATH": support.TOOLS}, capture_output=True, text=True, check=True)
        return r.stdout.strip()

    def test_a_remotion_and_a_hyperframes_film_take_a_new_title_and_keep_their_folders(self):
        hf = os.path.join(self.root, "videos", "teaser")
        os.makedirs(hf, exist_ok=True)
        with open(os.path.join(hf, "index.html"), "w") as f:
            f.write('<div data-composition-id="main" data-width="320" data-height="180" data-duration="2">'
                    '<div data-composition-id="a" data-composition-src="a.html" data-start="0" data-duration="2"></div></div>')
        for slug in ("demo", "teaser"):
            r = self.cli("rename", slug, "  A  new   name ")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("A new name", r.stdout)
            self.assertEqual(self.title(slug), "A new name")
        self.assertTrue(os.path.isfile(os.path.join(hf, "review.json")))
        with open(os.path.join(self.root, ".cache", "standin-renamed.jsonl")) as f:
            self.assertEqual([json.loads(line) for line in f], [["demo", "A new name"], ["teaser", "A new name"]])

    def test_what_is_refused(self):
        for args, said in ((("demo", "   "), "1 to 120"), (("demo", "x" * 121), "1 to 120"), (("nothing", "A name"), "no film called nothing")):
            r = self.cli("rename", *args)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn(said, r.stderr)


if __name__ == "__main__":
    unittest.main()

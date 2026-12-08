"""film.making: how far a film being made has come, read from its files."""
import json, os, subprocess, sys, unittest

import support


class Making(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        self.env.update(SPLICED_PROJECT=self.root, PYTHONPATH=support.TOOLS)

    def py(self, code):
        r = subprocess.run([sys.executable, "-c", "import json, os, film, hfkit\n" + code], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout.strip().splitlines()[-1])

    def test_a_hyperframes_film_from_nothing_to_playable(self):
        got = self.py("""
d = os.path.join(film.VIDEOS_DIR, "offer")
seen = [film.making("offer")]
os.makedirs(d); seen.append(film.making("offer"))
hfkit.write(d, {}, fmt="1280x720"); seen.append(film.making("offer"))
open(os.path.join(d, "compositions", "open.html"), "a").write("<!-- written -->"); seen.append(film.making("offer"))
open(os.path.join(d, "STORYBOARD.md"), "a").write("\\n## Frame 2: More (compositions/more.html)\\n- status: todo\\n"); seen.append(film.making("offer"))
print(json.dumps([[x["stage"], x["n"], x["m"]] for x in seen]))""")
        self.assertEqual(got, [["waiting", 0, 0], ["planning", 0, 0], ["planning", 0, 1], ["ready", 1, 1], ["building", 2, 2]])

    def test_a_render_and_a_name_that_is_a_path(self):
        got = self.py("""
a = film.making("demo")["stage"]
try:
    film.making("../x"); b = "taken"
except KeyError:
    b = "refused"
print(json.dumps([a, b]))""")
        self.assertEqual(got, ["ready", "refused"])


if __name__ == "__main__":
    unittest.main()

"""film.making: how far a film being made has come, read from its files."""
import json, os, shutil, subprocess, sys, tempfile, unittest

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

    def test_how_a_render_ended_is_written_whole(self):
        """Asked at that moment, the job is as it was or as it ended, never an empty file (which reads as: nothing was started)."""
        import film
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        job = os.path.join(d, "demo.json")
        with open(job, "w") as f:
            json.dump({"id": "abc"}, f)
        with open(job) as asked:   # opened just before the end is written
            subprocess.run([sys.executable, "-c", film._RENDER_WRAP, os.path.join(d, "demo.log"), job, sys.executable, "-c", "raise SystemExit(3)"], check=True, timeout=60)
            self.assertEqual(json.load(asked), {"id": "abc"})
        with open(job) as f:
            now = json.load(f)
        self.assertEqual((now["id"], now["exit"]), ("abc", 3))
        self.assertEqual(sorted(os.listdir(d)), ["demo.json", "demo.log"])

    def test_a_render_job_is_asked_for_by_a_films_name(self):
        got = self.py("""
os.makedirs(film.RENDER_JOBS)
for at in (os.path.join(film.RENDER_JOBS, "demo.json"), os.path.join(film.RENDER_JOBS, "..", "other.json")):
    open(at, "w").write('{"id": "1", "exit": 0}')
print(json.dumps([bool(film.render_job(n)) for n in ("demo", "../other", "/etc/hosts")]))""")
        self.assertEqual(got, [True, False, False])

    def test_a_render_and_a_name_that_is_a_path(self):
        got = self.py("""
a = film.making("demo")["stage"]
try:
    film.making("../x"); b = "taken"
except KeyError:
    b = "refused"
print(json.dumps([a, b]))""")
        self.assertEqual(got, ["ready", "refused"])


class NewestCode(unittest.TestCase):
    """When a film's code last changed: its own files, never a hidden folder beside them, and never a crash when a file
    goes while it is looked at (HyperFrames' lock files under .hyperframes/ come and go while Live preview runs)."""
    def setUp(self):
        import tempfile, shutil
        self.d = tempfile.mkdtemp(prefix="spliced-newest-")
        self.addCleanup(shutil.rmtree, self.d, ignore_errors=True)
        sys.path.insert(0, support.TOOLS)
        import film
        self.film = film

    def put(self, rel, t):
        p = os.path.join(self.d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").close()
        os.utime(p, (t, t))

    def test_hidden_folders_are_not_the_film(self):
        self.put("index.html", 1000)
        self.put("compositions/open.html", 2000)
        self.put(".hyperframes/video-state-lock/owner.pid-1.tmp", 9000)
        self.put(".speech/.venv/lib/site.py", 9000)
        self.assertEqual(self.film.newest_code(self.d), 2000)

    def test_a_file_that_goes_mid_look_is_passed_by(self):
        self.put("index.html", 1000)
        self.put("compositions/gone.html", 5000)
        real = os.path.getmtime
        def flaky(p):
            if p.endswith("gone.html"):
                raise FileNotFoundError(p)
            return real(p)
        from unittest import mock
        with mock.patch("os.path.getmtime", flaky):
            self.assertEqual(self.film.newest_code(self.d), 1000)


if __name__ == "__main__":
    unittest.main()

"""film.making: how far a film being made has come, read from its files."""
import json, os, shutil, subprocess, sys, tempfile, unittest

import support
from test_plugins import GOOD

# where a link may not lead out of a film: hosted, and with a plug-in that says so. Everywhere else it may
HOSTED = {"SPLICED_HOSTED": "1"}
HELD = (HOSTED, {"PYTHONPATH": os.pathsep.join((support.TOOLS, GOOD)), "STANDIN_LINKS_OUT": "no"})


class Making(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        self.env.update(SPLICED_PROJECT=self.root, PYTHONPATH=support.TOOLS)

    def py(self, code, **env):
        r = subprocess.run([sys.executable, "-c", "import json, os, film, hfkit\n" + code], env={**self.env, **env}, capture_output=True, text=True)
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
assert seen[0]["changed"] == 0 and all(x["changed"] > 0 for x in seen[1:]), seen
print(json.dumps([[x["stage"], x["n"], x["m"]] for x in seen]))""")
        self.assertEqual(got, [["waiting", 0, 0], ["planning", 0, 0], ["planning", 0, 1], ["ready", 1, 1], ["building", 2, 2]])

    def test_a_scene_is_built_from_the_films_own_files_only(self):
        """A page that names a file outside the film: that scene isn't built, and the file is neither looked for nor opened."""
        got = self.py("""
import sys
d = os.path.join(film.VIDEOS_DIR, "offer")
hfkit.write(d, {}, fmt="1280x720")
page = os.path.join(d, "index.html")
was = open(page).read()
out = os.path.join(os.path.dirname(film.ROOT), "outside", "there.html")
os.makedirs(os.path.dirname(out)); open(out, "w").write("<p>there</p>")
own = os.path.join(d, "compositions", "open.html"); open(own, "a").write("<!-- written -->")
opened, asked = [], []
sys.addaudithook(lambda e, a: e == "open" and opened.append(str(a[0])))
isfile = os.path.isfile
os.path.isfile = lambda p: (asked.append(os.path.normpath(str(p))), isfile(p))[1]
seen = []
for src in ("compositions/open.html", out, "../../../outside/there.html", "compositions/../../../../outside/there.html", "../offer-2/there.html"):
    new = was.replace('"compositions/open.html"', '"' + src + '"')
    assert src in new
    open(page, "w").write(new)
    x = film.making("offer")
    seen.append([x["stage"], [s["built"] for s in x["scenes"]]])
print(json.dumps([seen, [p for p in opened + asked if "there.html" in p]]))""")
        self.assertEqual(got, [[["ready", [True]]] + [["planning", [False]]] * 4, []])

    # a film with one scene and a file outside it, which says some words. look(src): how the film stands with that scene, the
    # words read from it, and whether its look is read from the file outside; `touched`: what was looked for or opened of the file outside
    SCENE = """
import sys, handlook
d = os.path.join(film.VIDEOS_DIR, "offer")
hfkit.write(d, {}, fmt="1280x720")
page = os.path.join(d, "index.html")
was = open(page).read()
says = lambda text: "<div data-composition-variables='" + json.dumps([{"id": "t", "type": "string", "default": text}]) + "'></div>"
out = os.path.join(os.path.dirname(film.ROOT), "outside", "there.html")
os.makedirs(os.path.dirname(out)); open(out, "w").write(says("there"))
at = os.path.join(d, "compositions")
open(os.path.join(at, "own.html"), "w").write(says("own"))
os.symlink(out, os.path.join(at, "led-out.html")); os.symlink(os.path.dirname(out), os.path.join(at, "led"))
os.symlink("own.html", os.path.join(at, "same.html"))
touched = []
sys.addaudithook(lambda e, a: e == "open" and touched.append(str(a[0])))
isfile = os.path.isfile
os.path.isfile = lambda p: (touched.append(os.path.normpath(str(p))), isfile(p))[1]
def look(src):
    new = was.replace('"compositions/open.html"', '"' + src + '"')
    assert src in new
    open(page, "w").write(new)
    x = film.making("offer")
    return [x["stage"], [s["built"] for s in x["scenes"]], list(film.hf_words(d, new).values()), os.path.realpath(out) in handlook._files(d)]
"""

    def test_a_scene_that_is_a_link_out_of_the_film_is_not_built(self):
        """Where links may not lead out. Neither is one in a folder that is a link out; the file it leads to is neither looked for nor
        opened, for its words or its look either."""
        for env in HELD:
            env = {**env, "SPLICED_PROJECT": support.project(self)}
            got = self.py(self.SCENE + """
seen = [look("compositions/led-out.html"), look("compositions/led/there.html")]
print(json.dumps([seen, [p for p in touched if os.path.realpath(p) == os.path.realpath(out)]]))""", **env)
            self.assertEqual(got, [[["planning", [False], [], False]] * 2, []], env)

    def test_a_scene_a_person_linked_in_counts_on_their_own_computer(self):
        got = self.py(self.SCENE + """
print(json.dumps([look("compositions/led-out.html"), look("compositions/led/there.html")]))""")
        self.assertEqual(got, [["ready", [True], ["there"], True]] * 2)

    def test_a_scene_counts_through_a_link_that_stays_in_the_film(self):
        """And in a film folder that is itself linked in."""
        got = self.py(self.SCENE + """
seen = [look("compositions/same.html")]
away = os.path.join(os.path.dirname(film.ROOT), "another-disk"); os.rename(d, away); os.symlink(away, d)
seen += [look("compositions/own.html"), look("compositions/same.html"), look("compositions/led-out.html")]
print(json.dumps(seen))""", **HOSTED)
        self.assertEqual(got, [["ready", [True], ["own"], False]] * 3 + [["planning", [False], [], False]])

    # a film whose page plays one sound, and a file outside it. look(src): what hf_audio finds, whether the film has anything to
    # hear, and the sound map's tracks; `touched`: what was looked for or opened of the file outside
    SOUND = """
import sys, types
sys.modules["numpy"] = types.ModuleType("numpy")   # (sound.py's own environment has it; listing the tracks doesn't use it)
import sound
d = os.path.join(film.VIDEOS_DIR, "offer")
hfkit.write(d, {}, fmt="1280x720")
page = os.path.join(d, "index.html")
was = open(page).read()
out = os.path.join(os.path.dirname(film.ROOT), "outside", "there.wav")
os.makedirs(os.path.dirname(out)); open(out, "w").write("there")
os.makedirs(os.path.join(d, "assets")); open(os.path.join(d, "assets", "own.wav"), "w").write("own")
os.symlink(out, os.path.join(d, "assets", "led-out.wav")); os.symlink(os.path.dirname(out), os.path.join(d, "assets", "led"))
os.symlink("own.wav", os.path.join(d, "assets", "same.wav"))
touched = []
sys.addaudithook(lambda e, a: e == "open" and touched.append(str(a[0])))
isfile = os.path.isfile
os.path.isfile = lambda p: (touched.append(os.path.normpath(str(p))), isfile(p))[1]
def look(src):
    open(page, "w").write(was.replace("</body>", '<audio id="a" src="' + src + '" data-start="0"></audio></body>'))
    return [[os.path.relpath(p, d) for _, p in film.hf_audio(d)], film.silent_map("offer") is None, [t["file"] for t in sound.hf_tracks(d)]]
"""

    def test_a_films_sounds_are_its_own_files_only(self):
        """Where links may not lead out: a page that names a sound outside the film, by its path or through a link, has no sound, and the
        file isn't looked for or opened."""
        for env in HELD:
            env = {**env, "SPLICED_PROJECT": support.project(self)}
            got = self.py(self.SOUND + """
seen = [look(s) for s in (out, "../../../outside/there.wav", "assets/../../../../outside/there.wav", "assets/led-out.wav", "assets/led/there.wav", "assets/none.wav")]
print(json.dumps([seen, [p for p in touched if "there.wav" in p or "led" in p]]))""", **env)
            self.assertEqual(got, [[[[], False, []]] * 6, []], env)

    def test_a_sound_a_person_linked_in_counts_on_their_own_computer(self):
        """Through a link to the file or to a folder of sounds, and by its path, as before."""
        got = self.py(self.SOUND + """
print(json.dumps([look(s) for s in ("assets/led-out.wav", "assets/led/there.wav", "../../../outside/there.wav", "assets/none.wav")]))""")
        self.assertEqual(got, [[[n], True, [os.path.normpath("videos/offer/" + n)]] for n in ("assets/led-out.wav", "assets/led/there.wav", "../../../outside/there.wav")]
                         + [[[], False, []]])

    def test_a_films_own_sound_counts_through_a_link_too(self):
        """A link that stays in the film, and a film folder that is itself linked in."""
        got = self.py(self.SOUND + """
seen = [look("assets/own.wav"), look("assets/same.wav")]
away = os.path.join(os.path.dirname(film.ROOT), "another-disk"); os.rename(d, away); os.symlink(away, d)
seen.append(look("assets/own.wav"))
print(json.dumps(seen))""", **HOSTED)
        self.assertEqual(got, [[[f"assets/{n}"], True, [f"videos/offer/assets/{n}"]] for n in ("own.wav", "same.wav", "own.wav")])

    def test_a_scene_too_big_to_read_is_not_read_whole(self):
        got = self.py("""
import readfile
d = os.path.join(film.VIDEOS_DIR, "offer")
hfkit.write(d, {}, fmt="1280x720")
with open(os.path.join(d, "compositions", "open.html"), "a") as f:
    f.truncate(readfile.MOST + 1)
real, whole = readfile.read_bytes, []
def read(p, *a, **k):
    try:
        return real(p, *a, **k)
    except ValueError:
        whole.append(os.path.basename(p)); raise
readfile.read_bytes = read
own = os.path.join(d, "compositions", "open.html")
print(json.dumps([film._untouched_starter(own, "open"), whole]))""")
        self.assertEqual(got, [False, ["open.html"]])   # (it isn't the kit's starting scene, so somebody wrote it)

    def test_a_films_name_has_no_line_break(self):
        got = self.py("""
def ask(f, n):
    try:
        f(n); return "taken"
    except KeyError:
        return "refused"
print(json.dumps([ask(f, n) for f in (film.making, film.hf_dir) for n in ("demo\\n", "de\\nmo")]))""")
        self.assertEqual(got, ["refused"] * 4)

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

"""Rendering a HyperFrames film with `spliced film render` (film.py hf_render): the HyperFrames command line run in
the film's folder, quiet, film.json compiled first when it changed, a beat as a window of the film, and the same
sidecar a Remotion render has, so Build and `film status` read both alike. A stand-in for the CLI records what it was
asked and writes the video; tests/test_hf.py's Lint (with HYPERFRAMES_CLI set) runs the real one."""
import json, os, subprocess, sys, time, unittest

import support

STAND_IN = r"""#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
with open(os.environ["HF_LOG"], "a") as f:
    f.write(json.dumps({"args": args, "cwd": os.getcwd(), "quiet": os.environ.get("HYPERFRAMES_NO_TELEMETRY")}) + "\n")
fails = os.environ.get("HF_FAILS")   # a file holding how many runs fail before one works (media that didn't load)
if fails and int(open(fails).read() or 0) > 0:
    n = int(open(fails).read())
    open(fails, "w").write(str(n - 1))
    print("[FrameCapture:media_load_failed] image media failed to load before capture", file=sys.stderr)
    sys.exit(1)
out = args[args.index("-o") + 1]
if "--batch" in args:
    rows = json.load(open(args[args.index("--batch") + 1]))
    bad = [i for i, r in enumerate(rows) if r.get("picture") == "missing.png"]
    for i, _ in enumerate(rows):   # (as HyperFrames does: a row that fails is in the manifest, may leave a part of its video, and the batch ends well)
        if i in bad and i % 2:
            continue
        p = out.replace("{index}", str(i))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(b"\0" * 64)
    json.dump({"rows": [{"outputPath": out.replace("{index}", str(i)), "status": "failed" if i in bad else "completed"} for i in range(len(rows))]}, open(os.path.join(os.path.dirname(out), "manifest.json"), "w"))
else:
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "wb").write(b"\0" * 64)
print("Render complete")
"""


class HyperFramesRender(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.bin = os.path.join(os.path.dirname(self.root), "hyperframes")
        with open(self.bin, "w") as f:
            f.write(STAND_IN)
        os.chmod(self.bin, 0o755)
        self.log = os.path.join(os.path.dirname(self.root), "hf.log")
        self.film = os.path.join(self.root, "videos", "teaser")
        r = self.cli("film", "specimen", "teaser")
        self.assertEqual(r.returncode, 0, r.stderr)

    def cli(self, *args, fails=0):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_", "HYPERFRAMES_"))}
        counter = os.path.join(os.path.dirname(self.root), "fails")
        with open(counter, "w") as f:
            f.write(str(fails))
        return subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, *args], capture_output=True, text=True,
                              env={**env, "SPLICED_OFFLINE": "1", "HYPERFRAMES_CLI": self.bin, "HF_LOG": self.log, "HF_FAILS": counter}, timeout=120)

    def test_a_render_whose_media_didnt_load_runs_once_more_and_never_ships_broken(self):
        r = self.cli("film", "render", "teaser", fails=1)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len(self.asked()), 2, "the stopped render ran once more")
        self.assertTrue(all("--no-best-effort" in c["args"] for c in self.asked()), "a frame with a picture missing fails the render")
        self.assertIn("trying once more", r.stdout)
        r = self.cli("film", "render", "teaser", fails=2)
        self.assertNotEqual(r.returncode, 0, "twice is a real problem: said, not hidden")
        self.assertIn("render failed", r.stdout + r.stderr)

    def asked(self):
        with open(self.log) as f:
            return [json.loads(l) for l in f if l.strip()]

    def made_apart(self, call, out):
        """The render was made in a new folder outside the project, then put in its place; nothing is left of the folder."""
        flag, to = call["args"][-2:]
        d, name = os.path.split(to)
        self.assertEqual((flag, name, d.startswith(os.path.realpath(self.root))), ("-o", os.path.basename(out), False))
        self.assertRegex(d, r"/[Ss]pliced/rooms/\d+-[^/]+$")
        self.assertTrue(os.path.isfile(out) and not os.path.exists(d))

    def test_a_render_is_a_file_of_its_own(self):
        renders, theirs = os.path.join(self.film, "renders"), os.path.join(os.path.dirname(self.root), "theirs")
        os.makedirs(renders, exist_ok=True)
        os.symlink(theirs, os.path.join(renders, "teaser-v1-stat.mp4"))
        os.symlink(os.path.dirname(theirs), os.path.join(renders, "teaser-batch-1"))
        r = self.cli("film", "render", "teaser", "--beat", "stat")
        self.assertFalse(os.path.exists(theirs))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("teaser-v1-stat.mp4 leads outside this project", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        rows = os.path.join(os.path.dirname(self.root), "rows.json")
        with open(rows, "w") as f:
            json.dump([{}], f)
        r = self.cli("film", "render", "teaser", "--batch", rows)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(sorted(os.listdir(os.path.join(renders, "teaser-batch-2"))), ["0.mp4", "manifest.json"])
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(theirs), "0.mp4")))

    def test_a_beat_renders_as_a_window_with_a_sidecar_build_reads(self):
        r = self.cli("film", "render", "teaser", "--beat", "stat", "--pad", "0", "--note", "the count")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        call = self.asked()[-1]
        out = os.path.join(self.film, "renders", "teaser-v1-stat.mp4")
        self.assertEqual(call["args"][:-2], ["render", ".", "--quality", "draft", "--no-best-effort", "--start", "6", "--end", "9"])
        self.made_apart(call, out)
        self.assertEqual(os.path.realpath(call["cwd"]), os.path.realpath(self.film), "run in the film's folder")
        self.assertEqual(call["quiet"], "1", "no telemetry")
        with open(out[:-4] + ".json") as f:
            side = json.load(f)
        for k, v in (("slug", "teaser"), ("version", 1), ("file", "videos/teaser/renders/teaser-v1-stat.mp4"), ("beat", "stat"), ("span", [6, 9]),
                     ("fps", 30), ("note", "the count"), ("quality", "draft")):
            self.assertEqual(side[k], v, k)
        self.assertEqual(side["beats"]["stat"], [6, 9])
        self.assertTrue({"created", "git"} <= set(side))
        st = self.cli("film", "status", "teaser").stdout
        self.assertIn("teaser-v1-stat.mp4", st)
        p = json.loads(subprocess.run([sys.executable, "-c", "import json, film; print(json.dumps(film.production('teaser')))"], cwd=support.TOOLS,
                                      capture_output=True, text=True, env={**os.environ, "SPLICED_PROJECT": self.root}).stdout)
        self.assertEqual((p["renders"][0]["span"], p["renders"][0]["offset"], p["renders"][0]["note"]), ([6, 9], 6, "the count"), "Build sees where the render sits in the film")

    def test_a_changed_film_json_is_compiled_first_and_versions_count_up(self):
        self.assertEqual(self.cli("film", "render", "teaser").returncode, 0)
        spec_p, idx = os.path.join(self.film, "film.json"), os.path.join(self.film, "index.html")
        with open(spec_p) as f:
            spec = json.load(f)
        spec["title"] = "Teaser, retitled"
        with open(spec_p, "w") as f:
            json.dump(spec, f)
        later = time.time() + 5
        os.utime(spec_p, (later, later))
        r = self.cli("film", "render", "teaser", "--quality", "delivery", "--variables", '{"saving": 77}', "--fixes", "stat", "--done", "counted again")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("film.json changed, compiling first", r.stdout)
        with open(idx) as f:
            self.assertIn("<title>Teaser, retitled</title>", f.read())
        args = self.asked()[-1]["args"]
        self.assertEqual(args[:-2], ["render", ".", "--quality", "delivery", "--no-best-effort", "--variables", '{"saving": 77}'])
        self.made_apart(self.asked()[-1], os.path.join(self.film, "renders", "teaser-v2.mp4"))
        with open(os.path.join(self.film, "renders", "teaser-v2.json")) as f:
            side = json.load(f)
        self.assertEqual((side["version"], side["variables"], side["span"][0], side["beat"]), (2, {"saving": 77}, 0.0, None))
        self.assertIn("Closed 1 note as done in teaser-v2: stat", r.stdout)
        self.assertNotEqual(self.cli("film", "render", "teaser", "--variables", "[1]").returncode, 0, "variables are an object")

    def test_a_batch_renders_one_video_per_row_into_its_own_folder(self):
        rows = os.path.join(os.path.dirname(self.root), "rows.json")
        with open(rows, "w") as f:
            json.dump([{"merchant": "Acme"}, {"merchant": "Globex"}], f)
        r = self.cli("film", "render", "teaser", "--batch", rows)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        args = self.asked()[-1]["args"]
        made = args[args.index("-o") + 1]
        self.assertEqual((os.path.basename(made), os.path.exists(os.path.dirname(made))), ("{index}.mp4", False))
        with open(os.path.join(self.film, "renders", "teaser-batch-1", "manifest.json")) as f:
            self.assertEqual([x["outputPath"] for x in json.load(f)["rows"]], [os.path.join(self.film, "renders", "teaser-batch-1", f"{i}.mp4") for i in (0, 1)])
        self.assertEqual(sorted(os.listdir(os.path.join(self.film, "renders", "teaser-batch-1"))), ["0.mp4", "1.mp4", "manifest.json"])
        self.assertIn("videos/teaser/renders/teaser-batch-1/  (2 videos", r.stdout)
        self.cli("film", "render", "teaser", "--batch", rows)
        self.assertTrue(os.path.isdir(os.path.join(self.film, "renders", "teaser-batch-2")), "the next batch gets the next folder")

    def batch(self, *pictures, args=(), fails=0):
        rows = os.path.join(os.path.dirname(self.root), "rows.json")
        with open(rows, "w") as f:
            json.dump([{"picture": p} for p in pictures], f)
        r = self.cli("film", "render", "teaser", "--batch", rows, *args, fails=fails)
        return r, (r.stdout + r.stderr).strip().splitlines()[-1]

    def test_a_batch_with_a_row_that_failed_ends_as_failed_and_names_it(self):
        renders, bad = os.path.join(self.film, "renders"), "missing.png"
        r, last = self.batch("a.png", bad, bad, "b.png")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertEqual(last, "2 of 4 rows made no video: rows 1, 2 (counted from 0, as the videos are named). The other 2 are in videos/teaser/renders/teaser-batch-1/, with a manifest.json that says why")
        self.assertEqual(sorted(os.listdir(os.path.join(renders, "teaser-batch-1"))), ["0.mp4", "3.mp4", "manifest.json"], "the good rows stay; a part of a failed one doesn't")
        self.assertEqual(len(self.asked()), 1, "the rows that worked aren't rendered again")
        r, last = self.batch(bad, bad, bad)
        self.assertEqual((r.returncode, last), (1, "none of the 3 rows made a video. videos/teaser/renders/teaser-batch-2/manifest.json says why"))
        self.assertEqual(os.listdir(os.path.join(renders, "teaser-batch-2")), ["manifest.json"])
        r, last = self.batch(bad)
        self.assertEqual((r.returncode, last), (1, "the batch's one row made no video. videos/teaser/renders/teaser-batch-3/manifest.json says why"))
        r, last = self.batch("a.png", *[bad] * 12)
        self.assertIn("12 of 13 rows made no video: rows 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 and 2 more (", last)
        r, last = self.batch("a.png", "b.png", fails=2)
        self.assertEqual((r.returncode, last), (1, "none of the 2 rows made a video"), "a batch that never started")

    def test_a_background_batch_with_a_failed_row_is_a_failed_job(self):
        r, _ = self.batch("a.png", "missing.png", args=("--background",))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for _ in range(300):
            r = self.cli("film", "render-status", "teaser")
            if "still rendering" not in r.stdout:
                break
            time.sleep(0.1)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("failed (exit 1)", r.stdout)
        self.assertTrue(r.stdout.strip().splitlines()[-1].startswith("1 of 2 rows made no video: row 1 ("), r.stdout)

    def test_what_a_killed_render_left_is_no_render(self):
        r = self.cli("film", "render", "teaser")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        left = ".spliced-" + "a" * 16
        for p in (("renders", left + ".part.mp4"), ("renders", left, "teaser-v9.mp4"), ("assets", left + ".mp4"), ("assets", left, "b.mp4")):
            p = os.path.join(self.film, *p)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(b"0" * 64)
        code = "import json, film; print(json.dumps([film.production('teaser'), film.assets('teaser'), film.library_assets()], default=str))"
        env = {k: v for k, v in os.environ.items() if not k.startswith("SPLICED_")}
        r = subprocess.run([sys.executable, "-c", code], env={**env, "SPLICED_PROJECT": self.root, "PYTHONPATH": support.TOOLS}, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        self.assertIn("teaser-v1.mp4", r.stdout)
        self.assertNotIn(left, r.stdout)

    def test_in_the_background_like_a_remotion_film(self):
        r = self.cli("film", "render", "teaser", "--beat", "1", "--background")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("rendering in the background", r.stdout)
        for _ in range(200):
            st = self.cli("film", "render-status", "teaser")
            if "still rendering" not in st.stdout and "no background render has been started" not in st.stdout:   # (the render writes its status once it starts)
                break
            time.sleep(0.2)
        self.assertIn("finished", st.stdout, st.stdout + st.stderr)
        self.assertTrue(os.path.isfile(os.path.join(self.film, "renders", "teaser-v1-open.mp4")))

    def test_a_renders_record_cant_show_another_file(self):
        """The log a background render's record names is read only from its own folder, as a plain file: the record is in
        the project, and the app and the connector show what the log says."""
        r = self.cli("film", "render", "teaser", "--background")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for _ in range(200):
            st = self.cli("film", "render-status", "teaser")
            if "finished" in st.stdout:
                break
            time.sleep(0.2)
        secret = os.path.join(os.path.dirname(self.root), "id")
        with open(secret, "w") as f:
            f.write("a secret key\n")
        jobs = os.path.join(self.root, ".cache", "renders")
        record = os.path.join(jobs, "teaser.json")
        with open(record) as f:
            j = json.load(f)
        os.symlink(secret, os.path.join(jobs, "teaser-link.log"))
        for log in (secret, os.path.relpath(secret, self.root), ".cache/renders/teaser-link.log"):
            with open(record, "w") as f:
                json.dump({**j, "log": log}, f)
            st = self.cli("film", "render-status", "teaser")
            self.assertNotIn("a secret key", st.stdout, log)
            code = "import film; print(film.render_progress('teaser'))"
            env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_", "HYPERFRAMES_"))}
            got = subprocess.run([sys.executable, "-c", code], cwd=self.root, capture_output=True, text=True, timeout=60,
                                 env={**env, "SPLICED_OFFLINE": "1", "SPLICED_PROJECT": self.root, "PYTHONPATH": support.TOOLS})
            self.assertEqual(got.returncode, 0, got.stderr)
            self.assertNotIn("a secret key", got.stdout + got.stderr, log)

    def test_a_film_that_isnt_there_is_said_plainly(self):
        r = self.cli("film", "render", "nope")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no film called nope", r.stderr)


if __name__ == "__main__":
    unittest.main()

"""How the AI sees motion (strip.py, `film strip`, `film sheet --beat`) and the looks at each scene beside its reference
before it is ready for review (film.py), on clips made here whose stillness is known."""
import json, os, re, shutil, subprocess, sys, threading, unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

import support


def clip(path, moves, dur=4.0, size="640x360", colour="orange", y="120", crf="23"):
    """A clip of a box that crosses a dark stage while `moves` (an ffmpeg expression of t, 0 to 1) grows, and stands when it doesn't."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=0x15171c:s={size}:r=24:d={dur}", "-f", "lavfi", "-i", f"color={colour}:s=120x80:r=24:d={dur}",
                    "-filter_complex", f"[0][1]overlay=x='20+400*({moves})':y='{y}':eval=frame,format=yuv420p", "-c:v", "libx264", "-crf", crf, path], check=True, timeout=60)


class SameFrameAtOnce(unittest.TestCase):
    def test_many_grabs_of_one_frame_each_get_it(self):
        # two scenes that borrow the same reference ask for the same frames at the same moment. Here every grab has
        # written its frame before any of them puts it in place, so a file they share is gone for all but one
        import film
        n = 8
        root = support.project(self)
        video, all_written = os.path.join(root, "a.mp4"), threading.Barrier(n, timeout=20)
        with open(video, "wb") as f:
            f.write(b"a video")

        def grab(cmd, **kw):
            with open(cmd[-1], "wb") as f:
                f.write(b"a frame")
            all_written.wait()
        with mock.patch.object(film, "CACHE", os.path.join(root, "frames")), mock.patch.object(film.subprocess, "run", grab), ThreadPoolExecutor(n) as ex:
            got = [j.exception() or j.result() for j in [ex.submit(film.frame_jpg, video, 1.0) for _ in range(n)]]
        self.assertEqual([x for x in got if not isinstance(x, str)], [], "a grab lost its frame to another")
        self.assertEqual(os.listdir(os.path.join(root, "frames")), [os.path.basename(got[0])], "one frame kept, nothing left over")


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("uv"), "needs ffmpeg, and uv for the picture tools")
class Strips(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.film = os.path.join(self.root, "remotion", "src", "films", "demo")
        # the reference: two scenes, the first moving for its first half, the second all the way
        clip(os.path.join(self.root, "reference", "demo-one.mp4"), "if(lt(t,2), min(t,1), (t-2)/2)")
        sb = self.storyboard()
        for b, ref in zip(sb["beats"], ("demo-one/s01", "demo-one/s02", "demo-one/s01")):
            b.update(status="todo", refs=[ref])
        self.write(sb)
        self.render(1)

    def storyboard(self):
        with open(os.path.join(self.film, "storyboard.json")) as f:
            return json.load(f)

    def write(self, sb):
        with open(os.path.join(self.film, "storyboard.json"), "w") as f:
            json.dump(sb, f)

    def render(self, v, changed=(), crf="23"):
        """A render of ours, as `film render` leaves one: beats of 2 s each, only the first of them moving. In the beats
        `changed` names, the box sits lower."""
        at = {"hook": 0, "demo": 2, "end-card": 4}
        out = os.path.join(self.root, "remotion", "out", f"demo-v{v}.mp4")
        clip(out, "min(t/2,1)", dur=6.0, colour="teal", crf=crf, y="120" + "".join(f"+40*gte(t,{at[b]})*lt(t,{at[b] + 2})" for b in changed))
        with open(out[:-4] + ".json", "w") as f:
            json.dump({"slug": "demo", "version": v, "beat": None, "span": [0.0, 6.0], "beats": {"hook": [0, 2], "demo": [2, 4], "end-card": [4, 6]}}, f)
        os.utime(out, (2_000_000_000 + v, 2_000_000_000 + v))

    def cli(self, *args, path=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, *args],
                           env={**env, "SPLICED_OFFLINE": "1", **({"PATH": path} if path else {})}, capture_output=True, text=True, cwd=support.REPO, timeout=180)
        return r.returncode, r.stdout + r.stderr

    def after_render(self, v):
        """What `film render` prints once render v is made (the rendering itself needs Remotion)."""
        with open(os.path.join(support.TOOLS, "film.py")) as f:
            head = f.read().split('"""', 1)[0]
        script = os.path.join(self.root, "after.py")
        with open(script, "w") as f:
            f.write(head + f"import sys; sys.path.insert(0, {support.TOOLS!r}); import film\nprint(chr(10).join(film.compare_lines('demo', 'demo-v{v}.mp4')))\n")
        env = {k: x for k, x in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        r = subprocess.run(["uv", "run", "-q", script], env={**env, "SPLICED_PROJECT": self.root}, capture_output=True, text=True, timeout=180)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def pictured(self, v):
        """The scenes the end of render v hands over a picture of."""
        return re.findall(rf"^  ([\w-]+): \.cache/strips/demo/demo-v{v}-\1\.jpg", self.after_render(v), re.M)

    def gaps(self, beat, *said, render=None, status="wip"):
        return self.cli("film", "mark", "demo", beat, status, *(["--render", render] if render else []), "--gaps", *said)

    def measured(self, name):
        with open(os.path.join(self.root, ".cache", "strips", name + ".json")) as f:
            return json.load(f)

    def test_the_frames_are_spread_over_the_scene_in_order(self):
        sys.path.insert(0, support.TOOLS)
        import strip
        for dur, n in ((0.8, 12), (4, 12), (6, 12), (7, 14), (8, 16), (30, 16)):
            self.assertEqual(strip.count(dur), n)
            ts = strip.times(10, 10 + dur, n)
            self.assertEqual((len(ts), ts), (n, sorted(set(ts))), "each frame later than the one before")
            self.assertTrue(10 < ts[0] <= 10.05 and 10 + dur - 0.06 <= ts[-1] < 10 + dur, "from the scene's first frame to its last, never a neighbour's")

    def test_a_reference_scene_says_when_it_moves_and_when_it_stands_still(self):
        code, out = self.cli("film", "strip", "demo-one/s01")
        self.assertEqual(code, 0, out)
        m = self.measured("demo-one--s01")["motion"]
        self.assertAlmostEqual(m["still"], 0.5, delta=0.06, msg="it moves for 1 of its 2 seconds")
        self.assertEqual((len(m["moves"]), len(m["stills"])), (1, 1))
        self.assertAlmostEqual(m["stills"][0][0], 1.0, delta=0.15)
        self.assertRegex(out, r"still \d+% of it\. Moves 0\.0-[\d.]+ s\. Stands still [\d.]+-2\.0 s\.")
        self.assertIn(".cache/strips/demo-one--s01.jpg", out)
        self.cli("film", "strip", "demo-one/s02")
        self.assertEqual(self.measured("demo-one--s02")["motion"]["still"], 0, "a scene that never rests")
        code, out = self.cli("board", "scene", "demo-one/s01")
        self.assertIn("demo-one--s01.jpg", out, "reading a scene gives its strip")
        self.assertIn("Stands still", out)

    def test_ours_goes_under_its_reference(self):
        code, out = self.cli("film", "sheet", "demo", "--beat", "demo")
        self.assertEqual(code, 0, out)
        got = self.measured("demo/demo-v1-demo")
        self.assertEqual((got["refs"], [m["still"] for m in got["references"]], got["ours"]["still"]), (["demo-one/s02"], [0], 1))
        self.assertIn("ours 2.0 s, still 100%; reference 2.0 s, still 0%", out)
        code, out = self.cli("film", "strip", "demo", "hook")
        self.assertRegex(out, r"still 0% of it\. Moves 0\.0-2\.0 s\. Never stands still\.")

    def test_a_film_that_is_not_here_gives_its_kept_stills(self):
        os.remove(os.path.join(self.root, "reference", "demo-one.mp4"))
        code, out = self.cli("film", "strip", "demo-one/s01")
        self.assertEqual(code, 0, out)
        self.assertIn("kept stills", out)

    def test_a_reference_with_nothing_of_it_here_never_blocks_a_scene(self):
        os.remove(os.path.join(self.root, "reference", "demo-one.mp4"))
        shutil.rmtree(os.path.join(self.root, "library", "references", "demo-one", "scenes"))
        self.assertEqual(self.pictured(1), [])
        self.assertEqual(self.cli("film", "mark", "demo", "demo", "review")[0], 0)

    def test_every_render_pictures_every_scene_that_changed(self):
        ids = ["hook", "demo", "end-card"]
        code, out = self.cli("film", "context", "demo")
        self.assertNotIn("How the borrowed scenes move", out, "it is rendered: the comparison is next")
        self.assertEqual(self.pictured(1), ids, "none has a picture yet")
        for i in ids:
            self.assertTrue(os.path.isfile(os.path.join(self.root, ".cache", "strips", "demo", f"demo-v1-{i}.jpg")))
            self.assertEqual(self.gaps(i, "none")[0], 0)
        self.render(2, crf="30")
        said = self.after_render(2)
        self.assertNotIn(".cache/strips", said, "encoded another way, and nothing in it changed")
        self.assertIn("mark each review: hook, demo, end-card.", said)
        for v, changed in ((3, ["demo"]), (4, []), (5, ["demo"]), (6, ["hook"])):   # (4 and 6 put demo back where it was: a change too)
            self.render(v, changed)
            self.assertEqual(self.pictured(v), {6: ["hook", "demo"]}.get(v, ["demo"]), f"render {v}: however often it was compared before")

    def test_a_scene_is_ready_once_compared_since_its_last_change(self):
        code, out = self.cli("film", "mark", "demo", "demo", "review")
        self.assertEqual((code, "was never compared" in out), (1, True), out)
        self.after_render(1)
        code, out = self.gaps("demo", "The box is teal", "It stops early")   # (two, not three)
        self.assertEqual((code, "2 gaps kept for demo-v1.mp4" in out), (0, True), out)
        self.assertIn("kept already", self.gaps("demo", "Another")[1])
        self.render(2, ["demo"])
        code, out = self.cli("film", "mark", "demo", "demo", "review")
        self.assertEqual((code, "changed since it was compared" in out), (1, True), out)
        self.after_render(2)
        code, out = self.gaps("demo", "none", status="review")
        self.assertEqual((code, "it matches its reference in demo-v2.mp4" in out), (0, True), out)
        looks = self.storyboard()["beats"][1]["compared"]
        self.assertEqual([(x["render"], x["refs"], x["gaps"], x["still"], x["ref_still"]) for x in looks],
                         [("demo-v1.mp4", ["demo-one/s02"], ["The box is teal", "It stops early"], 1, 0), ("demo-v2.mp4", ["demo-one/s02"], [], 1, 0)])
        self.assertIn("compared with its reference in demo-v2.mp4: it matches", self.cli("film", "status", "demo")[1])

    def test_what_differs_is_kept_for_the_render_it_was_seen_in(self):
        self.assertIn("no picture of demo beside its reference was made yet", self.gaps("demo", "One")[1])
        self.after_render(1)
        self.render(2, ["demo"])
        code, out = self.gaps("demo", "One")   # v2 is there, and no picture was made of it
        self.assertIn("1 gap kept for demo-v1.mp4", out)
        self.after_render(2)
        self.render(3)
        self.after_render(3)
        code, out = self.gaps("demo", "Two")
        self.assertEqual((code, "pictures of demo-v3, demo-v2: add --render" in out), (1, True), out)
        self.assertIn("1 gap kept for demo-v2.mp4", self.gaps("demo", "Two", render="demo-v2")[1])
        self.assertIn("changed since it was compared", self.cli("film", "mark", "demo", "demo", "review")[1], "v2 was compared, v3 wasn't")

    def test_an_empty_gap_is_not_a_match(self):
        self.after_render(1)
        for said in ([""], ["  "], ["It stops early", ""]):
            code, out = self.gaps("demo", *said, status="review")
            self.assertEqual((code, "write none when the scene matches" in out, "Traceback" in out), (1, True, False), out)
        self.assertFalse(self.storyboard()["beats"][1].get("compared"), "nothing is kept")

    def test_two_references_are_both_shown(self):
        sb = self.storyboard()
        sb["beats"][1]["refs"] = ["demo-one/s02"]
        self.write(sb)
        self.after_render(1)
        self.gaps("demo", "none")
        sb = self.storyboard()
        sb["beats"][1]["refs"] = ["demo-one/s02", "demo-one/s01"]
        self.write(sb)
        self.render(2)
        self.assertIn("demo", self.pictured(2), "the same scene, beside one more")
        got = self.measured("demo/demo-v2-demo")
        self.assertEqual((got["refs"], got["references"][0]["still"]), (["demo-one/s02", "demo-one/s01"], 0))
        self.assertAlmostEqual(got["references"][1]["still"], 0.5, delta=0.06)
        self.assertIn("changed since it was compared", self.cli("film", "mark", "demo", "demo", "review")[1])
        self.assertEqual(self.gaps("demo", "none", status="review")[0], 0)

    def test_an_ai_without_a_shell_gets_the_same_pictures(self):
        calls = [("library_scene", {"scene": "demo-one/s01"}), ("film_sheet", {"film": "demo", "beat": "demo"}),
                 ("film_mark", {"film": "demo", "beat": "demo", "status": "review"}), ("film_mark", {"film": "demo", "beat": "demo", "status": "wip", "gaps": ["One", "Two", "Three"]})]
        sent = "".join(json.dumps({"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": n, "arguments": a}}) + "\n" for i, (n, a) in enumerate(calls))
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "mcp"], input=sent, env={**env, "SPLICED_OFFLINE": "1"},
                           capture_output=True, text=True, timeout=180)
        got = {m["id"]: m["result"] for m in map(json.loads, r.stdout.splitlines())}
        for i in (0, 1):
            self.assertEqual([c["type"] for c in got[i]["content"]], ["text", "image"], got[i]["content"][0])
        self.assertIn("Stands still", got[0]["content"][0]["text"])
        self.assertTrue(got[2]["isError"])
        self.assertFalse(got[3]["isError"], got[3])
        self.assertEqual(self.storyboard()["beats"][1]["compared"][0]["gaps"], ["One", "Two", "Three"])

    def test_no_reference_or_a_note_of_the_persons_never_holds_a_scene_up(self):
        sb = self.storyboard()
        sb["beats"][0]["refs"] = []
        sb["beats"][1]["review"] = "Bigger type"
        self.write(sb)
        self.assertEqual(self.pictured(1), ["demo", "end-card"])
        self.assertRegex(self.after_render(1), r"  demo: .*The person's note or lock leads here")
        self.assertEqual(self.cli("film", "mark", "demo", "hook", "review")[0], 0)
        self.assertEqual(self.cli("film", "mark", "demo", "demo", "review", "--done", "Bigger")[0], 0)

    def test_a_locked_scene_and_one_with_a_pinned_note_are_never_held_up(self):
        sb = self.storyboard()
        sb["beats"][0]["status"] = "approved"
        sb["pins"] = [{"id": "n1", "t": 2.5, "beat": "demo", "render": "demo-v1.mp4", "note": "The box is late", "by": "person", "at": "2026-01-01", "status": "open"}]
        self.write(sb)
        self.assertEqual(len(re.findall("note or lock leads here", self.after_render(1))), 2)
        self.assertEqual(self.cli("film", "mark", "demo", "demo", "review")[0], 0)
        got = self.film_py("lib, p = film.library(), film.production('demo')\nout = {b['id']: film.next_look(p, b, lib) for b in p['beats']}\n"
                           "hook = p['beats'][0]\nout['locked only'] = film.next_look(p, {**hook, 'passed': False}, lib)\nout['unlocked'] = film.next_look(p, {**hook, 'passed': False, 'locked': False}, lib)")
        self.assertEqual(got, {"hook": None, "demo": None, "end-card": "look", "locked only": None, "unlocked": "look"})

    def film_py(self, code):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        r = subprocess.run([sys.executable, "-c", f"import json, sys; sys.path.insert(0, {support.TOOLS!r}); import film\n{code}\nprint(json.dumps(out))"],
                           env={**env, "SPLICED_PROJECT": self.root}, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def never_held_up(self, beat, path=None):
        """A scene no picture can be made of: nothing asks for a look, naming gaps answers in a sentence, and it goes to review."""
        code, out = self.cli("film", "context", "demo", path=path)
        self.assertEqual((code, "Traceback" in out, "no picture" in out), (0, False, False), out[-600:])
        code, out = self.cli("film", "mark", "demo", beat, "wip", "--gaps", "One", "Two", "Three", path=path)
        self.assertEqual((code, "Traceback" in out), (1, False), out)
        self.assertIn("no picture can be made of the scene it borrows. Mark it review when it is done", out)
        code, out = self.cli("film", "mark", "demo", beat, "review", path=path)
        self.assertEqual(code, 0, out)

    def test_a_reference_that_cant_be_read_never_blocks_a_scene(self):
        with open(os.path.join(self.root, "reference", "demo-one.mp4"), "wb") as f:
            f.write(b"not a video" * 500)
        self.assertIn("demo", self.pictured(1), "its kept stills still show it")
        shutil.rmtree(os.path.join(self.root, "library", "references", "demo-one", "scenes"))
        self.assertEqual(self.pictured(1), [])
        self.never_held_up("demo")

    def test_an_uploaded_still_is_a_reference_too(self):
        sb = self.storyboard()
        sb["beats"][1]["refs"] = ["uploads/f1x7u0"]
        self.write(sb)
        self.assertIn("demo", self.pictured(1))

    def test_a_kept_still_gives_its_frame(self):
        # what the library keeps of a film is JPEGs, and ffmpeg gives nothing of one when told to seek, even to 0
        # (a PNG or a flat colour survives it, so this is a real one)
        import film
        still = os.path.join(self.root, "library", "references", "demo-one", "scenes", "s01.jpg")
        with mock.patch.object(film, "CACHE", os.path.join(self.root, "frames")):
            self.assertTrue(film.frame_jpg(still, 0))

    def test_no_ffmpeg_never_blocks_a_scene(self):
        self.cli("film", "strip", "demo-one/s02")   # (frames kept from when it was here don't bring the look back)
        bare = os.path.join(os.path.dirname(self.root), "bare")   # the programs a command needs, and no ffmpeg
        os.makedirs(bare)
        for n in ("uv", "git", "python3"):
            if shutil.which(n):
                os.symlink(shutil.which(n), os.path.join(bare, n))
        path = os.pathsep.join([bare, "/usr/bin", "/bin"])
        if shutil.which("ffmpeg", path=path):
            path = bare
        self.never_held_up("demo", path)
        for what in (("sheet", "demo", "--beat", "demo"), ("strip", "demo", "demo")):
            code, out = self.cli("film", *what, path=path)
            self.assertEqual((code, "Traceback" in out, "ffmpeg" in out), (1, False, True), out)

    def test_before_a_scene_is_built_its_reference_comes_in_motion(self):
        os.remove(os.path.join(self.root, "remotion", "out", "demo-v1.mp4"))
        code, out = self.cli("film", "context", "demo")
        self.assertEqual(code, 0, out)
        self.assertEqual(re.findall(r"^  ([\w-]+): demo-one/s0\d  \.cache/strips/demo-one--s0\d\.jpg  2\.0 s, still \d+%", out, re.M), ["hook", "demo", "end-card"], out[-900:])


if __name__ == "__main__":
    unittest.main()

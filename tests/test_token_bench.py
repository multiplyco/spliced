"""The token benchmark (scripts/token_bench.py): what it counts from a session's stream, and when a film counts as made.
A recorded stream stands in for a live session; nothing here runs an agent or spends a token."""
import importlib.util, json, os, shutil, subprocess, tempfile, unittest

import support

spec = importlib.util.spec_from_file_location("token_bench", os.path.join(support.REPO, "scripts", "token_bench.py"))
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)

STREAM = os.path.join(support.HERE, "token_bench_stream.jsonl")


def parsed():
    with open(STREAM) as f:
        return bench.parse_stream(f)


class Stream(unittest.TestCase):
    def test_the_result_totals_count_every_model_the_session_used(self):
        s = parsed()
        self.assertEqual(s["tokens_source"], "result")
        self.assertEqual(s["tokens"], {"input": 906, "output": 320, "cache_creation": 11900, "cache_read": 82300, "total": 95426})
        self.assertEqual(s["models"], ["claude-haiku-5-5", "claude-opus-5-5"])
        self.assertEqual((s["model"], s["cost_usd"], s["turns"], s["api_seconds"]), ("claude-opus-5-5", 0.4321, 4, 42.0))

    def test_a_message_split_over_several_events_is_counted_once(self):
        s = parsed()
        self.assertEqual(s["api_calls"], 5)
        self.assertEqual(s["stream_tokens"], {"input": 8, "output": 310, "cache_creation": 11900, "cache_read": 82300, "total": 94518})

    def test_what_the_session_did_is_kept(self):
        s = parsed()
        self.assertEqual(s["tools"], {"Skill": 1, "Read": 1, "Bash": 2})
        self.assertEqual(s["tool_calls"], 4)
        self.assertEqual(s["skills_used"], ["hyperframes"])
        self.assertEqual(s["tool_errors"], ["File does not exist."])
        self.assertTrue(s["files_read"][0].endswith("references/gone.md"))
        self.assertEqual(s["hyperframes_unpinned"], ["npx hyperframes lint"])
        self.assertEqual(s["telemetry_sent"], [])
        self.assertEqual(s["tool_result_chars"], 72)
        self.assertEqual(s["bad_lines"], 1)
        self.assertTrue(s["finished"])
        self.assertFalse(s["is_error"])

    def test_a_session_stopped_before_its_result_keeps_the_tokens_so_far(self):
        with open(STREAM) as f:
            lines = [l for l in f if '"type": "result"' not in l]
        s = bench.parse_stream(lines)
        self.assertFalse(s["finished"])
        self.assertEqual(s["tokens_source"], "stream")
        self.assertEqual(s["tokens"]["total"], 94518)
        self.assertEqual(s["turns"], 4)   # the main thread's messages; the subagent's is not a turn
        self.assertIsNone(s["cost_usd"])


class Render(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="token-bench-test-")
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.path = os.path.join(self.dir, "out.mp4")

    def film(self, data=b"\0" * 64):
        with open(self.path, "wb") as f:
            f.write(data)

    def test_no_film(self):
        r = bench.check_render(self.path, 30, probe=lambda p: 30.0)
        self.assertEqual((r["rendered"], r["why"]), (False, "no out.mp4"))

    def test_an_empty_film(self):
        self.film(b"")
        self.assertFalse(bench.check_render(self.path, 30, probe=lambda p: 30.0)["rendered"])

    def test_a_film_ffprobe_cannot_read(self):
        self.film()
        self.assertFalse(bench.check_render(self.path, 30, probe=lambda p: None)["rendered"])

    def test_the_length_must_be_within_a_fifth_of_the_brief(self):
        self.film()
        for seconds, ok in ((30.0, True), (24.0, True), (36.0, True), (23.9, False), (36.1, False), (12.0, False)):
            self.assertEqual(bench.check_render(self.path, 30, probe=lambda p: seconds)["rendered"], ok, seconds)

    def test_a_real_film_is_measured_by_ffprobe(self):
        if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
            self.skipTest("ffmpeg is not installed")
        import subprocess
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=64x64:d=2", "-y", self.path], check=True)
        r = bench.check_render(self.path, 2)
        self.assertTrue(r["rendered"], r)
        self.assertAlmostEqual(r["seconds"], 2.0, delta=0.2)


class Setup(unittest.TestCase):
    def test_only_the_hyperframes_skills_are_linked_into_the_scratch_folder(self):
        root = tempfile.mkdtemp(prefix="token-bench-test-")
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        skills, scratch = os.path.join(root, "skills"), os.path.join(root, "scratch")
        for name, text in (("hyperframes", "Read first to make a video with HyperFrames."),
                           ("general-video", "Author a HyperFrames composition."),
                           ("copywriting", "Write copy. Tools such as Hyperframes exist."), ("empty", None)):
            os.makedirs(os.path.join(skills, name))
            if text:
                with open(os.path.join(skills, name, "SKILL.md"), "w") as f:
                    f.write(text)
        os.makedirs(scratch)
        self.assertEqual(bench.setup_upstream(scratch, skills), ["general-video", "hyperframes"])
        linked = os.path.join(scratch, ".claude", "skills")
        self.assertEqual(sorted(os.listdir(linked)), ["general-video", "hyperframes"])
        self.assertTrue(os.path.islink(os.path.join(linked, "hyperframes")))

    def test_the_prompt_asks_for_a_draft_render_no_questions_and_no_usage_note(self):
        briefs = bench.load_briefs()
        self.assertEqual(set(briefs), {"teaser", "explainer", "social"})
        for name, b in briefs.items():
            self.assertFalse(support.named(json.dumps(b)), name)
            self.assertNotIn(chr(0x2014), b["brief"])   # no em dash in copy
            p = bench.prompt(b)
            for words in ("ask no questions", "draft quality", "`out.mp4`", "usage note is no", "npx hyperframes@0.10.0",
                          f"{b['seconds']} seconds"):
                self.assertIn(words, p, name)
        self.assertEqual(sorted(b["format"] for b in briefs.values()), ["16:9", "16:9", "9:16"])

    def test_the_session_is_headless_and_sees_only_its_own_folder(self):
        cmd = bench.command("make a film", "sonnet")
        for flag in ("-p", "--verbose", "--strict-mcp-config", "--no-session-persistence"):
            self.assertIn(flag, cmd)
        self.assertEqual(cmd[cmd.index("--output-format") + 1], "stream-json")
        self.assertEqual(cmd[cmd.index("--setting-sources") + 1], "project")
        self.assertEqual(cmd[cmd.index("--model") + 1], "sonnet")
        self.assertNotIn("--model", bench.command("make a film"))
        for var in ("HYPERFRAMES_NO_TELEMETRY", "DO_NOT_TRACK", "HYPERFRAMES_NO_UPDATE_CHECK"):
            self.assertEqual(bench.QUIET[var], "1")

    def test_what_a_session_leaves_running_in_its_folder_is_stopped(self):
        if not shutil.which("lsof"):
            self.skipTest("lsof is not installed")
        import subprocess
        root = tempfile.mkdtemp(prefix="token-bench-test-")
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        p = subprocess.Popen(["sleep", "60"], cwd=root)
        self.addCleanup(p.kill)
        found = bench.stray_processes(root)
        self.assertIn(p.pid, found)
        bench.stop(found)
        self.assertIsNotNone(p.wait(timeout=10))

    def test_our_own_setup_is_a_spliced_project_with_its_skill(self):
        root = tempfile.mkdtemp(prefix="bench-spliced-")
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        skills = bench.setup_spliced(root)
        self.assertIn("make-film-hf", skills)
        for f in ("spliced.json", "AGENTS.md", ".claude/skills/make-film-hf/SKILL.md", ".bench-bin/spliced"):
            self.assertTrue(os.path.exists(os.path.join(root, f)), f)
        r = subprocess.run([os.path.join(root, ".bench-bin", "spliced"), "film", "guide", "edits"], cwd=root, capture_output=True, text=True, timeout=60)
        self.assertIn("retime", r.stdout, "the shim runs this checkout's spliced")
        p = bench.prompt(bench.load_briefs()["teaser"], "spliced")
        for want in ("make-film-hf", "film.json", "out.mp4", "ask no questions", "draft quality"):
            self.assertIn(want, p)

    def test_the_table_has_a_row_per_brief(self):
        s = parsed()
        run = dict(s, brief="teaser", format="16:9", target_seconds=30, status="done", ok=True, minutes=1.0,
                   render={"seconds": 29.5})
        t = bench.table([run, dict(run, brief="social", ok=False, status="timeout", render={"seconds": None})])
        self.assertIn("| teaser (16:9) | yes | 29.5 / 30 s | 906 | 320 | 11,900 | 82,300 | 95,426 | 4 | 4 | 1.0 | $0.43 |", t)
        self.assertIn("| social (16:9) | no (timeout) | - / 30 s |", t)


if __name__ == "__main__":
    unittest.main()

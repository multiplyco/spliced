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
            for words in ("ask no questions", "draft quality", "`out.mp4`", "usage note is no", f"npx {bench.HF}",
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

    def test_another_checkouts_skill_and_kit_can_be_the_ones_measured(self):
        old = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, old, True)
        shutil.copytree(os.path.join(support.REPO, "spliced"), os.path.join(old, "spliced"), ignore=shutil.ignore_patterns("__pycache__", "*.mp4"))
        skill = os.path.join(old, "spliced", "skills", "make-film-hf", "SKILL.md")
        with open(skill, "a") as f:
            f.write("\nthe older guide\n")
        scratch = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, scratch, True)
        bench.setup_spliced(scratch, old)
        with open(os.path.join(scratch, ".claude", "skills", "make-film-hf", "SKILL.md")) as f:
            self.assertIn("the older guide", f.read())
        with open(os.path.join(scratch, ".bench-bin", "spliced")) as f:
            self.assertIn(os.path.join(old, "spliced", "cli.py"), f.read())

    def test_the_films_files_are_kept_without_its_renders(self):
        scratch = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, scratch, True)
        for f in ("videos/halo/index.html", "videos/halo/renders/a.mp4"):
            os.makedirs(os.path.dirname(os.path.join(scratch, f)), exist_ok=True)
            open(os.path.join(scratch, f), "w").close()
        bench.keep_film(scratch, os.path.join(scratch, "kept"))
        self.assertEqual(os.listdir(os.path.join(scratch, "kept", "halo")), ["index.html"])

    def test_two_runs_side_by_side(self):
        run = lambda brief, mark, total: {"brief": brief, "tokens": {"total": total}, "authored_bytes": 10, "quality": {"overall": mark, "spread": 1} if mark else None}
        out = bench.compare({"runs": [run("teaser", 7, 1000), run("social", 6, 5), run("gone", 9, 5)]}, {"runs": [run("teaser", 7.5, 1200), run("social", None, 5)]})
        self.assertIn("| teaser | 7 | 7.5 | +0.5 | 1, 1 | 1,000 | 1,200 | 10 | 10 |", out)
        self.assertEqual(out.count("not both scored"), 2)
        self.assertIn("Mean difference over 1 brief: +0.50 of 10", out)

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


REVIEW = {"scores": {"hierarchy": 4, "beats": 5, "craft": 3, "motion": 3, "fit": 4}, "overall": 7,
          "notes": "Clear and on brief. The middle beats look alike."}


class Quality(unittest.TestCase):
    """The quality score: the contact sheet a reviewer reads, its answer, and the table. No reviewer is called."""

    def test_the_sheet_is_eight_frames_tiled_small_enough_to_read(self):
        if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
            self.skipTest("ffmpeg is not installed")
        d = tempfile.mkdtemp(prefix="token-bench-test-")
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        film, sheet = os.path.join(d, "film.mp4"), os.path.join(d, "sheet.jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=25:duration=4",
                        "-pix_fmt", "yuv420p", "-y", film], check=True)
        s = bench.contact_sheet(film, sheet)
        self.assertEqual(len(s["times"]), 8)
        self.assertAlmostEqual(s["times"][0], 0.12, delta=0.05)   # the first and last 3% are skipped
        self.assertAlmostEqual(s["times"][-1], 3.88, delta=0.05)
        self.assertLessEqual(s["bytes"], bench.SHEET_MAX_BYTES)
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "json", sheet],
                           capture_output=True, text=True, check=True)
        size = json.loads(r.stdout)["streams"][0]
        self.assertEqual((size["width"], size["height"]), (4 * 480 + 3 * 6, 2 * 270 + 6))

    def test_the_times_are_even_and_skip_the_ends(self):
        self.assertEqual(bench.sheet_times(100, 8), [3.0, 16.43, 29.86, 43.29, 56.71, 70.14, 83.57, 97.0])
        self.assertEqual(bench.sheet_times(10, 1), [5.0])

    def test_a_bare_answer_is_read(self):
        self.assertEqual(bench.parse_review(json.dumps(REVIEW)), REVIEW)

    def test_an_answer_wrapped_in_prose_or_a_code_fence_is_read(self):
        bare = json.dumps(REVIEW, indent=2)
        for text in (f"Here is my review:\n{bare}\nHope that helps.", f"```json\n{bare}\n```",
                     f"Looking at {{the frames}} first.\n```\n{bare}\n```"):
            self.assertEqual(bench.parse_review(text), REVIEW, text)

    def test_a_half_mark_overall_is_kept_and_a_score_is_rounded(self):
        r = bench.parse_review(json.dumps(dict(REVIEW, overall=6.5, scores=dict(REVIEW["scores"], craft=3.0))))
        self.assertEqual((r["overall"], r["scores"]["craft"]), (6.5, 3))

    def test_a_broken_answer_is_an_error(self):
        for text in ("", "I could not open sheet.jpg.", '{"overall": 7}',
                     json.dumps(dict(REVIEW, scores={"hierarchy": 4})),
                     json.dumps(dict(REVIEW, scores=dict(REVIEW["scores"], motion=6))),
                     json.dumps(dict(REVIEW, overall=11)), json.dumps(dict(REVIEW, overall="good"))):
            with self.assertRaises(ValueError, msg=text):
                bench.parse_review(text)

    def test_the_review_is_blind_and_asks_for_json_only(self):
        p = bench.review_prompt("Make a teaser for Acme Halo.", {"times": [1.0, 2.5], "seconds": 30})
        self.assertIn("Acme Halo", p)
        self.assertIn("sheet.jpg", p)
        self.assertIn("ONLY a JSON object", p)
        for k, _ in bench.RUBRIC:
            self.assertIn(f"- {k}:", p)
        for word in ("upstream", "spliced", "Spliced", "setup", "skill"):
            self.assertNotIn(word, p)
        self.assertNotIn(chr(0x2014), p)
        cmd = bench.review_command(p, "opus")
        self.assertEqual(cmd[cmd.index("--output-format") + 1], "json")
        self.assertEqual(cmd[cmd.index("--setting-sources") + 1], "project")
        self.assertEqual(cmd[cmd.index("--model") + 1], "opus")
        self.assertIn("--strict-mcp-config", cmd)

    def test_reviews_are_averaged_with_their_spread_and_cost(self):
        reviews = [dict(REVIEW, cost_usd=0.10), dict(REVIEW, overall=8, scores=dict(REVIEW["scores"], craft=4),
                                                     cost_usd=0.12), {"error": "timed out", "cost_usd": 0.05}]
        q = bench.aggregate(reviews, "opus")
        self.assertEqual((q["overall"], q["spread"], q["cost_usd"]), (7.5, 1, 0.27))
        self.assertEqual(q["scores"]["craft"], 3.5)
        self.assertEqual(q["reviewer"], "opus")
        failed = bench.aggregate([{"error": "no film"}])
        self.assertEqual((failed["overall"], failed["error"]), (None, "no film"))

    def test_score_only_writes_the_quality_back_beside_the_film(self):
        d = tempfile.mkdtemp(prefix="token-bench-test-")
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        path = os.path.join(d, "results.json")
        with open(path, "w") as f:
            json.dump({"setup": "spliced", "runs": [{"brief": "teaser"}, {"brief": "social"}]}, f)
        open(os.path.join(d, "teaser.mp4"), "wb").close()
        seen = []

        def review(mp4, brief, model, keep):
            seen.append((os.path.basename(mp4), brief, model, os.path.basename(keep)))
            return dict(REVIEW, cost_usd=0.1)

        briefs = {"teaser": {"brief": "Make a teaser."}, "social": {"brief": "Make a clip."}}
        with open(os.devnull, "w") as quiet:
            import contextlib
            with contextlib.redirect_stdout(quiet):
                bench.score_only([path], briefs, "opus", 2, review=review)
        self.assertEqual(seen, [("teaser.mp4", "Make a teaser.", "opus", "teaser.sheet.jpg")] * 2)
        with open(path) as f:
            runs = json.load(f)["runs"]
        self.assertEqual((runs[0]["quality"]["overall"], len(runs[0]["quality"]["reviews"])), (7, 2))
        self.assertIsNone(runs[1]["quality"]["overall"])
        self.assertIn("no social.mp4", runs[1]["quality"]["error"])

    def test_the_quality_table_has_a_row_per_scored_film(self):
        q = bench.aggregate([dict(REVIEW, cost_usd=0.1), dict(REVIEW, overall=8, cost_usd=0.12)], "opus")
        runs = [{"brief": "teaser", "setup": "spliced", "quality": q}, {"brief": "social", "setup": "upstream"},
                {"brief": "explainer", "setup": "upstream", "quality": bench.aggregate([{"error": "x", "cost_usd": 0.02}])}]
        t = bench.quality_table(runs).splitlines()
        self.assertEqual(t[0], "| Brief | Setup | Overall | Reviews | Spread | Hierarchy | Beats | Craft | Motion | Fit | Review cost |")
        self.assertEqual(t[2], "| teaser | spliced | 7.5 | 7, 8 | 1 | 4 | 5 | 3 | 3 | 4 | $0.22 |")
        self.assertEqual(t[3], "| explainer | upstream | - | failed | - | - | - | - | - | - | $0.02 |")
        self.assertEqual(len(t), 4)

    def test_the_report_gains_an_overall_column_once_a_film_is_scored(self):
        run = dict(parsed(), brief="teaser", format="16:9", target_seconds=30, status="done", ok=True, minutes=1.0,
                   render={"seconds": 29.5})
        self.assertNotIn("Overall", bench.table([run]))
        q = bench.aggregate([dict(REVIEW, overall=6.5)])
        t = bench.table([dict(run, quality=q), run])
        self.assertIn("| Cost | Overall |", t)
        self.assertIn("| $0.43 | 6.5 |", t)
        self.assertTrue(t.splitlines()[-1].endswith("| $0.43 | - |"))
        self.assertIn("| teaser (16:9, spliced) |", bench.table([dict(run, setup="spliced")]))


if __name__ == "__main__":
    unittest.main()

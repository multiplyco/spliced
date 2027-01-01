"""What GitHub runs, and when: the Mac's jobs only where a Mac can matter, and no required check that never reports."""
import ast, contextlib, io, json, os, re, shutil, subprocess, sys, tempfile, textwrap, unittest

from support import REPO

sys.path.insert(0, os.path.join(REPO, "scripts"))
import night_issue  # noqa: E402


FLOWS = os.path.join(REPO, ".github", "workflows")
WHAT = os.path.join(REPO, ".github", "scripts", "what-runs.sh")


def workflow(name):
    with open(os.path.join(FLOWS, name), encoding="utf-8") as f:
        return f.read()


def needs(*names):
    """These modules of the engine, and the ones they import as they load."""
    seen, todo = set(), list(names)
    while todo:
        n = todo.pop()
        p = os.path.join(REPO, "spliced", n + ".py")
        if n in seen or not os.path.isfile(p):
            continue
        seen.add(n)
        with open(p, encoding="utf-8") as f:
            for x in ast.parse(f.read()).body:
                todo += [a.name for a in x.names] if isinstance(x, ast.Import) else [x.module] if isinstance(x, ast.ImportFrom) and x.module else []
    return seen


def lists():
    """The two lists of files in .github/scripts/what-runs.sh, as it reads them: the Mac app's own, and all that can differ on a Mac."""
    with open(WHAT, encoding="utf-8") as f:
        text = f.read()
    app, mac = (re.search(rf'(?m)^{n}="([^"]*)"', text).group(1) for n in ("APP", "MAC"))
    return app.split(), mac.replace("$APP", app).split()


def jobs(text):
    """{job: its lines} of a workflow."""
    parts = re.split(r"(?m)^  ([\w-]+):\n", text[text.index("\njobs:\n") + 7:])
    return dict(zip(parts[1::2], parts[2::2]))


class WhatRuns(unittest.TestCase):
    """.github/scripts/what-runs.sh, on histories made here."""

    def setUp(self):
        self.d = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, ignore_errors=True)
        self.env = {**{k: v for k, v in os.environ.items() if k not in ("FULL", "LAST_GREEN", "WANT")}, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                    **{f"GIT_{who}_{x}": "test@example.com" for who in ("AUTHOR", "COMMITTER") for x in ("NAME", "EMAIL")}}
        self.git("init", "-q", "-b", "main")
        for p in ("mac/old.swift", "spliced/film.py", "docs/a.md"):
            self.put(p, "a file with a few words in it\n")
        self.first = self.commit()

    def git(self, *a):
        return subprocess.run(["git", "-C", self.d, *a], env=self.env, check=True, capture_output=True, text=True, timeout=30).stdout.strip()

    def put(self, p, text="new"):
        os.makedirs(os.path.dirname(os.path.join(self.d, p)), exist_ok=True)
        with open(os.path.join(self.d, p), "w", encoding="utf-8") as f:
            f.write(text)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "one")
        return self.git("rev-parse", "HEAD")

    def says(self, *a, **env):
        r = subprocess.run(["sh", WHAT, *a], cwd=self.d, env={**self.env, **env}, check=True, capture_output=True, text=True, timeout=30)
        return dict(line.split("=") for line in r.stdout.split())

    def pull(self, files):
        """A pull request that changed these files (none: moved one out of the app's folder), merged into a main that moved on."""
        self.git("checkout", "-qb", "pr", "main")
        for p in files or ():
            self.put(p)
        if not files:
            self.git("mv", "mac/old.swift", "docs/old.swift")
        self.commit()
        self.git("checkout", "-q", "main")
        self.git("commit", "-q", "--allow-empty", "-m", "main moved")
        self.git("checkout", "-q", "--detach", "main")
        self.git("merge", "-q", "--no-ff", "-m", "merge", "pr")

    def test_a_pull_request(self):
        self.assertEqual(self.says("pull-request", FULL="false"), {"mac": "yes"}, "a commit that is no merge can't be told")
        apps = [[p] for p in ("mac/Sources/a.swift", "mac/Sources/\u00dcn\u00efcode.swift", "mac/a\ttab.swift", 'mac/a "quote".swift', "mac/a\nline.swift",
                              ".github/workflows/ci.yml", "scripts/check.sh")] + [["docs/b.md", "mac/b.swift"], None]
        engine = [["spliced/__main__.py"], ["docs/b.md", "spliced/writefile.py"], ["tests/support.py"]]
        neither = [["spliced/film.py", "docs/mac/a.md", "docs/\u00fc.md", "macros/a.py"]]
        for files, ours, full in [(f, "yes", "yes") for f in apps] + [(f, "no", "yes") for f in engine] + [(f, "no", "no") for f in neither]:
            with self.subTest(files):
                self.pull(files)
                self.assertEqual(self.says("pull-request", FULL="false"), {"mac": ours})
                self.assertEqual(self.says("pull-request", FULL="true"), {"mac": full})
                self.assertEqual(self.says("pull-request"), {"mac": full}, "not told whose it is")
                self.git("checkout", "-q", "main")
                self.git("branch", "-qD", "pr")

    def test_a_night(self):
        every = {"unit": "yes", "browser": "yes", "mac": "yes"}
        self.assertEqual(self.says("nightly"), every, "no green night yet")
        self.assertEqual(self.says("nightly", LAST_GREEN="0" * 40), every, "a commit that isn't here")
        self.assertEqual(self.says("nightly", LAST_GREEN=self.first), dict.fromkeys(every, "no"), "main hasn't moved")
        self.put("spliced/film.py")
        second = self.commit()
        self.assertEqual(self.says("nightly", LAST_GREEN=self.first), {**every, "mac": "no"})
        self.put("spliced/paths.py")
        self.commit()
        self.assertEqual(self.says("nightly", LAST_GREEN=second), every)
        self.put("docs/a.md")
        self.commit()   # (that night was red: the last green one is still `second`, so the Mac isn't forgotten)
        self.assertEqual(self.says("nightly", LAST_GREEN=second), every)

    def test_the_swift(self):
        self.assertEqual(self.says("swift"), {"swift": "yes"}, "never scanned")
        self.assertEqual(self.says("swift", LAST_GREEN="0" * 40), {"swift": "yes"})
        self.put("spliced/paths.py")
        second = self.commit()
        self.assertEqual(self.says("swift", LAST_GREEN=self.first), {"swift": "no"})
        self.put("mac/new.swift")
        self.commit()
        self.assertEqual(self.says("swift", LAST_GREEN=second), {"swift": "yes"})

    def test_what_is_asked_for(self):
        for want, parts in (("run-browser", ["browser"]), ("run-mac  \n ", ["mac"]), ("run-all", ["unit", "browser", "mac"]), (" run-unit run-browser ", ["unit", "browser"]),
                            ("", []), ("run-macos", []), ("bug", [])):
            with self.subTest(want):
                self.assertEqual(self.says("asked", WANT=want), {p: "yes" if p in parts else "no" for p in ("unit", "browser", "mac")})

    def test_the_list_holds_what_starts_the_engine_and_writes_files(self):
        app, mac = lists()
        self.assertEqual(sorted(p for p in mac if p.startswith("spliced/")),
                         sorted(["spliced/__init__.py", "spliced/askperson.py", "spliced/blender/render.sb", "spliced/soundevents.sb", *(f"spliced/{n}.py" for n in needs("__main__", "cli", "person", "plugins", "writefile", "paths", "projects", "bounds", "blenderlock", "soundevents"))]))
        self.assertIn("mac", app)
        with open(os.path.join(REPO, "scripts", "check.sh"), encoding="utf-8") as f:
            for t in re.findall(r"discover tests -p (\S+)", f.read()):
                self.assertIn(f"tests/{t}", mac, "what the Mac's check runs")
        for p in mac:
            self.assertTrue(os.path.exists(os.path.join(REPO, p)), p)


class Workflows(unittest.TestCase):
    def test_a_check_a_merge_waits_for_always_reports(self):
        ci = workflow("ci.yml")
        self.assertEqual(ci[ci.index("\non:"):ci.index("\npermissions:")], "\non:\n  pull_request:", "no paths, and no label: a run that skipped would hide a red one")
        self.assertNotRegex(jobs(ci)["tests"], r"(?m)^    (if|needs):")
        self.assertRegex(jobs(ci)["mac"], r"(?m)^    needs: changes\n    if: \$\{\{ !cancelled\(\) && needs\.changes\.outputs\.mac != 'no' \}\}$")
        for n in os.listdir(FLOWS):
            for job, text in jobs(workflow(n)).items() if n != "ci.yml" else ():
                name = re.search(r"(?m)^    name: (.+)$", text)
                self.assertNotIn(name.group(1) if name else job, ("tests", "mac"), f"{n}: a merge waits for that name from ci.yml")

    def test_a_forks_code_gets_no_secret(self):
        for n in os.listdir(FLOWS):
            with self.subTest(n):
                code = re.sub(r"(?m)#.*$", "", workflow(n))
                self.assertNotRegex(code, r"pull_request_target|workflow_run:|secrets\b")

    def test_a_push_to_main_starts_nothing(self):
        for n in os.listdir(FLOWS):
            self.assertNotRegex(workflow(n), r"(?m)^  push:", n)

    def test_who_gets_the_long_checks(self):
        theirs = "github.event.pull_request.head.repo.full_name != github.repository || github.event.pull_request.user.type == 'Bot'"
        self.assertIn("  FULL: ${{ " + theirs + " }}\n", workflow("ci.yml"))
        self.assertIn("        if: env.FULL == 'true'\n        run: scripts/check.sh browser\n", jobs(workflow("ci.yml"))["tests"])
        self.assertIn("(" + theirs + ")", workflow("codeql.yml"))

    def test_the_browsers_lines_show_as_they_come(self):
        with open(os.path.join(REPO, "scripts", "check.sh"), encoding="utf-8") as f:
            self.assertIn("\n  PYTHONUNBUFFERED=1 uv run tests/smoke.py ", f.read())

    def test_the_browsers_parts_are_the_whole_of_it(self):
        with open(os.path.join(REPO, "tests", "smoke.py"), encoding="utf-8") as f:
            body = ast.parse(f.read()).body
        listed = next(n.value.elts for n in body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "SECTIONS")
        listed = [(e.elts[0].id, e.elts[1].value) for e in listed]
        self.assertEqual(len(listed), len({n for n, _ in listed}), "no section twice")
        # Whatever checks something, by any name and with any arguments, is on the list or used by what is
        uses = {n.name: {x.id for x in ast.walk(n) if isinstance(x, ast.Name)} for n in body if isinstance(n, ast.FunctionDef)}
        reached, todo = set(), [n for n, _ in listed]
        while todo:
            n = todo.pop()
            if n not in reached:
                reached.add(n)
                todo += uses[n] & set(uses)
        self.assertEqual({n for n in uses if "check" in uses[n]} - reached, set(), "every section is on the list")
        browser = jobs(workflow("nightly.yml"))["browser"]
        parts = sorted({p for _, p in listed})
        self.assertEqual(json.loads(re.search(r"(?m)^        part: (\[.+?\])", browser).group(1)), parts, "every part has its machine")
        self.assertIn(f"    name: The app in a real browser (${{{{ matrix.part }}}} of {len(parts)})\n", browser)
        self.assertIn("      - run: scripts/check.sh browser:${{ matrix.part }}\n", browser)
        self.assertIn("      fail-fast: false ", browser)
        self.assertNotIn("continue-on-error", browser, "a red part makes the job red")
        with open(os.path.join(REPO, "scripts", "check.sh"), encoding="utf-8") as f:
            self.assertRegex(f.read(), r'(?s)smoke\.py \$\{1:\+--part "\$1"\} .+browser:\*\) browser "\$\{p#\*:\}" ;;', "the part it is given reaches the suite")

    def test_the_browser_suite_runs_every_section_of_a_part(self):
        """tests/smoke.py's own main(), with stand-ins for the browser, the server and what each section does: which ones ran."""
        code = textwrap.dedent("""
            import json, sys, types
            from unittest import mock
            sys.modules["playwright"], sys.modules["playwright.sync_api"] = types.ModuleType("playwright"), mock.MagicMock()
            sys.path.insert(0, "tests")
            import smoke
            listed, ran = [[f.__name__, n] for f, n in smoke.SECTIONS], []
            smoke.own_browser, smoke.subprocess, smoke.get = mock.MagicMock(), mock.MagicMock(), lambda url: {"root": ""}
            red, sys.argv = sys.argv[1], ["smoke.py", *sys.argv[2:]]
            smoke.SECTIONS = [((lambda *a, name=n_: (ran.append(name), smoke.check(name, name != red))), n) for n_, n in listed]
            try:
                smoke.main()
            except SystemExit as e:
                print(json.dumps([listed, ran, e.code]))
        """)

        def run(*args, red="-"):
            p = subprocess.run([sys.executable, "-c", code, red, *args], cwd=REPO, capture_output=True, text=True, timeout=60)
            self.assertEqual(p.returncode, 0, p.stderr)
            return json.loads(p.stdout.splitlines()[-1])
        listed, ran, ended = run()
        self.assertEqual((ran, ended), ([n for n, _ in listed], 0), "with no part named, all of them in order")
        for part in sorted({n for _, n in listed}):
            mine = [n for n, k in listed if k == part]
            self.assertEqual(run("--part", str(part))[1:], [mine, 0], f"part {part}")
            self.assertEqual(run("--part", str(part), red=mine[-1])[1:], [mine, 1], f"part {part}, red")

    def test_a_label_runs_what_it_names(self):
        for n, labels in (("nightly.yml", ["run-browser", "run-mac", "run-all"]), ("codeql.yml", ["run-codeql", "run-all"]), ("codeql-swift.yml", ["run-swift", "run-all"])):
            with self.subTest(n):
                self.assertEqual(re.findall(r"fromJSON\('(.+?)'\)", workflow(n)), [str(labels).replace("'", '"')])
                self.assertIn("-${{ github.event.label.name }}\n", workflow(n), "another label ends no run")
                with open(os.path.join(REPO, "README.md"), encoding="utf-8") as f:
                    readme = f.read()
                for label in labels:
                    self.assertTrue(f"`{label}`" in readme, f"{label} is in README.md")

    def test_blender_itself_is_only_started_by_its_label(self):
        text = workflow("blender.yml")
        self.assertEqual(text[text.index("\non:"):text.index("\nconcurrency:")], "\non:\n  pull_request:\n    types: [labeled]\npermissions:\n  contents: read")
        self.assertEqual(re.findall(r"(?m)^    if: (.+)$", text), ["github.event.label.name == 'run-blender'"] * len(jobs(text)))
        self.assertNotRegex(re.sub(r"(?m)#.*$", "", text), r"write|github\.token|cache@")
        self.assertIn("persist-credentials: false", text)
        self.assertLess(text.index("sha256sum -c -"), text.index("tar -xJf"), "held to its hash before it is opened")
        pinned = re.findall(r'series: "([\d.]+)"\n +version: "([\d.]+)"\n +sha256: ([0-9a-f]{64})\n', text)
        self.assertEqual((len(pinned), [v.rpartition(".")[0] for _, v, _ in pinned]), (text.count("- series:"), [s for s, _, _ in pinned]))
        with open(os.path.join(REPO, "spliced", "blender", "render.py"), encoding="utf-8") as f:
            first, last = re.search(r'(?m)^WRITTEN_FOR = "([\d.]+) to ([\d.]+)"', f.read()).groups()
        self.assertEqual((pinned[-1][0], pinned[0][0]), (first, last), "the oldest and the newest the check says it knows")
        self.assertGreaterEqual(text.count("timeout-minutes:"), 4)
        with open(os.path.join(REPO, "README.md"), encoding="utf-8") as f:
            self.assertIn("`run-blender`", f.read())
        r = subprocess.run([sys.executable, os.path.join(REPO, "tests", "real_blender.py"), "/no/such/blender"], capture_output=True, text=True, timeout=30,
                           env={k: v for k, v in os.environ.items() if k != "GITHUB_ACTIONS"})
        self.assertIn("GitHub's Linux machine", r.stderr, "never on a person's own machine")

    def test_an_older_macos_is_only_tried_by_its_label(self):
        text = workflow("old-mac.yml")
        self.assertEqual(text[text.index("\non:"):text.index("\nconcurrency:")], "\non:\n  pull_request:\n    types: [labeled]\npermissions:\n  contents: read")
        self.assertEqual(re.findall(r"(?m)^    if: (.+)$", text), ["github.event.label.name == 'run-old-mac'"] * len(jobs(text)))
        self.assertNotRegex(re.sub(r"(?m)#.*$", "", text), r"write|github\.token|cache@")
        with open(os.path.join(REPO, "README.md"), encoding="utf-8") as f:
            self.assertIn("`run-old-mac`", f.read())

    def test_a_look_up_that_fails_is_seen(self):
        for n in ("nightly.yml", "codeql-swift.yml"):
            self.assertNotRegex(re.sub(r"(?m)#.*$", "", workflow(n)), r"export \w+=")
            self.assertRegex(workflow(n), r'(?m)^          LAST_GREEN="\$\(gh api .+\)"\n          export LAST_GREEN$')
            self.assertIn("        shell: bash\n", jobs(workflow(n))["look"], "a failure before `| tee` is seen (bash is given -o pipefail only when named)")
        self.assertIn("event=schedule&branch=main&status=success", workflow("nightly.yml"))
        self.assertIn("branch=main&status=success", workflow("codeql-swift.yml"))
        self.assertIn('select(.event == "schedule" or .event == "workflow_dispatch")', workflow("codeql-swift.yml"))

    def test_a_night_whose_look_failed_runs_everything(self):
        night = jobs(workflow("nightly.yml"))
        for job, part in (("unit", "unit"), ("browser", "browser"), ("mac-app", "mac")):   # (skipped: a label that asks for nothing)
            self.assertIn(f"    if: ${{{{ !cancelled() && needs.look.result != 'skipped' && needs.look.outputs.{part} != 'no' }}}}\n", night[job])

    def test_a_red_night_is_said_in_an_issue(self):
        files = {"nightly.yml": "nightly", "codeql.yml": "codeql", "codeql-swift.yml": "codeql swift"}
        self.assertEqual(list(files.values()), list(night_issue.JOBS))
        for n, name in files.items():
            with self.subTest(n):
                text = workflow(n)
                self.assertTrue(text.startswith(f"name: {name}\n"), "the name the script is given (GITHUB_WORKFLOW)")
                every = jobs(text)
                # (a job in parts has one result, and one name in the issue: what comes before "(1 of 4)")
                said = {job: re.search(r"(?m)^    name: (.+?)(?: \(\$\{\{ matrix\.part \}\} of \d\))?$", every[job]).group(1) for job in every if job != "tell"}
                if n == "codeql.yml":   # (one job for three languages: GitHub gives one result for them)
                    self.assertEqual((list(said), "[actions, javascript-typescript, python]" in text), (["analyze"], True))
                else:
                    self.assertEqual(said, night_issue.JOBS[name])
                self.assertIn(f"    needs: [{', '.join(night_issue.JOBS[name])}]\n    if: ${{{{ always() && github.event_name == 'schedule' }}}}\n", every["tell"])
                self.assertIn("    concurrency: night-issue ", every["tell"])
                self.assertIn("      issues: write\n", every["tell"])
        writes = {n: len(re.findall(r"issues: write", workflow(n))) for n in os.listdir(FLOWS)}
        self.assertEqual({n: c for n, c in writes.items() if c}, {**dict.fromkeys(files, 1), "chrome.yml": 1}, "no job a pull request can start")

    def test_the_mac_is_used_only_where_it_is_asked_for(self):
        on = {(n, job) for n in os.listdir(FLOWS) for job, text in jobs(workflow(n)).items() if "runs-on: macos" in text}
        self.assertEqual(on, {("ci.yml", "mac"), ("nightly.yml", "mac-app"), ("codeql-swift.yml", "analyze"), ("release.yml", "dmg")})
        self.assertIn("language: [actions, javascript-typescript, python]", workflow("codeql.yml"))

    def test_a_pull_requests_older_runs_are_ended_and_mains_are_not(self):
        self.assertIn("  cancel-in-progress: true\n", workflow("ci.yml"))   # (it runs for pull requests only)
        for n in ("nightly.yml", "codeql.yml", "codeql-swift.yml"):
            self.assertIn("  group: ${{ github.workflow }}-${{ github.event.pull_request.number || github.run_id }}-${{ github.event.label.name }}\n"
                          "  cancel-in-progress: ${{ github.event_name == 'pull_request' }}\n", workflow(n))


class ANightsIssue(unittest.TestCase):
    """scripts/night_issue.py, against a GitHub made here that keeps its issues."""

    def setUp(self):
        self.issues = [{"number": 1, "body": None}, {"number": 2, "body": "another"}, {"number": 3, "body": night_issue.MARKER, "pull_request": {}}]

    def run_(self, workflow="nightly", **results):
        """One scheduled run with these results (the rest passed): what it sent."""
        needs = {job: {"result": results.get(job.replace("-", "_"), "success"), "outputs": {}} for job in night_issue.JOBS[workflow]}
        sent = []

        def api(method, path, payload, token, repo):
            self.assertEqual((token, repo), ("t", "acme/films"))
            if method == "GET":
                return [i for i in self.issues if i.get("state") != "closed"]
            sent.append((method, path, payload))
            if path == "issues":
                self.issues.append({"number": max(i["number"] for i in self.issues) + 1, **payload})
            elif method == "PATCH":
                next(i for i in self.issues if path == f"issues/{i['number']}").update(payload)
        with contextlib.redirect_stdout(io.StringIO()):
            night_issue.main({"GITHUB_REPOSITORY": "acme/films", "GITHUB_TOKEN": "t", "GITHUB_RUN_ID": "7", "GITHUB_WORKFLOW": workflow, "RESULTS": json.dumps(needs)}, api)
        return sent

    def test_what_counts_as_red(self):
        for workflow, results, failed in (("nightly", {}, []), ("nightly", {"unit": "skipped", "browser": "skipped", "mac-app": "skipped"}, []),
                                          ("nightly", {"unit": "failure"}, ["Unit tests"]), ("nightly", {"mac-app": "cancelled"}, ["The Mac app"]),
                                          ("nightly", {"look": "failure"}, ["What to check"]), ("nightly", {"look": "skipped"}, ["What to check"]),
                                          ("codeql", {"analyze": "skipped"}, list(night_issue.JOBS["codeql"].values())),
                                          ("codeql swift", {"analyze": "skipped"}, []), ("codeql swift", {"analyze": "failure"}, ["Analyze (swift)"])):
            with self.subTest(workflow=workflow, results=results):
                self.assertEqual(night_issue.red(workflow, {j: {"result": results.get(j, "success")} for j in night_issue.JOBS[workflow]}), failed)
        for workflow, all_ in night_issue.JOBS.items():
            self.assertEqual(night_issue.red(workflow, {}), list(all_.values()), "nothing said is not green")

    def test_one_issue_from_red_to_green(self):
        self.assertEqual(self.run_(), [], "green, and no issue")
        [(method, path, new)] = self.run_(browser="failure")
        self.assertEqual((method, path, new["title"]), ("POST", "issues", night_issue.TITLE))
        self.assertIn("- The app in a real browser\n", new["body"])
        self.assertIn("https://github.com/acme/films/actions/runs/7", new["body"])
        self.assertNotIn("Unit tests", new["body"])
        self.issues.append({"number": 9, "body": new["body"]})   # (a second one: the oldest is the one)
        self.issues[3]["body"] = new["body"].replace("\n", "\r\n")
        self.assertEqual([s[:2] for s in self.run_(browser="failure")], [("PATCH", "issues/4")], "the same parts: no comment")
        self.assertEqual([s[:2] for s in self.run_(unit="failure")], [("PATCH", "issues/4"), ("POST", "issues/4/comments")])
        done = self.run_()
        self.assertEqual([s[:2] for s in done], [("POST", "issues/4/comments"), ("PATCH", "issues/4")])
        self.assertEqual(self.issues[3]["state"], "closed")

    def test_the_tests_and_the_scans_share_it(self):
        self.run_(unit="failure")
        self.assertEqual([s[:2] for s in self.run_("codeql", analyze="failure")], [("PATCH", "issues/4"), ("POST", "issues/4/comments")])
        self.assertEqual(self.run_("codeql swift"), [], "a green one with nothing in it says nothing")
        self.assertEqual(len(self.issues), 4)
        self.assertEqual(list(night_issue.parts(self.issues[3]["body"])), ["nightly", "codeql"])
        self.run_()
        self.assertEqual((self.issues[3].get("state"), list(night_issue.parts(self.issues[3]["body"]))), (None, ["codeql"]), "a green night leaves the scan's part")
        self.run_("codeql")
        self.assertEqual(self.issues[3]["state"], "closed")

    def test_an_issue_somebody_rewrote_is_not_closed_by_a_scan(self):
        self.issues.append({"number": 4, "body": night_issue.MARKER + "\nWhat failed:\n\n- Unit tests\n"})
        self.assertEqual(self.run_("codeql"), [])
        self.run_("codeql", analyze="failure")
        self.assertIn("- Unit tests", night_issue.parts(self.issues[3]["body"])["nightly"])
        self.run_("codeql")
        self.assertIsNone(self.issues[3].get("state"))
        self.run_()
        self.assertEqual(self.issues[3]["state"], "closed")


class Parallel(unittest.TestCase):
    """tests/parallel.py on tests made here: nothing that is wrong ends green."""

    def run_on(self, body, **more):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        shutil.copy(os.path.join(REPO, "tests", "parallel.py"), d)
        for name, text in {"test_a": body, **more}.items():
            os.makedirs(os.path.dirname(os.path.join(d, name)), exist_ok=True)
            with open(os.path.join(d, name + ".py"), "w", encoding="utf-8") as f:
                f.write("import os, unittest\n" + text)
        r = subprocess.run([sys.executable, os.path.join(d, "parallel.py"), "-j", "2"], capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout + r.stderr

    def test_the_classes_that_run_alone_exist(self):
        with open(os.path.join(REPO, "tests", "parallel.py"), encoding="utf-8") as f:
            alone = ast.literal_eval(re.search(r"(?m)^ALONE = (.+)$", f.read()).group(1))
        for k in alone:
            name, cls = k.split(".")
            with open(os.path.join(REPO, "tests", name + ".py"), encoding="utf-8") as f:
                self.assertRegex(f.read(), rf"(?m)^class {cls}\(")

    def test_what_it_makes_of_them(self):
        ok = "class A(unittest.TestCase):\n    def test_1(self): pass\nclass B(unittest.TestCase):\n    def test_2(self): self.skipTest('no')\n"
        code, out = self.run_on(ok)
        self.assertEqual(code, 0, out)
        self.assertIn("Ran 2 of 2 tests", out)
        self.assertIn("OK (failures=0, errors=0, skipped=1, unexpected=0)", out)
        case = "class C(unittest.TestCase):\n"
        code, out = self.run_on(ok, test_b=case + "    @classmethod\n    def setUpClass(cls): raise unittest.SkipTest('not here')\n    def test_3(self): pass\n    def test_4(self): pass\n")
        self.assertEqual(code, 0, "a class that skips itself: " + out)
        self.assertIn("Ran 4 of 4 tests", out)
        self.assertIn("skipped=3,", out)
        for why, body in (("fails", case + "    def test_3(self): self.fail()\n"),
                          ("passes, and was expected to fail", case + "    @unittest.expectedFailure\n    def test_3(self): pass\n"),
                          ("ends its process", case + "    def test_3(self): os._exit(0)\n"),
                          ("its class can't be set up", case + "    @classmethod\n    def setUpClass(cls): raise OSError('x')\n    def test_3(self): pass\n"),
                          ("has a test that never ran", case + "    def run(self, result=None): pass\n    def test_3(self): pass\n"),
                          ("imports what isn't there", "import not_there_at_all\n"),
                          ("doesn't load", "raise ValueError('x')\n")):
            with self.subTest(why):
                code, out = self.run_on(ok, test_b=body)
                self.assertEqual(code, 1, out)
                self.assertIn("FAILED", out)
        for why, files in (("no tests", {}), ("tests in a folder of their own", {"test_b": ok, "more/__init__": "", "more/test_c": ok})):
            with self.subTest(why):
                code, out = self.run_on("", **files)
                self.assertEqual(code, 1, out)
                self.assertIn("no tests here" if not files else "finds 4 tests, and the files here hold 2", out)


if __name__ == "__main__":
    unittest.main()

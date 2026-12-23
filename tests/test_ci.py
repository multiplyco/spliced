"""What GitHub runs, and when: the Mac's jobs only where a Mac can matter, and no required check that never reports."""
import ast, os, re, shutil, subprocess, tempfile, textwrap, unittest

from support import REPO


def workflow(name):
    with open(os.path.join(REPO, ".github", "workflows", name), encoding="utf-8") as f:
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


class WhatRunsOnAMac(unittest.TestCase):
    def setUp(self):
        self.ci = workflow("ci.yml")
        self.mac = " ".join(re.search(r"(?m)^ +MAC: >-\n((?: {12}.+\n)+)", self.ci).group(1).split())
        self.look = textwrap.dedent(re.search(r"(?m)^        run: \|\n((?: {10}.+\n)+)", self.ci[self.ci.index("- id: look"):]).group(1))

    def test_the_list_holds_what_starts_the_engine_and_writes_files(self):
        self.assertEqual(sorted(p for p in self.mac.split() if p.startswith("spliced/")),
                         sorted(["spliced/__init__.py", *(f"spliced/{n}.py" for n in needs("__main__", "cli", "person", "plugins", "writefile", "paths", "projects", "bounds"))]))
        for p in self.mac.split():
            self.assertTrue(os.path.exists(os.path.join(REPO, p)), p)

    def test_what_a_pull_request_changed_is_seen(self):
        d = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        out = os.path.join(d, "out")
        env = {**os.environ, "MAC": self.mac, "GITHUB_OUTPUT": out, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
               **{f"GIT_{who}_{x}": "test@example.com" for who in ("AUTHOR", "COMMITTER") for x in ("NAME", "EMAIL")}}

        def git(*a):
            subprocess.run(["git", "-C", d, *a], env=env, check=True, capture_output=True, timeout=30)

        def put(p, text="new"):
            os.makedirs(os.path.dirname(os.path.join(d, p)), exist_ok=True)
            with open(os.path.join(d, p), "w", encoding="utf-8") as f:
                f.write(text)

        def said():
            open(out, "w").close()
            subprocess.run(["bash", "-e", "-c", self.look], cwd=d, env=env, check=True, capture_output=True, timeout=30)
            with open(out, encoding="utf-8") as f:
                return f.read().strip()
        git("init", "-q", "-b", "main")
        for p in ("mac/old.swift", "spliced/film.py", "docs/a.md"):
            put(p, "a file with a few words in it\n")
        git("add", "mac", "spliced", "docs")
        git("commit", "-qm", "one")
        self.assertEqual(said(), "mac=yes", "a first commit")
        put("docs/a.md")
        git("commit", "-qam", "words")
        self.assertEqual(said(), "mac=yes", "a commit that is no merge, whatever it changed")
        cases = [("yes", [p]) for p in ("mac/Sources/a.swift", "mac/Sources/\u00dcn\u00efcode.swift", "mac/a\ttab.swift", 'mac/a "quote".swift', "mac/a\nline.swift",
                                        "spliced/__main__.py", "spliced/plugins.py", ".github/workflows/ci.yml")]
        cases += [("no", ["spliced/film.py", "docs/mac/a.md", "docs/\u00fc.md", "macros/a.py"]), ("yes", ["docs/b.md", "spliced/writefile.py"]), ("yes", None)]
        for want, files in cases:
            with self.subTest(files):
                git("checkout", "-qb", "pr", "main")
                for p in files or ():
                    put(p)
                if files:
                    git("add", "--", *files)
                else:   # (one moved out of the app's folder)
                    git("mv", "mac/old.swift", "docs/old.swift")
                git("commit", "-qm", "two")
                git("checkout", "-q", "main")
                git("commit", "-q", "--allow-empty", "-m", "main moved")
                git("checkout", "-q", "--detach", "main")
                git("merge", "-q", "--no-ff", "-m", "merge", "pr")
                self.assertEqual(said(), f"mac={want}")
                git("checkout", "-q", "main")
                git("branch", "-qD", "pr")

    def test_a_check_a_merge_waits_for_always_reports(self):
        on = self.ci[self.ci.index("\non:"):self.ci.index("\npermissions:")]
        self.assertNotIn("paths", on)
        self.assertRegex(self.ci, r"(?m)^  mac:\n    needs: changes\n    if: \$\{\{ !cancelled\(\) && needs\.changes\.outputs\.mac != 'no' \}\}$")

    def test_swift_is_scanned_only_when_it_changes(self):
        swift, rest = workflow("codeql-swift.yml"), workflow("codeql.yml")
        self.assertEqual((swift.count("paths: &swift [\"mac/**\""), swift.count("paths: *swift"), swift.count("- cron:")), (1, 1, 1))
        self.assertNotIn("macos", rest)
        for w in (swift, rest):
            self.assertIn("\n  workflow_dispatch:\n", w)   # (and by hand)
        self.assertIn("language: [actions, javascript-typescript, python]", rest)

    def test_only_a_pull_requests_older_runs_are_ended(self):
        for n in ("ci.yml", "codeql.yml", "codeql-swift.yml"):
            with self.subTest(n):
                self.assertIn("  group: ${{ github.workflow }}-${{ github.event.pull_request.number || github.run_id }}\n"
                              "  cancel-in-progress: ${{ github.event_name == 'pull_request' }}\n", workflow(n))


if __name__ == "__main__":
    unittest.main()

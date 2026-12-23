"""What GitHub runs, and when: the Mac's jobs only where a Mac can matter, and no required check that never reports."""
import ast, os, re, unittest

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
        self.mac = re.compile(re.search(r"(?m)^ +MAC: (.+)$", self.ci).group(1))

    def test_what_can_act_differently_there(self):
        for p in ["mac/build.sh", "mac/Sources/Spliced/App.swift", ".github/workflows/ci.yml", "tests/test_writefile.py", "tests/support.py", "spliced/__init__.py", "spliced/cli.py",
                  *(f"spliced/{n}.py" for n in needs("writefile", "paths"))]:
            self.assertRegex(p, self.mac)
        for p in ("spliced/web/app.js", "spliced/film.py", "docs/rendering.md", "docs/mac/a.md", "tests/test_film.py", "README.md", ".github/workflows/chrome.yml", "spliced/hfcli.py"):
            self.assertNotRegex(p, self.mac)

    def test_a_check_a_merge_waits_for_always_reports(self):
        on = self.ci[self.ci.index("\non:"):self.ci.index("\npermissions:")]
        self.assertNotIn("paths", on)
        self.assertRegex(self.ci, r"(?m)^  mac:\n    needs: changes\n    if: \$\{\{ !cancelled\(\) && needs\.changes\.outputs\.mac != 'no' \}\}$")

    def test_swift_is_scanned_only_when_it_changes(self):
        swift, rest = workflow("codeql-swift.yml"), workflow("codeql.yml")
        self.assertEqual((swift.count("paths: &swift [\"mac/**\""), swift.count("paths: *swift"), swift.count("- cron:")), (1, 1, 1))
        self.assertNotIn("macos", rest)
        self.assertIn("language: [actions, javascript-typescript, python]", rest)

    def test_only_a_pull_requests_older_runs_are_ended(self):
        for n in ("ci.yml", "codeql.yml", "codeql-swift.yml"):
            with self.subTest(n):
                self.assertIn("  group: ${{ github.workflow }}-${{ github.event.pull_request.number || github.run_id }}\n"
                              "  cancel-in-progress: ${{ github.event_name == 'pull_request' }}\n", workflow(n))


if __name__ == "__main__":
    unittest.main()

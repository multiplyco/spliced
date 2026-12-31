"""The tests' own guard (run_on_top/sitecustomize.py): what Spliced keeps for whoever runs the tests is closed to them, however it is named."""
import os, shlex, shutil, subprocess, sys, tempfile, unittest

import support

WATCH = os.path.join(support.HERE, "run_on_top", "sitecustomize.py")
ASK = """import os, runpy, shutil, sys
home, seen = sys.argv[1:3]
os.chdir(home)
top = runpy.run_path(sys.argv[3])
fd = os.open(home, os.O_RDONLY)
top["watch"]([os.path.join(home, ".config", "spliced")], seen, True)
try:
    exec(sys.argv[4])
except RuntimeError as e:
    print(e)
"""


@unittest.skipUnless(shutil.which("node") and os.name == "posix", "needs node")
class ByTheLauncher(unittest.TestCase):
    """bin/spliced.js starts Python clean, so what the tests put on its path isn't loaded: launcher_seam.js puts it in the line itself. The Python
    here only says whether it did, and runs nothing of Spliced: with the guard gone too, no settings are looked for."""
    LOOK = "import os, pwd, sys; print(sys.flags.isolated, hasattr(sys, 'tests_account'), pwd.getpwuid(os.getuid()).pw_dir == os.environ['HOME'], flush=True)"

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        python = os.path.join(self.d, "python")
        with open(python, "w") as f:   # (the launcher's own line, up to where Spliced would begin)
            f.write(f"""#!/bin/sh
[ "$#" -gt 3 ] || exec '{sys.executable}' "$@"
exec '{sys.executable}' "$1" "$2" "${{3%%import runpy, sys*}}{self.LOOK}; import subprocess; subprocess.run([sys.executable, '-c', os.environ['LOOK']])"\n""")
        os.chmod(python, 0o755)
        self.env = {"PATH": os.pathsep.join((os.path.dirname(shutil.which("node")), "/usr/bin", "/bin")), "HOME": self.d, "SPLICED_PYTHON": python, "LOOK": self.LOOK}

    def test_however_it_is_started_its_python_and_what_that_starts_know_the_tests_account_only(self):
        real, node = os.path.join(support.REPO, "bin", "spliced.js"), shutil.which("node")
        link, copy = os.path.join(self.d, "spliced"), os.path.join(self.d, "bin", "other.js")
        os.symlink(real, link)
        os.mkdir(os.path.dirname(copy))
        shutil.copy(real, copy)
        shutil.copy(os.path.join(support.REPO, "package.json"), self.d)
        for how, args, more in (("its path", [node, real, "x"], {}), ("without .js", [node, real[:-3], "x"], {}), ("a shell's line", shlex.join([node, real, "x"]), {"shell": True}),
                                ("a link", [node, link, "x"], {}), ("the link itself, as npm makes one", [link, "x"], {}), ("a shell's line with the link", "spliced x", {"shell": True}),
                                ("a copy", [node, copy, "x"], {}), ("options of its own", [node, real, "x"], {"env": {**self.env, "NODE_OPTIONS": "--no-warnings"}})):
            with self.subTest(how):
                env = {**self.env, "PATH": self.d + os.pathsep + self.env["PATH"]}
                r = subprocess.run(args, **{"env": env, **more}, capture_output=True, text=True, timeout=60)
                self.assertEqual((r.stdout, r.stderr), ("1 True True\n0 True True\n", ""))

    def test_a_node_that_runs_something_else_is_left_alone(self):
        p = os.path.join(self.d, "own.js")
        with open(p, "w") as f:
            f.write("require('node:child_process').spawn('/bin/echo', ['as', 'it', 'was'], { stdio: 'inherit' });\n")
        for args in ([shutil.which("node"), p], [shutil.which("node"), "-e", "require('./own.js')"]):
            r = subprocess.run(args, cwd=self.d, env=self.env, capture_output=True, text=True, timeout=60)
            self.assertEqual((r.stdout, r.stderr), ("as it was\n", ""))
        r = subprocess.run([shutil.which("node"), "-p", "process.noDeprecation"], env={**self.env, "NODE_OPTIONS": "--no-deprecation"}, capture_output=True, text=True, timeout=60)
        self.assertEqual((r.stdout, r.stderr), ("true\n", ""), "an option the test gives it is kept")


class Closed(unittest.TestCase):
    def setUp(self):
        self.home = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.home)
        os.makedirs(os.path.join(self.home, ".config", "spliced"))
        os.symlink(os.path.join(self.home, ".config"), os.path.join(self.home, "other"))
        for name in ("limits.json", "own"):
            with open(os.path.join(self.home, ".config", "spliced", name) if name != "own" else os.path.join(self.home, name), "w") as f:
                f.write("{}")

    def ask(self, code):
        r = subprocess.run([sys.executable, "-c", ASK, self.home, os.path.join(self.home, "seen"), WATCH, code], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_every_way_of_touching_them(self):
        f, d = ".config/spliced/limits.json", ".config/spliced"
        for code in (f"open(home + '/{f}')", f"open('{f}')", f"open('own/../{f}')", "open('other/spliced/limits.json')", f"open(b'{f}')", f"os.open('{f}', os.O_RDONLY, dir_fd=fd)",
                     f"os.listdir('{d}')", f"list(os.scandir('{d}'))", f"os.remove('{f}')", f"os.remove('{f}', dir_fd=fd)", f"os.rename('{f}', 'x')", f"os.replace('own', '{f}')",
                     "os.rename('.config', 'x')", "shutil.rmtree('.config')", f"shutil.rmtree('{d}')", f"os.mkdir('{d}/x')", f"os.rmdir('{d}')", f"os.link('{f}', 'x')",
                     f"os.symlink('own', '{d}/x')", f"os.truncate('{f}', 0)", f"os.chmod('{f}', 0)", f"os.utime('{f}')", f"os.chdir('{d}')", f"open('{d}/new', 'w')"):
            with self.subTest(code):
                self.assertIn("reached for the real settings", self.ask(code))
                with open(os.path.join(self.home, *f.split("/"))) as g:
                    self.assertEqual(g.read(), "{}")
                self.assertEqual(os.listdir(os.path.join(self.home, *d.split("/"))), ["limits.json"])

    def test_the_rest_is_left_alone(self):
        self.assertEqual(self.ask("open('own').close(); os.listdir('.config'); os.mkdir('.config/other'); os.rename('own', '.config/own')"), "")

    def test_whatever_a_test_starts_has_an_account_of_the_tests_own(self):
        """With the environment as it is, one of the test's own, or none at all, and for what that starts in turn."""
        say = "import sys; sys.path.insert(0, sys.argv[1]); import limits; print(limits.folder())"
        twice = "import subprocess, sys; print(subprocess.run([sys.executable, '-c', *sys.argv[1:]], capture_output=True, text=True).stdout, end='')"
        home = os.environ["HOME"]
        import limits
        self.assertEqual(limits.folder(), os.path.join(home, ".config", "spliced"))
        for env, want in ((None, home), ({}, home), ({"PYTHONPATH": support.TOOLS, "XDG_CONFIG_HOME": self.home}, home), ({"HOME": self.home}, self.home), ({"HOME": support._HOME}, home),
                          (support.on_top(self.home), self.home), ({"PYTHONPATH": os.pathsep.join([support.TOOLS, os.path.join(support.HERE, "blender_locked")])}, home)):
            env = env if env is None else {"SPLICED_PROJECT": support.FIXTURE, **env}
            for argv in ((say, support.TOOLS), (twice, say, support.TOOLS)):
                with self.subTest(env=env and sorted(env), twice=argv[0] == twice):
                    r = subprocess.run([sys.executable, "-c", *argv], env=env, capture_output=True, text=True, timeout=30)
                    self.assertEqual(r.stdout.strip(), os.path.join(want, ".config", "spliced"), r.stderr[-300:])

    def test_a_run_that_reached_for_them_fails(self):
        """Also when the code under test let the error pass."""
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import support\n"
                "support._TOP['REAL'] = sys.argv[2]\nopen(sys.argv[2], 'w').write('x')\n")
        r = subprocess.run([sys.executable, "-c", code, support.HERE, os.path.join(self.home, "real")], capture_output=True, text=True, timeout=30)
        self.assertEqual((r.returncode, "reached for the real settings" in r.stderr), (1, True))


if __name__ == "__main__":
    unittest.main()

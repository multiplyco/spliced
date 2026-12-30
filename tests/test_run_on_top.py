"""The tests' own guard (run_on_top/sitecustomize.py): what Spliced keeps for whoever runs the tests is closed to them, however it is named."""
import os, shutil, subprocess, sys, tempfile, unittest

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

    def test_a_run_that_reached_for_them_fails(self):
        """Also when the code under test let the error pass."""
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import support\n"
                "support._TOP['REAL'] = sys.argv[2]\nopen(sys.argv[2], 'w').write('x')\n")
        r = subprocess.run([sys.executable, "-c", code, support.HERE, os.path.join(self.home, "real")], capture_output=True, text=True, timeout=30)
        self.assertEqual((r.returncode, "reached for the real settings" in r.stderr), (1, True))


if __name__ == "__main__":
    unittest.main()

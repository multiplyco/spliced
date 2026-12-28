"""What uv may pick for a script with packages. librosa needs numba, and each numba works with numpy up to one version.
With no least numba, uv answers a numpy newer than that with an old numba that names no limit, and the two crash."""
import os, re, unittest

import support

LEAST_NUMBA = "numba>=0.68"


class Packages(unittest.TestCase):
    def test_a_script_with_librosa_names_the_least_numba(self):
        found = []
        for top in ("spliced", "starter", "scripts", "tests", "skills"):
            for d, dirs, names in os.walk(os.path.join(support.REPO, top)):
                dirs[:] = [x for x in dirs if x not in ("__pycache__", "node_modules")]
                for n in names:
                    if not n.endswith(".py"):
                        continue
                    with open(os.path.join(d, n), encoding="utf-8") as f:
                        header = re.search(r"(?ms)^# /// script$(.*?)^# ///$", f.read())
                    needs = re.findall(r"""["']([^"']+)["']""", header.group(1).partition("dependencies")[2]) if header else []
                    if any(re.match(r"(librosa|numba)\b", x) for x in needs):
                        found.append(n)
                        with self.subTest(file=os.path.relpath(os.path.join(d, n), support.REPO)):
                            self.assertIn(LEAST_NUMBA, needs)
        self.assertLessEqual({"voice.py", "analyze_reference.py", "sound.py", "soundkit.py", "score.py", "sfx.py"}, set(found))


if __name__ == "__main__":
    unittest.main()

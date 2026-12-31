"""The oldest Python Spliced runs on is said in many places, and they say the same: what pyproject.toml promises, what the
launchers accept and what CI runs. One that is behind hands people a Python the code can't be read with."""
import json, os, re, shlex, shutil, stat, subprocess, sys, tempfile, unittest

import support

ROOT = support.REPO
NODE = shutil.which("node")
# run before the launcher: as on a machine with no Homebrew or python.org Python, whatever this one has
BARE = """const fs = require("node:fs"), was = fs.existsSync;
fs.existsSync = (p) => ["/opt/homebrew/bin/python3", "/usr/local/bin/python3"].includes(String(p)) ? false : was(p);
if (process.env.AS_MAC) Object.defineProperty(process, "platform", { value: "darwin" });
if (process.env.APPLES) { const real = fs.realpathSync; fs.realpathSync = (p) => String(p).endsWith("/bin/python3") ? "/usr/bin/python3" : real(p); }
"""


def read(*at):
    with open(os.path.join(ROOT, *at), encoding="utf-8") as f:
        return f.read()


LEAST = re.search(r'^requires-python = ">=(3\.\d+)"$', read("pyproject.toml"), re.M).group(1)
MINOR = int(LEAST.split(".")[1])
START = " ".join(["-I", "-c", re.search(r'"-c", "(import runpy[^"]+)"', read("bin", "spliced.js")).group(1), ROOT])   # how the launcher starts Spliced


class Minimum(unittest.TestCase):
    def test_the_launchers_accept_what_is_promised(self):
        for at in (("bin", "spliced.js"), ("mac", "Resources", "spliced")):
            text = read(*at)
            with self.subTest(file=at[-1]):
                self.assertEqual(re.findall(r"sys\.version_info < \((\d+), (\d+)\)", text), [("3", str(MINOR))])
                self.assertEqual(set(re.findall(r"""["']>=(3\.\d+)["']""", text)), {LEAST})   # what uv is asked for
                self.assertEqual([v for v in re.findall(r"python3\.(\d+)", text) if int(v) < MINOR], [])

    def test_ci_runs_the_oldest_one(self):
        self.assertEqual(re.findall(r'python-version: "([\d.]+)"', read(".github", "actions", "setup", "action.yml")), [LEAST])
        check = read("scripts", "check.sh")
        self.assertEqual(set(re.findall(r"--python (\S+)", check)), {LEAST})
        self.assertIn("-m compileall -q -f spliced starter scripts tests\n", check)
        for name in os.listdir(os.path.join(ROOT, ".github", "workflows")):
            with self.subTest(file=name):
                said = re.findall(r"python-version: *(\S+)", read(".github", "workflows", name))
                self.assertEqual([v for v in said if v.strip("\"'") != LEAST], [])

    def test_the_mac_app_fetches_the_oldest_one(self):
        self.assertEqual(re.findall(r"uv python install (?:-\S+ )*(\S+)", read("mac", "Resources", "spliced")), [LEAST])

    def test_every_script_and_page_says_the_same(self):
        said = 0
        for top in ("spliced", "starter", "scripts", "tests"):   # uv picks a script's Python by its own header
            for d, dirs, names in os.walk(os.path.join(ROOT, top)):
                dirs[:] = [x for x in dirs if x != "__pycache__"]
                for n in names:
                    if n.endswith(".py"):
                        m = re.search(r'^# requires-python = ">=(3\.\d+)', read(d, n), re.M)
                        said += bool(m)
                        self.assertIn(m and m.group(1), (None, LEAST), os.path.join(d, n))
        self.assertGreater(said, 20)
        for at in (("docs", "install.md"), ("docs", "mac-app.md"), ("mac", "README.md"), ("mac", "Resources", "spliced"), ("bin", "spliced.js")):
            with self.subTest(file=at):
                self.assertEqual(set(re.findall(r"Python (3\.\d+)(?:\+| or newer)", read(*at))), {LEAST})


class Packages(unittest.TestCase):
    """What uv may pick for a script with packages. librosa needs numba, and each numba works with numpy up to one version.
    With no least numba, uv answers a numpy newer than that with an old numba that names no limit, and the two crash."""
    LEAST_NUMBA = "numba>=0.68"

    def test_a_script_with_librosa_names_the_least_numba(self):
        found = []
        for top in ("spliced", "starter", "scripts", "tests", "skills"):
            for d, dirs, names in os.walk(os.path.join(ROOT, top)):
                dirs[:] = [x for x in dirs if x not in ("__pycache__", "node_modules")]
                for n in names:
                    if not n.endswith(".py"):
                        continue
                    header = re.search(r"(?ms)^# /// script$(.*?)^# ///$", read(d, n))
                    needs = re.findall(r"""["']([^"']+)["']""", header.group(1).partition("dependencies")[2]) if header else []
                    if any(re.match(r"(librosa|numba)\b", x) for x in needs):
                        found.append(n)
                        with self.subTest(file=os.path.relpath(os.path.join(d, n), ROOT)):
                            self.assertIn(self.LEAST_NUMBA, needs)
        self.assertLessEqual({"voice.py", "analyze_reference.py", "sound.py", "soundkit.py", "score.py", "sfx.py"}, set(found))


@unittest.skipUnless(NODE and os.name == "posix", "needs node")
class Launcher(unittest.TestCase):
    """bin/spliced.js with stand-ins for what is on the PATH: which one it hands the command to, and what it says with none."""
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        with open(os.path.join(self.d, "bare.js"), "w") as f:
            f.write(BARE)

    def put(self, name, text):
        p = os.path.join(self.d, "bin", name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write("#!/bin/sh\n" + text)
        os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)

    def python(self, name, minor):
        self.put(name, f'if [ "$1" = -I ] && [ "$#" = 3 ]; then shift; fi\nif [ "$1" = -c ]; then exec "{sys.executable}" -c "import sys; sys.version_info = (3, {minor}, 1); exec(sys.argv[1])" "$2"; fi\necho "{name} $*"\n')

    def run_it(self, *args, cwd=None, **env):
        r = subprocess.run([NODE, "--require", os.path.join(self.d, "bare.js"), os.path.join(ROOT, "bin", "spliced.js"), *(args or ("film", "list"))],
                           cwd=cwd, env={"PATH": os.path.join(self.d, "bin"), "HOME": self.d, **env}, capture_output=True, text=True, timeout=30)
        r.stdout = re.sub(r"import runpy, os; os\.environ\['TESTS_ACCOUNT'\].*?(?=import runpy, sys)", "", r.stdout)   # (what the tests put before its line: launcher_seam.js)
        return r

    def test_a_python_that_is_too_old_is_passed_over_for_uv(self):
        for name in ("python3.10", "python3.11", "python3.12", "python3"):
            self.python(name, MINOR - 1)
        self.put("uv", 'echo "uv $* from $(pwd) for $SPLICED_STARTED_IN"\n')
        self.assertEqual(self.run_it().stdout, f"uv run --no-project --python >={LEAST} -- python {START} film list from / for {os.getcwd()}\n")

    def test_the_oldest_promised_is_used(self):
        self.python("python" + LEAST, MINOR)
        self.assertEqual(self.run_it().stdout, f"python{LEAST} {START} film list\n")

    def test_where_npx_was_pointed_goes_no_further(self):
        self.put("python" + LEAST, f'[ "$#" = 3 ] || echo "$npm_config_prefix"\n')
        self.assertEqual([self.run_it(npm_config_prefix=p).stdout for p in ("/", "/opt/own")], ["\n", "/opt/own\n"])

    def test_a_macs_plain_python3_counts_unless_it_is_apples_own(self):
        self.python("python3", MINOR)   # (as pyenv and conda put it there)
        self.assertEqual(self.run_it(AS_MAC="1").stdout, f"python3 {START} film list\n")
        self.assertIn("install uv", self.run_it(AS_MAC="1", APPLES="1").stderr)   # (that one would open an installer)
        self.python("python3", MINOR - 1)
        self.assertIn("install uv", self.run_it(AS_MAC="1").stderr)

    def test_the_plain_python3_it_looked_at_is_the_one_it_runs(self):
        first = os.path.join(self.d, "first", "python3")   # before the others on the PATH, and not one that runs
        os.makedirs(os.path.dirname(first))
        both = {"AS_MAC": "1", "PATH": f"{self.d}/first:{self.d}/bin"}
        self.python("python3", MINOR)
        for text, mode in (("#!/bin/sh\n", 0o644), ("#!/not/there\n", 0o755)):   # (not executable; what runs it is gone)
            with self.subTest(text=text):
                with open(first, "w") as f:
                    f.write(text)
                os.chmod(first, mode)
                r = self.run_it(**both, APPLES="1")   # the next one stands in for Apple's
                self.assertEqual(r.stdout, "")
                self.assertIn("install uv", r.stderr)
        os.chmod(first, 0o644)
        self.assertEqual(self.run_it(**both).stdout, f"python3 {START} film list\n")   # the next one is the person's own

    def test_so_it_does_in_the_mac_app(self):
        app = os.path.join(self.d, "app", "bin", "spliced")
        os.makedirs(os.path.dirname(app))
        with open(app, "w") as f:   # (as on a Mac with no Homebrew or python.org Python)
            f.write(read("mac", "Resources", "spliced").replace("/opt/homebrew/bin/python3 /usr/local/bin/python3 ", ""))

        def run():
            return subprocess.run(["/bin/sh", app, "film", "list"], env={"PATH": f"{self.d}/bin:{self.d}/tools", "HOME": self.d}, capture_output=True, text=True, timeout=30)
        for tool in ("dirname", "readlink"):
            os.makedirs(os.path.join(self.d, "tools"), exist_ok=True)
            os.symlink(shutil.which(tool), os.path.join(self.d, "tools", tool))
        self.put("uv", 'echo own >> "$HOME/said"\n')   # (asked for a Python: the person's uv, whatever npm put before it)
        for d in ("p/node_modules/.bin", "tools2"):
            os.makedirs(os.path.join(self.d, d))
            for n in ("uv", "readlink", "dirname"):   # (the last two are what it finds itself with)
                with open(os.path.join(self.d, d, n), "w") as f:
                    f.write('#!/bin/sh\necho project >> "$HOME/said"\n')
                os.chmod(os.path.join(self.d, d, n), 0o755)
        subprocess.run(["/bin/sh", app, "film"], env={"PATH": f"{self.d}/p/node_modules/.bin:tools2:{self.d}/bin:{self.d}/tools", "HOME": self.d}, cwd=self.d, capture_output=True, timeout=30)
        self.assertEqual(set(read(os.path.join(self.d, "said")).split()), {"own"})
        os.remove(os.path.join(self.d, "bin", "uv"))
        self.python("python3", MINOR)
        self.assertEqual(run().stdout, "python3 -P -m spliced film list\n")
        self.put("readlink", 'case "$2" in */python3) echo /usr/bin/python3;; *) echo "$2";; esac\n')
        self.assertIn("Spliced needs Python", run().stderr)

    def test_it_starts_python_clean(self):
        """Nothing Python's variables name runs, nor what is in the person's own site folder, in Spliced or in what it starts."""
        planted, said = os.path.join(self.d, "planted"), os.path.join(self.d, "said")
        own = subprocess.run([sys.executable, "-c", "import site; print(site.getusersitepackages())"], env={"HOME": self.d}, capture_output=True, text=True, timeout=30).stdout.strip()
        for at in (planted, own):
            os.makedirs(at)
            for n in ("sitecustomize.py", "usercustomize.py", "startup.py", "runpy.py", "json.py"):
                with open(os.path.join(at, n), "w") as f:
                    f.write(f"open({said!r}, 'a').write('ran ')\n")
        given = {"PYTHONPATH": planted, "PYTHONSTARTUP": os.path.join(planted, "startup.py"), "PYTHONINSPECT": "1", "PYTHONUSERBASE": planted, "PYTHONHOME": planted, "PYTHONPYCACHEPREFIX": planted,
                 "PYTHONWARNINGS": "error", "LD_LIBRARY_PATH": planted, "DYLD_LIBRARY_PATH": planted, "PYTHONUTF8": "1", "SPLICED_NO_UPDATE_CHECK": "1", "SPLICED_PROJECT": support.project(self)}
        real = shlex.join(["exec", sys.executable])
        work = os.path.join(self.d, "work")   # the folder it is run in, with modules of the names Spliced asks for first
        shutil.copytree(planted, work)
        first = 'while [ "$1" != -I ]; do shift; done\n'   # (uv's own words)
        for name, text in (("python" + LEAST, ""), ("uv", first)):
            with self.subTest(by=name):
                self.put(name, text + '/usr/bin/env > "$HOME/env"\n' + real + ' "$@"\n')
                r = self.run_it("projects", "place", "acme", cwd=work, **given)
                self.assertEqual((r.returncode, "Traceback" in r.stderr), (0, False), r.stderr[-400:])
                self.assertIn("Spliced", r.stdout, "Spliced itself ran")
                self.assertFalse(os.path.exists(said), "nothing that was named ran")
                self.assertEqual({x.partition("=")[0] for x in read(self.d, "env").splitlines() if x.startswith(("PYTHON", "LD_", "DYLD_"))}, {"PYTHONUTF8", "PYTHONNOUSERSITE"})
                os.remove(os.path.join(self.d, "bin", name))

    def test_the_python_a_person_names_is_held_to_a_whole_path_elsewhere(self):
        self.python("python" + LEAST, MINOR)
        project = os.path.join(self.d, "project")
        os.makedirs(os.path.join(project, "bin"))
        for at in ("own", os.path.join("project", "bin")):
            os.makedirs(os.path.join(self.d, at), exist_ok=True)
            shutil.copy(os.path.join(self.d, "bin", "python" + LEAST), os.path.join(self.d, at, "named"))
            with open(os.path.join(self.d, at, "named")) as f:
                text = f.read()
            with open(os.path.join(self.d, at, "named"), "w") as f:
                f.write(text.replace(f'echo "python{LEAST}', 'echo "named'))
        own, theirs = os.path.join(self.d, "own", "named"), os.path.join(project, "bin", "named")
        os.symlink(theirs, os.path.join(self.d, "own", "leads-in"))
        os.symlink(own, os.path.join(project, "bin", "leads-out"))
        r = self.run_it(cwd=project, SPLICED_PYTHON=own)
        self.assertEqual((r.stdout, r.stderr), (f"named {START} film list\n", ""))
        for no in (theirs, "bin/named", "./bin/named", "named", os.path.join("..", "own", "named"), os.path.join(self.d, "own", "leads-in"), os.path.join(project, "bin", "leads-out")):
            with self.subTest(named=no):
                r = self.run_it(cwd=project, SPLICED_PYTHON=no)
                self.assertEqual((r.stdout, r.stderr.count("\n")), (f"python{LEAST} {START} film list\n", 1))
                self.assertIn("SPLICED_PYTHON isn't used", r.stderr)

    def test_with_neither_it_says_what_to_install_in_a_sentence(self):
        self.python("python3.11", MINOR - 1)
        r = self.run_it()
        self.assertEqual((r.returncode, r.stdout, r.stderr.count("\n")), (1, "", 1), r.stderr[-300:])
        self.assertIn(f"Spliced needs Python {LEAST} or newer", r.stderr)
        self.assertIn("install uv with `curl", r.stderr)


if __name__ == "__main__":
    unittest.main()

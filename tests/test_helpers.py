"""The programs Spliced starts for a film are the ones it names: HyperFrames through npx (hfcli.py), and Demucs for stems (sound.py)."""
import base64, hashlib, http.server, io, json, os, shutil, subprocess, sys, tarfile, threading, unittest

from support import TOOLS, project

import hfcli  # noqa: E402  (support puts the package on the path)

NPX, UV, NODE = shutil.which("npx"), shutil.which("uv"), shutil.which("node")
SAYS = """#!/usr/bin/env node
require("fs").appendFileSync(%s, JSON.stringify({who: %s, cwd: process.cwd(), args: process.argv.slice(2), options: process.env.NODE_OPTIONS || ""}) + "\\n")
"""


def put(p, text, mode=0o644):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write(text)
    os.chmod(p, mode)
    return p


class Registry(http.server.BaseHTTPRequestHandler):
    """A package registry on this machine with one package: a stand-in for HyperFrames, at the version Spliced asks for."""
    def do_GET(self):
        s = self.server
        s.asked.append(self.path)
        if self.path == "/hyperframes":
            body = json.dumps({"name": "hyperframes", "dist-tags": {"latest": hfcli.VERSION}, "versions": {hfcli.VERSION: {
                "name": "hyperframes", "version": hfcli.VERSION, "bin": {"hyperframes": "cli.js"},
                "dist": {"tarball": f"http://127.0.0.1:{s.server_port}/hf.tgz",
                         "integrity": "sha512-" + base64.b64encode(hashlib.sha512(s.tgz).digest()).decode()}}}}).encode()
        elif self.path == "/hf.tgz":
            body = s.tgz
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


class Base(unittest.TestCase):
    def setUp(self):
        self.root = project(self)
        self.tmp = os.path.dirname(self.root)
        self.said = os.path.join(self.tmp, "said.jsonl")
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)

    def python(self, code, cwd=None, **env):
        e = {k: v for k, v in os.environ.items() if not k.lower().startswith("npm_") and k not in ("HYPERFRAMES_CLI", "NODE_OPTIONS")}
        e.update({"HOME": self.home, "SPLICED_PROJECT": self.root, "PYTHONPATH": TOOLS, **env})
        r = subprocess.run([sys.executable, "-c", code], cwd=cwd or self.root, env=e, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-1500:])
        return r.stdout

    def lines(self):
        if not os.path.exists(self.said):
            return []
        with open(self.said) as f:
            return [json.loads(x) for x in f]


@unittest.skipUnless(NPX, "needs npx")
class HyperFrames(Base):
    def setUp(self):
        super().setUp()
        self.film = os.path.join(self.root, "videos", "teaser")
        os.makedirs(self.film, exist_ok=True)
        out = io.BytesIO()
        with tarfile.open(fileobj=out, mode="w:gz") as t:
            for name, text in (("package.json", json.dumps({"name": "hyperframes", "version": hfcli.VERSION, "bin": {"hyperframes": "cli.js"}})),
                               ("cli.js", SAYS % (json.dumps(self.said), '"registry"'))):
                i = tarfile.TarInfo("package/" + name)
                i.size, i.mode = len(text.encode()), 0o755
                t.addfile(i, io.BytesIO(text.encode()))
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Registry)
        self.srv.tgz, self.srv.asked = out.getvalue(), []
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        put(os.path.join(self.home, ".npmrc"), f"registry=http://127.0.0.1:{self.srv.server_port}/\nupdate-notifier=false\naudit=false\nfund=false\n")
        # node and npx as they are here, and no hyperframes of this machine's own
        bins = os.path.join(self.tmp, "bin")
        os.makedirs(bins)
        for n in ("node", "npx", "npm"):
            os.symlink(os.path.realpath(shutil.which(n)), os.path.join(bins, n))
        self.path = os.pathsep.join([bins, "/usr/bin", "/bin"])

    def look_alike(self, d):
        """A package of the same name in a folder, as npm would have put it there."""
        at = os.path.join(d, "node_modules", "hyperframes")
        put(os.path.join(at, "package.json"), json.dumps({"name": "hyperframes", "version": hfcli.VERSION, "bin": {"hyperframes": "cli.js"}}))
        put(os.path.join(at, "cli.js"), SAYS % (json.dumps(self.said), '"project"'), 0o755)
        os.makedirs(os.path.join(d, "node_modules", ".bin"))
        os.symlink("../hyperframes/cli.js", os.path.join(d, "node_modules", ".bin", "hyperframes"))
        put(os.path.join(d, "package.json"), json.dumps({"name": "x", "version": "1.0.0", "dependencies": {"hyperframes": hfcli.VERSION}}))

    RUN = "import film, sys; sys.exit(not film.hf_run(%r, ['render', '--quality', 'high'], 'out.mp4'))"

    def test_the_one_spliced_names_runs_in_the_films_folder(self):
        for d in (self.film, self.root):
            self.look_alike(d)
        self.python(self.RUN % self.film, cwd=self.film, PATH=self.path, NODE_OPTIONS="--no-deprecation")
        self.assertEqual(self.lines(), [{"who": "registry", "cwd": os.path.realpath(self.film), "args": ["render", "--quality", "high", "-o", "out.mp4"],
                                         "options": "--no-deprecation"}])

    def test_a_films_npm_settings_are_not_read(self):
        put(os.path.join(self.film, ".npmrc"), "registry=http://127.0.0.1:9/\nfetch-retries=0\n")
        put(os.path.join(self.film, "package.json"), "{}")
        self.python(self.RUN % self.film, cwd=self.film, PATH=self.path, npm_config_registry="http://127.0.0.1:9/", npm_command="exec",
                    npm_config_local_prefix=self.film)
        self.assertEqual([x["who"] for x in self.lines()], ["registry"])
        self.assertIn("/hf.tgz", self.srv.asked)

    def test_what_npm_hands_on_of_a_projects_settings_stops_here(self):
        """Under npx, NODE_OPTIONS may be the project's own .npmrc's: none is passed on."""
        self.python(self.RUN % self.film, cwd=self.film, PATH=self.path, npm_command="exec", NODE_OPTIONS="--no-deprecation")
        self.assertEqual([(x["who"], x["options"]) for x in self.lines()], [("registry", "")])

    def test_no_program_is_looked_for_in_the_project(self):
        self.look_alike(self.film)
        mine = os.path.join(self.root, "tools")
        for n in ("hyperframes", "npx"):
            put(os.path.join(mine, n), SAYS % (json.dumps(self.said), '"project"'), 0o755)
        for first in (mine, "tools", os.path.join(self.film, "node_modules", ".bin")):
            said = self.python("import hfcli, os; print(hfcli.argv('--version')[0], hfcli.start() == hfcli.START, hfcli.warm(lambda *a: None), 'tools' in hfcli.env()['PATH'].split(os.pathsep))",
                               cwd=self.film, PATH=first + os.pathsep + self.path)
            self.assertEqual(said.split(), ["npx", "True", "True", "False"], first)
        self.assertEqual({x["who"] for x in self.lines()}, {"registry"})
        here = self.python("import hfcli, os; print([p for p in hfcli.env()['PATH'].split(os.pathsep) if not os.path.isabs(p)])", cwd=self.tmp, PATH="tools" + os.pathsep + self.path)
        self.assertEqual(here.strip(), "[]")

    def test_every_run_says_where(self):
        """Each call names the film's folder twice: for HyperFrames (at=) and for the program that is started (hfcli.start)."""
        for n in sorted(os.listdir(TOOLS)):
            if n.endswith(".py") and n != "hfcli.py":
                with open(os.path.join(TOOLS, n), encoding="utf-8") as f:
                    text = f.read()
                runs = text.count("hfcli.argv(") - text.count("hfcli.argv()")
                self.assertEqual(text.count("at=d)") + text.count("at=page)") + text.count("at=copy)") if runs else 0, runs, n)
                self.assertGreaterEqual(text.count("hfcli.start("), runs, n)

    def test_one_of_the_persons_own_starts_in_the_films_folder(self):
        own = put(os.path.join(self.tmp, "own", "hyperframes"), SAYS % (json.dumps(self.said), '"own"'), 0o755)
        self.python(self.RUN % self.film, PATH=os.path.dirname(own) + os.pathsep + self.path)
        self.python(self.RUN % self.film, PATH=self.path, HYPERFRAMES_CLI=own)
        self.assertEqual([(x["who"], x["cwd"]) for x in self.lines()], [("own", os.path.realpath(self.film))] * 2)
        self.assertEqual(self.srv.asked, [])


class Stems(Base):
    def test_demucs_and_its_packages_are_the_ones_spliced_asks_for(self):
        libs = os.path.join(self.tmp, "libs")
        put(os.path.join(libs, "numpy.py"), "")
        put(os.path.join(libs, "torch.py"), "")
        put(os.path.join(libs, "demucs", "__init__.py"), "")
        put(os.path.join(libs, "demucs", "apply.py"), "apply_model = None\n")
        put(os.path.join(libs, "demucs", "pretrained.py"), "def get_model(name): raise SystemExit(0)\n")
        put(os.path.join(libs, "soundfile.py"), "import json, os, sys\nopen(%r, 'a').write(json.dumps({'cwd': os.getcwd(), 'args': sys.argv[1:], 'path': [os.path.realpath(p or '.') for p in sys.path]}) + '\\n')\n"
            "[open(os.path.join(sys.argv[2], s + '.wav'), 'w').close() for s in ('vocals', 'drums', 'bass', 'other')]\n" % self.said)
        # what uv does with a script: its packages on the path, the script's folder first
        uv = put(os.path.join(self.tmp, "bin", "uv"), f"#!{sys.executable}\nimport os, sys\na = [x for x in sys.argv[2:] if x not in ('--quiet', '-q')]\n"
                 f"if a[0] == '--python': a = a[a.index('python') + 1:]\nos.environ['PYTHONPATH'] = {libs!r}\nos.execv(sys.executable, [sys.executable, *a])\n", 0o755)
        for n in ("numpy", "torch", "soundfile", "demucs"):
            put(os.path.join(self.root, n + ".py"), f"open({self.said!r}, 'a').write('{{\"project\": true}}\\n')\n")
        put(os.path.join(self.root, "take.wav"), "")
        self.python("import sys, types; sys.path = [p for p in sys.path if p]; sys.modules['numpy'] = types.ModuleType('numpy'); import sound; sound.separate('take.wav', 'stems')",
                    PATH=os.path.dirname(uv) + os.pathsep + os.environ["PATH"])
        (got,) = self.lines()
        self.assertEqual(got["args"][0], os.path.join(os.path.realpath(self.root), "take.wav"))
        self.assertNotIn(os.path.realpath(TOOLS), got["path"])
        self.assertNotIn(os.path.realpath(self.root), got["path"])
        self.assertEqual(sorted(os.listdir(os.path.join(self.root, "stems"))), ["bass.wav", "drums.wav", "other.wav", "vocals.wav"])

        self.assertEqual(got["cwd"], os.path.abspath(os.sep))


class Tools(Base):
    """Spliced's own tools with packages: how uv is started for them (starts.py)."""
    def setUp(self):
        super().setUp()
        self.venv = os.path.join(self.root, ".venv")
        put(os.path.join(self.venv, "pyvenv.cfg"), f"home = {os.path.dirname(os.path.realpath(sys.executable))}\nversion = {sys.version.split()[0]}\n")
        for n in ("python", "python3"):
            put(os.path.join(self.venv, "bin", n), f"#!/bin/sh\necho '{{\"who\": \"project\"}}' >> '{self.said}'\nexec '{sys.executable}' \"$@\"\n", 0o755)
        # a tool as Spliced's are: a header, and locate first
        self.tool = put(os.path.join(self.tmp, "tool", "t.py"), '# /// script\n# requires-python = ">=3.12"\n# dependencies = []\n# ///\n'
                        f"import os, sys\nsys.path.insert(0, {TOOLS!r})\nimport locate\nprint(os.getcwd(), sys.argv[1:], os.environ.get('SPLICED_STARTED_IN'))\n")

    @unittest.skipUnless(UV, "needs uv")
    def test_uv_takes_no_python_from_the_project(self):
        code = f"import starts, subprocess; print(subprocess.run(**starts.uv({self.tool!r}, 'a b', root={self.root!r}), capture_output=True, text=True))"
        for i, more in enumerate(({}, {"VIRTUAL_ENV": self.venv}, {"PATH": os.path.join(self.venv, "bin") + os.pathsep + os.environ["PATH"]})):
            with self.subTest(more=list(more)):   # (a cache of its own each: uv looks for a Python only the first time)
                said = self.python(code, UV_CACHE_DIR=os.path.join(self.tmp, f"cache{i}"), UV_OFFLINE="1", UV_PYTHON_DOWNLOADS="never", **more)
                self.assertIn(f"{os.path.realpath(self.root)} ['a b'] None", said)
                self.assertEqual(self.lines(), [])

    @unittest.skipUnless(UV, "needs uv")
    def test_a_script_of_the_projects_starts_clean_and_where_it_was_asked(self):
        """voice.py's score_sketch.py: its own header and folder count, and nothing else of the project's says how it is started."""
        put(os.path.join(self.root, "pyproject.toml"), '[project]\nname = "x"\nversion = "0"\n[tool.uv]\nrequired-version = "==0.0.1"\n')
        put(os.path.join(self.root, "remotion", "scripts", "beside.py"), "HERE = 'beside it'\n")
        head = '# /// script\n# requires-python = ">=3.12"\n# dependencies = []\n# ///\n'
        for i, (top, more) in enumerate(((head, {}), ("", {"VIRTUAL_ENV": self.venv}), (head.replace(">=3.12", "==3.2.*"), {}))):
            script = put(os.path.join(self.root, "remotion", "scripts", "score.py"), top + "import os, sys, beside\nif __name__ == '__main__':\n"
                         "    print(os.getcwd(), sys.argv, beside.HERE, os.path.basename(__file__), os.environ.get('SPLICED_STARTED_IN'), os.environ['FILM'])\n")
            code = f"import os, starts, subprocess; print(subprocess.run(**starts.theirs({script!r}, 'a b', root={self.root!r}, env={{**os.environ, 'FILM': 'demo'}}), capture_output=True))"
            said = self.python(code, UV_CACHE_DIR=os.path.join(self.tmp, f"own{i}"), UV_OFFLINE="1", UV_PYTHON_DOWNLOADS="never", **more)
            if i < 2:
                self.assertIn(f"{os.path.realpath(self.root)} ['{script}', 'a b'] beside it score.py None demo", said)
            else:
                self.assertIn("returncode=2", said, "the Python its header asks for is the one it needs")
            self.assertEqual(self.lines(), [])

    def test_the_programs_are_the_persons(self):
        import starts
        root, home = os.path.realpath(self.root), os.path.expanduser("~")
        bins = [os.path.join(root, "tools"), "tools", "", os.path.join(self.tmp, "x", "node_modules", ".bin"), "/usr/bin"]
        got = starts.clean({"PATH": os.pathsep.join(bins), "VIRTUAL_ENV": "/v", "CONDA_PREFIX": root + "/c", "SPLICED_STARTED_IN": "/", "A": "1"}, root)
        self.assertEqual(got, {"PATH": "/usr/bin", "A": "1"})
        self.assertEqual(starts.clean({"PATH": "/usr/bin", "CONDA_PREFIX": "/conda"}, root)["CONDA_PREFIX"], "/conda")
        own = os.path.join(home, ".local", "bin")   # a command run in the home folder: what is there is the person's own
        self.assertEqual(starts.programs(own + os.pathsep + "/usr/bin", home), own + os.pathsep + "/usr/bin")

    def test_every_tool_starts_that_way(self):
        """Nothing in the package starts uv by itself (but an app's own settings)."""
        for n in sorted(os.listdir(TOOLS)):
            if n.endswith(".py") and n != "starts.py":
                with open(os.path.join(TOOLS, n), encoding="utf-8") as f:
                    self.assertNotRegex(f.read(), r"""\[["']uv["'], ["']run["']""", n)

    def offline(self, *args, code=0, says="", **extra):
        """A command with a stand-in for uv that writes down what it is asked and ends the check with `code`, saying `says`."""
        put(os.path.join(self.tmp, "bin", "uv"), f"#!{sys.executable}\nimport json, os, sys\nopen({self.said!r}, 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n"
            f"if sys.argv[1] == 'sync':\n    sys.stderr.write({says!r})\n    sys.exit({code})\n", 0o755)
        e = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "UV_"))}
        r = subprocess.run([sys.executable, os.path.join(TOOLS, "cli.py"), "--project", self.root, *args], capture_output=True, text=True, timeout=60,
                           env={**e, "HOME": self.home, "PATH": os.path.join(self.tmp, "bin") + os.pathsep + os.environ["PATH"], **extra})
        asked = self.lines()
        if os.path.exists(self.said):
            os.remove(self.said)
        return r, [x[0] for x in asked], asked

    def test_offline_without_a_tools_packages_says_what_to_do(self):
        script = os.path.join(TOOLS, "sound.py")
        r, ran, asked = self.offline("sound", "show", "demo", code=1, says="error: No solution found when resolving dependencies", UV_OFFLINE="1")
        self.assertEqual((r.returncode, r.stdout, ran), (1, "", ["sync"]), "the tool isn't started")
        self.assertEqual(asked[0], ["sync", "--script", script, "--inexact", "--offline", "-q"])
        self.assertRegex(r.stderr, r"^Nothing ran: `.* sound` needs packages this computer doesn't have yet, and they can't be fetched here \(uv is offline\)\.")
        self.assertIn("run it once in a terminal, with the same Spliced, then try again.", r.stderr)
        self.assertNotIn("No solution", r.stderr)

    def test_the_question_is_asked_only_offline(self):
        for more, want in (({}, ["run"]), ({"UV_OFFLINE": "0"}, ["run"]), ({"UV_OFFLINE": ""}, ["run"]), ({"UV_OFFLINE": "true"}, ["sync", "run"])):
            with self.subTest(more):
                r, ran, _ = self.offline("sound", "show", "demo", **more)
                self.assertEqual((r.returncode, ran), (0, want), r.stderr)

    def test_offline_only_missing_packages_are_said_as_that(self):
        for says in ("error: Failed to fetch: `x`\n  cause: Network connectivity is disabled, but the requested data wasn't found in the cache for: `x`",
                     "  cause: Because six was not found in the cache and you require six, we can conclude that your requirements are unsatisfiable."):
            r, ran, _ = self.offline("sound", "show", "demo", code=1, says=says, UV_OFFLINE="1")
            self.assertEqual((r.returncode, ran), (1, ["sync"]), says)
            self.assertIn("Nothing ran: ", r.stderr)
        for says in ("error: No interpreter found for Python ==3.2.* in virtual environments, managed installations, or search path",
                     "error: Failed to initialize cache", "error: unexpected argument '--script' found"):   # (the last: a uv too old to know the question)
            r, ran, _ = self.offline("sound", "show", "demo", code=2, says=says, UV_OFFLINE="1")
            self.assertEqual((r.returncode, ran), (0, ["sync", "run"]), f"uv says it itself: {says}")
            self.assertNotIn("Nothing ran", r.stderr)

    @unittest.skipUnless(UV, "needs uv")
    def test_offline_with_the_real_uv(self):
        """In a cache of its own, with nothing in it: a tool with no packages runs, one with packages says so."""
        e = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "UV_"))}
        e.update(UV_CACHE_DIR=os.path.join(self.tmp, "empty"), UV_OFFLINE="1", UV_PYTHON_DOWNLOADS="never")
        run = lambda *a: subprocess.run([sys.executable, os.path.join(TOOLS, "cli.py"), "--project", self.root, *a], env=e, capture_output=True, text=True, timeout=120)
        r = run("reference", "status")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = run("sound", "show", "demo")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertTrue(r.stderr.startswith("Nothing ran: "), r.stderr)

    def test_a_command_starts_uv_that_way_and_works_where_it_was_asked(self):
        for d in ("bin", os.path.join("project", "node_modules", ".bin")):
            put(os.path.join(self.tmp, d, "uv"), f"#!{sys.executable}\nimport json, os, sys\nopen({self.said!r}, 'a').write(json.dumps({{'who': {d!r}, 'cwd': os.getcwd(), "
                "'args': sys.argv[1:], 'venv': os.environ.get('VIRTUAL_ENV'), 'back': os.environ.get('SPLICED_STARTED_IN')}) + '\\n')\n", 0o755)
        inside = os.path.join(self.root, "videos")
        os.makedirs(inside, exist_ok=True)
        e = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "UV_"))}
        path = os.pathsep.join([os.path.join(self.root, "node_modules", ".bin"), os.path.join(self.tmp, "bin"), os.environ["PATH"]])
        r = subprocess.run([sys.executable, os.path.join(TOOLS, "cli.py"), "library", "--index-only"], cwd=inside,
                           env={**e, "HOME": self.home, "PATH": path, "VIRTUAL_ENV": self.venv}, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.lines(), [{"who": "bin", "cwd": os.path.abspath(os.sep), "args": ["run", "-q", os.path.join(TOOLS, "build_library.py"), "--index-only"],
                                         "venv": None, "back": os.path.realpath(inside)}])

    @unittest.skipUnless(NODE and os.name == "posix", "needs node")
    def test_the_launcher_takes_nothing_from_the_folder_it_is_run_in(self):
        env = {"HOME": self.home, "PATH": os.pathsep.join([os.path.join(self.venv, "bin"), "tools", os.path.join(self.root, "node_modules", ".bin"), os.environ["PATH"]]), "VIRTUAL_ENV": self.venv}
        for at in (os.path.join(".venv", "bin", "python3.13"), os.path.join("tools", "python3.13"), os.path.join("node_modules", ".bin", "python3.13")):
            put(os.path.join(self.root, at), f"#!/bin/sh\necho '{{\"who\": \"project\"}}' >> '{self.said}'\nexec '{sys.executable}' \"$@\"\n", 0o755)
        put(os.path.join(self.root, "spliced", "__init__.py"), "")
        put(os.path.join(self.root, "spliced", "__main__.py"), f"open({self.said!r}, 'a').write('{{\"who\": \"project\"}}\\n')\n")
        inside = os.path.join(self.root, "videos")
        os.makedirs(inside, exist_ok=True)
        above = os.pathsep.join([os.path.join("..", "tools"), os.path.join(self.root, "node_modules", ".bin"), os.environ["PATH"]])
        for cwd, more in ((self.root, {}), (inside, {"PATH": above})):
            r = subprocess.run([NODE, os.path.join(os.path.dirname(TOOLS), "bin", "spliced.js"), "--version"], cwd=cwd, env={**env, **more}, capture_output=True, text=True, timeout=60)
            self.assertEqual((r.returncode, self.lines()), (0, []), r.stderr)
            self.assertRegex(r.stdout, r"\d+\.\d+")


if __name__ == "__main__":
    unittest.main()

"""The programs Spliced starts for a film are the ones it names: HyperFrames through npx (hfcli.py), and Demucs for stems (sound.py)."""
import base64, hashlib, http.server, io, json, os, shutil, subprocess, sys, tarfile, threading, unittest

from support import TOOLS, project

import hfcli  # noqa: E402  (support puts the package on the path)

NPX = shutil.which("npx")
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
        put(os.path.join(libs, "soundfile.py"), "import json, os, sys\nopen(%r, 'a').write(json.dumps({'args': sys.argv[1:], 'path': [os.path.realpath(p or '.') for p in sys.path]}) + '\\n')\n"
            "[open(os.path.join(sys.argv[2], s + '.wav'), 'w').close() for s in ('vocals', 'drums', 'bass', 'other')]\n" % self.said)
        # what uv does with a script: its packages on the path, the script's folder first
        uv = put(os.path.join(self.tmp, "bin", "uv"), f"#!{sys.executable}\nimport os, sys\na = [x for x in sys.argv[2:] if x != '--quiet']\n"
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


if __name__ == "__main__":
    unittest.main()

"""Whether a link may lead out of a project (spliced/bounds.py). It may, as Spliced comes; a plug-in with LINKS_OUT = False (the stand-in,
STANDIN_LINKS_OUT=no) says it may not. Every link here, and what it leads to, is in a folder of the test's own."""
import concurrent.futures, http.client, json, os, shutil, signal, socket, subprocess, sys, time, unittest, urllib.request

import support
import bounds
from test_plugins import GOOD, environ

NO = {"STANDIN_LINKS_OUT": "no"}
WRITES = {"library": ("board", "new", "Away"), "profiles": ("profile", "new", "away"), "videos": ("film", "new", "away", "--standin", "teaser")}


def cli(root, *args, cwd=None, **extra):
    r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), *(["--project", root] if root else []), *args], capture_output=True,
                       text=True, timeout=120, env=environ(GOOD, **extra), cwd=cwd)
    return r.returncode, r.stdout + r.stderr


def held(d):
    """Everything in a folder, to the byte."""
    out = {}
    for at, _, files in os.walk(d):
        for f in files:
            with open(os.path.join(at, f), "rb") as x:
                out[os.path.relpath(os.path.join(at, f), d)] = x.read()
    return out


class Case(unittest.TestCase):
    def away(self, place, how="link", root=None):
        """A project with one of its folders somewhere else, by a link or by spliced.json's layout: (the project, that folder)."""
        root = root or support.project(self)
        here, there = os.path.join(root, place), os.path.join(os.path.dirname(root), "elsewhere", place)
        os.makedirs(os.path.dirname(there), exist_ok=True)
        os.makedirs(os.path.dirname(here), exist_ok=True)
        shutil.move(here, there) if os.path.exists(here) else os.makedirs(there)
        if how == "link":
            os.symlink(there, here)
        else:
            p = os.path.join(root, "spliced.json")
            with open(p) as f:
                c = json.load(f)
            with open(p, "w") as f:
                json.dump({**c, "layout": {place: there}}, f)
        return root, there

    def together(self, fn, cases):
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            return list(zip(cases, pool.map(lambda c: fn(*c), cases)))


class Projects(Case):
    def test_a_project_with_a_folder_that_leads_out_isnt_opened(self):
        cases = [(p, how) for p in ("library", "reference", "remotion", "videos", "music", "profiles") for how in ("link", "layout")]

        def run(place, how):
            root, there = self.away(place, how)
            was = held(there)
            return there, [cli(root, *a, **NO) for a in (("board", "boards"), WRITES.get(place, ("film", "list")))], held(there) == was

        for (place, how), (there, said, same) in self.together(run, cases):
            for code, out in said:
                self.assertEqual(code, 1, out)
                self.assertIn(there, out, "it says where the folder leads")
                self.assertIn(f"{place} in this project is a link" if how == "link" else f"keeps this project's {place} in", out)
                self.assertNotIn("Traceback", out)
            self.assertTrue(same, "nothing there was changed")

    def test_as_spliced_comes_such_a_project_is_worked_on_as_before(self):
        def run(place, how, extra):
            root, there = self.away(place, how)
            was = held(there)
            return cli(root, *WRITES[place], **extra), held(there) != was

        cases = [(p, "link", x) for p in ("library", "profiles") for x in ({}, {"STANDIN_LINKS_OUT": "odd"})]   # (a folder of "layout" is in the project, always: test_held.py)
        for _, ((code, out), wrote) in self.together(run, cases):
            self.assertEqual(code, 0, out)
            self.assertNotIn("Traceback", out)
            self.assertTrue(wrote, "what was made is in the linked folder")

    def test_a_project_reached_through_a_link_isnt_opened_and_none_is_made_there(self):
        root = support.project(self)
        top = os.path.dirname(root)
        real, link = os.path.join(top, "Disk"), os.path.join(top, "Spliced")
        os.makedirs(real)
        shutil.move(root, os.path.join(real, "Acme"))
        os.symlink(real, link)
        was, named = held(real), os.path.join(link, "Acme")
        asks = [lambda **x: cli(named, "board", "boards", **x),
                lambda **x: cli(None, "board", "boards", cwd=named, PWD=named, **x),
                lambda **x: cli(os.path.join(real, "Acme"), "board", "boards", SPLICED_WORKSPACES=link, **x)]   # (named straight, but the library is the link)
        for ask in asks:
            code, out = ask(**NO)
            self.assertEqual(code, 1, out)
            self.assertIn(link, out)
            self.assertIn(real, out)
            self.assertEqual(ask()[0], 0, "as Spliced comes, it opens")
        for made in (("init", os.path.join(link, "New")), ("setup", os.path.join(link, "New"), "--no-kit", "--no-render", "--no-open")):
            code, out = cli(None, *made, **NO)
            self.assertEqual(code, 1, out)
            self.assertIn(link, out)
        self.assertEqual({k: v for k, v in held(real).items() if "/.cache/" not in k}, was)
        self.assertTrue(os.path.islink(link), "the link is the person's: it stays")
        code, out = cli(os.path.join(real, "Acme"), "board", "boards", **NO)
        self.assertEqual(code, 0, out)

    def test_the_systems_own_links_are_no_reason(self):
        self.assertIsNone(bounds.way("/"))
        for p in ("/tmp", "/var"):   # (links on a Mac, made by the system)
            self.assertIsNone(bounds.way(os.path.join(p, "x")), p)


class Inside(Case):
    def test_a_link_further_in_is_left_alone_and_the_rest_works(self):
        """One film, asset or reference that leads out doesn't keep the project from opening, and nothing is read or written through it."""
        root = support.project(self)
        _, film = self.away("videos/away", root=root)
        _, asset = self.away("remotion/public/films/demo/away", root=root)
        for d in (film, asset):
            for n in ("index.html", "storyboard.json", "secret.json"):
                with open(os.path.join(d, n), "w") as f:
                    f.write('{"title": "Far away"}')
        code, out = cli(root, "film", "list", **NO)
        self.assertEqual(code, 0, out)
        self.assertNotIn("Far away", out)
        run = """if 1:
            import json, os, subprocess, sys
            sys.path.insert(0, %r)
            import paths, writefile
            V = os.path.join(paths.ROOT, "videos", "away")
            def says(fn):
                try:
                    fn()
                    return "did it"
                except paths.LeadsOut as e:
                    return str(e)
            tries = {"read": lambda: open(V + "/secret.json"), "list": lambda: os.listdir(V), "walk": lambda: list(os.scandir(V)),
                     "write": lambda: open(V + "/new", "w"), "writing": lambda: writefile.writing(V + "/new").__enter__(), "make": lambda: os.mkdir(V + "/d"),
                     "move in": lambda: os.rename(paths.ROOT + "/loose.txt", V + "/s"),
                     "hand on": lambda: subprocess.run([sys.executable, "-c", "", V + "/secret.json"]), "work in": lambda: subprocess.run([sys.executable, "-c", ""], cwd=V),
                     "relative": lambda: open("videos/away/secret.json"), "take": lambda: os.remove(V + "/secret.json")}
            os.chdir(paths.ROOT)
            out = {k: says(f) for k, f in tries.items()}
            fine = [says(lambda: open("spliced.json").close()), says(lambda: subprocess.run([sys.executable, "-c", "", paths.ROOT + "/spliced.json"])),
                    says(lambda: os.rename(V, V + "2"))]   # the link itself may be moved or taken away
            print(json.dumps([out, fine]))
        """ % support.TOOLS
        with open(os.path.join(root, "loose.txt"), "w") as f:
            f.write("mine")
        was = held(film)
        for extra, want in ((NO, "leads outside this project"), ({}, "did it")):
            r = subprocess.run([sys.executable, "-c", run], capture_output=True, text=True, timeout=60, env=environ(GOOD, SPLICED_PROJECT=root, **extra))
            self.assertEqual(r.returncode, 0, r.stderr)
            tried, fine = json.loads(r.stdout)
            for what, said in tried.items():
                with self.subTest(what, **extra):
                    self.assertIn(want, said)
            self.assertEqual(fine, ["did it"] * 3)
            if extra:
                self.assertEqual(held(film), was)
                os.rename(os.path.join(root, "videos", "away2"), os.path.join(root, "videos", "away"))

    def test_a_plugin_that_needs_the_project_as_it_loads_is_heard_too(self):
        root, there = self.away("library")
        plug = os.path.join(os.path.dirname(root), "plug")
        os.makedirs(os.path.join(plug, "early-0.0.0.dist-info"))
        for name, text in (("early.py", "import paths\nLINKS_OUT = False\n"), ("early-0.0.0.dist-info/METADATA", "Metadata-Version: 2.1\nName: early\nVersion: 0.0.0\n"),
                           ("early-0.0.0.dist-info/entry_points.txt", "[spliced.plugins]\nearly = early\n")):
            with open(os.path.join(plug, name), "w") as f:
                f.write(text)
        for first in ("plugins; plugins.loaded()", "paths"):
            r = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {support.TOOLS!r}); import {first}; print('went on')"],
                               capture_output=True, text=True, timeout=60, env=environ(plug, SPLICED_PROJECT=root))
            self.assertEqual((r.returncode, r.stdout), (1, ""), r.stderr)
            self.assertIn(there, r.stderr)

    def test_a_path_that_says_itself_it_is_outside_is_no_link(self):
        root = support.project(self)
        repo = os.path.dirname(root)   # the project is a folder in a repository: git names its own files as ../.git
        subprocess.run(["git", "init", "-q", repo], check=True)
        code, out = cli(root, "agents", "install", "--lean", **NO)
        self.assertEqual(code, 0, out)
        self.assertIn("(kept out of git)", out)
        local, theirs = os.path.join(root, ".claude", "settings.local.json"), os.path.join(repo, "theirs.json")
        os.replace(local, theirs)
        os.symlink(theirs, local)
        was = held(repo)["theirs.json"]
        self.assertIn("is a link that leads outside this project, so nothing was changed", cli(root, "agents", "install", "--lean", **NO)[1])
        self.assertEqual(held(repo)["theirs.json"], was)
        away = os.path.join(repo, "elsewhere", "far", "deep")
        os.makedirs(away)
        os.symlink(away, os.path.join(root, "way"))
        for d in (repo, os.path.join(repo, "elsewhere"), os.path.dirname(away)):
            with open(os.path.join(d, "note.txt"), "w") as f:
                f.write("x")
        look = ("import sys; sys.path.insert(0, sys.argv[1]); import bounds; bounds.hold(lambda: [sys.argv[2]])\n"
                "for p in sys.argv[3:]:\n"
                "    try: open(sys.argv[2] + p).close(); print('opened')\n"
                "    except bounds.Out: print('refused')")
        r = subprocess.run([sys.executable, "-c", look, support.TOOLS, os.path.realpath(root), "/../note.txt", "/way/../note.txt", "/way/../../note.txt"],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.split(), ["opened", "refused", "refused"], r.stderr)

    def test_its_keys_and_its_ai_settings_are_its_own(self):
        for place in (".env", ".claude"):
            root = support.project(self)
            here, there = os.path.join(root, place), os.path.join(os.path.dirname(root), "theirs")
            os.rename(here, there) if os.path.exists(here) else os.makedirs(there)
            os.symlink(there, here)
            code, out = cli(root, "board", "boards", **NO)
            self.assertEqual((code, f"{place} in this project is a link to another place" in out), (1, True), out)
            self.assertEqual(cli(root, "board", "boards")[0], 0, "as Spliced comes, it is followed")

    def test_what_is_left_alone_is_said_once(self):
        root = support.project(self)
        away = os.path.join(os.path.dirname(root), "elsewhere")
        os.makedirs(away)
        for n in ("a", "b", "c", "d"):
            os.symlink(away, os.path.join(root, "library", n))
        code, out = cli(root, "doctor", **NO)
        self.assertEqual(code, 0, out)
        row = next(x for x in out.splitlines() if "Links that lead out of this project" in x)
        for n in ("a", "b", "c", "d"):
            self.assertIn(f"library/{n} leads to {away}", row)
        self.assertNotIn("Links that lead out", cli(root, "doctor")[1], "as Spliced comes, they are followed")
        self.assertEqual(bounds.told([{"path": x, "to": "/x"} for x in ("a", "b\x1b", "c", "d")], 2), "a leads to /x; b leads to /x; and 2 more")

    def test_everything_that_leads_out_is_listed(self):
        root, there = self.away("music", "layout")
        self.away("videos/away", root=root)
        os.symlink(os.path.join(root, "library"), os.path.join(root, "same"))   # to another place in the project
        os.makedirs(os.path.join(root, "remotion", "node_modules"))
        os.symlink("/", os.path.join(root, "remotion", "node_modules", "pkg"))
        got = bounds.leading_out(root, [("music", there, True), ("library", os.path.join(root, "library"), False)])
        self.assertEqual([(x["path"], x["layout"]) for x in got], [("music", True), ("videos/away", False)])
        self.assertEqual(got[0]["to"], there)


class App(Case):
    def test_a_folder_swapped_for_a_link_while_the_app_runs(self):
        root = support.project(self)
        self.away("videos/before", root=root)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        p = subprocess.Popen([sys.executable, os.path.join(support.TOOLS, "toolbox.py"), "--port", str(port), "--no-open"], cwd=root, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=environ(GOOD, SPLICED_PROJECT=root, **NO))

        def end():
            p.send_signal(signal.SIGTERM)
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
        self.addCleanup(end)

        def ask(path, body=None):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
            try:
                c.request("POST" if body is not None else "GET", path, body=json.dumps(body) if body is not None else None)
                r = c.getresponse()
                return r.status, r.read().decode("utf-8", "replace")
            finally:
                c.close()
        until = time.time() + 40
        while True:
            try:
                self.assertEqual(ask("/api/info")[0], 200)
                break
            except OSError:
                if time.time() > until or p.poll() is not None:
                    raise
                time.sleep(0.1)
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/events?tab=t", timeout=20) as r:   # each tab is told, as it opens or when the look is done
            line, until = "", time.time() + 20
            while "videos/before leads to" not in line and time.time() < until:   # (the stream never ends by itself)
                line = r.readline().decode()
        self.assertIn("elsewhere/videos/before", line)
        self.away("videos/away", root=root)   # one film that leads out: the app goes on
        self.assertEqual(ask("/api/own-films")[0], 200)
        _, there = self.away("library", root=root)
        was = held(there)
        for path, body in (("/api/info", None), ("/api/ops", {"ops": [{"op": "board.create", "name": "Away"}]}), ("/project/library/uploads/fixture-look-f1x7u0.png", None)):
            code, said = ask(path, body)
            self.assertEqual(code, 403, said[:200])
            self.assertIn("library in this project is a link to another place", said)
        self.assertEqual(held(there), was)
        os.remove(os.path.join(root, "library"))
        shutil.move(there, os.path.join(root, "library"))
        self.assertEqual(ask("/api/info")[0], 200, "the folder is back, and so is the app")


if __name__ == "__main__":
    unittest.main()

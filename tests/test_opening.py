"""Which folders may be opened as projects (projects.closed, a plug-in's may_open). Any, as Spliced comes; the stand-in (STANDIN_MAY_OPEN)
lets in only what is in the library's own folder, by no link, and no git worktree. Everything is in a folder of the test's own."""
import http.client, json, os, plistlib, re, shutil, socket, subprocess, sys, tempfile, time, unittest

import support
from test_bounds import cli, held
from test_plugins import GOOD, environ


def git(d, *a):
    subprocess.run(["git", "-c", "user.name=Ada", "-c", "user.email=ada@example.com", "-c", "init.defaultBranch=main", *a], cwd=d, check=True, capture_output=True)


class Opening(unittest.TestCase):
    def setUp(self):
        first = support.project(self)
        self.top = os.path.dirname(first)
        self.lib = os.path.join(self.top, "Spliced")
        os.makedirs(self.lib)
        self.mine = os.path.join(self.lib, "Acme")
        shutil.move(first, self.mine)
        self.far = os.path.join(self.top, "Documents", "Globex")
        shutil.copytree(self.mine, self.far)
        self.on = {"STANDIN_MAY_OPEN": "yes", "SPLICED_WORKSPACES": self.lib}

    def check(self, folder, **extra):
        code, out = cli(None, "projects", "check", folder, "--json", **{**self.on, **extra})
        self.assertEqual(code, 0, out)
        return json.loads(next(x for x in out.splitlines() if x.startswith("{")))

    def test_a_command_works_only_on_a_project_that_may_be_opened(self):
        was = held(self.far)
        self.assertEqual(cli(self.mine, "board", "boards", **self.on)[0], 0)
        for how in (dict(root=self.far), dict(root=None, cwd=self.far)):
            for args in (("board", "new", "Away"), ("film", "list"), ("agents", "install"), ("open", "--background", "--no-open")):
                code, out = cli(how["root"], *args, cwd=how.get("cwd"), **self.on)
                self.assertEqual((code, "opens only what is in its folder" in out), (1, True), out)
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "board.py"), "boards"], capture_output=True, text=True, env=environ(GOOD, SPLICED_PROJECT=self.far, **self.on))
        self.assertEqual((r.returncode, "opens only" in r.stderr), (1, True), "a tool run by itself asks too")
        self.assertEqual(held(self.far), was, "trying changed nothing")

    def test_a_new_project_is_made_only_where_one_may_be_opened(self):
        away, here = os.path.join(self.top, "Documents", "New"), os.path.join(self.lib, "New")
        for cmd in (("init",), ("setup", "--no-kit", "--no-render", "--no-open")):
            code, out = cli(None, cmd[0], away, *cmd[1:], **self.on)
            self.assertEqual((code, "opens only" in out), (1, True), out)
            self.assertFalse(os.path.exists(away))
        log = os.path.join(self.top, "asked")
        self.assertEqual(cli(None, "init", here, STANDIN_OPEN_LOG=log, **self.on)[0], 0)
        with open(log) as f:
            self.assertEqual({(x["folder"], x["new"]) for x in map(json.loads, f)}, {(here, True)}, "asked as a new one")
        code, out = cli(None, "projects", "place", "Acme", "--json", **self.on)
        self.assertEqual(json.loads(next(x for x in out.splitlines() if x.startswith("{"))), {"folder": os.path.join(self.lib, "Acme 2")})

    def test_what_a_plugin_is_told(self):
        self.assertEqual((self.check(self.mine)["ok"], self.check(os.path.join(self.mine, "library"))["folder"]), (True, self.mine))
        new = self.check(os.path.join(self.top, "Documents"))
        self.assertEqual((new["ok"], new["new"]), (False, True))
        log = os.path.join(self.top, "asked")
        self.check(self.mine, STANDIN_OPEN_LOG=log)
        with open(log) as f:
            self.assertEqual(json.loads(f.readline()), {"folder": self.mine, "root": self.mine, "new": False, "library": self.lib, "library_root": self.lib, "in_library": True,
                                                        "worktree": False, "main": None, "link": None})
        os.rename(self.lib, self.lib + "-disk")
        os.symlink(self.lib + "-disk", self.lib)
        for named in (self.mine, os.path.join(self.lib + "-disk", "Acme")):
            self.assertIn(f"through {self.lib}, which leads to {self.lib}-disk", self.check(named)["said"])
        self.assertTrue(self.check(self.mine, STANDIN_MAY_OPEN="")["ok"], "as Spliced comes, it opens")

    def test_a_plugin_that_cant_say_opens_nothing(self):
        got = self.check(self.mine, STANDIN_MAY_OPEN="breaks")
        self.assertEqual((got["ok"], "couldn't be told" in got["said"]), (False, True))
        for how in ("leaves", "unsayable", "false", "number"):
            got = self.check(self.mine, STANDIN_MAY_OPEN=how)
            self.assertEqual((how, got["ok"], "couldn't be told" in got["said"]), (how, False, True))
            code, out = cli(self.mine, "board", "boards", **{**self.on, "STANDIN_MAY_OPEN": how})
            self.assertEqual((code, "couldn't be told" in out, "Traceback" in out), (1, True, False), out)
        self.assertTrue(self.check(self.mine, STANDIN_MAY_OPEN="true")["ok"], "True is a yes, as None is")

    def test_a_command_the_person_stops_ends_quietly(self):
        new = os.path.join(self.lib, "New")
        for args in ((self.mine, "board", "boards"), (None, "init", new), (None, "projects", "check", self.mine, "--json")):
            code, out = cli(*args, **{**self.on, "STANDIN_MAY_OPEN": "stopped"})
            self.assertEqual((code, [x for x in out.splitlines() if "was left out: its command" not in x]), (130, []), args)
        self.assertFalse(os.path.exists(new))

    def test_a_plugins_words_are_only_words(self):
        got = self.check(self.mine, STANDIN_MAY_OPEN="colours")
        self.assertEqual((got["title"], got["said"], got["label"]), ("[31mNo", "Not here]0;x today. Try another.", "Go"))
        code, out = cli(self.mine, "board", "boards", **{**self.on, "STANDIN_MAY_OPEN": "colours"})
        self.assertEqual((code, "Not here]0;x today." in out, [c for c in out if c in "\x1b\x07\x9b\u202e"]), (1, True, []), out)

    def test_a_copy_that_keeps_the_projects_needs_a_yes(self):
        keeps = {"SPLICED_KEEPS_PROJECTS": "1", "HOME": self.top}
        self.assertEqual(cli(self.mine, "board", "boards", HOME=self.top)[0], 0, "as Spliced comes, nobody has to answer")
        for extra in ({}, {"SPLICED_NO_PLUGINS": "1", "STANDIN_MAY_OPEN": "true"}):
            for args in ((self.mine, "board", "boards"), (None, "init", os.path.join(self.lib, "New")), (None, "projects", "place", "New")):
                code, out = cli(*args, **keeps, **extra)
                self.assertEqual((code, "didn't load" in out), (1, True), out)
        self.assertFalse(os.path.exists(os.path.join(self.lib, "New")))
        self.assertEqual(cli(self.mine, "board", "boards", STANDIN_MAY_OPEN="yes", **keeps)[0], 0)

    def test_the_engine_inside_such_an_app_knows_by_itself(self):
        for i, (key, on) in enumerate((({}, False), ({"SplicedKeepsProjects": False}, False), ({"SplicedKeepsProjects": True}, True), ({"SplicedKeepsProjects": "YES"}, True))):
            inside = os.path.join(self.top, f"{i}.app", "Contents")
            engine = os.path.join(inside, "Resources", "engine", "spliced")
            shutil.copytree(support.TOOLS, engine, ignore=lambda d, names: [n for n in names if not n.endswith(".py")])
            with open(os.path.join(inside, "Info.plist"), "wb") as f:
                plistlib.dump(key, f)
            r = subprocess.run([sys.executable, os.path.join(engine, "projects.py"), "check", self.mine, "--json"], capture_output=True, text=True, env=environ(HOME=self.top))
            self.assertEqual(json.loads(r.stdout)["ok"], not on, (key, r.stdout + r.stderr))
        for made in ("mac/Resources/Info.plist", "mac/build/Spliced.app/Contents/Info.plist"):   # (what is shipped has no such key, and a host's is a real true or false)
            if os.path.isfile(os.path.join(support.REPO, made)):
                with open(os.path.join(support.REPO, made), "rb") as f:
                    self.assertIsInstance(plistlib.load(f).get("SplicedKeepsProjects", False), bool, made)

    def test_where_a_new_project_goes(self):
        def place(name, cwd=None, code=0, **extra):
            got, out = cli(None, "projects", "place", name, "--json", cwd=cwd, **{"HOME": self.top, **extra})
            self.assertEqual(got, code, out)
            return json.loads(next(x for x in out.splitlines() if x.startswith("{")))
        os.symlink(self.far, os.path.join(self.lib, "Linked"))
        os.symlink(os.path.join(self.top, "nothing"), os.path.join(self.lib, "Gone"))
        self.assertEqual([place(n) for n in ("Linked", "Gone", "--json")], [{"folder": os.path.join(self.lib, n)} for n in ("Linked 2", "Gone 2", "--json")])
        self.assertEqual(len({place("Acme launch of nowhere", cwd=d, HOME="films")["folder"] for d in (self.lib, self.far)}), 1, "a HOME that is no whole path")
        other = {"SPLICED_WORKSPACES": os.path.join(self.top, "Other"), "STANDIN_MAY_OPEN": "yes"}
        self.assertEqual(place("New", **other)["folder"], os.path.join(self.top, "Other", "New"))
        keeps = {**other, "SPLICED_KEEPS_PROJECTS": "1"}
        self.assertEqual(place("New", **keeps)["folder"], os.path.join(self.lib, "New"))
        self.assertIn("SPLICED_WORKSPACES names another folder", cli(self.mine, "doctor", HOME=self.top, **keeps)[1])
        self.assertNotIn("SPLICED_WORKSPACES", cli(self.mine, "doctor", HOME=self.top, **other, SPLICED_KEEPS_PROJECTS="0")[1])

    def test_a_project_behind_a_linked_folder_is_told_by_where_it_really_is(self):
        os.symlink(os.path.dirname(self.far), os.path.join(self.lib, "Clients"))
        for named in (self.far, os.path.join(self.lib, "Clients", "Globex")):
            log = os.path.join(self.top, "asked")
            code, out = cli(named, "board", "boards", STANDIN_OPEN_LOG=log, **self.on)
            self.assertEqual((code, "The stand-in opens" in out), (1, True), out)
            with open(log) as f:
                asked = json.loads(f.readlines()[-1])
            self.assertEqual((asked["root"], asked["library_root"], asked["in_library"]), (self.far, self.lib, False))

    def test_a_git_worktree_is_told_apart(self):
        git(self.mine, "init", "-q")
        self.assertTrue(self.check(self.mine)["ok"], "an ordinary project that uses git")
        git(self.mine, "add", "-A")
        git(self.mine, "commit", "-qm", "one")
        tree = os.path.join(self.lib, "tree")
        git(self.mine, "worktree", "add", "-q", tree)
        got = self.check(tree)
        self.assertEqual((got["ok"], got["title"], got["instead"], got["label"]), (False, "A working copy", self.mine, "Open the main project"))
        self.assertTrue(self.check(tree, STANDIN_MAY_OPEN="")["ok"])
        self.assertEqual(cli(tree, "board", "boards", SPLICED_WORKSPACES=self.lib)[0], 0, "as Spliced comes, a worktree is worked on")
        os.rename(os.path.join(self.mine, ".git"), os.path.join(self.top, "gone"))
        got = self.check(tree)
        self.assertEqual((got["title"], got["instead"]), ("A working copy", None), "with its main project gone it is still one")

    def test_an_ai_app_is_told_why(self):
        said = "".join(json.dumps(m) + "\n" for m in ({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                                                      {"jsonrpc": "2.0", "method": "notifications/initialized"}, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                                                      {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "project_info", "arguments": {}}}))
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.far, "mcp"], input=said, capture_output=True, text=True, timeout=60,
                           env=environ(GOOD, **self.on))
        first, tools, call = map(json.loads, r.stdout.splitlines())
        self.assertIn("opens only", first["result"]["instructions"])
        self.assertEqual([t["name"] for t in tools["result"]["tools"]], ["project_info"])
        self.assertEqual((call["result"]["isError"], "opens only" in call["result"]["content"][0]["text"]), (True, True))

    def test_the_apps_switcher_asks_too(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        config = os.path.join(self.top, "config")
        env = environ(GOOD, SPLICED_PROJECT=self.mine, XDG_CONFIG_HOME=config, **self.on)
        p = subprocess.Popen([sys.executable, os.path.join(support.TOOLS, "toolbox.py"), "--port", str(port), "--no-open"], cwd=self.mine, env=env, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(p.wait, 10)
        self.addCleanup(p.terminate)

        def ask(path, body):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
            try:
                c.request("POST" if body else "GET", path, body=json.dumps(body) if body else None)
                r = c.getresponse()
                return r.status, json.loads(r.read())
            finally:
                c.close()
        until = time.time() + 40
        while True:
            try:
                ask("/api/info", None)
                break
            except OSError:
                if time.time() > until or p.poll() is not None:
                    raise
                time.sleep(0.1)
        with open(os.path.join(config, "spliced", "projects.json"), "w") as f:
            json.dump([{"root": self.far, "opened": 1}], f)
        for path, body in (("/api/projects/open", {"root": self.far}), ("/api/projects/new", {"folder": self.far}), ("/api/projects/new", {"folder": os.path.join(self.top, "Documents", "New")})):
            code, got = ask(path, body)
            self.assertEqual((code, "opens only" in got.get("error", "")), (403, True), got)
        self.assertFalse(os.path.exists(os.path.join(self.top, "Documents", "New")))


@unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "the Mac app's own code, on a Mac")
class MacApp(unittest.TestCase):
    MAIN = r"""import Foundation
let cmd = URL(fileURLWithPath: CommandLine.arguments[1])
if CommandLine.arguments.last == "new" {
    Work.limit = 2
    var done = false, last = Date(), longest = 0.0
    let beat = Timer(timeInterval: 0.02, repeats: true) { _ in longest = max(longest, Date().timeIntervalSince(last)); last = Date() }
    RunLoop.main.add(beat, forMode: .common)
    Work.show = { say in print("shows", say, Thread.isMainThread); return { print("hides", Thread.isMainThread) } }
    last = Date()
    let moment = Double(CommandLine.arguments[3])!, past = Date().addingTimeInterval(moment < 10 ? moment + 0.2 : 0)
    Work.start("Making it", after: moment, { Work.new(cmd, "Acme") }) { made in
        print(made.folder?.path ?? made.why, Thread.isMainThread)
        done = true
    }
    while !done { RunLoop.main.run(until: Date().addingTimeInterval(0.02)) }
    repeat { RunLoop.main.run(until: Date().addingTimeInterval(0.2)) } while Date() < past
    print(longest < 0.8 ? "went on" : "stood still for \(longest) s")
    exit(0)
}
if CommandLine.arguments.count > 3 { Gate.limit = 1.5 }
let no = Gate.why(cmd, URL(fileURLWithPath: CommandLine.arguments[2]))
print(Gate.keeps, no.map { [$0.title, $0.said, $0.instead?.path ?? "-", $0.label].joined(separator: "|") } ?? "opens")
let at = Gate.place(cmd, "Acme")
print(at.folder?.path ?? at.why)
print(no.map { Gate.buttons($0, there: true).map(\.title).joined(separator: "|") } ?? "-", Gate.why(nil, cmd) == Gate.unsaid)
"""
    UNSAID = "couldn't tell whether this folder may be opened"

    @classmethod
    def setUpClass(cls):
        cls.top = os.path.realpath(tempfile.mkdtemp(prefix="spliced-gate-"))
        cls.addClassCleanup(shutil.rmtree, cls.top, ignore_errors=True)
        with open(os.path.join(cls.top, "main.swift"), "w") as f:
            f.write(cls.MAIN)
        src = os.path.join(support.REPO, "mac", "Sources", "Spliced")
        cls.exe = os.path.join(cls.top, "gate")
        subprocess.run(["swiftc", "-o", cls.exe, os.path.join(cls.top, "main.swift"), *(os.path.join(src, f"{x}.swift") for x in ("Gate", "Engine", "Work"))], check=True, timeout=300)

    def app(self, key):
        """The gate in an app of its own, with this in its Info.plist."""
        d = tempfile.mkdtemp(dir=self.top, suffix=".app")
        os.makedirs(os.path.join(d, "Contents", "MacOS"))
        with open(os.path.join(d, "Contents", "Info.plist"), "wb") as f:
            plistlib.dump({"CFBundleIdentifier": "com.example.gate", "CFBundleExecutable": "gate", **key}, f)
        return shutil.copy(self.exe, os.path.join(d, "Contents", "MacOS", "gate"))

    def run_(self, exe, engine, *more, **extra):
        root = self.root = support.project(self)
        cmd = os.path.join(os.path.dirname(root), "engine")   # (not "spliced": ~/Spliced is the same name on a Mac)
        with open(cmd, "w") as f:
            f.write("#!/bin/sh\n" + engine)
        os.chmod(cmd, 0o755)
        home = os.path.dirname(root)
        r = subprocess.run([exe, cmd, root, *more], capture_output=True, text=True, timeout=60, env=environ(GOOD, SHELL="/bin/sh", HOME=home, CFFIXED_USER_HOME=home, **extra))
        self.assertEqual(r.returncode, 0, r.stderr)
        return [x.replace(home, "~").replace(home.removeprefix("/private"), "~") for x in r.stdout.splitlines()]

    REAL = f"echo something first\nexec '{sys.executable}' '{os.path.join(support.TOOLS, 'cli.py')}' \"$@\"\n"

    def test_as_spliced_comes(self):
        for key in ({}, {"SplicedKeepsProjects": False}):
            exe = self.app(key)
            self.assertEqual(self.run_(exe, self.REAL)[:2], ["false opens", "~/Spliced/Acme"])
            self.assertEqual(self.run_(exe, "echo '[]'\n")[1], "~/Spliced/Acme", "an engine from before it was asked: workspaces are made as they were")

    def test_a_copy_that_keeps_the_projects_opens_only_on_a_clear_yes(self):
        for key in (True, "YES", 1):
            exe = self.app({"SplicedKeepsProjects": key})
            self.assertEqual(self.run_(exe, self.REAL, STANDIN_MAY_OPEN="true"), ["true opens", "~/Spliced/Acme", "- true"], key)
        self.assertEqual(self.run_(exe, self.REAL, STANDIN_MAY_OPEN="yes")[0::2], ["true |The stand-in opens only what is in its folder.|-|", "OK|Show in Finder true"])
        self.assertIn("didn't load", self.run_(exe, self.REAL)[0], "no plug-in answered")
        self.assertIn("couldn't be told", self.run_(exe, self.REAL, STANDIN_MAY_OPEN="leaves")[0])
        for engine in ("echo '[]'\n", "echo '[\n {\"root\": \"/x\"}\n]'\n", "exit 3\n", "true\n", "echo '{\"ok\": true}'; exit 1\n", "echo '{\"ok\": \"yes\"}'\n"):
            got = self.run_(exe, engine)
            self.assertIn(self.UNSAID, got[0], engine)
            self.assertIn("couldn't tell where the new workspace goes", got[1], engine)
        other = self.run_(exe, "echo '{\"ok\": false, \"said\": \"No.\", \"instead\": \"/x\"}'\n")
        self.assertEqual((other[0], other[2]), ("true |No.|/x|", "Open the Other One|Cancel|Show in Finder true"))

    def test_an_engine_that_never_answers_is_ended(self):
        exe, pids = self.app({"SplicedKeepsProjects": True}), os.path.join(self.top, "pids")
        for how in ("sleep 300 & echo $! >> PIDS; echo $$ >> PIDS; trap '' TERM; wait; sleep 300", "echo $$ >> PIDS; exec >&- 2>&-; exec sleep 300"):
            got = self.run_(exe, "[ \"$1\" = --version ] && exit 0\n" + how.replace("PIDS", f"'{pids}'") + "\n", "quick")
            self.assertIn(self.UNSAID, got[0])
        with open(pids) as f:
            left = [int(x) for x in f]
        self.assertEqual(len(left), 6)
        time.sleep(0.3)
        for pid in left:
            with self.assertRaises(ProcessLookupError, msg="nothing it started is left"):
                os.kill(pid, 0)

    def test_a_new_workspace_is_made_beside_the_app(self):
        exe, pids = self.app({}), os.path.join(self.top, "making")
        said = lambda: os.path.join(os.path.dirname(self.root), "Spliced", "Acme")
        self.assertEqual(self.run_(exe, self.REAL, "60", "new"), ["~/Spliced/Acme true", "went on"], "one that is soon done shows nothing")
        self.assertTrue(os.path.isfile(os.path.join(said(), "spliced.json")))
        place = "case \"$1\" in --version) exit 0;; projects) echo \"{\\\"folder\\\": \\\"$HOME/Spliced/Acme\\\"}\"; exit 0;; esac\n"
        got = self.run_(exe, place + f"echo $$ >> '{pids}'; exec sleep 300\n", "0.3", "new")
        self.assertEqual((got[:2], "didn't answer in time" in got[2], got[3:]), (["shows Making it true", "hides true"], True, ["went on"]), got)
        self.assertFalse(os.path.exists(said()), "nothing half made is left")
        with open(pids) as f, self.assertRaises(ProcessLookupError):
            os.kill(int(f.read()), 0)
        self.assertEqual(self.run_(exe, place + "echo No room; echo x > \"$2/theirs\"; exit 1\n", "2", "new"), ["No room", " true", "went on"], "nor when its moment comes after it is done")
        self.assertEqual(os.listdir(said()), ["theirs"], "a folder with something in it stays")
        self.assertIn("without saying why", self.run_(exe, place + "exit 0\n", "60", "new")[0], "no project was made, whatever it says")

    def test_the_app_never_waits_for_the_engine_itself(self):
        with open(os.path.join(support.REPO, "mac", "Sources", "Spliced", "AppDelegate.swift")) as f:
            code = f.read()
        self.assertEqual(re.findall(r"Engine\.(?:run|version)\(", code), [])
        calls = re.findall(r".*(?:Gate\.(?:why|place|prepare)|Work\.(?:make|new))\(.*", code)
        self.assertEqual((len(calls), [x for x in calls if not re.search(r"Work\.start\(.*, \{ (?:Gate|Work)\.\w+\(.*\) \}\) \{", x)]), (3, []))
        self.assertIn("Work.show = Waiting.show", code)

    def test_every_way_in_goes_through_the_question(self):
        with open(os.path.join(support.REPO, "mac", "Sources", "Spliced", "AppDelegate.swift")) as f:
            code = f.read()
        self.assertEqual(len(re.findall(r"ProjectWindowController\(project:", code)), 1, "one place makes a project's window")
        self.assertEqual(len(re.findall(r"[^.\w]show\(|\.show\(", code)) - 1, 1, "and only the question leads to it")
        self.assertIn("ask(project) { [weak self] in self?.show(project", code)
        self.assertIn("guard Gate.keeps else { return go() }\n        let cmd = Engine.command\n", code, "a missing engine is asked about too, which is a no")
        self.assertNotIn("homeDirectoryForCurrentUser", code, "where projects go is the engine's to say")


if __name__ == "__main__":
    unittest.main()

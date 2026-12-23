"""Which folders may be opened as projects (projects.closed, a plug-in's may_open). Any, as Spliced comes; the stand-in (STANDIN_MAY_OPEN)
lets in only what is in the library's own folder, by no link, and no git worktree. Everything is in a folder of the test's own."""
import http.client, json, os, re, shutil, socket, subprocess, sys, time, unittest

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
        self.assertEqual(cli(None, "init", here, **self.on)[0], 0)
        code, out = cli(None, "projects", "place", "Acme", "--json", **self.on)
        self.assertEqual(json.loads(next(x for x in out.splitlines() if x.startswith("{"))), {"folder": os.path.join(self.lib, "Acme 2")})

    def test_what_a_plugin_is_told(self):
        self.assertEqual((self.check(self.mine)["ok"], self.check(os.path.join(self.mine, "library"))["folder"]), (True, self.mine))
        new = self.check(os.path.join(self.top, "Documents"))
        self.assertEqual((new["ok"], new["new"]), (False, True))
        log = os.path.join(self.top, "asked")
        self.check(self.mine, STANDIN_OPEN_LOG=log)
        with open(log) as f:
            self.assertEqual(json.loads(f.readline()), {"folder": self.mine, "root": self.mine, "new": False, "library": self.lib, "in_library": True,
                                                        "worktree": False, "main": None, "link": None})
        os.rename(self.lib, self.lib + "-disk")
        os.symlink(self.lib + "-disk", self.lib)
        for named in (self.mine, os.path.join(self.lib + "-disk", "Acme")):
            self.assertIn(f"through {self.lib}, which leads to {self.lib}-disk", self.check(named)["said"])
        self.assertTrue(self.check(self.mine, STANDIN_MAY_OPEN="")["ok"], "as Spliced comes, it opens")

    def test_a_plugin_that_cant_say_opens_nothing(self):
        got = self.check(self.mine, STANDIN_MAY_OPEN="breaks")
        self.assertEqual((got["ok"], "couldn't be told" in got["said"]), (False, True))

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
    MAIN = """import Foundation
let cmd = URL(fileURLWithPath: CommandLine.arguments[1])
let no = Gate.why(cmd, URL(fileURLWithPath: CommandLine.arguments[2]))
print(Gate.keeps, no.map { [$0.title, $0.said, $0.instead?.path ?? "-", $0.label].joined(separator: "|") } ?? "opens")
let at = Gate.place(cmd, "Acme")
print(at.folder?.path ?? at.why)
"""

    def test_it_asks_the_engine(self):
        root = support.project(self)
        top = os.path.dirname(root)
        with open(os.path.join(top, "main.swift"), "w") as f:
            f.write(self.MAIN)
        src = os.path.join(support.REPO, "mac", "Sources", "Spliced")
        exe = os.path.join(top, "gate")
        r = subprocess.run(["swiftc", "-o", exe, os.path.join(top, "main.swift"), os.path.join(src, "Gate.swift"), os.path.join(src, "Engine.swift")], capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        lib = os.path.join(top, "Library")

        def run(engine, **extra):
            cmd = os.path.join(top, "spliced")
            with open(cmd, "w") as f:
                f.write("#!/bin/sh\n" + engine)
            os.chmod(cmd, 0o755)
            r = subprocess.run([exe, cmd, root], capture_output=True, text=True, timeout=60, env=environ(GOOD, SPLICED_WORKSPACES=lib, SHELL="/bin/sh", **extra))
            self.assertEqual(r.returncode, 0, r.stderr)
            return r.stdout.splitlines()
        real = f"echo something first\nexec '{sys.executable}' '{os.path.join(support.TOOLS, 'cli.py')}' \"$@\"\n"
        self.assertEqual(run(real), ["false opens", os.path.join(lib, "Acme")], "as Spliced comes: nobody is asked, and one place says where new ones go")
        self.assertEqual(run(real, STANDIN_MAY_OPEN="yes")[0], "false |The stand-in opens only what is in its folder.|-|")
        older = run("echo '[]'\n")
        self.assertEqual(older[0], "false opens", "an engine that can't answer refuses by itself as it starts")
        self.assertIn("may be older than the app", older[1])

    def test_every_way_in_goes_through_the_question(self):
        with open(os.path.join(support.REPO, "mac", "Sources", "Spliced", "AppDelegate.swift")) as f:
            code = f.read()
        self.assertEqual(len(re.findall(r"ProjectWindowController\(project:", code)), 1, "one place makes a project's window")
        self.assertEqual(len(re.findall(r"[^.\w]show\(|\.show\(", code)) - 1, 1, "and only the question leads to it")
        self.assertIn("ask(project) { [weak self] in self?.show(project", code)
        self.assertNotIn("homeDirectoryForCurrentUser", code, "where projects go is the engine's to say")


if __name__ == "__main__":
    unittest.main()

"""Whose request it is (spliced/person.py): what can't be told is never the person."""
import errno, json, os, socket, stat, subprocess, sys, tempfile, time, unittest
import urllib.error, urllib.request
from types import SimpleNamespace
from unittest import mock

import support

sys.path.insert(0, support.TOOLS)
import person


def blind(folder, script):
    """A stand-in for ps or lsof that does this."""
    p = os.path.join(tempfile.mkdtemp(dir=folder), "standin")
    with open(p, "w") as f:
        f.write(f"#!/bin/sh\n{script}\n")
    os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
    return p


def proc(folder, *rows):
    """A /proc of these programs: (pid, parent, name, its command line's words)."""
    d = tempfile.mkdtemp(dir=folder)
    for pid, up, name, words in rows:
        os.mkdir(os.path.join(d, str(pid)))
        with open(os.path.join(d, str(pid), "stat"), "w") as f:
            f.write(f"{pid} ({name}) S {up} {pid} {pid} 0 -1 4194560 1 0\n")
        with open(os.path.join(d, str(pid), "cmdline"), "w") as f:
            f.write("".join(w + "\0" for w in words))
    os.mkdir(os.path.join(d, "sys"))
    return d


class Whose(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp = t.name
        self.click = SimpleNamespace(headers={"Origin": "http://localhost:1"}, client_address=("127.0.0.1", 2), server=SimpleNamespace(server_port=1))

    def test_only_what_is_known_to_be_the_person(self):
        for peer, ai, want in ((None, None, ""), (7, None, ""), (7, True, "ai"), (7, False, "person")):
            with mock.patch.object(person, "peer", return_value=peer), mock.patch.object(person, "under_ai", return_value=ai):
                self.assertEqual((person.whose(self.click), person.clicked(self.click)), (want, want == "person"), (peer, ai))
                self.assertEqual(person.refusal(self.click, "An AI's window"), "An AI's window" if want else person.UNTOLD)
        self.assertEqual(person.whose(SimpleNamespace(headers={})), "ai", "a command")

    def test_ps_missing_failing_or_hanging(self):
        """The connection's program is known, and who runs it isn't."""
        empty = os.path.join(self.tmp, "none")
        with mock.patch.object(person, "peer", return_value=os.getpid()), mock.patch.object(person, "WAIT", 0.3), mock.patch.object(person, "PROC", os.path.join(self.tmp, "none")):
            for name, path in (("missing", empty), ("failing", blind(self.tmp, "exit 1")), ("hanging", blind(self.tmp, "exec sleep 30"))):
                began = time.time()
                with mock.patch.object(person, "PS", (path,)):
                    self.assertEqual((person.whose(self.click), person.clicked(self.click)), ("", False), name)
                self.assertLess(time.time() - began, 5, name)

    def test_the_path_names_no_program_that_is_asked(self):
        """A look-alike first on the PATH is never run: what the system's own say is what counts."""
        d, ran = tempfile.mkdtemp(dir=self.tmp), os.path.join(self.tmp, "ran")
        for name in ("ps", "lsof"):
            os.rename(blind(self.tmp, f"echo {name} >> '{ran}'; echo '{os.getpid()} 1 zsh'"), os.path.join(d, name))
        want, port = person.under_ai(os.getpid()), 9
        with mock.patch.dict(os.environ, {"PATH": d}):
            self.assertEqual(person.under_ai(os.getpid()), want)
            self.assertIn("ython", " ".join(map(str, person.processes()[os.getpid()])))
            person.peer(port, port)
        self.assertFalse(os.path.exists(ran))

    def test_linux_says_it_without_ps(self):
        """No ps, one that fails, one that hangs, one that says nothing: /proc tells the person's browser from an AI's."""
        rows = [(1, 0, "init", ["/sbin/init"]), (40, 1, "a) S 1 (b", ["/opt/a) S 1 (b", "-x"]), (50, 40, "firefox", ["/usr/lib/firefox/firefox"]),
                (60, 1, "node", ["node", "/usr/lib/node_modules/@openai/codex/bin/codex.js"]), (61, 60, "chrome", ["/opt/chrome", "--type=x"]),
                (70, 1, "claude", ["claude"]), (71, 70, "chrome", ["/opt/chrome"]), (80, 1, "kthread", [])]
        at = proc(self.tmp, *rows)
        paths = {"missing": os.path.join(self.tmp, "none"), "failing": blind(self.tmp, "exit 1"), "hanging": blind(self.tmp, "exec sleep 30"), "silent": blind(self.tmp, "exit 0"),
                 "half": blind(self.tmp, 'case "$*" in *ppid*) echo "61 1 chrome"; echo "71 1 chrome"; echo "50 1 firefox";; *) exit 1;; esac')}
        with mock.patch.object(person, "WAIT", 0.3), mock.patch.object(person, "PROC", at):
            for name, path in paths.items():
                with mock.patch.object(person, "PS", (path,)):
                    for pid, want in ((50, "person"), (61, "ai"), (71, "ai"), (99, "")):
                        with self.subTest(name, pid=pid), mock.patch.object(person, "peer", return_value=pid):
                            self.assertEqual(person.whose(self.click), want)
                    self.assertEqual(person.processes()[40], [1, "a) S 1 (b", "/opt/a) S 1 (b -x"])

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root reads everything")
    def test_a_proc_that_cant_be_read(self):
        """Neither way says it: not the person."""
        rows = [(1, 0, "init", ["/sbin/init"]), (40, 1, "node", ["node", "x.js"]), (50, 40, "firefox", ["/usr/lib/firefox/firefox"])]
        def whole(d): os.chmod(d, 0)
        def line(d): os.chmod(os.path.join(d, "50", "cmdline"), 0)
        def what_runs_it(d): os.chmod(os.path.join(d, "40", "cmdline"), 0)   # (left out, the browser would look like nobody's but the person's)
        def stat_(d): os.chmod(os.path.join(d, "50", "stat"), 0)
        def broken(d):
            with open(os.path.join(d, "50", "stat"), "w") as f:
                f.write("50 (firefox")
        with mock.patch.object(person, "PS", ()), mock.patch.object(person, "peer", return_value=50):
            with mock.patch.object(person, "PROC", proc(self.tmp, *rows)):
                self.assertEqual(person.whose(self.click), "person")
            for spoil in (whole, line, what_runs_it, stat_, broken):
                d = proc(self.tmp, *rows)
                spoil(d)
                self.addCleanup(os.chmod, d, 0o700)
                with self.subTest(spoil.__name__), mock.patch.object(person, "PROC", d):
                    self.assertEqual((person.whose(self.click), person.clicked(self.click)), ("", False))

    def test_a_file_closed_during_the_look_hides_no_browser(self):
        """Linux: whose open file the connection is. One that is gone is passed over; whatever else goes wrong, nobody is found."""
        d = proc(self.tmp, (1, 0, "init", ["/sbin/init"]), (50, 1, "firefox", ["/usr/lib/firefox/firefox"]), (60, 1, "claude", ["claude"]), (61, 60, "chrome", ["/opt/chrome"]))
        os.mkdir(os.path.join(d, "net"))
        with open(os.path.join(d, "net", "tcp"), "w") as f:
            f.write("  sl  local_address rem_address\n   0: 0100007F:0002 0100007F:0001 01 0:0 0:0 0 1000 0 777 1\n")
        for pid in (1, 50, 60, 61):
            os.mkdir(os.path.join(d, str(pid), "fd"))
            os.symlink("/dev/null", os.path.join(d, str(pid), "fd", "0"))
        at = lambda p: d + p[len("/proc"):] if str(p).startswith("/proc") else p
        listdir, readlink = os.listdir, os.readlink

        def look(pid, went=None, folder=None):
            """Whose click it is when `pid` has the connection and its file 3, listed before it, answers so (or its whole folder does)."""
            def names(p):
                if folder and p == f"/proc/{pid}/fd":
                    raise folder
                return sorted(listdir(at(p)) + (["3"] if went and p == f"/proc/{pid}/fd" else []))
            def link(p):
                if went and p == f"/proc/{pid}/fd/3":
                    if isinstance(went, str):
                        return went
                    raise went
                return readlink(at(p))
            mine = os.path.join(d, str(pid), "fd", "7")
            os.symlink("socket:[777]", mine)
            try:
                with mock.patch.object(person, "open", lambda p, *a, **k: open(at(p), *a, **k), create=True), mock.patch.object(person.os, "listdir", names), \
                        mock.patch.object(person.os, "readlink", link), mock.patch.object(person, "peer", person._proc_peer), \
                        mock.patch.object(person, "PROC", d), mock.patch.dict(os.environ, {"PATH": ""}):
                    return person.whose(self.click)
            finally:
                os.remove(mine)
        gone = FileNotFoundError(errno.ENOENT, "gone")
        self.assertEqual((look(50), look(61)), ("person", "ai"))
        self.assertEqual((look(50, gone), look(61, gone)), ("person", "ai"), "one file closed meanwhile")
        self.assertEqual(look(50, "/somewhere/else (deleted)"), "person", "another file of its own")
        for e in (errno.EACCES, errno.EPERM, errno.ESRCH, errno.EIO, errno.EINVAL, errno.ELOOP, errno.ENOTDIR):
            self.assertEqual(look(50, OSError(e, "no")), "", errno.errorcode[e])
        for e in (errno.ENOENT, errno.EACCES, errno.ESRCH):
            self.assertEqual(look(50, folder=OSError(e, "no")), "", "its whole folder: " + errno.errorcode[e])

    @unittest.skipUnless(sys.platform.startswith("linux"), "this machine's own /proc")
    def test_this_machine(self):
        with mock.patch.object(person, "PS", ()):
            me = person.processes()[os.getpid()]
        self.assertEqual(me[0], os.getppid())
        self.assertIn("python", me[2])

    def test_lsof_missing_failing_or_hanging(self):
        real = os.path.exists
        with mock.patch.object(person, "WAIT", 0.3), mock.patch.object(person.os.path, "exists", lambda p: p != "/proc/net/tcp" and real(p)):
            for name, at in (("missing", os.path.join(self.tmp, "none")), ("failing", blind(self.tmp, "exit 1")), ("hanging", blind(self.tmp, "exec sleep 30"))):
                with mock.patch.object(person, "LSOF", (at,)):
                    self.assertEqual((person.whose(self.click), person.clicked(self.click)), ("", False), name)


class OnThePage(unittest.TestCase):
    """The server when this machine can't say whose a click is: nothing is deleted, replaced or changed by hand, and the page is told why."""

    def app(self, **more):
        """The project, and how to ask its app, on a machine whose ps fails."""
        root = support.project(self)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        env.update(SPLICED_PROJECT=root, SPLICED_OFFLINE="1", SPLICED_PICKER="false", XDG_CONFIG_HOME=os.path.join(os.path.dirname(root), "config"))
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        with open(os.path.join(os.path.dirname(root), "log"), "w") as log:
            p = subprocess.Popen([*support.as_person("toolbox.py"), "--port", str(port), "--no-open"], env={**env, "TESTS_PS": blind(os.path.dirname(root), "exit 1"), **more}, stdout=log, stderr=log)
        self.addCleanup(p.wait), self.addCleanup(p.terminate)
        base = f"http://localhost:{port}"

        def ask(method, path, body=None):
            q = urllib.request.Request(base + path, None if body is None else json.dumps(body).encode(), {"Origin": base}, method=method)
            try:
                with urllib.request.urlopen(q, timeout=20) as f:
                    return f.status, json.load(f)
            except urllib.error.HTTPError as e:
                with e:
                    return e.code, json.load(e)
        for _ in range(200):
            try:
                ask("GET", "/api/info")
                break
            except OSError:
                time.sleep(0.05)
        return root, ask

    @unittest.skipUnless(sys.platform.startswith("linux"), "where /proc says it")
    def test_linux_without_ps_works_on(self):
        root, ask = self.app()
        self.assertEqual(ask("POST", "/api/kit", {"do": "later"})[0], 200)
        self.assertEqual(ask("DELETE", "/api/productions/demo")[0], 200)
        self.assertNotIn("demo", os.listdir(os.path.join(root, "remotion", "src", "films")))

    def test_nothing_goes_and_it_is_said(self):
        root, ask = self.app(TESTS_NO_PROC="1")
        films = sorted(os.listdir(os.path.join(root, "remotion", "src", "films")))
        for method, path, body in (("DELETE", "/api/productions/demo", None), ("POST", "/api/productions/demo/hand", {"undo": True}),
                                   ("POST", "/api/asks/decide", {"yes": True, "things": []}), ("POST", "/api/kit", {"do": "later"}),
                                   ("POST", "/api/ops", {"ops": [{"op": "board.delete", "name": "Fixture board"}, {"op": "board.create", "name": "New"}]}),
                                   ("POST", "/api/profiles", {"op": "bring", "profile": "calm", "replace": True})):
            code, said = ask(method, path, body)
            self.assertEqual((code, said["error"]), (403, person.UNTOLD), path)
        self.assertEqual(sorted(os.listdir(os.path.join(root, "remotion", "src", "films"))), films)
        with open(os.path.join(root, "library", "state.json")) as f:
            boards = json.load(f)["boards"]
        self.assertEqual(("Fixture board" in boards, "New" in boards), (True, False))
        self.assertEqual(ask("POST", "/api/productions/demo/pins", {"t": 1, "note": "Slower"})[0], 200, "everything else works on")

    def test_a_film_in_a_linked_folder_isnt_put_back_and_it_is_said(self):
        root, ask = self.app(TESTS_NO_PROC="1")
        away, tid = os.path.join(os.path.dirname(root), "disk"), "20260101-000001-film-launch-abcd"
        os.makedirs(away)
        if os.path.isdir(os.path.join(root, "videos")):
            os.rmdir(os.path.join(root, "videos"))
        os.symlink(away, os.path.join(root, "videos"))
        kept = os.path.join(root, ".trash", tid)
        os.makedirs(os.path.join(kept, "files", "videos", "launch"))
        with open(os.path.join(kept, "trash.json"), "w") as f:
            json.dump({"id": tid, "kind": "film", "name": "launch", "title": "launch", "at": "2026-01-01T00:00:00", "by": "x", "files": ["videos/launch"], "size": 1, "data": {}}, f)
        code, said = ask("POST", f"/api/trash/{tid}/restore", {})
        self.assertEqual((code, said["error"]), (400, person.UNTOLD))
        self.assertEqual((os.listdir(away), os.listdir(os.path.join(kept, "files", "videos"))), ([], ["launch"]))


if __name__ == "__main__":
    unittest.main()

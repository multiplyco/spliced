"""The server restarting itself for new code or settings (toolbox.restart) answers every request it took, and refuses none.

spliced.json or the server's Python changing restarts it in place. A request it was working on then (the Sound panel's
/api/sound/<slug>, which runs a sound analysis for seconds) used to be cut with no answer at all (the browser's
ERR_EMPTY_RESPONSE), and while the new process started, its port refused every connection.
"""
import http.client, json, os, shutil, socket, subprocess, sys, tempfile, threading, time, unittest

import support

SLOW = 4   # seconds the stand-in sound analysis takes: the restart lands while it runs


def standin_uv(bin_dir, real_uv):
    """A uv in bin_dir that takes SLOW seconds over a sound analysis (sound.py, a stand-in answer) and hands
    everything else (the library build) to the real uv."""
    uv = os.path.join(bin_dir, "uv")
    with open(uv, "w") as f:
        f.write(f"""#!{sys.executable}
import json, os, sys, tempfile, time
if any(a.endswith("sound.py") for a in sys.argv[1:]):
    time.sleep({SLOW})
    out = os.path.join(tempfile.mkdtemp(), "sound.json")
    with open(out, "w") as f:
        json.dump({{"fingerprint": "stand-in", "duration": 2.0, "lanes": [], "pid": os.getppid()}}, f)
    print(out)
    sys.exit(0)
os.execv({real_uv!r}, [{real_uv!r}] + sys.argv[1:])
""")
    os.chmod(uv, 0o755)


class Restart(unittest.TestCase):
    def setUp(self):
        real_uv = shutil.which("uv")
        if not real_uv:
            self.skipTest("needs uv")
        self.root = support.project(self)
        bin_dir = tempfile.mkdtemp(prefix="spliced-bin-")
        self.addCleanup(shutil.rmtree, bin_dir, ignore_errors=True)
        standin_uv(bin_dir, real_uv)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        env.update(SPLICED_PROJECT=self.root, SPLICED_NO_UPDATE_CHECK="1", PATH=bin_dir + os.pathsep + env.get("PATH", ""))
        self.log = os.path.join(bin_dir, "server.log")
        with open(self.log, "w") as log:
            self.proc = subprocess.Popen([sys.executable, os.path.join(support.TOOLS, "toolbox.py"), "--port", str(self.port), "--no-open"],
                                         env=env, stdout=log, stderr=subprocess.STDOUT)
        self.addCleanup(self.stop)
        for _ in range(900):   # the first start builds the library index
            try:
                if self.get("/api/info")[0] == 200:
                    return
            except OSError:
                time.sleep(0.1)
        self.fail("the server didn't start:\n" + self.said())

    def stop(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()

    def said(self):
        with open(self.log) as f:
            return f.read()

    def get(self, path, timeout=60):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        try:
            c.request("GET", path, headers={"Host": f"localhost:{self.port}"})
            r = c.getresponse()
            return r.status, r.read()
        finally:
            c.close()

    def change_settings(self):
        """spliced.json changed (Settings, a team sync, an editor): the server restarts for it."""
        with open(os.path.join(self.root, "spliced.json")) as f:
            c = json.load(f)
        c["restart_check"] = time.time()
        with open(os.path.join(self.root, "spliced.json"), "w") as f:
            json.dump(c, f, indent=1)

    def test_settings_the_app_could_not_start_with_leave_it_running(self):
        p = os.path.join(self.root, "spliced.json")
        with open(p) as f:
            was = f.read()
        with open(p, "w") as f:
            json.dump({**json.loads(was), "layout": {"videos": "../away"}}, f)
        for _ in range(150):
            if "still running the old version" in self.said():
                break
            time.sleep(0.1)
        self.assertIn("keeps this project's videos in ../away", self.said())
        self.assertEqual((self.proc.poll(), self.get("/api/info")[0]), (None, 200))
        with open(p, "w") as f:
            f.write(was)
        for _ in range(150):
            if "restarted with new code" in self.said():
                break
            time.sleep(0.1)
        self.assertIn("restarted with new code", self.said(), "put right, it is read again")

    def test_a_request_in_hand_is_answered_across_a_restart(self):
        got = {}

        def ask():
            try:
                got["sound"] = self.get("/api/sound/demo")
            except Exception as e:  # noqa: BLE001  (no answer at all: what the browser called ERR_EMPTY_RESPONSE)
                got["sound"] = e
        # an event stream stays open the whole time, as every tab keeps one: it must not hold the restart back
        stream = socket.create_connection(("127.0.0.1", self.port), timeout=30)
        self.addCleanup(stream.close)
        stream.sendall(f"GET /api/events HTTP/1.1\r\nHost: localhost:{self.port}\r\n\r\n".encode())
        self.assertIn(b"text/event-stream", stream.recv(4096))
        t = threading.Thread(target=ask)
        t.start()
        time.sleep(0.5)
        self.change_settings()
        # while it restarts, every request is answered (by the old process or the new one): none refused, none dropped
        missed, deadline = [], time.time() + SLOW + 6
        while time.time() < deadline:
            try:
                code = self.get("/api/info", timeout=30)[0]
                if code != 200:
                    missed.append(code)
            except Exception as e:  # noqa: BLE001
                missed.append(repr(e))
            time.sleep(0.05)
        t.join(60)
        self.assertNotIsInstance(got.get("sound"), Exception, f"the sound analysis in hand got no answer: {got.get('sound')!r}\n{self.said()}")
        code, body = got["sound"]
        self.assertEqual(code, 200, body)
        self.assertEqual(json.loads(body)["fingerprint"], "stand-in")
        self.assertEqual(missed, [], "requests during the restart were refused or dropped:\n" + self.said())
        for _ in range(100):
            if "restarted with new code" in self.said():
                break
            time.sleep(0.1)
        self.assertIn("restarted with new code", self.said(), "the server did restart (an open event stream didn't hold it back)")
        self.assertEqual(self.proc.poll(), None, "the same process, still running")
        self.assertEqual(self.get("/api/sound/demo")[0], 200, "and the new one answers too")


if __name__ == "__main__":
    unittest.main()

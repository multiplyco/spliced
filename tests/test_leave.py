"""The server stopping for good (handoff.leave): in order, with exit code 0, and never through Python's own teardown.

Python aborts itself ("Fatal Python error: _enter_buffered_busy", which macOS shows as "Python quit unexpectedly") when it
ends while one of its background threads is in the middle of writing a line. The server has such threads all the time.
"""
import http.client, os, signal, socket, struct, subprocess, sys, threading, time, unittest

import support

# Around every process here: should Python abort all the same, it ends as exit code 6 and macOS files no crash report,
# so a red test puts no dialog on anybody's screen. And Ctrl+C reaches it, also where the tests run in the background.
QUIET = """import ctypes, os, signal, sys, threading, time
libc = ctypes.CDLL(None)
libc.signal.argtypes, libc.signal.restype = [ctypes.c_int, ctypes.c_void_p], ctypes.c_void_p
libc.signal(signal.SIGABRT, ctypes.cast(libc._exit, ctypes.c_void_p))
signal.signal(signal.SIGINT, signal.default_int_handler)
"""
WRITER = """
def write():
    while True:
        sys.stderr.write("w" * 4000 + "\\n")
threading.Thread(target=write, daemon=True).start()
"""
TOOLBOX = """
path = sys.argv[1]
sys.argv, sys.path[0] = sys.argv[1:], os.path.dirname(path)
exec(compile(open(path, encoding="utf-8").read(), path, "exec"), {"__name__": "__main__", "__file__": path})
"""


def started(case, code, *args, **env):
    """A Python running this code, with its stderr on a pipe. Ended for good after the test if it is still there."""
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_")) and k != "PYTHONUNBUFFERED"}   # (unbuffered, nothing here could abort)
    p = subprocess.Popen([sys.executable, "-c", QUIET + code, *args], env={**clean, "SPLICED_NO_UPDATE_CHECK": "1", **env},
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def end():
        if p.poll() is None:
            p.kill()
        p.wait()
        p.stdout.close()
        p.stderr.close()
    case.addCleanup(end)
    return p


def reading(pipe):
    """Read a pipe to its end on the side, keeping the last of it: (the thread, [bytes])."""
    last = [b""]

    def read():
        while b := os.read(pipe.fileno(), 65536):
            last[0] = (last[0] + b)[-4000:]
    t = threading.Thread(target=read, daemon=True)
    t.start()
    return t, last


class App(unittest.TestCase):
    """The app itself, with a thread that is always writing."""
    def stop(self, sig, read=True, writer=True, before=None):
        root = support.project(self)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        p = started(self, (WRITER if read and writer else "") + TOOLBOX, os.path.join(support.TOOLS, "toolbox.py"), "--port", str(port), "--no-open", SPLICED_PROJECT=root)
        out, err = reading(p.stdout), reading(p.stderr) if read else None

        def ask(path):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
            try:
                c.request("GET", path)
                return c.getresponse().status
            finally:
                c.close()
        for _ in range(900):   # the first start builds the library index
            try:
                if ask("/api/info") == 200:
                    break
            except OSError:
                time.sleep(0.1)
        else:
            self.fail("the server didn't start")
        self.assertTrue(os.path.exists(os.path.join(root, ".cache", "server.json")))
        if not read:   # refusals go to stderr, a line each, until nobody has room for the next: that request gets no answer
            for _ in range(3000):
                try:
                    ask("/api/nothing-here/" + "x" * 2000)
                except OSError:
                    break
            else:
                self.fail("the pipe never filled")
        if before:
            before(port)
        at = time.monotonic()
        p.send_signal(sig)
        code = p.wait(15)
        took = time.monotonic() - at
        out[0].join(5)
        if err:
            err[0].join(5)
            self.assertNotIn(b"Fatal Python error", err[1][0])
            if writer:   # (a dropped connection leaves one of its own)
                self.assertNotIn(b"Traceback", err[1][0])
        self.assertEqual(code, 0)
        self.assertLess(took, 3, "the Mac app ends it for good after three seconds")
        self.assertFalse(os.path.exists(os.path.join(root, ".cache", "server.json")), "it tidies up")

    def test_stopped_while_a_thread_writes(self):
        self.stop(signal.SIGTERM)

    def test_ctrl_c_while_a_thread_writes(self):
        self.stop(signal.SIGINT)

    def test_stopped_just_after_the_browser_dropped_its_connections(self):
        """How it happened: each dropped connection makes its thread write an error, many lines long."""
        def drop(port):
            open_ = []
            for i in range(150):
                try:   # (its queue may be full, and it then turns one away: the ones it has are enough)
                    s = socket.create_connection(("127.0.0.1", port), timeout=5)
                    open_.append(s)
                    s.sendall(f"GET {'/app/' if i % 2 else '/api/events'} HTTP/1.1\r\nHost: localhost:{port}\r\n\r\n".encode())
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))   # (closed at once, as when a browser is ended)
                except OSError:
                    pass
            for s in open_:
                s.close()
            time.sleep(0.03)   # (their threads are writing now)
        self.stop(signal.SIGTERM, writer=False, before=drop)

    def test_stopped_when_nobody_reads_what_it_says(self):
        self.stop(signal.SIGTERM, read=False)


SMALL = """
sys.path.insert(0, sys.argv[1])
import http.server, socketserver, handoff, atexit
def say(s): os.write(1, (s + "\\n").encode())
class H(handoff.Handler, http.server.BaseHTTPRequestHandler):
    def answer(self):
        say("asked")
        time.sleep(float(self.path[1:]))
        say("saved")
        self.send_response(200); self.end_headers(); self.wfile.write(b"done")
    do_GET = do_POST = answer
    def log_message(self, *a): pass
class S(handoff.Server, socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
srv = S(("127.0.0.1", 0), H)
LOCK = threading.Lock()
atexit.register(say, "tidied")
def stopped(*_):
    handoff.deaf()
    sys.exit(0)
signal.signal(signal.SIGTERM, stopped)
"""
SERVE = """
try:
    say(str(srv.server_port))
    with srv: srv.serve_forever()
except SystemExit:
    pass
handoff.leave(0, LOCK)
"""


class InHand(unittest.TestCase):
    """What is under way when the stop comes."""
    def run_it(self, extra="", ask=None, logged=b""):
        """What it said, how long it took to stop, and what the request `ask` was answered (None: no answer)."""
        p = started(self, SMALL + extra + SERVE, support.TOOLS)
        port, got = int(p.stdout.readline()), [None]
        t = threading.Thread(target=lambda: got.__setitem__(0, self.ask(port, *ask))) if ask else None
        if t:
            t.start()
            self.assertEqual(p.stdout.readline(), b"asked\n")
        at = time.monotonic()
        p.send_signal(signal.SIGTERM)
        self.assertEqual(p.wait(15), 0)
        took = time.monotonic() - at
        if t:
            t.join(10)
        self.assertEqual(p.stderr.read(), logged)
        return p.stdout.read().decode().split(), took, got[0]

    @staticmethod
    def ask(port, method, path):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        try:
            c.request(method, path)
            r = c.getresponse()
            return r.status, r.read()
        except (OSError, http.client.HTTPException):
            return None
        finally:
            c.close()

    def test_a_change_is_finished_and_answered(self):
        said, took, got = self.run_it(ask=("POST", "/1"))
        self.assertEqual((said, got), (["saved", "tidied"], (200, b"done")))
        self.assertLess(took, 2)

    def test_a_change_just_taken_is_finished_too(self):
        """The stop lands while the main thread is still handing the request to its own."""
        said, _, got = self.run_it("def slowly(*a, real=srv.process_request):\n    real(*a); time.sleep(0.5)\nsrv.process_request = slowly\n", ask=("POST", "/1"))
        self.assertEqual((said, got), (["saved", "tidied"], (200, b"done")))

    def test_a_page_reading_something_is_not_waited_for(self):
        said, took, _ = self.run_it(ask=("GET", "/8"))
        self.assertEqual(said, ["tidied"])
        self.assertLess(took, 1.5)

    def test_a_change_that_takes_too_long_is_left(self):
        said, took, got = self.run_it(ask=("POST", "/8"))
        self.assertEqual((said, got), (["tidied"], None))
        self.assertTrue(1.5 < took < 3, took)

    def test_a_save_on_the_side_is_finished(self):
        said, _, _ = self.run_it("def save():\n    with LOCK:\n        time.sleep(1); say('written')\nthreading.Thread(target=save, daemon=True).start(); time.sleep(0.1)\n")
        self.assertEqual(said, ["written", "tidied"])

    def test_a_thread_that_must_finish_does(self):
        said, _, _ = self.run_it("threading.Thread(target=lambda: (time.sleep(1), say('ended'))).start()\n")
        self.assertEqual(said, ["ended", "tidied"])

    def test_an_exit_function_that_hangs_holds_nothing_up(self):
        _, took, _ = self.run_it("atexit.register(time.sleep, 60)\n", logged=b"Spliced: something didn't finish in time, so the app was stopped without it\n")
        self.assertLess(took, 3)

    def test_what_is_started_on_the_way_out_can_still_be_stopped(self):
        """A render begun by the change in hand: Cancel ends it with SIGTERM, a terminal with SIGINT."""
        said, _, _ = self.run_it("""
import subprocess
def begin(self):
    say("asked")
    time.sleep(0.5)
    for sig in (signal.SIGTERM, signal.SIGINT):
        c = subprocess.Popen(["sleep", "30"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        c.send_signal(sig)
        try:
            say(str(c.wait(0.5)))
        except subprocess.TimeoutExpired:
            c.kill()
            say("deaf")
    self.send_response(200); self.end_headers()
H.do_POST = begin
""", ask=("POST", "/"))
        self.assertEqual(said, [str(-signal.SIGTERM), str(-signal.SIGINT), "tidied"])

    def test_a_restart_never_brings_back_a_server_that_is_stopping(self):
        # (the restart comes just after the stop, however long the stop took to come: once leave() has the lock, or a second later when it never takes it)
        said, _, _ = self.run_it("""
def again():
    handoff.STOPPING.wait()
    end = time.monotonic() + 1
    while not handoff.GOING.locked() and time.monotonic() < end:
        time.sleep(0.01)
    handoff.GOING.acquire()
    say("back")
threading.Thread(target=again, daemon=True).start()
""", ask=("POST", "/1.5"))
        self.assertEqual(said, ["saved", "tidied"])


if __name__ == "__main__":
    unittest.main()

"""A server that restarts in place (toolbox.restart: new code, or spliced.json changed) answers every request it took,
and refuses none.

Restarting replaces the process (os.execv, so its pid, and the Mac app's hold on it, stay the same). Before this, a
request still being worked on was cut with no answer at all (the browser's ERR_EMPTY_RESPONSE: the Sound panel's
/api/sound/<slug>, which analyses for seconds, was the usual one), and the port refused connections until the new
process had started and bound it again. Now:

  1. while the old process goes on serving, the restart waits for a moment when no request is waiting for its answer
     (a response already being sent, such as an event stream or a long video, doesn't count: the page picks it up again);
  2. then no new connection is taken: they wait in the listening socket's queue;
  3. what was taken in between is answered, and anything still unanswered after LIMIT is told so in one sentence (503);
  4. the listening sockets go to the new process (inherited across exec, named in the environment), which takes the
     queued connections as soon as it serves.

A server that stops for good (SIGTERM, Ctrl+C) leaves in order instead (leave): what was asked of it is finished, within
a short limit, and the process ends without Python's own teardown.

Servers use the mixins: Server before socketserver's classes, Handler before http.server's.
"""
import atexit, json, os, signal, socket, sys, threading, time

LIMIT = 120          # seconds a restart waits for the answers in hand before it says so and goes ahead
HOLD = threading.Event()   # set: no new connection is taken (they queue for the process that comes next)
_LOCK = threading.Condition()
_ACCEPT = threading.Lock()  # held across "may we take one?" and taking it, so settle() sees every connection taken
_OPEN = {}           # each connection being served: {"answered": the status line went out, "told": settle() answered it}
LEAVE = 2.0          # seconds a server that stops gives what is in hand (the Mac app ends it for good after three)
GOING = threading.Lock()   # taken once, by whichever comes first: the restart (just before it replaces the process) or leave()
STOPPING = threading.Event()   # set: this process is on its way out (deaf)
SAID = b"Spliced restarted for new code or settings before this was done. Ask again."


class Server:
    def get_request(self):
        while True:
            with _ACCEPT:
                if not HOLD.is_set():
                    conn, addr = super().get_request()
                    with _LOCK:
                        _OPEN[conn] = {"answered": False, "told": False}
                    return conn, addr
            time.sleep(0.2)   # (the main thread, held: a SIGTERM still stops the server from here)

    def shutdown_request(self, request):
        if STOPPING.is_set() and threading.current_thread() is threading.main_thread():
            return   # (the stop landed while this one was being handed to its thread: that thread answers and closes it)
        with _LOCK:
            _OPEN.pop(request, None)
            _LOCK.notify_all()
        super().shutdown_request(request)


class Handler:
    def parse_request(self):
        ok = super().parse_request()
        if ok and self.command not in ("GET", "HEAD"):
            with _LOCK:
                if self.connection in _OPEN:
                    _OPEN[self.connection]["change"] = True   # (leave() waits for it)
        return ok

    def flush_headers(self):
        with _LOCK:
            st = _OPEN.get(self.connection)
            if st is not None:
                if st["told"]:   # settle() has answered it already: nothing more goes out
                    self._headers_buffer = []
                    raise ConnectionAbortedError("answered by the restart")
                st["answered"] = True
        super().flush_headers()


def _unanswered():
    return [c for c, st in _OPEN.items() if not st["answered"] and not st["told"]]


def settle(limit=LIMIT, grace=1.0, say=print):
    """Call before replacing the process. Returns once nothing taken is waiting for its answer, with no new connection
    being taken. Says how it went with say()."""
    end = time.monotonic() + limit
    with _LOCK:
        waiting = len(_unanswered())
        if waiting:
            say(f"Spliced: waiting for {waiting} request{'s' if waiting > 1 else ''} in hand before restarting")
        _LOCK.wait_for(lambda: not _unanswered(), timeout=max(0, end - time.monotonic()))
    HOLD.set()
    with _ACCEPT:   # (a connection being taken as HOLD was set is in _OPEN now)
        pass
    with _LOCK:
        _LOCK.wait_for(lambda: not _unanswered(), timeout=max(1.0, end - time.monotonic()))
        _LOCK.wait_for(lambda: not _OPEN, timeout=grace)   # a response on its way out: a moment to finish
        left = _unanswered()
        for conn in left:
            _OPEN[conn]["told"] = True
            body = json.dumps({"error": SAID.decode()}).encode()
            try:
                conn.sendall(b"HTTP/1.0 503 Service Unavailable\r\nContent-Type: application/json\r\nCache-Control: no-store\r\n"
                             + f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode() + body)
            except OSError:
                pass
    if left:
        say(f"Spliced: {len(left)} request{'s' if len(left) > 1 else ''} still running after {limit}s, told to ask again")


def deaf():
    """A stop that comes while we are stopping changes nothing (main thread only). Handled by nothing rather than ignored:
    an ignored signal stays ignored in every process started from here, and a render begun now must still end when asked."""
    STOPPING.set()
    for sig in (signal.SIGTERM, signal.SIGINT):
        if signal.getsignal(sig) != signal.SIG_IGN:   # (one that whoever started us keeps from us stays so)
            signal.signal(sig, lambda *_: None)


def _cut(code):
    """The limit is over and something is still stuck: say so, and end. The line goes straight to the log's file, on the
    side and with a moment only, since what is stuck may be the log itself."""
    def say():
        try:
            os.write(2, b"Spliced: something didn't finish in time, so the app was stopped without it\n")
        except OSError:
            pass
    t = threading.Thread(target=say, daemon=True)
    t.start()
    t.join(0.1)
    os._exit(code)


def leave(code=0, lock=None, limit=LEAVE):
    """End this process, in order. Never returns; call it from the main thread, once no connection is being taken.

    The server's threads are daemons, and Python's teardown stops each one wherever it is. One stopped in the middle of
    writing a line keeps the stream it was writing to, and Python then aborts itself over it ("Fatal Python error", which
    macOS shows as "Python quit unexpectedly"). So the teardown never runs. What it did for us is done here instead: a
    change a person asked for, a thread that must finish and whatever holds `lock` (the server's own, held while it
    saves) get up to `limit` seconds together, then the exit functions run and the streams are flushed. A timer ends the
    process all the same when one of those is stuck, as a flush is when nobody reads the other end."""
    deaf()
    hard = threading.Timer(limit + 0.5, _cut, (code,))
    hard.daemon = True
    hard.start()
    end = time.monotonic() + (limit if GOING.acquire(blocking=False) else 0)   # (a restart is replacing us right now: no waiting)
    left = lambda: max(0, end - time.monotonic())
    with _LOCK:
        _LOCK.wait_for(lambda: not any(st.get("change") for st in _OPEN.values()), timeout=left())
    for t in threading.enumerate():
        if not t.daemon and t is not threading.current_thread():
            t.join(left())
    if lock:
        lock.acquire(timeout=left())   # (and kept: nothing starts to save now)
    atexit._run_exitfuncs()
    for out in (sys.stdout, sys.stderr):
        try:
            out.flush()
        except (AttributeError, OSError, ValueError):   # (no stream, or nobody at the other end)
            pass
    os._exit(code)


def pass_on(server, name):
    """Leave this server's listening socket open across the exec, for the next process to take up (adopt)."""
    fd = server.socket.fileno()
    os.set_inheritable(fd, True)
    os.environ[name] = str(fd)


def adopt(cls, address, handler, name):
    """cls on the listening socket the process before passed on (pass_on), when it is the one for this address;
    else a new one, bound to it (OSError when the address is taken)."""
    fd = os.environ.pop(name, "")
    if fd.isdigit():
        try:
            sock = socket.socket(fileno=int(fd))
        except OSError:
            sock = None
        if sock is not None:
            if address[1] in (0, sock.getsockname()[1]):
                sock.set_inheritable(False)   # (a command the server runs must never hold the port open)
                srv = cls(address, handler, bind_and_activate=False)
                srv.socket.close()
                srv.socket, srv.server_address = sock, sock.getsockname()
                srv.server_name, srv.server_port = socket.getfqdn(srv.server_address[0]), srv.server_address[1]   # (HTTPServer.server_bind's)
                srv.server_activate()
                return srv
            sock.close()
    return cls(address, handler)

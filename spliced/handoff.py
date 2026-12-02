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

Servers use the mixins: Server before socketserver's classes, Handler before http.server's.
"""
import json, os, socket, threading, time

LIMIT = 120          # seconds a restart waits for the answers in hand before it says so and goes ahead
HOLD = threading.Event()   # set: no new connection is taken (they queue for the process that comes next)
_LOCK = threading.Condition()
_ACCEPT = threading.Lock()  # held across "may we take one?" and taking it, so settle() sees every connection taken
_OPEN = {}           # each connection being served: {"answered": the status line went out, "told": settle() answered it}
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
        with _LOCK:
            _OPEN.pop(request, None)
            _LOCK.notify_all()
        super().shutdown_request(request)


class Handler:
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

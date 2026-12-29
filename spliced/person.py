# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Is it the person who asks, or an AI working for them? Asked before anything a person made is deleted (asks.py).

A person is one of two things, and nothing an AI can pass along makes it count as either:

  at_keyboard()   a command in a real terminal, with no AI program among the processes above it, and no sign of one in
                  the environment. (The environment can only count against: no variable and no flag says "a person".)
  clicked(...)    a request from the app's own page, in a browser or window that no AI program runs. Hosted, it is who the
                  host says it is (hosted.py).

What can't be told is not a person, for a command and for the page alike. A command then asks in the app instead; the page is told
why (`refusal`), and nothing is lost by it.

This keeps an ordinary request to an AI from deleting anything by itself. It is no wall against a program that sets out to
pass for a person: one that cuts itself loose from what started it, or drives the person's own browser, gets past it.

Standard library only.
"""
import contextlib, os, re, shutil, stat, subprocess, sys

# what AI programs set in the commands they run. Not CLAUDE_CODE_SSE_PORT and the like: an editor's own terminal has those.
SIGNS = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_AGENT_SDK_VERSION", "CODEX_SANDBOX", "CODEX_SANDBOX_NETWORK_DISABLED", "CODEX_THREAD_ID",
         "CURSOR_AGENT", "GEMINI_CLI", "OPENCODE", "AI_AGENT")
AI = re.compile(r"(claude|claude-code|codex|codex-[\w-]+|cursor-agent|gemini|gemini-cli|opencode|aider|goose|copilot|amp|crush|qwen|droid|kimi|auggie)(\.exe|\.c?js|\.mjs|\.py)?", re.I)
RUNS = re.compile(r"(node|nodejs|bun|deno|npx|python[\d.]*|uv|sh|bash|zsh|env)(\.exe)?", re.I)   # these run a program named in what follows


WAIT = 5   # seconds for ps and lsof to answer
PROC = "/proc"
UNTOLD = "Spliced couldn't tell that this came from your own browser on this computer, so nothing was changed. Try again, or in another browser"


def _ps(*a):
    return subprocess.run(["ps", *a], capture_output=True, text=True, timeout=WAIT, env={**os.environ, "LC_ALL": "C"}, check=True).stdout


def processes():
    """{pid: (its parent, the program's path, its whole command line)} for everything running here, {} when that can't be read."""
    out = {}
    try:
        for line in _ps("-axww", "-o", "pid=,ppid=,comm=").splitlines():
            pid, up, name = line.split(None, 2)
            out[int(pid)] = [int(up), name.strip(), ""]
        for line in _ps("-axww", "-o", "pid=,args=").splitlines():
            bits = line.split(None, 1)
            if len(bits) == 2 and int(bits[0]) in out:
                out[int(bits[0])][2] = bits[1]
    except (OSError, ValueError, subprocess.SubprocessError):
        out = {}
    return out or _proc_processes()   # (a small Linux has no ps, or one that can't say this)


def _proc_processes():
    """The same on Linux, from /proc, {} when it isn't there or can't be read."""
    out = {}
    try:
        for pid in filter(str.isdigit, os.listdir(PROC)):
            try:
                with open(f"{PROC}/{pid}/stat", encoding="utf-8", errors="replace") as f:
                    head, _, rest = f.read().rpartition(")")   # (its name, in brackets, may hold anything)
            except (FileNotFoundError, ProcessLookupError, PermissionError):   # it ended meanwhile, or is another user's and hidden
                continue
            try:
                with open(f"{PROC}/{pid}/cmdline", encoding="utf-8", errors="replace") as f:
                    line = f.read().replace("\0", " ").strip()
            except (FileNotFoundError, ProcessLookupError):
                continue
            out[int(pid)] = [int(rest.split()[1]), head.partition("(")[2], line]
    except (OSError, ValueError, IndexError):   # (a command line that is there and can't be read could be an AI's)
        return {}
    return out


def above(pid, all_):
    """The processes over `pid`, itself first, up to the system's own. [] when it isn't there to be seen."""
    out, seen = [], set()
    while pid in all_ and pid > 1 and pid not in seen:
        seen.add(pid)
        out.append(all_[pid])
        pid = all_[pid][0]
    return out


def is_ai(proc):
    """Is this process an AI program: by its own name, or a script of that name run by node, python or a shell?"""
    _, name, line = proc
    if AI.fullmatch(os.path.basename(name)):
        return True
    words = line.split()
    if not words:
        return False
    if AI.fullmatch(os.path.basename(words[0])):
        return True
    if not RUNS.fullmatch(os.path.basename(words[0]).lstrip("-")):
        return False
    script = next((w for w in words[1:] if not w.startswith("-") and "=" not in w), "")
    return bool(AI.fullmatch(os.path.basename(script)) or re.search(r"/(claude-code|@openai/codex|gemini-cli|opencode-ai)/", script))


def under_ai(pid):
    """Does an AI program run this process, however far up? None when that can't be told."""
    line = above(pid, processes())
    return any(is_ai(p) for p in line) if line else None


def at_keyboard():
    """Is a person at the keyboard of this command? Only in a real terminal, with no AI over it."""
    import hosted
    try:
        if hosted.on() or not (sys.stdin.isatty() and sys.stdout.isatty()):
            return False
    except (AttributeError, ValueError):   # (no stdin at all)
        return False
    return not any(os.environ.get(k) for k in SIGNS) and under_ai(os.getpid()) is False


def whose(handler):
    """Whose request is this: "person", "ai", or "" when this machine can't say? A browser sends its page's Origin with every change (the
    server's guard has checked it is ours); a command sends none. Then whose browser: the program on the other end of the
    connection. Hosted, a person is who the host says."""
    import hosted
    if hosted.on():
        return "person" if hosted.who() else "ai"
    if not handler.headers.get("Origin"):
        return "ai"
    pid = peer(handler.client_address[1], handler.server.server_port)
    ai = under_ai(pid) if pid else None
    return "" if ai is None else "ai" if ai else "person"


def clicked(handler):
    """Is this request the person's own click? Only when that is known (whose)."""
    return whose(handler) == "person"


ASKED = "SPLICED_ASKED_FD"


@contextlib.contextmanager
def passing(slug, yes=True):
    """For a render the person asked for: what subprocess needs to say so to the command it starts, and to nothing else that runs
    meanwhile: subprocess.run(..., pass_fds=how["pass_fds"], env={**os.environ, **how["env"]}). The word goes through a pipe only that
    command is given. (An AI that makes a pipe of its own gets the same render in the same lock, without the person's switch: blenderlock.py.)"""
    if not yes:
        yield {"pass_fds": (), "env": {}}
        return
    r, w = os.pipe()
    try:
        os.write(w, f"person:{slug}".encode())
        os.close(w)
        w = None
        yield {"pass_fds": (r,), "env": {ASKED: str(r)}}
    finally:
        os.close(r)
        if w is not None:
            os.close(w)


def asked(slug):
    """Did whoever started this command say, by `passing`, that the person asked for this film's render? It is read once, then gone."""
    fd = os.environ.pop(ASKED, "")
    if not fd.isdecimal() or int(fd) < 3:
        return False
    fd = int(fd)
    try:
        if not stat.S_ISFIFO(os.fstat(fd).st_mode):
            return False
        os.set_blocking(fd, False)
        said = os.read(fd, 1000)
        os.close(fd)
    except OSError:
        return False
    return said == f"person:{slug}".encode()


def refusal(handler, said):
    """What to answer when it isn't the person's click: `said`, or that it couldn't be told."""
    return said if whose(handler) else UNTOLD


def peer(port, ours):
    """The process on this machine whose connection comes from `port` to our `ours`, or None."""
    try:
        if os.path.exists("/proc/net/tcp"):
            return _proc_peer(port, ours)
        lsof = shutil.which("lsof") or "/usr/sbin/lsof"
        out = subprocess.run([lsof, "-nP", f"-iTCP:{int(port)}", "-Fpn"], capture_output=True, text=True, timeout=WAIT).stdout
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    pid = None
    for line in out.splitlines():
        if line[:1] == "p":
            pid = int(line[1:])
        elif line[:1] == "n" and re.search(rf":{int(port)}->.*:{int(ours)}$", line):
            return pid
    return None


def _proc_peer(port, ours):
    """The same on Linux, from /proc: the connection's inode, then whose open file that is."""
    inode = None
    for name in ("tcp", "tcp6"):
        try:
            with open(f"/proc/net/{name}") as f:
                rows = [line.split() for line in f.readlines()[1:]]
        except OSError:
            continue
        for r in rows:
            if int(r[1].rsplit(":", 1)[1], 16) == int(port) and int(r[2].rsplit(":", 1)[1], 16) == int(ours) and r[9] != "0":
                inode = r[9]
    if not inode:
        return None
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            for fd in os.listdir(f"/proc/{pid}/fd"):
                if os.readlink(f"/proc/{pid}/fd/{fd}") == f"socket:[{inode}]":
                    return int(pid)
        except OSError:
            continue
    return None

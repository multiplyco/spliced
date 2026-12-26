"""Ask the person at this computer one question, in a window of the system's own, and take only their answer.

  yes(title, text, agree, keep) -> "yes", or why it isn't one:
    "no"     they pressed `keep`, Escape, or closed it
    "late"   nobody answered within WAIT seconds
    "busy"   a question of Spliced's is up already, here or in another project's app
    "rest"   the last one was answered no, or not at all, less than REST seconds ago
    "none"   no window can be shown: no screen, no program for it, a hosted Spliced

Who sent the request that led here doesn't matter: the answer comes from the dialog's program to this process, never in a
request. So nothing in a request, an environment variable, a setting or a project answers it or picks the program: that is
the system's own, by its full path. `keep` is the default button, and whatever isn't plainly a yes is a no.

For what only the person may loosen (limits.py). A plug-in may ask with it too, from its own code. It waits for the answer,
so never call it with a lock held. Standard library only.
"""
import os, re, subprocess, sys, time, unicodedata
from contextlib import contextmanager

import hosted

try:
    import fcntl
except ImportError:   # (Windows: no dialog there yet, so nothing is asked)
    fcntl = None

WAIT = 120   # seconds a question stays up
REST = 30    # seconds before another, after one that wasn't a yes
OSASCRIPT = "/usr/bin/osascript"
ZENITY = ("/usr/bin/zenity", "/usr/local/bin/zenity", "/run/current-system/sw/bin/zenity")
SCREEN = ("DISPLAY", "WAYLAND_DISPLAY")
KEPT = ("HOME", "USER", "LOGNAME", "LANG", "LC_ALL", "TMPDIR", "XDG_RUNTIME_DIR", "XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS", *SCREEN)   # what the program gets of the environment
# The words come as arguments, never as part of the script.
MAC = """on run argv
	tell me to activate
	try
		set said to display dialog (item 1 of argv) with title (item 2 of argv) buttons {item 3 of argv, item 4 of argv} default button 2 cancel button 2 with icon caution giving up after ((item 5 of argv) as integer)
	on error number -128
		return "no"
	end try
	if gave up of said then return "late"
	if button returned of said is (item 3 of argv) then return "yes"
	return "no"
end run"""


def plain(s, most=160):
    """A name or a path as one line of a question: nothing in it can break the line or turn the text round, and a long one loses its middle."""
    s = "".join("\N{REPLACEMENT CHARACTER}" if unicodedata.category(c) in ("Cc", "Cf", "Cs", "Zl", "Zp") else c for c in str(s))
    s = re.sub(r"\s+", " ", s)
    return s if len(s) <= most else s[:most // 3] + "…" + s[-(most - most // 3 - 1):]


def command(title, text, agree, keep):
    """The program that shows it: (its command line, what reads its answer), or None when there is none here."""
    if sys.platform == "darwin":
        return [OSASCRIPT, "-e", MAC, text, title, agree, keep, str(WAIT)], lambda r: r.stdout.strip() if r.returncode == 0 else "none"
    program = next((p for p in ZENITY if os.access(p, os.X_OK)), None)
    if not sys.platform.startswith("linux") or not program or not any(os.environ.get(k) for k in SCREEN):
        return None
    return ([program, "--question", "--no-markup", "--default-cancel", f"--title={title}", f"--text={text}", f"--ok-label={agree}", f"--cancel-label={keep}", f"--timeout={WAIT}"],
            lambda r: {0: "yes", 1: "no", 5: "late"}.get(r.returncode, "none"))


@contextmanager
def _turn():
    """One question at a time for this person, whichever project's app asks, and a rest after a no: the open file, or "busy" or "rest"."""
    import limits
    os.makedirs(limits.folder(), exist_ok=True)
    fd = os.open(os.path.join(limits.folder(), "asking"), os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK, 0o600)
    with os.fdopen(fd, "r+", encoding="utf-8", errors="replace") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield "busy"
            return
        try:
            last = float(f.read(40) or 0)
        except ValueError:
            last = 0
        yield "rest" if 0 <= time.time() - last < REST else f


def yes(title, text, agree, keep):
    """The person's answer to one question (above). Only "yes" is a yes."""
    if hosted.on() or fcntl is None:
        return "none"
    try:
        with _turn() as f:
            if isinstance(f, str):
                return f
            how = command(title, text, agree, keep)
            if not how:
                return "none"
            argv, read = how
            try:
                got = read(subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=WAIT + 15, cwd=os.sep,
                                          env={k: os.environ[k] for k in KEPT if k in os.environ}))
            except subprocess.TimeoutExpired:
                got = "late"
            got = got if got in ("yes", "no", "late") else "none"
            if got in ("no", "late"):
                f.seek(0), f.truncate()
                f.write(str(time.time()))
            return got
    except OSError:
        return "none"

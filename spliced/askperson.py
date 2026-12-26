"""Ask the person at this computer one question, in a window of the system's own, and take only their answer.

  yes(title, text, agree, keep) -> "yes", or why it isn't one:
    "no"     they pressed `keep`, Escape, or closed it
    "late"   nobody answered within WAIT seconds
    "busy"   a question of Spliced's is up already, here or in another project's app
    "rest"   the last one was answered no, or not at all, less than REST seconds ago
    "stop"   MOST in a row were: no more until Spliced is closed and opened again
    "none"   no window can be shown: no screen, no program for it, a hosted Spliced

Who sent the request that led here doesn't matter: the answer comes from the dialog's program to this process, never in a
request. So nothing in a request, an environment variable, a setting or a project answers it or picks the program: that is
the system's own, by its full path. `keep` is the default button, and whatever isn't plainly a yes is a no.

For what only the person may loosen (limits.py). A plug-in may ask with it too, from its own code. It waits for the answer,
so never call it with a lock held. Standard library only.
"""
import json, os, re, subprocess, sys, time, unicodedata
from contextlib import contextmanager, suppress

import hosted, readfile, writefile

WAIT = 120   # seconds a question stays up
REST = 30    # seconds before another, after one that wasn't a yes
MOST = 2     # this many in a row that weren't, and it stops asking
DAY = 86400  # and a count this old is over (its process number may be another program's by then)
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


def _alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:   # (another user's)
        pass
    return True


def _held(p):
    """Is a question up? Its file says which process asks. One left by a process that ended, or older than a question lasts, doesn't count."""
    try:
        if not -5 < time.time() - os.lstat(p).st_mtime < WAIT + 20:
            return False
        with open(p, encoding="utf-8", errors="replace") as f:
            said = f.read(20).strip()
    except FileNotFoundError:
        return False
    return not said.isdecimal() or int(said) < 2 or _alive(int(said))   # (nothing in it yet: it is being made)


@contextmanager
def _turn():
    """One question at a time for this person, whichever project's app asks: True when it is ours. What says so is that the file
    is there, made by us alone. It is no lock on a file, which any program that can read the file could hold."""
    import limits
    os.makedirs(limits.folder(), exist_ok=True)
    p, fd, cleared = os.path.join(limits.folder(), "asking"), None, False
    for _ in range(2):
        try:
            fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
            break
        except FileExistsError:
            if _held(p):
                break
            with suppress(FileNotFoundError):
                os.unlink(p)
            cleared = True
    if fd is None:
        yield False
        return
    try:
        os.write(fd, str(os.getpid()).encode())

        def ours():
            try:
                return os.path.samestat(os.fstat(fd), os.lstat(p))
            except FileNotFoundError:
                return False
        if cleared:   # (two that cleared the same old one: the last to make it has it)
            time.sleep(0.2)
        try:
            yield ours()
        finally:
            if ours():
                os.unlink(p)
    finally:
        os.close(fd)


def _asked():
    """How many questions in a row got no yes, and when the last was: [0, 0] when there were none. They count while the Spliced that
    asked is open, and it stays the same process when it restarts by itself (toolbox.restart), so only closing it starts over."""
    import limits
    try:
        d = readfile.read_json(os.path.join(limits.folder(), "asked.json"), 1000)
        n, last, by = int(d["n"]), float(d["last"]), int(d["by"])
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        return [0, 0]
    age = time.time() - last
    return [n if by > 1 and _alive(by) and age < DAY else 0, last] if age >= 0 else [0, 0]


def _keep(n, last):
    import limits
    with writefile.writing(os.path.join(limits.folder(), "asked.json")) as f:
        json.dump({"n": n, "last": last, "by": os.getpid()}, f)


def yes(title, text, agree, keep):
    """The person's answer to one question (above). Only "yes" is a yes."""
    how = None if hosted.on() else command(title, text, agree, keep)
    if not how:
        return "none"
    try:
        with _turn() as mine:
            if not mine:
                return "busy"
            n, last = _asked()
            if n >= MOST:
                return "stop"
            if time.time() - last < REST:
                return "rest"
            _keep(n + 1, time.time())   # (first, so one that is cut short counts too)
            argv, read = how
            try:
                got = read(subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=WAIT + 15, cwd=os.sep,
                                          env={k: os.environ[k] for k in KEPT if k in os.environ}))
            except subprocess.TimeoutExpired:
                got = "late"
            except OSError:
                got = "none"
            got = got if got in ("yes", "no", "late") else "none"
            _keep(*{"yes": (0, 0), "none": (n, last)}.get(got, (n + 1, time.time())))
            return got
    except OSError:
        return "none"

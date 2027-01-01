"""What every lock Spliced starts a program in on a Mac has in common (blenderlock.py, soundevents.py): macOS's own sandbox, a fixed text
of rules for each, and every path in it a parameter, never a part of the text. Standard library only."""
import ctypes, os, re, subprocess, sys

SANDBOX, TRUE = "/usr/bin/sandbox-exec", "/usr/bin/true"
PLAIN = {"PATH": "/usr/bin:/bin", "LC_ALL": "en_US.UTF-8"}
CLOSED = re.compile(r"/\.(env[^/]*|git|cache)(/|$)", re.I)   # (what a lock never lets a program read, wherever it is)


def here():
    """Are there such locks on this computer?"""
    return sys.platform == "darwin"


STARTED_BY = "SPLICED_STARTED_BY"   # "tool" or "app": set for a command one of those starts for somebody else (mcp_server.run, toolbox.cli)


def inside():
    """Does macOS itself say that this process is in a sandbox already? No other lock can be put on then. It says that it is, never how
    tight, so nothing may be promised from it. Anything but a clear yes is a no."""
    try:
        asked = ctypes.CDLL("/usr/lib/libSystem.B.dylib").sandbox_check
        asked.argtypes, asked.restype = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int), ctypes.c_int
        return asked(os.getpid(), None, 0) == 1
    except (OSError, AttributeError):
        return False


def spelled(path):
    """A folder that is there, as the disk itself spells it: links followed, and upper and lower case as they are."""
    import fcntl
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        return os.fsdecode(fcntl.fcntl(fd, getattr(fcntl, "F_GETPATH", 50), bytes(1024)).split(b"\0", 1)[0])
    finally:
        os.close(fd)


def fits(p):
    """Can a lock hold this path? The top of a disk, a home folder, or everybody's, would open far more than a project."""
    try:
        p.encode()
    except UnicodeEncodeError:
        return False
    home = os.path.realpath(os.path.expanduser("~"))
    return (os.path.isabs(p) and p.isprintable() and p.count(os.sep) > 1 and not (home + os.sep).startswith(p + os.sep)
            and not re.fullmatch(r"/(Users|Volumes|private/(tmp|var))(/[^/]+)?", p))


def starts(cmd):
    try:
        return subprocess.run(cmd, env=PLAIN, stdin=subprocess.DEVNULL, capture_output=True, timeout=20).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def command(sandbox, profile, where):
    """What comes before a program's own command to start it in the lock `profile`, with these paths in it."""
    return [sandbox, *(x for k, v in where.items() for x in ("-D", f"{k}={v}")), "-f", profile]

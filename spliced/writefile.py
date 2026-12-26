"""Writing a file of the project, in a folder anything may write in: whole or not at all, through a new file of its own, and never
through a file that is a link out of the project. By itself, for what runs before a project is known (cli.py). Standard library only."""
import contextlib, errno, os, re, secrets, shutil, stat, sys, tempfile, time

import locate

LEFTOVER = re.compile(r"\.spliced-[0-9a-f]{16}(\.|$)")   # what `_new` makes
ROOM = "spliced-room-"   # a room in the temporary folder (see `room`)
ROOMS = re.compile(r"(\d+)-")   # and one in `rooms`


class LeadsOut(OSError, ValueError):
    """A file that is really somewhere outside the project, so it isn't written: said in a sentence."""

    def __init__(self, path, project=""):
        super().__init__(f"{os.path.relpath(path, project) if project else path} leads outside this project, so nothing was written and what "
                         f"it leads to is as it was. Put a {'folder' if os.path.isdir(path) else 'file'} of its own in its place, then try again.")


class Unsafe(OSError):
    """The folder things are made in isn't this person's alone, so nothing is made there: said in a sentence."""


class Full(OSError):
    """A disk with no room left: which one, in a sentence."""


# What a person reads when Spliced runs on a machine that isn't theirs (hosted.py): no folder of it, and no reason of its system's
NOWHERE = "Nothing was made: the place Spliced makes files in can't be used on the machine it runs on. Ask whoever runs Spliced for you to look at it"
NO_SPACE = "there is {} room left on the machine Spliced runs on: ask whoever runs it for you to make some, then try again"


def _hosted():
    """As hosted.on, which needs a project."""
    return (os.environ.get("SPLICED_HOSTED") or os.environ.get("CUTTING_ROOM_HOSTED") or "").strip() == "1"


def _hook(kind, e, tb, was=sys.excepthook):
    if issubclass(kind, (LeadsOut, Unsafe, Full)):   # a command it ended: the sentence, never a traceback
        print(f"Spliced: {e}", file=sys.stderr)
    else:
        was(kind, e, tb)


sys.excepthook = _hook


def project_of(path):
    """The project a file is in: the nearest folder above it with a spliced.json, or None (a person's own settings)."""
    d = os.path.dirname(os.path.abspath(path))
    while not os.path.isfile(os.path.join(d, locate.MARKER)):
        up = os.path.dirname(d)
        if up == d:
            return None
        d = up
    return d


def check(path):
    """Where a file is really written: `path`, or for a link what it leads to, which must be in the project (LeadsOut). Only the file
    itself is asked about: a folder kept on another disk and linked in is the person's own way of keeping it."""
    if not os.path.islink(path):
        return path
    project, real = project_of(path), os.path.realpath(path)
    if project is None:
        return path
    for top in (project, os.path.dirname(os.path.abspath(path))):
        if real.startswith(os.path.join(os.path.realpath(top), "")):
            return real
    raise LeadsOut(path, project)


def _new(folder, mode=0o666):
    """A file made just now, under a name nobody could know: never one that was there, never through a link. (its descriptor, its path)"""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    while True:
        p = os.path.join(folder, f".spliced-{secrets.token_hex(8)}.tmp")
        try:
            return os.open(p, flags, mode), p
        except FileExistsError:
            continue


@contextlib.contextmanager
def _gone(tmp):
    """Whatever happens, nothing is left at `tmp`."""
    try:
        yield
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


@contextlib.contextmanager
def near(path):
    """A new, empty file in the same folder, for a copy the system makes itself (cp -c). The caller puts it in place."""
    check(path)
    fd, tmp = _new(os.path.dirname(path))
    os.close(fd)
    with _gone(tmp):
        yield tmp


@contextlib.contextmanager
def writing(path, mode="w", private=False, keep=False):
    """`with writing(p) as f` in place of open(p, "w"): what is written takes the file's place in one step when the block ends, and
    a block that fails leaves the file as it was. `private`: only the owner may read it, from the first byte. `keep`: a file that is
    there keeps its permissions, and a link in the project stays one (as when a file is written in place)."""
    to = check(path)
    to = to if keep else path
    if keep and os.path.exists(to) and not os.access(to, os.W_OK):   # (one the person made read-only stays as it is)
        raise PermissionError(errno.EACCES, os.strerror(errno.EACCES), to)
    fd, tmp = _new(os.path.dirname(to), mode=0o600 if private else 0o666)
    with _gone(tmp):
        with open(fd, mode, encoding=None if "b" in mode else "utf-8") as f:
            if keep and os.path.isfile(to):
                os.chmod(tmp, stat.S_IMODE(os.stat(to).st_mode))
            yield f
        os.replace(tmp, to)


def copy(src, dst, like=False):
    """shutil.copyfile, written as `writing` writes. `like`: with the original's permissions and times."""
    with open(src, "rb") as a, writing(dst, "wb", keep=True) as b:
        shutil.copyfileobj(a, b)
    if like:
        shutil.copystat(src, check(dst))


def rooms():
    """Where rooms are: in this person's own cache, which no agent's fence opens (the temporary folder is one they do open)."""
    if sys.platform == "darwin":
        return os.path.join(os.path.expanduser("~"), "Library", "Caches", "Spliced", "rooms")
    base = os.environ.get("XDG_CACHE_HOME", "")
    return os.path.join(base if os.path.isabs(base) else os.path.join(os.path.expanduser("~"), ".cache"), "spliced", "rooms")


def _own(p, above=False):
    """Refuse a folder someone else could change. `above`: one over Spliced's own, which may be the system's, or a link to one that is
    looked at too."""
    if not hasattr(os, "getuid"):
        return
    st, me = os.lstat(p), os.getuid()
    link = stat.S_ISLNK(st.st_mode)
    others = 0 if link else st.st_mode & 0o022
    if above and (st.st_mode & stat.S_ISVTX or (others == 0o020 and st.st_gid == me)):   # (/tmp's kind; a group that is this person alone)
        others = 0
    if st.st_uid not in ((me, 0) if above else (me,)) or others or (not above and not stat.S_ISDIR(st.st_mode)):
        raise Unsafe(NOWHERE if _hosted() else f"{p} should be a folder only you can write in, and it isn't, so nothing was made. Check who owns it and who may "
                     "write in it, then try again.")


def _rooms(d=None):
    """`rooms` (or the folder `d` beside it), made if it isn't there, once everything over it is known to be this person's or the
    system's."""
    d = d or rooms()
    top = os.path.dirname(d)
    base = os.path.dirname(top)
    os.makedirs(base, 0o700, exist_ok=True)
    for p in {base, os.path.realpath(base)}:
        while True:
            _own(p, above=True)
            if os.path.dirname(p) == p:
                break
            p = os.path.dirname(p)
    for p in (top, d):
        try:
            os.mkdir(p, 0o700)
        except FileExistsError:
            pass
        _own(p)
    if stat.S_IMODE(os.lstat(d).st_mode) != 0o700:
        os.chmod(d, 0o700)
    return d


def _confined():
    """Does the system say this very process runs inside a fence? It is asked, never guessed from what was refused, and nothing outside
    the process can make it say yes. An agent's fence on a Mac is the system's sandbox; on Linux one always gives up new privileges
    first, which a program a person starts hasn't. False when it can't be told."""
    try:
        if sys.platform == "darwin":
            import ctypes
            ask = ctypes.CDLL(None).sandbox_check
            ask.argtypes, ask.restype = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int], ctypes.c_int
            return ask(os.getpid(), None, 0) == 1
        if sys.platform == "linux":
            with open("/proc/self/status", encoding="utf-8", errors="replace") as f:
                return any(x.split() == ["NoNewPrivs:", "1"] for x in f)
    except (ImportError, OSError, AttributeError):
        pass
    return False


def _fenced(e):
    """Was this refused by a fence round this very process, and not by anything about the folder? What it starts is in the fence too.
    Both must hold: the process is in one (`_confined`), and the refusal is the one such a fence gives. A folder that is locked, that
    has a rule or permissions against it, or a disk that is full or read-only is said in a sentence, and nothing is made. Never when hosted
    (hosted.on, which needs a project): what a host runs the app in can look like a fence."""
    if _hosted() or not _confined():
        return False
    p = rooms()
    while not os.path.lexists(p):
        p = os.path.dirname(p)
    st = os.stat(p)
    if sys.platform == "darwin":   # (a rule on the folder is EACCES; one locked in Finder is EPERM too)
        return e.errno == errno.EPERM and not st.st_flags & (stat.UF_IMMUTABLE | stat.SF_IMMUTABLE)
    return e.errno == errno.EROFS or (e.errno == errno.EACCES and st.st_uid == os.getuid() and st.st_mode & 0o300 == 0o300)


@contextlib.contextmanager
def room(path):
    """A new, empty folder outside the project, only this person's, for a program that is given a name to write to (a renderer,
    ffmpeg -y): it writes in there, where nothing in the project can put a link in its way, and `settle` brings the file to `path`.
    The folder is gone when the block ends. Its name starts with the process it is for (`sweep`). An agent's own command can't write
    in the cache: it gets one in the temporary folder, where a link leads nowhere its fence doesn't let it write."""
    check(path)
    try:
        d = os.path.realpath(tempfile.mkdtemp(prefix=f"{os.getpid()}-", dir=_rooms()))
    except Unsafe:
        raise
    except OSError as e:
        if e.errno == errno.ENOSPC:
            raise Full(full(os.path.expanduser("~"), least=None)) from e
        if not _fenced(e):
            raise Unsafe(NOWHERE if _hosted() else f"{rooms()} can't be written in ({(os.strerror(e.errno) if e.errno else str(e)).lower()}), so nothing was made. "
                         "Spliced makes renders there before they come into the project. Check that the folder isn't locked and is yours to write "
                         "in, then try again.") from e
        d = os.path.realpath(tempfile.mkdtemp(prefix=f"{ROOM}{os.getpid()}-"))
    try:
        yield d
    finally:
        _clear(d)


@contextlib.contextmanager
def beside(path, suffix):
    """A name in a `room` of its own, for a program that writes one file. The caller brings it to `path` with `settle`."""
    with room(path) as d:
        yield os.path.join(d, "new" + suffix)


def bring(made, folder):
    """A folder a program made in a room, brought beside where it goes in the project's `folder`, under a name nobody could know: its
    path there. The caller puts it in place with a rename. Links in it stay links."""
    to = os.path.join(folder, f".spliced-{secrets.token_hex(8)}.d")
    if os.path.islink(made) or not os.path.isdir(made):
        raise OSError(errno.ENOENT, os.strerror(errno.ENOENT), made)
    try:
        os.rename(made, to)
    except OSError as e:
        if e.errno != errno.EXDEV:
            raise
        try:
            shutil.copytree(made, to, symlinks=True)   # (the project is on another disk; a new folder, or it stops)
        except (OSError, shutil.Error) as e:
            _clear(to)
            if shutil.disk_usage(folder).free < 50 << 20:
                raise Full(full(folder, least=None, project=True)) from e
            raise
    return to


def settle(tmp, path):
    """Bring what a program wrote to its place, in one step. False when it wrote nothing, or when what is there isn't a plain file
    made in that folder (a link, a file with another name too, a folder that was swapped for a link): none of that is brought in."""
    try:
        st = os.lstat(tmp)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink > 1 or not st.st_size or os.path.islink(os.path.dirname(tmp)):
            return False
    except OSError:
        return False
    check(path)
    try:
        os.replace(tmp, path)
    except OSError as e:
        if e.errno != errno.EXDEV:
            raise
        fd = os.open(tmp, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0))   # (the project is on another disk)
        try:
            with open(fd, "rb") as a, writing(path, "wb") as b:
                shutil.copyfileobj(a, b, 1 << 20)
        except OSError as e:
            if e.errno != errno.ENOSPC:
                raise
            raise Full(full(os.path.dirname(path), least=None, project=True)) from e
    return True


def full(made, to=None, least=200 << 20, project=False):
    """What to add when a program failed and a disk is (nearly) full: which one. "" when neither is. `made`: where it was made, on this
    computer's own disk; `to`: the project's folder, which may be on another."""
    for p, whose in ((made, "the project's disk" if project else "this computer's own disk, where a render is made first,"), (to, "the project's disk")):
        try:
            free = shutil.disk_usage(p).free if p else None
        except OSError:
            continue
        if free is not None and (least is None or free < least):
            if _hosted():
                return NO_SPACE.format("hardly any" if free >> 20 else "no")
            return f"{whose} is {'nearly ' if free >> 20 else ''}full ({free >> 20} MB left): make room on it, then try again"
    return ""


def _clear(p):
    """A leftover or a room, gone: a link is removed as a link, and what it leads to is never touched."""
    try:
        if os.path.isdir(p) and not os.path.islink(p):
            shutil.rmtree(p, ignore_errors=True)
        else:
            os.remove(p)
    except OSError:
        pass


def _running(pid):
    """Is this process of this person's still there? (Another person's has the number of one that ended.)"""
    try:
        os.kill(pid, 0)
        return True
    except (OSError, OverflowError):
        return False


def leftover(name):
    """Is this a temporary file or folder of the writer's? One that is still there was left by a run that was killed."""
    return bool(LEFTOVER.match(name))


def _deserted():
    """The rooms among this person's whose process ended without clearing them."""
    out = []
    for top, name in ((rooms(), ROOMS), (tempfile.gettempdir(), re.compile(ROOM + r"(\d+)-"))):
        try:
            _own(top, above=name is not ROOMS)
            out += [os.path.join(top, n) for n in os.listdir(top) if (m := name.match(n)) and not _running(int(m[1]))]
        except OSError:
            pass
    return out


def abandoned(holds):
    """Clear the rooms a killed run left that hold a folder of this name, at once: for a tool whose rooms nobody would look in."""
    for p in _deserted():
        try:
            if os.path.isdir(os.path.join(p, holds)) and not os.path.islink(p) and (not hasattr(os, "getuid") or os.lstat(p).st_uid == os.getuid()):
                _clear(p)
        except OSError:
            pass


def sweep(root, older=86400):
    """Remove what killed runs left more than a day ago, in the project and among this person's rooms. One whose process still runs
    stays, however old. How many."""
    now, found = time.time(), []
    for d, dirs, files in os.walk(root):
        found += [os.path.join(d, n) for n in dirs + files if leftover(n)]
        dirs[:] = [n for n in dirs if not leftover(n) and n not in ("node_modules", ".git", ".trash")]
    found += _deserted()
    n = 0
    for p in found:
        try:
            st = os.lstat(p)
            times = [st.st_mtime]
            if stat.S_ISDIR(st.st_mode):   # (a long render: what is in the folder is newer than the folder)
                times += [e.stat(follow_symlinks=False).st_mtime for e in os.scandir(p)]
            if now - max(times) < older or (hasattr(os, "getuid") and st.st_uid != os.getuid()):
                continue
        except OSError:
            continue
        _clear(p)
        n += not os.path.lexists(p)
    return n


def tree(src, dst):
    """shutil.copytree into a folder that may be there already, each file written as `copy` writes."""
    for d, _, names in os.walk(src):
        to = os.path.normpath(os.path.join(dst, os.path.relpath(d, src)))
        os.makedirs(to, exist_ok=True)
        for n in names:
            copy(os.path.join(d, n), os.path.join(to, n), like=True)


def adding(path, mode="a"):
    """open(path, "a"), never through a link out of the project, and only into a plain file with no other name."""
    fd = os.open(check(path), os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
                 | getattr(os, "O_BINARY", 0), 0o666)
    st = os.fstat(fd)
    if not stat.S_ISREG(st.st_mode) or st.st_nlink > 1:
        os.close(fd)
        raise LeadsOut(path, project_of(path) or "")
    return open(fd, mode, encoding=None if "b" in mode else "utf-8")


@contextlib.contextmanager
def alone(folder, name=".lock", wait=5, busy="something else is being kept or put back just now. Try again"):
    """One at a time in this block, of every process and thread that asks for the same file in `folder`. The file is opened as `adding`
    opens one, and neither it nor the folder may be a link. Waits `wait` seconds at most (then `busy` is what it says). A ValueError says why it can't be had: a disk
    that can't lock a file is refused too, never taken a chance on."""
    import fcntl
    until = time.monotonic() + wait
    try:
        at = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError as e:
        raise ValueError(f"{os.path.basename(folder)} is a link, or can't be opened ({e.strerror})") from None
    fd = None
    try:
        while True:
            try:
                fd = os.open(name, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o666, dir_fd=at)
            except OSError as e:
                raise ValueError(f"{os.path.basename(folder)}/{name} is a link, or can't be opened ({e.strerror})") from None
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_nlink > 1:
                raise ValueError(f"{os.path.basename(folder)}/{name} isn't a plain file of its own")
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                with contextlib.suppress(FileNotFoundError):
                    if os.path.samestat(os.stat(name, dir_fd=at, follow_symlinks=False), st):
                        break   # (else somebody removed the file meanwhile, and the next one would lock another)
                # Removed while it is held, it lets a second one in. Only what can write in the folder already can do that, and in the
                # trash that could remove the kept copies themselves.
            except BlockingIOError:
                pass
            except OSError as e:
                raise ValueError(f"the disk {os.path.basename(folder)} is on can't lock a file ({e.strerror})") from None
            os.close(fd)
            fd = None
            if time.monotonic() > until:
                raise ValueError(busy)
            time.sleep(0.05)
        yield
    finally:
        if fd is not None:
            os.close(fd)   # (which lets go of it)
        os.close(at)


def anew(path):
    """A log begun again: what was there is gone, and the file is a new one. Open, for a program to write into."""
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
    return open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o666), "w", encoding="utf-8")

"""Writing a file of the project, in a folder anything may write in: whole or not at all, through a new file of its own, and never
through a file that is a link out of the project. By itself, for what runs before a project is known (cli.py). Standard library only."""
import contextlib, errno, os, re, secrets, shutil, stat, sys, tempfile, time

import locate

LEFTOVER = re.compile(r"\.spliced-[0-9a-f]{16}(\.|$)")   # what `_new` makes
ROOM = "spliced-room-"


class LeadsOut(OSError, ValueError):
    """A file that is really somewhere outside the project, so it isn't written: said in a sentence."""

    def __init__(self, path, project=""):
        super().__init__(f"{os.path.relpath(path, project) if project else path} leads outside this project, so nothing was written and what "
                         "it leads to is as it was. Put a file of its own in its place, then try again.")


def _hook(kind, e, tb, was=sys.excepthook):
    if issubclass(kind, LeadsOut):   # a command it ended: the sentence, never a traceback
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


@contextlib.contextmanager
def room(path):
    """A new, empty folder outside the project, only this person's, for a program that is given a name to write to (a renderer,
    ffmpeg -y): it writes in there, where nothing in the project can put a link in its way, and `settle` brings the file to `path`.
    The folder is gone when the block ends."""
    check(path)
    d = os.path.realpath(tempfile.mkdtemp(prefix=ROOM))
    try:
        yield d
    finally:
        _clear(d)


@contextlib.contextmanager
def beside(path, suffix):
    """A name in a `room` of its own, for a program that writes one file. The caller brings it to `path` with `settle`."""
    with room(path) as d:
        yield os.path.join(d, "new" + suffix)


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
        with open(fd, "rb") as a, writing(path, "wb") as b:
            shutil.copyfileobj(a, b, 1 << 20)
    return True


def _clear(p):
    """A leftover or a room, gone: a link is removed as a link, and what it leads to is never touched."""
    try:
        if os.path.isdir(p) and not os.path.islink(p):
            shutil.rmtree(p, ignore_errors=True)
        else:
            os.remove(p)
    except OSError:
        pass


def leftover(name):
    """Is this a temporary file or folder of the writer's? One that is still there was left by a run that was killed."""
    return bool(LEFTOVER.match(name))


def sweep(root, older=86400):
    """Remove what killed runs left more than a day ago, in the project and among this person's temporary files. How many."""
    now, found = time.time(), []
    for d, dirs, files in os.walk(root):
        found += [os.path.join(d, n) for n in dirs + files if leftover(n)]
        dirs[:] = [n for n in dirs if not leftover(n) and n not in ("node_modules", ".git", ".trash")]
    try:
        tmp = tempfile.gettempdir()
        found += [os.path.join(tmp, n) for n in os.listdir(tmp) if n.startswith(ROOM)]
    except OSError:
        pass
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


def anew(path):
    """A log begun again: what was there is gone, and the file is a new one. Open, for a program to write into."""
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
    return open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o666), "w", encoding="utf-8")

"""Writing a file of the project, in a folder anything may write in: whole or not at all, through a new file of its own, and never
through a file that is a link out of the project. By itself, for what runs before a project is known (cli.py). Standard library only."""
import contextlib, errno, os, secrets, shutil, stat, sys, time

import locate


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


def _new(folder, suffix=".tmp", mode=0o666):
    """A file made just now, under a name nobody could know: never one that was there, never through a link. (its descriptor, its path)"""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    while True:
        p = os.path.join(folder, f".spliced-{secrets.token_hex(8)}{suffix}")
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
def beside(path, suffix):
    """A new, empty file in the same folder, for a program that is given a name to write to (ffmpeg -y). The caller puts it in place
    with `settle`; one that isn't is gone when the block ends."""
    check(path)
    fd, tmp = _new(os.path.dirname(path), suffix)
    os.close(fd)
    with _gone(tmp):
        yield tmp


def settle(tmp, path):
    """Put what a program wrote in its place. False when it wrote nothing."""
    try:
        if os.path.islink(tmp) or not os.path.getsize(tmp):
            return False
    except OSError:
        return False
    os.replace(tmp, path)
    return True


@contextlib.contextmanager
def room(path):
    """A new, empty folder beside `path`, for a program that makes files of its own next to what it writes (a renderer). It writes
    to a name in there, `settle` puts that in place, and the folder is gone when the block ends."""
    check(path)
    while True:
        d = os.path.join(os.path.dirname(path), f".spliced-{secrets.token_hex(8)}")
        try:
            os.mkdir(d, 0o700)
            break
        except FileExistsError:
            continue
    try:
        yield d
    finally:
        shutil.rmtree(d, ignore_errors=True)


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
def alone(folder, name=".lock", wait=5):
    """One at a time in this block, of every process and thread that asks for the same file in `folder`. The file is opened as `adding`
    opens one, and neither it nor the folder may be a link. Waits `wait` seconds at most. A ValueError says why it can't be had: a disk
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
            except BlockingIOError:
                pass
            except OSError as e:
                raise ValueError(f"the disk {os.path.basename(folder)} is on can't lock a file ({e.strerror})") from None
            os.close(fd)
            fd = None
            if time.monotonic() > until:
                raise ValueError("something else is being kept or put back just now. Try again")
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

"""Reading a file of the project, which anything may have written: never waiting for it, never without a limit, and whatever is
wrong with it is a ValueError, as bad JSON is. By itself, for what runs before a project is known (cli.py). Standard library only."""
import contextlib, errno, json, os, stat

MOST = 64 * 1024 * 1024           # the most that is read of a project's file: far above any real one
MOST_SETTINGS = 4 * 1024 * 1024   # and of a file of settings


def read_bytes(path, most=MOST):
    """What a project's file holds. Anything may have written the file, so reading it never waits for one and never fills the memory:
    what isn't a plain file, or is bigger than `most`, is a ValueError. One that isn't there is the OSError it always was."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0))
    except OSError as e:
        if e.errno in (errno.ENXIO, errno.EOPNOTSUPP):   # (a socket can't be opened at all)
            raise ValueError("it isn't a plain file") from None
        raise
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("it isn't a plain file")
        with open(fd, "rb", closefd=False) as f:
            raw = f.read(most + 1)
    finally:
        os.close(fd)
    if len(raw) > most:
        raise ValueError(f"it is bigger than {most // (1024 * 1024)} MB")
    return raw


@contextlib.contextmanager
def opened(path):
    """A big file, open to be read in pieces (read_bytes is for the rest): its descriptor. It never waits for one, and what isn't a plain
    file, a link too, is a ValueError."""
    if not stat.S_ISREG(os.lstat(path).st_mode):
        raise ValueError("it isn't a plain file")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("it isn't a plain file")
        yield fd
    finally:
        os.close(fd)


def read_text(path, most=MOST):
    """A project file's text."""
    return read_bytes(path, most).decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")   # (as open() reads a text file)


def read_json(path, most=MOST, **how):
    """What a project's JSON file holds (`how`: as json.loads takes it, READ). One that can't be parsed is a ValueError, whatever is wrong in it."""
    try:
        return json.loads(read_text(path, most), **how)
    except (RecursionError, MemoryError):
        raise ValueError("it is nested too deep") from None

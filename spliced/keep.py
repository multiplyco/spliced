# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""What a plug-in replaces, kept in the project's trash first, and swapped back from there (trash.py; docs/plugins.md, "Before
you replace something"). Two kinds of entry:

  replaced   one file. The trash gets a copy and the file stays where it is, for the plug-in to replace.
  values     values that aren't a file of their own (some keys of a settings file): the plug-in reads and writes them.

Restoring one swaps: what is there now goes into the trash first, as an entry of its own, and then the kept one takes its place
in one step. So a restore can itself be undone, and neither is ever only half there.

trash.json is a file like any other in the project, so nothing in it is believed: the plug-in is asked which places are its own
when a file is kept and again when it goes back, and Spliced's own limits hold whatever it answers (_place). Standard library only.
"""
import contextlib, hashlib, json, os, re, shutil, stat, sys, threading
import datetime as dt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths, plugins, readfile, trash, writefile  # noqa: E402
from trash import Refused  # noqa: E402

MOST = 500 * 1024 * 1024       # the biggest file that is kept
MOST_VALUES = 1024 * 1024      # and the most that is kept of values, as JSON
PIECE = 1024 * 1024
NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,59}")
_busy, _lock = set(), threading.Lock()   # the entries being put back by this process


def _line(s, most):
    """Text as one line."""
    return " ".join(str(s or "").split())[:most]


def _sentence(e):
    """What a plug-in's exception says, as one line without its full stop (what shows a Refused adds one)."""
    return (_line(e, 400) or type(e).__name__).rstrip(".")


# ---------- the plug-in, and what is its own ----------
def _hook(plugin, name):
    mod = dict(plugins.loaded()).get(plugin) if isinstance(plugin, str) else None
    if mod is None:
        raise Refused(f"it belongs to the plug-in {str(plugin)[:40]!r}, which isn't here")
    fn = getattr(mod, name, None)
    if fn is None and name == "trash_restoring":
        return None
    if not callable(fn):
        raise Refused(f"the plug-in {plugin!r} doesn't say what is its own ({name})")
    return fn


def _place(plugin, path):
    """The real path of one of the plug-in's own files, which need not be there. Inside the project, with no link on the way and
    none at the end, in no hidden folder but a skill's, never spliced.json, and only where the plug-in says True."""
    parts = path.split("/") if isinstance(path, str) else [""]
    inner = parts[2:] if path and str(path).startswith(".claude/skills/") else parts
    if (not inner or any(p in ("", ".", "..") or p.startswith(".") or re.search(r"[\\\x00-\x1f\x7f]", p) for p in inner)
            or parts[0] == paths.MAIN_PREFIX.strip("/") or (len(parts) == 1 and parts[0].lower() == paths.MARKER)):
        raise Refused(f"{str(path)[:200]!r} isn't a place a plug-in's file is kept from or put back to")
    fn = _hook(plugin, "trash_place")
    try:
        own = fn(path) is True
    except Exception as e:  # noqa: BLE001
        raise Refused(f"the plug-in {plugin!r} couldn't say whether {path} is its own ({_sentence(e)})") from None
    if not own:
        raise Refused(f"{path} isn't one of the places of the plug-in {plugin!r}")
    p = os.path.realpath(paths.ROOT)
    for n, part in enumerate(parts, 1):
        p = os.path.join(p, part)
        try:
            mode = os.lstat(p).st_mode
        except FileNotFoundError:
            continue
        except OSError as e:
            raise Refused(f"{path} can't be looked at: {trash._why(e)}") from None
        if stat.S_ISLNK(mode):
            raise Refused(f"{'/'.join(parts[:n])} is a link, and nothing is kept or put back through one")
        if not (stat.S_ISREG(mode) if n == len(parts) else stat.S_ISDIR(mode)):
            raise Refused(f"{'/'.join(parts[:n])} isn't a {'file' if n == len(parts) else 'folder'}")
    return p


# ---------- copying, in pieces ----------
def _mark(st):
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns


@contextlib.contextmanager
def _file(path):
    """A plain file open for reading, never through a link and never waiting for one: (it, its stat)."""
    with readfile.opened(path) as fd, open(fd, "rb", closefd=False) as f:
        yield f, os.fstat(fd)


def _pour(src, out=None):
    """Read a file in pieces, into `out` when there is one, with its permissions: (its fingerprint, its stat). One that changes
    meanwhile is a ValueError."""
    h = hashlib.sha256()
    with _file(src) as (f, st):
        n = 0
        while piece := f.read(PIECE):
            n += len(piece)
            if n > MOST:
                raise ValueError(f"it is bigger than {MOST // PIECE} MB, the most that is kept")
            h.update(piece)
            if out:
                out.write(piece)
        if n != st.st_size or _mark(os.fstat(f.fileno())) != _mark(st):
            raise ValueError("it changed while it was read")
    if out:
        out.flush()
        if os.chmod in os.supports_fd:
            os.chmod(out.fileno(), stat.S_IMODE(st.st_mode) & 0o777)
    return h.hexdigest(), st


# ---------- one at a time ----------
@contextlib.contextmanager
def _alone(said=""):
    """One file or set of values kept or put back at a time, by whatever process: two that swapped the same place at once could each
    keep what the other was about to replace. Not to be asked for twice by one that holds it."""
    top = trash.home()
    if not paths.env("TRASH") and os.path.islink(top):
        raise Refused(f"{said}{os.path.basename(top)} is a link, and nothing is kept or put back through one")
    with contextlib.ExitStack() as hold:
        try:
            trash._ignored(top)
            hold.enter_context(writefile.alone(os.path.realpath(top) if paths.env("TRASH") else top))
        except (OSError, ValueError) as e:
            raise Refused(f"{said}{trash._why(e)}") from None
        yield


# ---------- in ----------
def _enter(kind, name, title, by, plugin, files, size, data):
    """A new entry, its trash.json written and nothing in it yet: (what trash.json says, its folder)."""
    at, top = dt.datetime.now(), trash.home()
    tid = trash._new_id(at, kind, name)
    d = paths.inside(top, tid)
    note = {"id": tid, "kind": kind, "name": name, "title": _line(title, 120) or name, "at": at.isoformat(timespec="seconds"),
            "by": _line(by, 80) or "someone", "in": trash._in(), "files": files, "size": size, "data": {"plugin": plugin, **data}}
    trash._ignored(top)
    os.makedirs(d)
    try:
        trash._write(os.path.join(d, "trash.json"), note)
    except BaseException:
        trash._clear(d)
        raise
    return note, d


def _keep_file(plugin, path, src, title, by):
    """(the new entry, the stat of what was copied)."""
    try:
        size = os.lstat(src).st_size
    except OSError as e:
        raise Refused(f"{path} couldn't be kept in the trash, so nothing was replaced: {trash._why(e)}") from None
    said = f"{path} ({trash.size(size)}) couldn't be kept in the trash, so nothing was replaced"
    if size > MOST:
        raise Refused(f"{said}: it is bigger than {MOST // PIECE} MB, the most that is kept")
    d = None
    try:
        note, d = _enter("replaced", path, title or os.path.basename(path), by, plugin, [path], size, {})
        to = trash._kept(d, path)
        os.makedirs(os.path.dirname(to), exist_ok=True)
        with paths.writing(to, "wb") as f:
            print_, st = _pour(src, f)
        note["data"]["sha256"] = print_   # (without it the copy was never finished, and is never put back)
        trash._write(os.path.join(d, "trash.json"), note)
    except (OSError, ValueError) as e:
        if d:
            trash._clear(d)
        raise Refused(f"{said}: {trash._why(e)}") from None
    return trash._said(note, None, trash.home()), st


def keep(plugin, path, title="", by="someone"):
    _place(plugin, path)
    with _alone(f"{path} couldn't be kept in the trash, so nothing was replaced: "):
        return _keep_file(plugin, path, _place(plugin, path), title, by)[0]


def _json(data):
    try:
        if not isinstance(data, dict):
            raise ValueError("they aren't a table")
        raw = json.dumps(data, ensure_ascii=False, allow_nan=False)
        if json.loads(raw) != data:
            raise ValueError("they don't come back from JSON the same")
    except (TypeError, ValueError, RecursionError) as e:
        raise Refused(f"these values can't be kept: {_sentence(e)}") from None
    if len(raw.encode("utf-8", "replace")) > MOST_VALUES:
        raise Refused(f"these values can't be kept: they are bigger than {MOST_VALUES // PIECE} MB")
    return raw


def keep_values(plugin, name, title, data, by="someone"):
    _hook(plugin, "trash_values")
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise Refused(f"{str(name)[:60]!r} isn't a name for values: up to 60 lower-case letters, digits, and . _ -")
    raw = _json(data)
    with _alone(f"{_line(title, 120) or name} couldn't be kept in the trash, so nothing was replaced: "):
        return _keep_values(plugin, name, title, raw, by)


def _keep_values(plugin, name, title, raw, by):
    try:
        note, _ = _enter("values", name, title, by, plugin, [], len(raw.encode("utf-8", "replace")), {"values": json.loads(raw)})
    except (OSError, ValueError) as e:
        raise Refused(f"{_line(title, 120) or name} couldn't be kept in the trash, so nothing was replaced: {trash._why(e)}") from None
    return trash._said(note, None, trash.home())


# ---------- out ----------
def untrash(e, state):
    """Put an entry back, through the plug-in's trash_restoring when it has one (trash.restore)."""
    plugin = e["data"].get("plugin")
    with _lock:
        if e["id"] in _busy:
            raise Refused(f"{e['title']} is being put back already")
        _busy.add(e["id"])
    try:
        return _restoring(e, plugin)
    finally:
        with _lock:
            _busy.discard(e["id"])


def _restoring(e, plugin):
    try:
        around = _hook(plugin, "trash_restoring")
    except Refused as err:
        raise Refused(f"{e['title']} stays in the trash: {err}{_where(e)}") from None
    done, open_ = [], [True]

    def put():
        """Put it back: {"replaced": the id of what was there, or None}. Once. One that was refused may be tried again."""
        if done:
            raise Refused(f"{e['title']} is back already")
        if not open_:
            raise Refused("the restore is over")
        new = _swap_file(e, plugin) if e["kind"] == "replaced" else _swap_values(e, plugin)
        done.append(new["id"] if new else None)
        trash.done(e["id"])   # (here, so what the plug-in holds around a restore covers all of it)
        return {"replaced": done[0]}

    failed = None
    if around is None:
        put()
    else:
        about = {k: e[k] for k in ("id", "kind", "name", "title", "by", "at", "size")}
        try:
            around(about, put)
        except Exception as err:  # noqa: BLE001  (a refusal in the plug-in's words, or its failure)
            failed = _sentence(err)
        finally:
            open_.clear()
        if not done:
            raise Refused(failed or f"{e['title']} is still in the trash: the plug-in {plugin!r} didn't put it back")
    said = [f"The {'settings' if e['kind'] == 'values' else 'file'} in its place {'are' if e['kind'] == 'values' else 'is'} in the trash now."] if done[0] else []
    if failed:
        said.append(f"It is back, but the plug-in {plugin!r} said: {failed}.")
    return {"said": said, "replaced": done[0]}


def _where(e):
    """Where a kept file is, for someone who has to get it by hand."""
    return f". The kept file is in {e['kept']}/files" if e["kind"] == "replaced" else ""


def _swap_file(e, plugin):
    """The kept file in its place in one step, and what was there in the trash first: its entry, or None."""
    path = e["files"][0] if len(e["files"]) == 1 else None
    print_, new = e["data"].get("sha256"), None
    stays = f"{e['title']} stays in the trash"
    try:
        to = _place(plugin, path)
        kept = trash._kept(e["dir"], path)
        if not isinstance(print_, str):
            raise Refused("its copy was never finished, and what it was made from was never replaced")
        made = [d for d in _above(to) if not os.path.isdir(d)]
        try:
            os.makedirs(os.path.dirname(to), exist_ok=True)
            with contextlib.ExitStack() as hold, paths.writing(to, "wb") as f:   # (beside its place; it takes the place when the block ends)
                got, _ = _pour(kept, f)
                if got != print_:
                    raise Refused("the kept file isn't the one that was put there: it changed in the trash")
                hold.enter_context(_alone())   # (from the look at what is in the place until the kept one has taken it)
                if os.path.lexists(to):
                    if _pour(_place(plugin, path))[0] == print_:
                        raise _Same
                    new, was = _keep_file(plugin, path, to, e["title"], e["person_name"])
                    if _place(plugin, path) != to or _mark(os.lstat(to)) != _mark(was):
                        raise Refused(f"{path} changed just now. Try again")
                elif _place(plugin, path) != to or os.path.lexists(to):
                    raise Refused(f"{path} changed just now. Try again")
        except BaseException:
            for d in made:
                with contextlib.suppress(OSError):
                    os.rmdir(d)   # (only an empty one goes)
            raise
    except _Same:
        return None   # (the same file is there: an earlier restore stopped before the entry left the trash, or nothing changed)
    except (OSError, ValueError) as err:
        if new:
            trash._clear(new["dir"])   # (what it is a copy of is still in its place)
        raise Refused(f"{stays}, and nothing changed: {trash._why(err)}{_where(e)}") from None
    return new


class _Same(Exception):
    """What is in the place is what would go there."""


def _above(path):
    """The folders over a file in the project, the nearest first."""
    d, top = os.path.dirname(path), os.path.realpath(paths.ROOT)
    while d != top and d.startswith(top + os.sep):
        yield d
        d = os.path.dirname(d)


def _swap_values(e, plugin):
    stays, name, data = f"{e['title']} stays in the trash", e["name"], e["data"].get("values")
    if not isinstance(name, str) or not NAME.fullmatch(name) or not isinstance(data, dict):
        raise Refused(f"{stays}: what was kept of it can't be read")
    fn = _hook(plugin, "trash_values")
    try:
        _json(data)
    except Refused as err:
        raise Refused(f"{stays}: {err}") from None
    with _alone(f"{stays}, and nothing changed: "):
        return _set_values(e, plugin, name, data, fn, stays)


def _set_values(e, plugin, name, data, fn, stays):

    def now():
        v = fn(name)
        return json.loads(_json(v))
    try:
        was = now()
    except Exception as err:  # noqa: BLE001
        raise Refused(f"{stays}, and nothing changed: the values there now couldn't be read ({_sentence(err)})") from None
    if was == data:
        return None
    new = _keep_values(plugin, name, e["title"], _json(was), e["person_name"])
    failed = None
    try:
        fn(name, json.loads(json.dumps(data)))
    except Exception as err:  # noqa: BLE001
        failed = _sentence(err)
    try:
        same = now() == was
    except Exception:  # noqa: BLE001
        same = False   # (not known: then what was there stays in the trash too)
    if same:
        trash._clear(new["dir"])
        raise Refused(f"{stays}, and nothing changed: {failed or f'the plug-in {plugin!r} left the values as they were'}")
    if failed:
        raise Refused(f"{stays}: {failed}. What was there before is in the trash too")
    return new

# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""The project's trash: everything deleted is kept here until the person empties it.

  spliced trash                     what is in it, newest first, and how big it is
  spliced trash restore <what>      put one back: its id, or its name (the newest of that name)
  spliced trash empty               delete what is in it for good. The person's own: asked at their keyboard

Deleting a film, a storyboard, a collection, an upload, a reference film, a profile or a skill moves it here. Nothing
leaves by itself. A film takes its storyboard and its places in collections along, and brings them back.

Restoring never writes over anything. A film, a reference film, an upload, a profile or a skill whose place is taken
again is left in the trash, and Spliced says what is in the way. A storyboard or a collection whose name is taken comes
back as "<name> (restored)".

It is the folder .trash/ in the project (SPLICED_TRASH names another), one folder per thing: trash.json says what it
was, when and by whom it was deleted and where each file belongs, and files/ holds the files. Git leaves it out (it
carries its own .gitignore). It is not in .cache, which may be thrown away at any time.

A git worktree keeps what it deletes in the main checkout's .trash/, so removing the worktree doesn't take it along. Each
checkout lists what was deleted in it, and what was deleted in a worktree that is gone. While the main checkout doesn't have
the project (it is new, on this branch only), a worktree has a .trash/ of its own, moved over once the main checkout has it.

Nothing is ever taken from where it was before the trash has all of it: a delete or a restore that can't be finished leaves
every file in one of the two places, and says which. A restore that stopped half way is carried on by restoring again.

What knows how to put each kind back is the module that deletes it (RESTORE). Standard library only.
"""
import datetime as dt, errno, json, os, re, secrets, shutil, stat, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

ID = re.compile(r"\d{8}-\d{6}-[a-z]+-[a-z0-9._-]{1,60}-[0-9a-f]{4}")
WORDS = {"film": "film", "board": "storyboard", "collection": "collection", "upload": "upload", "reference": "reference film",
         "profile": "profile", "skill": "skill"}
# which module puts a kind back: its untrash(entry, state) -> {"ops": [...], "said": [sentences], "name": what it is called now}
RESTORE = {"film": "film", "upload": "uploads", "reference": "remove_reference", "profile": "profiles", "skill": "skillstore",
           "board": "trash", "collection": "trash"}
# where a file may go back to: what Spliced itself deletes from. Never another dot folder (.git, .cache), whatever trash.json says
DOT_OK = (".claude/skills/", ".cache/imports/")


class Refused(ValueError):
    """It can't be deleted or put back now: said in a sentence."""


def _main():
    """The main checkout's project folder when this is a git worktree of one, else None."""
    m = paths.main_checkout()
    return os.path.realpath(m) if m and os.path.isfile(os.path.join(m, paths.MARKER)) else None


def home(root=None):
    """The trash's folder: the project's, and a worktree's is the main checkout's."""
    at = root if root and os.path.realpath(root) not in (os.path.realpath(paths.ROOT), _main()) else _main() or paths.ROOT
    return paths.env("TRASH") or os.path.join(at, ".trash")


def _homes(root=None):
    """Every folder this checkout's deletes may be in, the one new ones go to first: a worktree's are in the main checkout's trash,
    and in its own from when the main checkout didn't have the project."""
    m = None if root or paths.env("TRASH") else paths.main_checkout()
    return list(dict.fromkeys([home(root), *([os.path.join(m, ".trash"), os.path.join(paths.ROOT, ".trash")] if m else [])]))


def _in(root=None):
    """Which checkout a thing is deleted in, as trash.json writes it: "" for the main one (or the only one)."""
    here = os.path.realpath(root or paths.ROOT)
    return here if paths.main_checkout() and here == os.path.realpath(paths.ROOT) else ""


def _gather():
    """A worktree's own trash goes over to the main checkout's once that has the project: there it outlives the worktree."""
    own = os.path.join(paths.ROOT, ".trash")
    if paths.env("TRASH") or not _main() or not os.path.isdir(own) or os.path.islink(own):
        return
    for n in os.listdir(own):
        if ID.fullmatch(n) and not os.path.islink(os.path.join(own, n)):
            try:
                _ignored(home())
                _move(os.path.join(own, n), os.path.join(home(), n))
            except OSError:
                pass   # (it stays where it is, and is listed from there)


def _ignored(top):
    """The trash's folder, made, and left out of git."""
    os.makedirs(top, exist_ok=True)
    if not os.path.exists(os.path.join(top, ".gitignore")):
        with open(os.path.join(top, ".gitignore"), "w") as f:
            f.write("*\n")


def _mine(note, root=None):
    """Is this entry this checkout's to list, put back and empty? What was deleted in it, what was deleted in a worktree that is
    gone, and a profile of the store it shares with the main checkout."""
    was = str(note.get("in") or "")
    if was == _in(root):
        return True
    if not was:
        return note.get("kind") == "profile" and os.path.realpath(paths.profile_home()) == _main()
    return not os.path.isfile(os.path.join(was, paths.MARKER))


def _slug(name):
    return re.sub(r"[^a-z0-9._]+", "-", str(name).lower()).strip("-.")[:60].strip("-.") or "untitled"


def _write(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def _size(path):
    if not os.path.isdir(path) or os.path.islink(path):
        try:
            return os.lstat(path).st_size
        except OSError:
            return 0
    return sum(_size(os.path.join(d, f)) for d, _, files in os.walk(path) for f in files)


def size(n):
    return f"{n / 1e9:.1f} GB" if n >= 1e9 else f"{n / 1e6:.1f} MB" if n >= 1e5 else f"{max(1, round(n / 1e3))} KB"


def _held(path, root, linked=""):
    """(the file's real place, how trash.json writes it: project-relative, or @main/... in the main checkout of a worktree).
    A folder on the way that is a link is followed; the file itself is not, since what moves is the link. `linked`: the film a
    person deletes, which may be in a folder they linked to another disk (_through)."""
    name = os.path.basename(path)
    p = os.path.join(os.path.realpath(os.path.dirname(path)), name)
    bases = ((root or paths.ROOT, ""), (paths.main_checkout() or paths.ROOT, paths.MAIN_PREFIX))
    for base, before in bases:
        b = os.path.realpath(base)
        if p.startswith(b + os.sep):
            return p, before + os.path.relpath(p, b).replace(os.sep, "/")
    seen = os.path.normpath(os.path.join(paths.ROOT, path))
    for base, before in bases:
        for b in dict.fromkeys((os.path.realpath(base), os.path.normpath(base))):
            if seen.startswith(b + os.sep):
                inner = os.path.relpath(seen, b).replace(os.sep, "/")
                _through(b, inner, linked)   # (the same question as when it is put back, so what goes can come back)
                return p, before + inner
    raise Refused(f"{path} isn't in the project, so it can't go to its trash")


def _through(base, inner, film):
    """The place of a film that is in a folder the person linked out of the project (videos/ on another disk). Only a film's own
    folder or a render of it, only when the person asks (`film` is empty otherwise), and never in a hidden folder there."""
    if not film:
        raise Refused(f"{inner} is in a folder that is linked to a place outside the project. Only the person deletes or restores a film there: in Spliced, or at their own keyboard")
    at, name = os.path.split(inner)
    up = os.path.realpath(os.path.join(base, at))
    beyond = os.path.relpath(up, os.path.commonpath([up, os.path.realpath(paths.ROOT)])).split(os.sep)   # (a project may be in a hidden folder itself)
    lay = paths.LAYOUT
    folder = name == film and at in (lay["videos"], *paths.FOLDER_NAMES, f"{lay['remotion']}/src/films", f"{lay['remotion']}/public/films")
    render = at in (f"{lay['remotion']}/out", *(f"{f}/renders" for f in paths.FOLDER_NAMES)) and re.fullmatch(re.escape(film) + r"(-(v\d+|draft)[^/]*)?\.(mp4|mov|webm|json)", name)
    if not (folder or render) or not os.path.isdir(up) or any(x.startswith(".") and x != ".." for x in beyond):
        raise Refused(f"{inner} is in a folder that is linked to a place outside the project, where nothing is put back to, so nothing is deleted from there either")
    return paths.inside(up, name)


def _place(rel, e):
    """The real path a kept file goes back to. Held inside the project, and out of every dot folder but DOT_OK; through a link out
    of it only a film a person restores (_through)."""
    main = str(rel).startswith(paths.MAIN_PREFIX)
    inner = str(rel)[len(paths.MAIN_PREFIX):] if main else str(rel)
    if any(s in ("", "..") or s.startswith(".") for s in inner.split("/")) and not (
            inner.startswith(DOT_OK) and not any(s in ("", "..") or s.startswith(".") for s in inner.split("/")[2:])):
        raise Refused(f"{rel!r} isn't a place in the project that anything is put back to")
    base = (paths.main_checkout() or paths.ROOT) if main else e["root"] or paths.ROOT
    try:
        return paths.inside(base, inner)
    except ValueError:
        return _through(os.path.realpath(base), inner, str(e["name"]) if e["person"] and e["kind"] == "film" else "")


# ---------- moving, all or nothing ----------
def _move(src, to):
    """Move a file or a folder, or leave it whole where it was (OSError). Never shutil.move: refused by a locked folder, that
    copies, empties the original and only then fails."""
    os.makedirs(os.path.dirname(to), exist_ok=True)
    try:
        return os.rename(src, to)
    except OSError as e:
        if e.errno != errno.EXDEV:
            raise
    # another disk: a whole copy first, checked against the original; then the original is taken aside, which fails while it is
    # still whole when its folder can't be changed; and only then it goes
    was = _tally(src)
    aside = os.path.join(os.path.dirname(src), f".{os.path.basename(src).lstrip('.')}.{secrets.token_hex(4)}")
    try:
        if os.path.isdir(src) and not os.path.islink(src):
            shutil.copytree(src, to, symlinks=True)
        else:
            shutil.copy2(src, to, follow_symlinks=False)
        if _tally(to) != was:
            raise OSError(errno.EIO, "the copy isn't the same as the original")
        os.rename(src, aside)
    except (OSError, shutil.Error) as e:
        _clear(to)
        raise e if isinstance(e, OSError) and e.errno else OSError(errno.EIO, str(e))
    if not _clear(aside):   # (a file in it that nothing here may remove)
        try:
            _fill(to, aside)
            os.rename(aside, src)
            whole = _tally(src) == was
        except OSError:
            whole = False
        if whole:
            _clear(to)
            raise OSError(errno.EPERM, f"a file in {os.path.basename(src)} can't be removed")
        # (else the whole copy is the one that counts, and what can't be removed is left over beside it)


def _tally(path):
    """What a file or a folder holds: every name in it, with its size, or where it leads for a link."""
    def one(p):
        return os.readlink(p) if os.path.islink(p) else os.path.getsize(p)
    if os.path.islink(path) or not os.path.isdir(path):
        return {"": one(path)}
    out = {}
    for d, dirs, files in os.walk(path):
        for n in dirs + files:
            p = os.path.join(d, n)
            out[os.path.relpath(p, path)] = None if n in dirs and not os.path.islink(p) else one(p)
    return out


def _fill(whole, part):
    """Copy what `part` lacks of `whole`."""
    if os.path.isdir(whole) and not os.path.islink(whole):
        os.makedirs(part, exist_ok=True)
        for n in os.listdir(whole):
            _fill(os.path.join(whole, n), os.path.join(part, n))
    elif not os.path.lexists(part):
        shutil.copy2(whole, part, follow_symlinks=False)


def _clear(path):
    """Remove a file or a folder of which there is a whole copy, or that the person deletes for good: locked files and folders in
    it too. Is it gone?"""
    def unlock(p):
        try:
            if hasattr(os, "lchflags"):
                os.lchflags(p, 0)
            if not os.path.islink(p):
                os.chmod(p, os.lstat(p).st_mode | stat.S_IRWXU)
        except OSError:
            pass
    if not os.path.lexists(path):
        return True
    for again in (False, True):
        if again:
            unlock(path)
            for d, dirs, files in os.walk(path):   # (from the top: a folder is opened before what is in it is read)
                for n in dirs + files:
                    unlock(os.path.join(d, n))
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path, ignore_errors=True)
        else:
            try:
                os.remove(path)
            except OSError:
                pass
        if not os.path.lexists(path):
            return True
    return False


# ---------- in ----------
def put(kind, name, title, files=(), data=None, by="someone", root=None, person=False):
    """Move files (real paths) into the trash as one thing, with `data`: what its module needs to put it back. All of it
    or none: when a file can't be moved, what was moved goes back. The new entry, as entries() gives it. `person`: the person
    themselves deletes it (a click in the app, their keyboard), which a film outside the project needs (_through)."""
    at = dt.datetime.now()
    tid = f"{at:%Y%m%d-%H%M%S}-{kind}-{_slug(name)}-{secrets.token_hex(2)}"
    top = home(root)
    d = paths.inside(top, tid)
    rels = [_held(f, root, str(name) if person and kind == "film" else "") for f in files]
    try:
        _ignored(top)
        os.makedirs(d)
        note = {"id": tid, "kind": kind, "name": name, "title": title or name, "at": at.isoformat(timespec="seconds"), "by": by,
                "in": _in(root), "files": [r for _, r in rels], "size": sum(_size(f) for f, _ in rels), "data": data or {}}
        _write(os.path.join(d, "trash.json"), note)   # (before anything moves: stopped half way, it still says where each file belongs)
    except OSError as e:
        shutil.rmtree(d, ignore_errors=True)   # (nothing has moved yet)
        raise Refused(f"{title or name} couldn't go to the trash, and is where it was: {_why(e)}")
    moved = []
    try:
        for src, rel in rels:
            _move(src, _kept(d, rel))
            moved.append((_kept(d, rel), src, rel))
    except (OSError, Refused) as e:
        left = []
        for to, src, rel in reversed(moved):
            try:
                _move(to, src)
            except OSError:
                left.append(rel)
        if not left:
            _clear(d)
            raise Refused(f"{title or name} couldn't go to the trash, and is where it was: {_why(e)}")
        _there(d, {rel: src for src, rel in rels if rel not in left})
        raise Refused(f"{title or name} couldn't all go to the trash ({_why(e)}), and what did couldn't be moved back. Nothing is lost: once that is sorted out, "
                      f"`{paths.CLI} trash restore {tid}` puts it back together")
    return _said(note, root, top)


def _why(e):
    """An error as a person is told it, without Python's number in front."""
    return f"{e.strerror}: {os.path.basename(str(e.filename))}" if isinstance(e, OSError) and e.strerror and e.filename else getattr(e, "strerror", None) or str(e)


def _there(d, where):
    """Write down which of an entry's files are in the project, put there by this entry: {how trash.json writes it: its real path}.
    A restore that stopped half way knows its own files by it (carrying_on)."""
    note = _read(os.path.join(d, "trash.json"))
    if note:
        note["there"] = {**(note.get("there") or {}), **{rel: os.lstat(p).st_ino for rel, p in where.items() if os.path.lexists(p)}}
        _write(os.path.join(d, "trash.json"), note)


def carrying_on(e):
    """Did an earlier restore of this entry put its files back, and stop before the rest? Then they are in the project, the same
    ones, and its module goes on from there instead of saying that something of its name is in the way."""
    there, mine = e.get("there") or {}, 0
    for rel, ino in there.items():
        try:
            p = _place(e["places"].get(rel, rel), e)
            if os.path.lexists(p):
                if os.lstat(p).st_ino != ino:
                    return False
                mine += 1
        except (Refused, OSError):
            return False
    return mine > 0


def never_finished(e):
    """Are all its files still in the trash, and nothing in their places? Then a list in the project that still names the same thing
    is from a delete that stopped before it was written, not something new in the way."""
    try:
        return bool(e["files"]) and all(os.path.lexists(_kept(e["dir"], rel)) and not os.path.lexists(_place(rel, e)) for rel in e["files"])
    except Refused:
        return False


def _kept(d, rel):
    """Where an entry's file is kept. Never through a link, and never out of the entry, whatever its trash.json says."""
    at, segs = d, ["files", *str(rel).split("/")]
    if any(x in ("", ".", "..") for x in segs):
        raise Refused(f"{rel!r} isn't a place in the project")
    for x in segs[:-1]:
        at = os.path.join(at, x)
        if os.path.islink(at):
            raise Refused(f"{os.path.basename(d)} in the trash leads somewhere else through a link, so nothing is put back from it")
    return os.path.join(at, segs[-1])


def change(state, ops, by="someone", known=None):
    """toolbox_state.apply, with every storyboard and collection the ops delete kept in the trash first:
    (new state, results, summary, [entries]). The caller saves the state."""
    import toolbox_state as ts
    gone = []
    new, results, summary = ts.apply(state, ops, by=by, known=known, deleted=gone)
    kept = [put(kind, name, name, data={kind: value}, by=by) for kind, name, value, along in gone if not _has_board(along, name, value)]
    return new, results, summary, kept


def _has_board(tid, name, value):
    """Is this storyboard, as it is now, kept already with the film it went with? (The op says which entry; the entry itself
    is asked.)"""
    e = entry(tid) if tid else None
    return bool(e and e["kind"] == "film" and (e["data"].get("boards") or {}).get(name) == value)


# ---------- what is in it ----------
def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def _said(note, root=None, top=None):
    was = str(note.get("in") or "")
    top = top or home(root)
    if not was and not root and _main():   # (a profile of the main checkout's store: its places are there)
        root = _main()
    return {**{k: note.get(k) for k in ("id", "kind", "name", "title", "at", "by", "size", "files")}, "data": note.get("data") or {},
            "there": note.get("there") if isinstance(note.get("there"), dict) else {}, "places": note.get("places") if isinstance(note.get("places"), dict) else {},
            "from": os.path.basename(was) if was and was != _in() else "", "mine": _mine(note, root if root != _main() else None),
            "what": WORDS.get(note["kind"], note["kind"]), "dir": os.path.join(top, note["id"]), "kept": _where(os.path.join(top, note["id"])), "root": root, "person": False}


def _where(d):
    said = paths.rel(d)
    return d if said.startswith("..") else said   # (SPLICED_TRASH, outside the project)


def entry(tid, root=None):
    """One entry by its id, or None."""
    if not ID.fullmatch(str(tid or "")):
        return None
    for top in _homes(root):
        name = next((n for n in _names(top) if n == tid), None)   # (the folder's own name, never the one asked with, is a path)
        note = _read(os.path.join(top, name, "trash.json")) if name else None
        if note and note.get("id") == name and note.get("kind") and isinstance(note.get("files"), list):
            return _said(note, root, top)
    return None


def _names(top):
    try:
        return [n for n in os.listdir(top) if ID.fullmatch(n) and not os.path.islink(os.path.join(top, n))]
    except OSError:
        return []


def entries(kind=None, name=None, root=None):
    """What is in the trash and this checkout's, newest first."""
    if root in (None, paths.ROOT):
        take_in_old()
        _gather()
    out = [e for e in (entry(n, root) for n in dict.fromkeys(n for top in _homes(root) for n in _names(top))) if e and e["mine"] and kind in (None, e["kind"]) and name in (None, e["name"])]
    return sorted(out, key=lambda e: (str(e["at"]), e["id"]), reverse=True)


def listing():
    """For the app and the command line: {entries, size}, without what each entry's module keeps for itself."""
    all_ = entries()
    return {"entries": [{k: v for k, v in e.items() if k not in ("data", "files", "root", "there", "places", "mine", "dir", "person")} | {"files": len(e["files"])} for e in all_], "size": sum(e["size"] or 0 for e in all_)}


# ---------- out ----------
def put_back(e, at=lambda rel: rel):
    """Move an entry's files back where they belong: all of them, or none when one's place is taken (Refused, saying
    which). `at` may send one somewhere else. The places, project-relative. Files an earlier try put back already count."""
    moves, back, d, on = [], [], e["dir"], carrying_on(e)
    for rel in e["files"]:
        src = _kept(d, rel)
        to = at(rel)
        dst = _place(to, e)
        if os.path.lexists(src):
            if os.path.lexists(dst):
                raise Refused(f"{to} is in the project again, so the deleted {e['what']} {e['title']} stays in the trash. Move or delete the new one first, then restore it")
            moves.append((src, dst, to, rel))
        elif on and rel in e["there"]:
            back.append(to)
    if e["files"] and not moves and not back:
        raise Refused(f"the files of {e['title']} aren't in {e['kept']}/ any more, so it can't be put back")
    done = []
    _placed(d, moves, 0)   # (before they move: stopped in the middle, it still knows which are its own)
    try:
        for m in moves:
            _move(m[0], m[1])
            done.append(m)
    except OSError as err:
        left = []
        for m in reversed(done):
            try:
                _move(m[1], m[0])
            except OSError:
                left.append(m)
        if not left:
            raise Refused(f"{e['title']} couldn't be put back, and is still in the trash: {_why(err)}")
        _placed(d, left)
        raise Refused(f"only a part of {e['title']} could be put back ({_why(err)}). The rest is still in the trash: once that is sorted out, restore it again, and it carries on from there")
    _placed(d, done)
    return [m[2] for m in moves] + back


def _placed(d, moves, now=1):
    """Remember what was put back and where, until the rest of the restore is done. `now`=0: about to be (a file keeps its number
    when it moves on one disk)."""
    note = _read(os.path.join(d, "trash.json"))
    if note and moves:
        try:
            _write(os.path.join(d, "trash.json"), {**note, "places": {**(note.get("places") or {}), **{rel: to for _, _, to, rel in moves}}})
            _there(d, {m[3]: m[now] for m in moves})
        except OSError:
            pass   # (the files are back all the same)


def find(what):
    """An entry by its id, or the newest whose name or title that is. Refused when there is none."""
    e = entry(what)
    if e:
        return e
    want = str(what or "").strip().lower()
    e = next((x for x in entries() if want and want in (str(x["name"]).lower(), str(x["title"]).lower())), None)
    if not e:
        raise Refused(f"nothing called {what} in the trash")
    return e


def restore(what, state, person=False):
    """Put one entry back: {id, kind, name, title, ops, said}. `ops` are for the caller to apply to the project's
    state and then call done(id): until then the entry stays, so nothing is lost if saving the state fails."""
    e = find(what)
    if not e["mine"]:
        raise Refused(f"{e['title']} was deleted in {e['from'] or 'the main checkout'}, another workspace of this project: restore it there")
    e["person"] = person
    mod = RESTORE.get(e["kind"])
    if not mod:
        raise Refused(f"this Spliced doesn't know how to put a {e['what']} back. Its files are in {e['kept']}/files/")
    fn = untrash if mod == "trash" else __import__(mod).untrash
    r = fn(e, state)
    return {"id": e["id"], "kind": e["kind"], "what": e["what"], "name": r.get("name") or e["name"], "title": r.get("title") or e["title"], "ops": r.get("ops") or [], "said": r.get("said") or []}


def untrash(e, state):
    """A storyboard or a collection back. Its name taken since: under another, so neither is lost."""
    kind, value = e["kind"], e["data"].get(e["kind"])
    if not isinstance(value, dict):
        raise Refused(f"what was kept of {e['title']} can't be read")
    have = state["boards" if kind == "board" else "collections"]
    if have.get(e["name"]) == value:
        return {}   # (an earlier restore saved it, and stopped before it left the trash)
    name = free(e["name"], have)
    said = [] if name == e["name"] else [f"There is a {e['what']} called {e['name']} again, so this one is now {name}."]
    return {"name": name, "title": name, "said": said, "ops": [{"op": "put.back", f"{kind}s": {name: value}}]}


def put_right(what, state, save, person=False):
    """Restore an entry to the end: its files, then save(ops) when it changes the project's state, then it leaves the trash. What
    goes wrong on the way is said in a sentence, and restoring again carries on."""
    tid = find(what)["id"]
    try:
        r = restore(tid, state, person)
        ops = r.pop("ops")
        if ops:
            save(ops)
    except Refused:
        raise
    except (OSError, ValueError, KeyError) as err:
        e = entry(tid)
        raise Refused(f"{e['title']} isn't all back: " + ("its files are, but " if e["there"] else "") + f"the rest couldn't be saved ({_why(err)}). "
                      "It is still in the trash: once that is sorted out, restore it again, and it carries on from there")
    done(tid)
    return r


def free(name, taken):
    """A name nothing has: the name itself, else "<name> (restored)", "<name> (restored 2)" ..."""
    out, n = name, 1
    while out in taken:
        out, n = f"{name[:60]} (restored{f' {n}' if n > 1 else ''})", n + 1
    return out


def done(tid, root=None):
    """An entry that was put back leaves the trash."""
    e = entry(tid, root)
    if e:
        _clear(e["dir"])


def empty(ids=None):
    """Delete what is in the trash for good: only the entries named (the ones the person saw), or all of them. How many and how big.
    The person's own to ask for: every caller makes sure of that."""
    n = freed = 0
    for e in entries():
        if ids is None or e["id"] in ids:
            if _clear(e["dir"]):
                n, freed = n + 1, freed + (e["size"] or 0)
    return {"deleted": n, "size": freed}


# ---------- what older versions kept in .cache ----------
def take_in_old():
    """Reference films, hosted films, profiles and skills that earlier versions of Spliced kept in .cache when they were
    removed, moved here: .cache may be thrown away. Each folder is moved once; one that can't be read is left."""
    for old, take in (("removed", _old_reference), ("deleted-films", _old_film), ("profiles-removed", _old_folder("profile", "profiles")),
                      ("skills-removed", _old_folder("skill", ".claude/skills"))):
        top = os.path.join(paths.CACHE, old)
        if not os.path.isdir(top) or os.path.islink(top):
            continue
        for n in sorted(os.listdir(top)):
            try:
                take(os.path.join(top, n))
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                pass   # (left where it is)
        try:
            os.rmdir(top)
        except OSError:
            pass


def _adopt(src, kind, name, title, at, files, data, by="someone"):
    """An old folder, its files already under <src>/files/, becomes an entry."""
    when = dt.datetime.fromisoformat(at) if at else dt.datetime.fromtimestamp(os.path.getmtime(src))
    tid = f"{when:%Y%m%d-%H%M%S}-{kind}-{_slug(name)}-{secrets.token_hex(2)}"
    _write(os.path.join(src, "trash.json"), {"id": tid, "kind": kind, "name": name, "title": title or name, "at": when.isoformat(timespec="seconds"), "by": by,
                                             "files": files, "in": _in(), "size": sum(_size(_kept(src, f)) for f in files), "data": data})
    _ignored(home())
    _move(src, os.path.join(home(), tid))


def _old_reference(d):
    note = _read(os.path.join(d, "removed.json"))
    if note:
        _adopt(d, "reference", str(note["slug"]), note.get("title"), note.get("at"), [str(x) for x in note.get("moved") or []],
               {k: note.get(k) for k in ("row", "row_at", "scenes", "indexed")}, str(note.get("by") or "someone"))


def _old_film(d):
    note = _read(os.path.join(d, "deleted.json"))
    if not note:
        return
    files = [str(f) for f in note["files"]]
    for f in files:   # (kept beside deleted.json, not under files/)
        src = os.path.join(d, *f.replace(paths.MAIN_PREFIX, "main checkout/", 1).split("/"))
        if os.path.lexists(src):
            os.makedirs(os.path.dirname(_kept(d, f)), exist_ok=True)
            _move(src, _kept(d, f))
    tsx = os.path.join(d, "Root.tsx before")
    if os.path.isfile(tsx):
        with open(tsx, encoding="utf-8") as h:
            tsx = {"before": h.read(), "after": None}
    remotion = any(f.startswith(paths.LAYOUT["remotion"] + "/") for f in files)
    _adopt(d, "film", str(note["slug"]), note.get("title"), None, files,
           {"engine": "remotion" if remotion else "hyperframes", "root_tsx": tsx if isinstance(tsx, dict) else None, "boards": note.get("boards") or {}, "collections": note.get("collections") or {}, "moments": note.get("moments") or [], "reviews": note.get("reviews") or {}})


def _old_folder(kind, where):
    def take(d):   # .cache/<kind>s-removed/<time>/<name>/
        for n in sorted(os.listdir(d)):
            if os.path.isdir(os.path.join(d, n)) and not n.startswith("."):
                stage = os.path.join(d, ".taking")
                rel = f"{paths.LAYOUT.get(where, where)}/{n}"
                os.makedirs(os.path.dirname(_kept(stage, rel)), exist_ok=True)
                _move(os.path.join(d, n), _kept(stage, rel))
                try:
                    at = dt.datetime.strptime(os.path.basename(d), "%Y%m%d-%H%M%S").isoformat()
                except ValueError:
                    at = None
                _adopt(stage, kind, n, n, at, [rel], {})
        os.rmdir(d)
    return take


# ---------- the command ----------
def at_keyboard():
    """Is there a person at this command's keyboard? What only a person may do asks this, and in the app Handler._person."""
    try:
        return sys.stdin.isatty()
    except (AttributeError, ValueError):
        return False


def say(e):
    return f"{e['id']}  {e['what']:<15} {e['title']}  ({size(e['size'] or 0)}, deleted {str(e['at'])[:16].replace('T', ' ')} by {e['by']}{' in ' + e['from'] if e['from'] else ''})"


def main(a):
    if a and a[0] in ("-h", "--help", "help"):
        return print(__doc__.strip())
    import board, plugins
    cmd, rest = (a[0] if a else "list"), a[1:]
    if cmd == "list" and not rest:
        all_ = entries()
        for e in all_:
            print(say(e))
        print(f"\n{len(all_)} thing{'s' if len(all_) != 1 else ''}, {size(sum(e['size'] or 0 for e in all_))}. Put one back with: {paths.CLI} trash restore <id or name>" if all_ else "The trash is empty.")
    elif cmd == "restore" and len(rest) == 1:
        try:
            e = find(rest[0])
            if board.server():   # the app is running: it puts it back, so every open page follows
                r = board.post(f"/api/trash/{e['id']}/restore", {"by": board.BY})
            else:
                import toolbox_state as ts
                r = put_right(e["id"], ts.load(), lambda ops: ts.save(ts.apply(ts.load(), ops, by=board.BY)[0]), person=at_keyboard())
        except Refused as err:
            sys.exit(f"Spliced: {err}.")
        print(" ".join([f"{r['title']} is back.", *r["said"]]))
    elif cmd == "empty" and not rest:
        plugins.no_deleting()
        all_ = entries()
        if not all_:
            return print("The trash is empty.")
        if not at_keyboard():
            sys.exit("Spliced: nothing was deleted. Emptying the trash is the person's own: in Spliced, Settings, Trash, or at their keyboard.")
        for e in all_:
            print(say(e))
        if input(f"\nDelete {'this' if len(all_) == 1 else f'these {len(all_)} things'} for good? This can't be undone. [y/N] ").strip().lower() not in ("y", "yes"):
            return print("Left as it is.")
        r = empty({e["id"] for e in all_})
        print(f"Deleted {r['deleted']} for good, {size(r['size'])}.")
    else:
        sys.exit(f"Spliced: no such trash command (see {paths.CLI} trash --help)")


if __name__ == "__main__":
    import trash   # (the module the others know, so its Refused is theirs)
    trash.main(sys.argv[1:])

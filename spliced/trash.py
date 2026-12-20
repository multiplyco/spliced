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

What knows how to put each kind back is the module that deletes it (RESTORE). Standard library only.
"""
import datetime as dt, json, os, re, secrets, shutil, sys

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


def home(root=None):
    return paths.env("TRASH") or os.path.join(root or paths.ROOT, ".trash")


def _roots(root=None):
    """Whose trash is looked in: the project's, and in a worktree the main checkout's too, for the profiles kept there."""
    if root:
        return [root]
    return [paths.ROOT] + ([paths.profile_home()] if paths.profile_home() != paths.ROOT and not paths.env("TRASH") else [])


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


def _held(path, root):
    """(the file's real place, how trash.json writes it: project-relative, or @main/... in the main checkout of a worktree).
    A folder on the way that is a link is followed; the file itself is not, since what moves is the link."""
    p = os.path.normpath(os.path.join(os.path.realpath(os.path.dirname(path)), os.path.basename(path)))
    base = os.path.realpath(root or paths.ROOT)
    if p.startswith(base + os.sep):
        return p, os.path.relpath(p, base).replace(os.sep, "/")
    main = paths.main_checkout()
    main = os.path.realpath(main) if main else base
    if p.startswith(main + os.sep):
        return p, paths.MAIN_PREFIX + os.path.relpath(p, main).replace(os.sep, "/")
    raise Refused(f"{path} isn't in the project, so it can't go to its trash")


def _place(rel, root):
    """The real path a kept file goes back to. Held inside the project, and out of every dot folder but DOT_OK."""
    inner = str(rel)[len(paths.MAIN_PREFIX):] if str(rel).startswith(paths.MAIN_PREFIX) else str(rel)
    if any(s in ("", "..") or s.startswith(".") for s in inner.split("/")) and not (
            inner.startswith(DOT_OK) and not any(s in ("", "..") or s.startswith(".") for s in inner.split("/")[2:])):
        raise Refused(f"{rel!r} isn't a place in the project that anything is put back to")
    try:
        if str(rel).startswith(paths.MAIN_PREFIX):
            return paths.resolve(rel, main_ok=True)
        return paths.inside(root or paths.ROOT, inner)
    except ValueError as e:
        raise Refused(str(e))


# ---------- in ----------
def put(kind, name, title, files=(), data=None, by="someone", root=None):
    """Move files (real paths) into the trash as one thing, with `data`: what its module needs to put it back. All of it
    or none: when a file can't be moved, what was moved goes back. The new entry, as entries() gives it."""
    at = dt.datetime.now()
    tid = f"{at:%Y%m%d-%H%M%S}-{kind}-{_slug(name)}-{secrets.token_hex(2)}"
    top = home(root)
    d = paths.inside(top, tid)
    rels = [_held(f, root) for f in files]
    try:
        os.makedirs(d)
        ignore = os.path.join(top, ".gitignore")
        if not os.path.exists(ignore):
            with open(ignore, "w") as f:
                f.write("*\n")
        note = {"id": tid, "kind": kind, "name": name, "title": title or name, "at": at.isoformat(timespec="seconds"), "by": by,
                "files": [r for _, r in rels], "size": sum(_size(f) for f, _ in rels), "data": data or {}}
        _write(os.path.join(d, "trash.json"), note)   # (before anything moves: stopped half way, it still says where each file belongs)
    except OSError as e:
        shutil.rmtree(d, ignore_errors=True)
        raise Refused(f"{title or name} couldn't go to the trash, and is where it was: {e}")
    moved = []
    try:
        for src, rel in rels:
            to = _kept(d, rel)
            os.makedirs(os.path.dirname(to), exist_ok=True)
            shutil.move(src, to)
            moved.append((to, src))
    except OSError as e:
        for to, src in reversed(moved):
            shutil.move(to, src)
        shutil.rmtree(d, ignore_errors=True)
        raise Refused(f"{title or name} couldn't go to the trash, and is where it was: {e}")
    return _said(note, root)


def _kept(d, rel):
    return os.path.join(d, "files", *str(rel).split("/"))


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


def _said(note, root=None):
    return {**{k: note.get(k) for k in ("id", "kind", "name", "title", "at", "by", "size", "files")}, "data": note.get("data") or {},
            "what": WORDS.get(note["kind"], note["kind"]), "kept": _where(os.path.join(home(root), note["id"])), "root": root}


def _where(d):
    said = paths.rel(d)
    return d if said.startswith("..") else said   # (SPLICED_TRASH, outside the project)


def entry(tid, root=None):
    """One entry by its id, or None."""
    if not ID.fullmatch(str(tid or "")):
        return None
    for at in _roots(root):
        name = next((n for n in _names(at) if n == tid), None)   # (the folder's own name, never the one asked with, is a path)
        note = _read(os.path.join(home(at), name, "trash.json")) if name else None
        if note and note.get("id") == name and note.get("kind") and isinstance(note.get("files"), list) and (at == _roots(root)[0] or note["kind"] == "profile"):
            return _said(note, at)
    return None


def _names(root=None):
    try:
        return [n for n in os.listdir(home(root)) if ID.fullmatch(n)]
    except OSError:
        return []


def entries(kind=None, name=None, root=None):
    """What is in the trash, newest first."""
    if root in (None, paths.ROOT):
        take_in_old()
    out = [e for e in (entry(n, root) for at in _roots(root) for n in _names(at)) if e and kind in (None, e["kind"]) and name in (None, e["name"])]
    return sorted(out, key=lambda e: (str(e["at"]), e["id"]), reverse=True)


def listing():
    """For the app and the command line: {entries, size}, without what each entry's module keeps for itself."""
    all_ = entries()
    return {"entries": [{k: v for k, v in e.items() if k not in ("data", "files", "root")} | {"files": len(e["files"])} for e in all_], "size": sum(e["size"] or 0 for e in all_)}


# ---------- out ----------
def put_back(e, at=lambda rel: rel):
    """Move an entry's files back where they belong: all of them, or none when one's place is taken (Refused, saying
    which). `at` may send one somewhere else. The places, project-relative."""
    moves, root = [], e["root"]
    d = os.path.join(home(root), e["id"])
    for rel in e["files"]:
        to = at(rel)
        src, dst = _kept(d, rel), _place(to, root)
        if os.path.lexists(src):
            if os.path.lexists(dst):
                raise Refused(f"{to} is in the project again, so the deleted {e['what']} {e['title']} stays in the trash. Move or delete the new one first, then restore it")
            moves.append((src, dst, to))
    if e["files"] and not moves:
        raise Refused(f"the files of {e['title']} aren't in {e['kept']}/ any more, so it can't be put back")
    done = []
    try:
        for src, dst, _ in moves:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.move(src, dst)
            done.append((src, dst))
    except OSError as err:
        for src, dst in reversed(done):
            shutil.move(dst, src)
        raise Refused(f"{e['title']} couldn't be put back, and is still in the trash: {err}")
    return [to for _, _, to in moves]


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


def restore(what, state):
    """Put one entry back: {id, kind, name, title, ops, said}. `ops` are for the caller to apply to the project's
    state and then call done(id): until then the entry stays, so nothing is lost if saving the state fails."""
    e = find(what)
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
    name = free(e["name"], state["boards" if kind == "board" else "collections"])
    said = [] if name == e["name"] else [f"There is a {e['what']} called {e['name']} again, so this one is now {name}."]
    return {"name": name, "title": name, "said": said, "ops": [{"op": "put.back", f"{kind}s": {name: value}}]}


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
        shutil.rmtree(os.path.join(home(e["root"]), e["id"]), ignore_errors=True)


def empty(ids=None):
    """Delete what is in the trash for good: only the entries named (the ones the person saw), or all of them. How many and how big.
    The person's own to ask for: every caller makes sure of that."""
    n = freed = 0
    for e in entries():
        if ids is None or e["id"] in ids:
            d = os.path.join(home(e["root"]), e["id"])
            shutil.rmtree(d, ignore_errors=True)
            if not os.path.exists(d):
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
                                             "files": files, "size": sum(_size(_kept(src, f)) for f in files), "data": data})
    os.makedirs(home(), exist_ok=True)
    if not os.path.exists(os.path.join(home(), ".gitignore")):
        with open(os.path.join(home(), ".gitignore"), "w") as f:
            f.write("*\n")
    shutil.move(src, os.path.join(home(), tid))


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
            shutil.move(src, _kept(d, f))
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
                shutil.move(os.path.join(d, n), _kept(stage, rel))
                try:
                    at = dt.datetime.strptime(os.path.basename(d), "%Y%m%d-%H%M%S").isoformat()
                except ValueError:
                    at = None
                _adopt(stage, kind, n, n, at, [rel], {})
        os.rmdir(d)
    return take


# ---------- the command ----------
def say(e):
    return f"{e['id']}  {e['what']:<15} {e['title']}  ({size(e['size'] or 0)}, deleted {str(e['at'])[:16].replace('T', ' ')} by {e['by']})"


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
                r = restore(e["id"], ts.load())
                if r["ops"]:
                    ts.save(ts.apply(ts.load(), r["ops"], by=board.BY)[0])
                done(e["id"])
        except Refused as err:
            sys.exit(f"Spliced: {err}.")
        print(" ".join([f"{r['title']} is back.", *r["said"]]))
    elif cmd == "empty" and not rest:
        plugins.no_deleting()
        all_ = entries()
        if not all_:
            return print("The trash is empty.")
        if not sys.stdin.isatty():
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

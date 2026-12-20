# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Delete things a person made: their AI asks, the person answers with a click in Spliced.

  spliced delete                        what is waiting for the person's answer, and what they said last
  spliced delete film:demo board:"Launch" ...   delete these, asked as one question
  spliced delete "board:*"              every storyboard. all: everything
  spliced delete <things> --dry-run     only say what would go

A thing is <kind>:<name>. Kinds: film, board (a storyboard), collection, reference (a reference film), upload, profile,
skill. Everything goes to the project's trash (spliced trash) and can be put back.

At their own keyboard a person is asked here, yes or no. Anyone else (an AI, a script) gets a question filed for the person
instead: nothing is deleted, a card in Spliced lists every thing asked for, and Spliced deletes them once the person says
yes there. No flag and no setting answers for the person (person.py says how the two are told apart).

The questions are small files in .cache/asks/, so an AI that can't reach the running app can still ask. A file says only which
things, and what each was then (mark): what the card says about each, the app looks up itself. One left unanswered for an hour is
dropped, and one about a thing that was deleted or made again since doesn't apply to what has its name now.

Every command and tool that deletes goes through agreed(), and the server does the same (toolbox.py). Standard library only.
"""
import datetime as dt, json, os, re, secrets, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import person  # noqa: E402
import trash  # noqa: E402

DIR = os.path.join(paths.CACHE, "asks")
DECIDED = os.path.join(DIR, "decided.json")
KINDS = ("film", "board", "collection", "reference", "upload", "profile", "skill", "trash")   # in this order: a film takes its storyboard along
ID = re.compile(r"\d{8}-\d{6}-[0-9a-f]{6}")
HOUR, DAY = 3600, 24 * 3600   # how long a question waits; how long what the person said is told
Refused = trash.Refused


# ---------- what there is ----------
def names(kind, state):
    """Every thing of a kind that can be deleted: its name."""
    if kind == "film":
        import film
        return [s for s in film.slugs() if film.production(s)]   # (not a folder that isn't a film yet, or can't be read)
    if kind in ("board", "collection"):
        return list(state[kind + "s"])
    if kind == "reference":
        import remove_reference
        return remove_reference.films()
    if kind == "upload":
        import uploads
        return [x["id"] for x in uploads.items()]
    if kind == "profile":
        import profiles
        return [p["slug"] for p in profiles.every() if not p.get("away")]
    if kind == "skill":
        import skillstore
        own = skillstore._shipped()
        return [s["name"] for s in skillstore.listing(paths.ROOT) if s["name"] not in own]
    return [e["id"] for e in trash.entries()]


def parse(words, state):
    """[(kind, name)] for what was typed: film:demo, board:*, all."""
    out = []
    for w in words:
        kind, sep, name = str(w).partition(":")
        kind, name = kind.strip().lower(), name.strip()
        if w == "all":
            out += [(k, n) for k in KINDS if k != "trash" for n in names(k, state)]
        elif not sep or kind not in KINDS or kind == "trash" or not name:
            raise Refused(f"{w!r} isn't a thing to delete: write <kind>:<name>, with a kind of {', '.join(KINDS[:-1])}")
        else:
            out += [(kind, n) for n in names(kind, state)] if name == "*" else [(kind, name)]
    return list(dict.fromkeys(out))


def look(things, state):
    """What each of [(kind, name)] is, for the card: [{kind, name, title, what, note}]. One that isn't there is left out."""
    out, films, n = [], None, lambda k, w: f"{k} {w}{'s' if k != 1 else ''}"
    for kind, name in things:
        title, note = name, ""
        if kind == "film":
            import film
            films = film.slugs() if films is None else films
            name = next((s for s in films if s == name), None) or next((s for s in films if s.lower() == name.lower()), None)
            p = film.production(name) if name else None
            if not p:
                continue
            title, note = p["title"], "with its storyboard and renders"
        elif kind in ("board", "collection"):
            if name not in state[kind + "s"]:
                continue
            note = n(len(state[kind + "s"][name].get("items") or []), "scene")
        elif kind == "reference":
            import remove_reference as rr
            if name not in rr.films():
                continue
            b = rr._load(os.path.join(paths.REFS, name, "breakdown.json"), {}) or {}
            title, note = str(b.get("title") or name), n(len(b.get("scenes") or []), "scene")
        elif kind == "upload":
            import uploads
            it = next((x for x in uploads.items() if x["id"] == name), None)
            if not it:
                continue
            title = it.get("title") or name
        elif kind == "profile":
            import profiles
            p = next((p for p in profiles.every() if p["slug"] == name and not p.get("away")), None)
            if not p:
                continue
            title, note = p["name"], "the default" if p["default"] else ""
        elif kind == "skill":
            import skillstore
            if name not in names("skill", state):
                continue
            title = skillstore.title(name)
        elif kind == "trash":
            e = trash.entry(name)
            if not e or not e["mine"]:
                continue
            title, note = e["title"], e["what"]
        out.append({"kind": kind, "name": name, "title": title, "what": trash.WORDS.get(kind, kind), "note": note})
    return out


def check(things, state):
    """look(), refusing a thing that isn't there or can't be deleted now."""
    for kind, name in things:
        if kind == "film":
            import film
            try:
                film._delete_plan(name)   # (no such film, or it is rendering)
            except (KeyError, ValueError) as e:
                raise Refused(str(e).strip("'\""))
        elif kind == "reference":
            import remove_reference
            p = remove_reference.plan(name)
            if p["busy"]:
                raise Refused(f"{name} is still being imported: cancel that first ({paths.CLI} imports cancel {p['busy'][0]})")
        elif kind == "profile":
            import profiles
            p = next((p for p in profiles.every() if p["slug"] == name and p.get("away")), None)
            if p:
                raise Refused(f"{name} is kept in {p['away']['label']}, another workspace of this project: remove it there")
        elif kind == "skill":
            import skillstore
            if name in skillstore._shipped():
                raise Refused(f"{skillstore.title(name)} is one of Spliced's own skills: your films need it")
    found = look(things, state)
    have = {(x["kind"], x["name"].lower()) for x in found}
    for kind, name in things:
        if (kind, name.lower()) not in have:
            raise Refused(f"no {trash.WORDS.get(kind, kind)} called {name}" if kind != "trash" else f"nothing called {name} in the trash")
    return found


# ---------- the same thing still? ----------
def _folder(kind, name):
    """The folder a thing of this kind is, or "" for one that isn't a folder (or a name that leads out of where its kind is kept)."""
    if kind == "film":
        import film
        p = film.production(name) or {}
        d = film._film_dir(name) if p.get("engine") == "remotion" else film.hf_dir(name) or ""
    elif kind == "profile":
        import profiles
        d = profiles._dir(name)
    elif kind in ("reference", "skill"):
        d = os.path.join(paths.REFS if kind == "reference" else os.path.join(paths.ROOT, ".claude", "skills"), name)
    else:
        return ""
    d = os.path.normpath(os.path.join(os.path.realpath(os.path.dirname(d)), os.path.basename(d)))
    for base in (os.path.realpath(paths.ROOT), os.path.realpath(paths.profile_home())):
        if d.startswith(base + os.sep) and os.path.basename(d) == name:
            return d
    return ""


def mark(kind, name, state):
    """What tells this thing from another made later under its name: its folder's own number on the disk, or what is in a
    storyboard or a collection. (An upload and a thing in the trash have a name nothing else ever gets.)"""
    if kind in ("board", "collection"):
        return sorted(str(x.get("uid")) for x in (state[kind + "s"].get(name) or {}).get("items") or [])
    try:
        return os.stat(_folder(kind, name)).st_ino if kind in ("film", "reference", "profile", "skill") else 0
    except OSError:
        return 0


def _same(kind, name, was, at, state):
    """Is it the thing that was asked about at `at`, by its mark then? Never true of one made since."""
    now = mark(kind, name, state)
    if kind in ("board", "collection"):
        return isinstance(was, list) and (bool(set(was) & set(now)) or not was and not now)
    if was != now:
        return False
    files = [os.path.join(d, f) for d, _, fs in os.walk(_folder(kind, name)) for f in fs] if now else []   # (a disk may give a new folder an old one's number)
    return not files or any(_changed(f) <= at for f in files)


def _changed(path):
    try:
        return os.lstat(path).st_ctime
    except OSError:
        return float("inf")


# ---------- asking ----------
def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _write(path, obj):
    os.makedirs(DIR, exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    os.replace(path + ".tmp", path)


def file(things, by="agent", state=None):
    """Leave a question for the person: may these [{kind, name}] go? Its id. `state`: the project's, when the caller has it."""
    if state is None:
        import board
        state = board.state()
    aid = f"{dt.datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(3)}"
    _write(os.path.join(DIR, aid + ".json"), {"id": aid, "at": time.time(), "by": by, "things": [{"kind": x["kind"], "name": x["name"], "mark": mark(x["kind"], x["name"], state)} for x in things]})
    return aid


def _open():
    """The questions still open, oldest first: [(path, question)]. Old and broken ones are dropped."""
    out = []
    for n in sorted(os.listdir(DIR)) if os.path.isdir(DIR) else []:
        if not (n.endswith(".json") and ID.fullmatch(n[:-5])):
            continue
        p = os.path.join(DIR, n)
        q = _read(p)
        ok = isinstance(q, dict) and isinstance(q.get("things"), list) and isinstance(q.get("at"), (int, float)) and abs(time.time() - q["at"]) < HOUR
        if ok:
            q["things"] = [{"kind": x["kind"], "name": x["name"], "mark": x.get("mark")} for x in q["things"] if isinstance(x, dict) and x.get("kind") in KINDS and isinstance(x.get("name"), str)]
            out.append((p, q))
        else:
            try:
                os.remove(p)
            except OSError:
                pass
    return out


def stamp():
    """Changes when a question is filed or answered: what the server watches."""
    try:
        return tuple(sorted(n for n in os.listdir(DIR) if ID.fullmatch(n[:-5])))
    except OSError:
        return ()


def pending(state):
    """What waits for the person's answer, every open question together and each thing once: [{kind, name, title, what, note, by,
    at}], `at` when it was asked last. A question about a thing that was made again since isn't one about the new one."""
    asked_ = {}
    for _, q in _open():
        for t in q["things"]:
            asked_.setdefault((t["kind"], t["name"]), []).append((q["at"], str(q.get("by") or "agent")[:80], t["mark"]))
    out = []
    for x in look(sorted(asked_, key=lambda t: KINDS.index(t[0])), state):
        about = [(at, by) for at, by, was in asked_.get((x["kind"], x["name"]), []) if _same(x["kind"], x["name"], was, at, state)]
        if about:
            out.append({**x, "at": max(about)[0], "by": max(about)[1]})
    return out


def forget(kind, name):
    """It was deleted: what was asked about it before doesn't come back with it, or with another of its name."""
    _take_out([(kind, str(name))])


def _take_out(things):
    gone = {(k, n.lower()) for k, n in things}
    for p, q in _open():
        left = [t for t in q["things"] if (t["kind"], t["name"].lower()) not in gone]
        if not left:
            try:
                os.remove(p)
            except OSError:   # (answered in another window at this moment)
                pass
        elif len(left) != len(q["things"]):
            _write(p, {**q, "things": left})


def settle(answered, yes, by, done=None):
    """Take the things a person answered out of the open questions, and write down what they said (`done`: what became of each)."""
    _take_out(answered)
    said = _read(DECIDED)
    said = said if isinstance(said, list) else []
    _write(DECIDED, (said + [{"at": time.time(), "yes": yes, "by": by, "things": done or [{"kind": k, "name": n} for k, n in answered]}])[-50:])


def decided(since=0):
    """What the person answered, oldest first: [{at, yes, by, things: [{kind, name, title?, trash?, error?}]}]."""
    said = _read(DECIDED)
    return [x for x in said if isinstance(x, dict) and (x.get("at") or 0) > since] if isinstance(said, list) else []


def do(kind, name, by, state, change):
    """Delete one thing, after a person's yes. `state()` is the project's state and `change(ops)` applies operations to it
    ([ids in the trash]). Its id in the trash, or None when the trash itself was emptied of it."""
    if kind == "film":
        import film
        r = film.delete_film(name, state(), by=by, person=True)
        if r["ops"]:
            change(r["ops"])
        return r["trash"]
    if kind in ("board", "collection"):
        return next(iter(change([{"op": f"{kind}.delete", "name": name}])), None)
    if kind == "trash":
        trash.empty({name})
        return None
    if kind == "skill":
        import skillstore
        return skillstore.remove(paths.ROOT, name, by=by)["trash"]
    mod = __import__({"upload": "uploads", "reference": "remove_reference", "profile": "profiles"}[kind])
    r = mod.remove(name, by=by)
    return r.get("trash") or r.get("id")


def do_all(things, by, state, change):
    """do() for each, films first. What became of each: [{kind, name, title, trash?, error?}]. A storyboard that went with its film
    is already where it should be."""
    out = []
    for x in look(sorted(things, key=lambda t: KINDS.index(t[0])), state()):
        r = {k: x[k] for k in ("kind", "name", "title")}
        if x["kind"] in ("board", "collection") and x["name"] not in state()[x["kind"] + "s"]:
            out.append(r)
            continue
        try:
            r["trash"] = do(x["kind"], x["name"], by, state, change)
        except (KeyError, ValueError, OSError) as e:
            r["error"] = str(e).strip("'\"")
        out.append(r)
    return out


# ---------- a command that deletes ----------
def line(x):
    return f"  {x['title']}" + (f" ({x['name']})" if x["title"] != x["name"] and x["kind"] != "trash" else "") + f", {x['what'] if x['kind'] != 'trash' else x['note']}" + (f", {x['note']}" if x["note"] and x["kind"] != "trash" else "")


def count(things):
    return "1 thing" if len(things) == 1 else f"{len(things)} things"


def agreed(things, yes=False):
    """Before a command deletes these [(kind, name)]: True when the person at this keyboard says yes (`yes`: they passed --yes).
    Anyone else: the question is filed for the person, said, and False."""
    import board, plugins
    plugins.no_deleting()
    try:
        found = check(things, board.state())
    except Refused as e:
        sys.exit(f"Spliced: {e}.")
    if not found:
        print("There is nothing to delete.")
        return False
    empty = found[0]["kind"] == "trash"
    if person.at_keyboard():
        if yes:
            return True
        print("\n".join(line(x) for x in found))
        ask = f"Delete {'this' if len(found) == 1 else 'these ' + count(found)} for good? This can't be undone." if empty else f"Move {'this' if len(found) == 1 else 'these ' + count(found)} to the trash? You can put it back."
        if input(f"\n{ask} [y/N] ").strip().lower() in ("y", "yes"):
            return True
        print("Left as it is.")
        return False
    file(found, by=paths.env("BY", "agent"))
    print(asked(found, bool(board.server())))
    return False


def asked(found, running):
    """What whoever asked is told: what happens now, and what not to do."""
    one = len(found) == 1
    return ("Nothing is deleted yet. Spliced asks the person first:\n" + "\n".join(line(x) for x in found[:40]) + (f"\n  and {len(found) - 40} more" if len(found) > 40 else "")
            + f"\nA card in Spliced shows {'it' if one else 'all of them'} and waits an hour for their yes; Spliced then "
            + ("empties the trash of them." if found[0]["kind"] == "trash" else "moves it to the trash." if one else "moves them to the trash.")
            + ("" if running else f" Spliced isn't open on this project now: the card shows when it is ({paths.CLI} open --background).")
            + f" Tell the person the card is there, and carry on without waiting. Don't delete anything another way. What they said: {paths.CLI} delete\n"
            + f"If a script or a scheduled job ran this: it deleted nothing, and it can't. A delete takes a person, with a click in Spliced or at their own keyboard.")


MIXED = ("these changes delete {what} along with other changes, and a delete waits for the person's yes. Nothing was changed. Ask for the delete first ({cli} delete {args}), "
         "and make the other changes once they have said yes")


def mixed(things):
    """Why a batch that deletes and does other things isn't taken from an AI."""
    return MIXED.format(cli=paths.CLI, what=", ".join(repr(n) for _, n in things), args=" ".join(json.dumps(f"{k}:{n}", ensure_ascii=False) for k, n in things))


def report(state):
    """What waits, and what the person said last."""
    open_, said = pending(state), decided(time.time() - DAY)
    ago = lambda at: "just now" if time.time() - at < 60 else f"{int((time.time() - at) // 60)} min ago"
    out = ["Waiting for the person's yes, on a card in Spliced:\n" + "\n".join(f"{line(x)}, asked {ago(x['at'])}" for x in open_)] if open_ else []
    for d in said[-5:]:
        when = dt.datetime.fromtimestamp(d["at"]).strftime("%H:%M")
        for yes, word in ((False, "failed"), (True, "")):
            some = [t for t in d["things"] if bool(t.get("error")) == (not yes)]
            if some:
                names_ = ", ".join(f"{t.get('title') or t['name']}" + (f" ({t['error']})" if t.get("error") else "") for t in some)
                out.append(f"{when}  " + (f"Couldn't be deleted: {names_}" if word else f"The person said yes. Deleted: {names_}" if d["yes"] else f"The person said no. Kept: {names_}. Don't ask again unless they bring it up"))
    return "\n\n".join(out) or "Nothing is waiting for an answer."


def main(a):
    import board
    if {"-h", "--help", "help"} & set(a):
        return print(__doc__.strip())
    bad = [x for x in a if x.startswith("-") and x not in ("--dry-run", "--yes", "-y")]
    if bad:
        sys.exit(f"Spliced: no option called {bad[0]} (see {paths.CLI} delete --help)")
    words = [x for x in a if not x.startswith("-")]
    state = board.state()
    if not words:
        return print(report(state))
    try:
        things = parse(words, state)
        if "--dry-run" in a:
            found = check(things, state)
            return print((f"{count(found)} would go to the trash:\n" + "\n".join(line(x) for x in found)) if found else "There is nothing to delete.")
    except Refused as e:
        sys.exit(f"Spliced: {e}.")
    if not agreed(things, yes=bool({"--yes", "-y"} & set(a))):
        return
    done = do_all(things, board.BY, board.state, board.keep)
    for x in done:
        print(f"{x['title']}: " + (x["error"] if x.get("error") else "in the trash"))
    print(f"\nPut one back with: {paths.CLI} trash restore <name>")
    if any(x.get("error") for x in done):
        sys.exit(1)


if __name__ == "__main__":
    import asks   # (the module the others know)
    asks.main(sys.argv[1:])

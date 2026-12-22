"""Spliced's shared state and the operations that change it.

One engine, used by the toolbox server (toolbox.py) and the command line (board.py), so a browser tab
and Claude can edit the same boards at the same time without overwriting each other: every change is a small,
named operation applied to the latest state, never a whole-file replace.

State (library/state.json):
  {
    "rev": 12,                                  # bumps on every change
    "reviews": {"film/s05": {"fav": true, "verdict": "use", "note": "..."}},
    "boards": {
      "Areas launch v1": {
        "profile": "soft",
        "folder": "branding-videos",            # one of the project's folders (spliced.json "folders"), or absent
        "brief": {"news": "...", "audience": "...", "aspect": "16:9", "length": 40, "notes": "..."},
        "items": [{"uid": "a1b2c3", "id": "film/s05", "t": 42.51, "beat": "hook", "copy": "On-screen words", "vo": "Voice-over line", "seconds": 3.0, "note": "..."}],
        "created": "2026-11-16", "updated": "2026-11-16T15:02:11"
      }
    },
    "moments": [{"uid": "d4e5f6", "key": "film/s12", "t": 42.51, "note": "layers gather into the UI", "at": "...", "by": "browser"}],
    "collections": {                            # the person's own sets of inspiration, like a mood board
      "Soft product shots": {"items": [{"uid": "c7d8e9", "key": "film/s05", "t": 21.4, "at": "..."}],
                             "created": "2026-12-03", "updated": "2026-12-03T11:02:11"}
    },
    "log": [{"rev": 12, "by": "claude", "at": "...", "summary": "..."}]   # last 50 changes
  }
An item's optional `t` is the moment inside the scene it borrows (film seconds of the reference, like a moment's t).
A moment is one exact frame the person pointed at: a scene key and a time in that reference film.
A collection is a named set of scenes the person gathered as inspiration (a look, a client, a mood); an item's
optional `t` is a frame inside the scene, as on a moment. Newest last.

Operations (a list of dicts, applied in order, all or nothing):
  review.set   {key, patch: {fav, verdict, note}}           empty / false / null values clear a field
  board.create {name, profile?, style?, folder?, brief?, items?, from?}   folder: one of the project's folders (default: none)
               profile: its motion profile. style: the profile (profiles/<slug>) it is built in, "none" to recreate
               the references as they are; absent, the project's default profile
               from: the checkout it is brought from (bring_ops): its scenes are taken as they are, since they may
               be in that checkout's library and not yet in this one's
  board.bring  {name, from?, replace?}   another checkout's board brought here (expand_bring turns it into the ops above)
  board.rename {name, to}
  board.delete {name}
  board.set    {name, profile?, style?, folder?, brief?: {...merged}}   folder "" takes it out of its folder, style "" back to the default
  item.add     {board, id, uid?, t?, beat?, copy?, vo?, seconds?, note?, at?}   at: 1-based position, default end
  item.update  {board, uid | n, patch: {id?, t?, beat?, copy?, vo?, seconds?, note?}}   "" clears t or seconds
  item.remove  {board, uid | n}
  item.move    {board, uid | n, to}                          to: 1-based position
  moment.add   {key, t, note?, uid?}                         t: seconds in the reference film, inside the scene
  moment.update {uid, patch: {note?, t?}}
  moment.remove {uid}
  collection.create {name}
  collection.rename {name, to}
  collection.delete {name}
  collection.add    {name, key, t?, uid?}                    makes the collection if there is none; a scene (at that t) already in it stays once
  collection.remove {name, uid | key}                        key: every item of that scene
  put.back     {boards?, collections?, entries?: {collection: [items]}, moments?, reviews?}   what the trash kept, added again (trash.py)
board.delete and collection.delete keep what they take in the project's trash (trash.change).
Unknown fields on items, briefs and moments are refused (an OpError), never silently dropped.
Items are addressed by their stable uid, or by n (1-based position at the time the op runs).
"""
import copy, datetime, json, os, re, secrets

import paths
import trash

ROOT = paths.ROOT
STATE = paths.STATE
PROFILES = list(paths.PROFILES)      # the project's own (spliced.json) and the kit's
DEFAULT_PROFILE = paths.DEFAULT_PROFILE
ITEM_FIELDS = ["id", "t", "beat", "copy", "vo", "seconds", "note"]
BRIEF_FIELDS = ["news", "audience", "aspect", "length", "notes"]
VERDICTS = ["use", "maybe", "skip"]


def now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def uid():
    return secrets.token_hex(3)


def empty():
    return {"rev": 0, "reviews": {}, "boards": {}, "moments": [], "collections": {}, "log": []}


def normalise(state):
    """Fill defaults and give every item a uid (older state files have none)."""
    state = state or {}
    for k, v in empty().items():
        state.setdefault(k, copy.deepcopy(v))
    for b in state["boards"].values():
        b.setdefault("items", [])
        b.setdefault("profile", DEFAULT_PROFILE)
        b.setdefault("brief", {})
        for it in b["items"]:
            it.setdefault("uid", uid())
            for f in ("beat", "copy", "vo", "note"):
                it.setdefault(f, "")
    for m in state["moments"]:
        m.setdefault("uid", uid())
        m.setdefault("note", "")
    for c in state["collections"].values():
        c.setdefault("items", [])
        for it in c["items"]:
            it.setdefault("uid", uid())
    return state


def load(path=None):
    """The state on disk (an empty one if there is none). Saving always writes STATE; a project last saved before
    the file moved is read from its old place once, and lands in the new one on its next change."""
    try:
        with open(path or paths.state_file()) as f:
            return normalise(json.load(f))
    except (FileNotFoundError, json.JSONDecodeError):
        return normalise(None)


def shown(state):
    """The state as the app gets it: what names a scene or itself with no id is left out (the file may be anybody's), and a
    time that is no number is none. The state itself, and so the file, keeps everything."""
    f = os.path.basename(STATE)
    scene = lambda k: isinstance(k, str) and k.count("/") == 1 and all(paths.is_id(x, f) for x in k.removeprefix("@").split("/"))   # ("@film/beat": a beat of an own film)
    num = lambda v: v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    def items(lst, k):
        return [{**x, **({"t": num(x["t"])} if "t" in x else {}), **({k: ""} if x.get(k) and not scene(x[k]) else {})}
                for x in lst if isinstance(x, dict) and paths.is_id(x.get("uid"), f)]
    keyed = lambda lst: [x for x in items(lst, "key") if x.get("key")]
    return {**state, "reviews": {k: v for k, v in state["reviews"].items() if scene(k)},
            "boards": {n: {**b, "items": items(b["items"], "id")} for n, b in state["boards"].items()},   # (a line keeps its words)
            "collections": {n: {**c, "items": keyed(c["items"])} for n, c in state["collections"].items()},
            "moments": [m for m in keyed(state["moments"]) if num(m.get("t")) is not None]}


def save(state, path=STATE):
    if path == STATE:
        trash.notice("boards", path, saving=state)   # (storyboards an edit of the file took out since: kept, to put back)
    raw = json.dumps(state, indent=1, ensure_ascii=False, sort_keys=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(raw)
    os.replace(tmp, path)
    if path == STATE:
        trash.seen("boards", raw.encode())


def unreadable(path=STATE):
    """Is the file there but not whole: half written, or with a merge's marks in it?"""
    try:
        with open(path, encoding="utf-8") as f:
            return not isinstance(json.load(f), dict)
    except FileNotFoundError:
        return False
    except (OSError, ValueError):
        return True


class OpError(ValueError):
    pass


def _folder(op):
    f = paths.clean_folder(op.get("folder") or "")
    if (op.get("folder") or "") and f not in paths.FOLDER_NAMES:
        paths.reload_folders()   # (added since this process started?)
        if f not in paths.FOLDER_NAMES:
            raise OpError(f"no folder called {op['folder']!r} (folders: {', '.join(sorted(paths.FOLDER_NAMES)) or 'none yet'})")
    return f


def _board(state, name):
    if name not in state["boards"]:
        raise OpError(f"no board called {name!r} (boards: {', '.join(state['boards']) or 'none'})")
    return state["boards"][name]


def _collection_name(v):
    name = str(v or "").strip()
    if not name:
        raise OpError("a collection needs a name")
    if len(name) > 80:
        raise OpError("a collection's name is 80 characters or fewer")
    return name


def _collection(state, name):
    if name not in state["collections"]:
        raise OpError(f"no collection called {name!r} (collections: {', '.join(state['collections']) or 'none yet'})")
    return state["collections"][name]


def _index(b, op):
    items = b["items"]
    if op.get("uid"):
        for i, it in enumerate(items):
            if it["uid"] == op["uid"]:
                return i
        raise OpError(f"no item {op['uid']} on this board")
    n = op.get("n")
    if not isinstance(n, int) or not 1 <= n <= len(items):
        raise OpError(f"item position must be 1..{len(items)}, got {n!r}")
    return n - 1


def _only(d, allowed, what):
    extra = [k for k in d if k not in allowed]
    if extra:
        raise OpError(f"{what} have {', '.join(allowed)}, not {', '.join(map(repr, extra))}")


def _secs(v, what):
    """A time in seconds: 42.51 or "0:42.51" (m:ss.xx)."""
    if isinstance(v, str) and ":" in v:
        m, _, sec = v.partition(":")
        v = int(m) * 60 + float(sec)
    v = round(float(v), 2)
    if v < 0:
        raise OpError(f"{what} must be 0 or more")
    return v


def _clean_item(patch, known=None):
    out = {}
    for f in ITEM_FIELDS:
        if f not in patch or patch[f] is None:
            continue
        v = patch[f]
        if f in ("seconds", "t"):
            v = _secs(v, f) if v != "" else None
            if v is None:
                out[f] = None
                continue
        elif f == "id":
            v = str(v)
            if not v:   # a scene of a sketch that borrows nothing (any more)
                out[f] = None
                continue
            if known is not None and v not in known:
                raise OpError(f"unknown scene {v!r}")
        else:
            v = str(v)
        out[f] = v
    return out


STYLE = re.compile(r"^[a-z0-9][a-z0-9-]{0,47}$")


def _style(op):
    """A board's profile: a profile's slug, "none" (as the reference) or "" (the project's default)."""
    v = str(op.get("style") or "").strip()
    if v and not STYLE.match(v):
        raise OpError(f"style is a profile's name, or none, not {v!r}")
    return v


def _put_back(s, op):
    """put.back: what the trash kept of the state, added to it. Never over anything: a storyboard or a collection whose
    name is there is an error, an entry whose collection already has that scene is left out, and a review is set only where
    there is none."""
    _only(op, ["op", "title", "boards", "collections", "entries", "moments", "reviews"], "put.back")
    for part in ("boards", "collections"):
        for name, v in (op.get(part) or {}).items():
            if name in s[part]:
                raise OpError(f"there is a {'storyboard' if part == 'boards' else 'collection'} called {name!r} again")
            if not isinstance(v, dict) or not all(isinstance(x, dict) for x in v.get("items") or []):
                raise OpError(f"what was kept of {name!r} can't be read")
            s[part][name] = copy.deepcopy(v)
    for name, items in (op.get("entries") or {}).items():
        c = s["collections"].setdefault(_collection_name(name), {"items": [], "created": now()[:10], "updated": now()})
        have, uids = {(x["key"], x.get("t")) for x in c["items"]}, {x.get("uid") for x in c["items"]}
        c["items"] += [copy.deepcopy(x) for x in items if isinstance(x, dict) and x.get("key") and (x["key"], x.get("t")) not in have and x.get("uid") not in uids]
    uids = {m["uid"] for m in s["moments"]}
    s["moments"] += [copy.deepcopy(m) for m in op.get("moments") or [] if isinstance(m, dict) and m.get("key") and m.get("uid") not in uids]
    for key, r in (op.get("reviews") or {}).items():
        if isinstance(r, dict):
            s["reviews"].setdefault(key, copy.deepcopy(r))
    normalise(s)
    return "put back " + (str(op["title"]) if op.get("title") else ", ".join(repr(n) for part in ("boards", "collections") for n in op.get(part) or {}) or "what was deleted")


def apply(state, ops, by="someone", known=None, deleted=None):
    """Apply ops to a copy of state; return (new_state, results, summary). Raises OpError, leaving state untouched.
    Each storyboard and collection the ops delete is added to `deleted` as (kind, name, what it held, the trash entry the op
    says has it already): whoever saves the state keeps them first (trash.change)."""
    s = normalise(copy.deepcopy(state))
    results, notes = [], []
    for op in ops:
        kind = op.get("op")
        if kind == "review.set":
            key = op["key"]
            if known is not None and key not in known:
                raise OpError(f"unknown scene {key!r}")
            r = dict(s["reviews"].get(key, {}))
            for k, v in (op.get("patch") or {}).items():
                if k not in ("fav", "verdict", "note"):
                    raise OpError(f"reviews have fav, verdict and note, not {k!r}")
                if k == "verdict" and v not in (None, "", *VERDICTS):
                    raise OpError(f"verdict must be one of {VERDICTS}")
                if v in (None, "", False):
                    r.pop(k, None)
                else:
                    r[k] = v
            if r:
                s["reviews"][key] = r
            else:
                s["reviews"].pop(key, None)
            notes.append(f"reviewed {key}")
        elif kind == "board.create":
            name = str(op["name"]).strip()
            if not name:
                raise OpError("a board needs a name")
            if name in s["boards"]:
                raise OpError(f"a board called {name!r} exists")
            prof = op.get("profile") or DEFAULT_PROFILE
            if prof not in PROFILES:
                raise OpError(f"profile must be one of {PROFILES}")
            _only(op.get("brief") or {}, BRIEF_FIELDS, "briefs")
            b = {"items": [], "profile": prof, "brief": dict(op.get("brief") or {}),
                 "created": now()[:10], "updated": now()}
            if _folder(op):
                b["folder"] = _folder(op)
            if _style(op):
                b["style"] = _style(op)
            for it in op.get("items") or []:
                _only(it, ["uid"] + ITEM_FIELDS, "items")
                b["items"].append({"uid": it.get("uid") or uid(), "beat": "", "copy": "", "vo": "", "note": "",
                                   **_clean_item(it, None if op.get("from") else known)})
            if op.get("from"):
                b["created"] = str(op.get("created") or b["created"])[:10]
            s["boards"][name] = b
            results.append({"board": name})
            notes.append(f"brought board {name!r} from {op['from']}" if op.get("from") else f"created board {name!r}")
        elif kind == "board.rename":
            b = _board(s, op["name"])
            to = str(op["to"]).strip()
            if not to or to in s["boards"]:
                raise OpError(f"can't rename to {to!r}")
            s["boards"] = {(to if k == op["name"] else k): v for k, v in s["boards"].items()}
            notes.append(f"renamed {op['name']!r} to {to!r}")
        elif kind == "board.delete":
            was = _board(s, op["name"])
            if deleted is not None:
                deleted.append(("board", op["name"], copy.deepcopy(was), op.get("kept")))
            del s["boards"][op["name"]]
            notes.append(f"deleted board {op['name']!r}")
        elif kind == "board.set":
            b = _board(s, op["name"])
            if "profile" in op:
                if op["profile"] not in PROFILES:
                    raise OpError(f"profile must be one of {PROFILES}")
                b["profile"] = op["profile"]
            if "style" in op:
                if _style(op):
                    b["style"] = _style(op)
                else:
                    b.pop("style", None)
            if "folder" in op:
                f = _folder(op)
                if f:
                    b["folder"] = f
                else:
                    b.pop("folder", None)
            for k, v in (op.get("brief") or {}).items():
                if k not in BRIEF_FIELDS:
                    raise OpError(f"brief fields are {BRIEF_FIELDS}, not {k!r}")
                if v in (None, ""):
                    b["brief"].pop(k, None)
                else:
                    b["brief"][k] = v
            b["updated"] = now()
            notes.append(f"updated {op['name']!r}")
        elif kind == "item.add":
            b = _board(s, op["board"])
            _only(op, ["op", "board", "uid", "at"] + ITEM_FIELDS, "items")
            given = op.get("uid")
            if given and any(x["uid"] == given for x in b["items"]):
                raise OpError(f"item uid {given} already on this board")
            it = {"uid": str(given or uid()), "beat": "", "copy": "", "vo": "", "note": "", **_clean_item(op, known)}
            if not it.get("id"):
                it.pop("id", None)
            at = op.get("at")
            pos = len(b["items"]) if at is None else max(0, min(len(b["items"]), int(at) - 1))
            b["items"].insert(pos, it)
            b["updated"] = now()
            results.append({"uid": it["uid"], "n": pos + 1})
            notes.append(f"added {it.get('id') or 'a scene'} to {op['board']!r}")
        elif kind == "item.update":
            b = _board(s, op["board"])
            i = _index(b, op)
            _only(op.get("patch") or {}, ITEM_FIELDS, "items")
            for k, v in _clean_item(op.get("patch") or {}, known).items():
                if v is None:
                    b["items"][i].pop(k, None)
                else:
                    b["items"][i][k] = v
            b["updated"] = now()
            results.append({"uid": b["items"][i]["uid"], "n": i + 1})
            notes.append(f"edited beat {i + 1} of {op['board']!r}")
        elif kind == "item.remove":
            b = _board(s, op["board"])
            i = _index(b, op)
            gone = b["items"].pop(i)
            b["updated"] = now()
            notes.append(f"removed {gone.get('id') or 'a scene'} from {op['board']!r}")
        elif kind == "item.move":
            b = _board(s, op["board"])
            i = _index(b, op)
            to = max(1, min(len(b["items"]), int(op["to"])))
            b["items"].insert(to - 1, b["items"].pop(i))
            b["updated"] = now()
            notes.append(f"moved beat {i + 1} to {to} in {op['board']!r}")
        elif kind == "moment.add":
            key = str(op.get("key") or "")
            if not key or (known is not None and key not in known):
                raise OpError(f"unknown scene {key!r}")
            _only(op, ["op", "key", "t", "note", "uid"], "moments")
            if op.get("t") in (None, ""):
                raise OpError("a moment needs its time t")
            given = op.get("uid")
            if given and any(m["uid"] == given for m in s["moments"]):
                raise OpError(f"moment {given} exists")
            m = {"uid": str(given or uid()), "key": key, "t": _secs(op["t"], "t"), "note": str(op.get("note") or ""), "at": now(), "by": by}
            s["moments"].append(m)
            results.append({"uid": m["uid"]})
            notes.append(f"saved a moment in {key} at {int(m['t'] // 60)}:{m['t'] % 60:05.2f}")
        elif kind in ("moment.update", "moment.remove"):
            i = next((j for j, m in enumerate(s["moments"]) if m["uid"] == op.get("uid")), None)
            if i is None:
                raise OpError(f"no moment {op.get('uid')!r}")
            if kind == "moment.remove":
                gone = s["moments"].pop(i)
                notes.append(f"removed a moment in {gone['key']}")
            else:
                patch = op.get("patch") or {}
                _only(patch, ["note", "t"], "moments")
                if "note" in patch:
                    s["moments"][i]["note"] = str(patch["note"] or "")
                if patch.get("t") not in (None, ""):
                    s["moments"][i]["t"] = _secs(patch["t"], "t")
                notes.append(f"edited a moment in {s['moments'][i]['key']}")
        elif kind == "collection.create":
            name = _collection_name(op.get("name"))
            if name in s["collections"]:
                raise OpError(f"a collection called {name!r} exists")
            s["collections"][name] = {"items": [], "created": now()[:10], "updated": now()}
            results.append({"collection": name})
            notes.append(f"created collection {name!r}")
        elif kind == "collection.rename":
            _collection(s, op.get("name"))
            to = _collection_name(op.get("to"))
            if to in s["collections"]:
                raise OpError(f"a collection called {to!r} exists")
            s["collections"] = {(to if k == op["name"] else k): v for k, v in s["collections"].items()}
            s["collections"][to]["updated"] = now()
            notes.append(f"renamed collection {op['name']!r} to {to!r}")
        elif kind == "collection.delete":
            was = _collection(s, op.get("name"))
            if deleted is not None:
                deleted.append(("collection", op["name"], copy.deepcopy(was), None))
            del s["collections"][op["name"]]
            notes.append(f"deleted collection {op['name']!r}")
        elif kind == "collection.add":
            _only(op, ["op", "name", "key", "t", "uid"], "collections")
            name = _collection_name(op.get("name"))
            key = str(op.get("key") or "")
            if not key or (known is not None and key not in known):
                raise OpError(f"unknown scene {key!r}")
            c = s["collections"].setdefault(name, {"items": [], "created": now()[:10], "updated": now()})
            t = None if op.get("t") in (None, "") else _secs(op["t"], "t")
            had = next((x for x in c["items"] if x["key"] == key and x.get("t") == t), None)
            if had:
                results.append({"uid": had["uid"], "collection": name})
                notes.append(f"{key} is already in {name!r}")
                continue
            given = op.get("uid")
            if given and any(x["uid"] == given for x in c["items"]):
                raise OpError(f"item uid {given} already in this collection")
            it = {"uid": str(given or uid()), "key": key, "at": now()}
            if t is not None:
                it["t"] = t
            c["items"].append(it)
            c["updated"] = now()
            results.append({"uid": it["uid"], "collection": name})
            notes.append(f"saved {key} to {name!r}")
        elif kind == "collection.remove":
            c = _collection(s, op.get("name"))
            if op.get("uid"):
                keep = [x for x in c["items"] if x["uid"] != op["uid"]]
            elif op.get("key"):
                keep = [x for x in c["items"] if x["key"] != op["key"]]
            else:
                raise OpError("collection.remove needs a uid or a key")
            if len(keep) == len(c["items"]):
                raise OpError(f"no such item in {op['name']!r}")
            c["items"] = keep
            c["updated"] = now()
            notes.append(f"took {op.get('key') or 'an item'} out of {op['name']!r}")
        elif kind == "put.back":
            notes.append(_put_back(s, op))
        else:
            raise OpError(f"unknown op {kind!r}")
    if ops:
        s["rev"] = int(s.get("rev", 0)) + 1
        summary = "; ".join(dict.fromkeys(notes)) if len(notes) <= 4 else f"{len(notes)} changes: " + "; ".join(list(dict.fromkeys(notes))[:3]) + " ..."
        s["log"] = (s.get("log") or [])[-49:] + [{"rev": s["rev"], "by": by, "at": now(), "summary": summary}]
    else:
        summary = ""
    return s, results, summary


# ---------- boards in the project's other checkouts (paths.checkouts): seen here, brought here to be changed ----------
def _content(b):
    """What a board says, without when it was saved: two copies with the same content are the same board."""
    return json.dumps({k: v for k, v in b.items() if k not in ("updated", "created")}, sort_keys=True, ensure_ascii=False)


def elsewhere(state=None):
    """The boards of the project's other checkouts, as this one should show them:
    "boards": each one this checkout has no board of that name for, with where it is (the main checkout first, so a
    board in several places is shown once); "newer": boards this checkout has too that another checkout has changed
    since (later `updated`, different content), with where. Read from their library/state.json, never written."""
    state = state or load()
    mine = state["boards"]
    away, newer, seen = [], [], set()
    for c in paths.checkouts():
        other = load(paths.in_checkout(c, STATE))["boards"]
        where = {"name": c["name"], "branch": c["branch"], "path": c["path"], "main": c["main"], "label": paths.checkout_label(c)}
        for name, b in other.items():
            if name in mine:
                if str(b.get("updated") or "") > str(mine[name].get("updated") or "") and _content(b) != _content(mine[name]):
                    newer.append({"name": name, "updated": b.get("updated") or "", "workspace": where})
            elif name not in seen:
                seen.add(name)
                away.append({"name": name, "board": b, "workspace": where})
    away.sort(key=lambda x: str(x["board"].get("updated") or ""), reverse=True)
    return {"boards": away, "newer": newer}


def find_elsewhere(name, where=None):
    """A board of another checkout by name, optionally from one checkout (its name, branch or path): (board, checkout)
    or (None, None). With no `where`, the newest copy of it."""
    best, only = (None, None), paths.checkout(where) if where else None
    if where and not only:
        raise OpError(f"no workspace of this project called {where!r} (workspaces: {', '.join(c['name'] for c in paths.checkouts()) or 'none'})")
    for c in paths.checkouts():
        if only and c["path"] != only["path"]:
            continue
        b = load(paths.in_checkout(c, STATE))["boards"].get(name)
        if b and (best[0] is None or str(b.get("updated") or "") > str(best[0].get("updated") or "")):
            best = (b, c)
    return best


def bring_ops(name, where=None, replace=False, state=None):
    """The ops that bring another checkout's board `name` here, as it is there: one board.create (after a
    board.delete of this checkout's own copy with `replace`). Raises OpError when no other checkout has it, or this
    one already has a board of that name and `replace` isn't given."""
    b, c = find_elsewhere(name, where)
    if not b:
        raise OpError(f"no other workspace of this project has a board called {name!r}"
                      + (f" ({where})" if where else ""))
    mine = (state or load())["boards"]
    if name in mine and not replace:
        raise OpError(f"this workspace has a board called {name!r} already: bring {paths.checkout_label(c)}'s with replace")
    op = {"op": "board.create", "name": name, "from": paths.checkout_label(c), "created": b.get("created") or "",
          "profile": b.get("profile") if b.get("profile") in PROFILES else DEFAULT_PROFILE, "brief": {k: v for k, v in (b.get("brief") or {}).items() if k in BRIEF_FIELDS},
          "items": [{k: v for k, v in it.items() if k in ["uid"] + ITEM_FIELDS and v not in (None, "")} for it in b.get("items") or []]}
    if b.get("style"):
        op["style"] = b["style"]
    if b.get("folder") and paths.clean_folder(b["folder"]) in paths.FOLDER_NAMES:
        op["folder"] = b["folder"]
    return ([{"op": "board.delete", "name": name}] if name in mine and replace else []) + [op]


def expand_bring(ops, state=None):
    """Ops with every board.bring {name, from?, replace?} turned into the ops that bring that board (bring_ops).
    Run before apply by everything that takes ops (the server, the command line, MCP)."""
    out = []
    for op in ops:
        if isinstance(op, dict) and op.get("op") == "board.bring":
            out += bring_ops(str(op.get("name") or ""), op.get("from") or None, bool(op.get("replace")), state)
        else:
            out.append(op)
    return out


def known_scenes():
    """Every scene ID in the library (film/sNN), for validating ops."""
    out = set()
    refs = paths.REFS
    for slug in (os.listdir(refs) if os.path.isdir(refs) else []):
        p = os.path.join(refs, slug, "breakdown.json")
        if os.path.exists(p):
            try:
                ids = [paths.as_id(sc.get("id")) for sc in json.load(open(p))["scenes"] if isinstance(sc, dict)]
                out |= {f"{slug}/{i}" for i in ids if paths.is_id(slug, "library/references") and paths.is_id(i, f"library/references/{slug}/breakdown.json")}
            except (OSError, ValueError, KeyError, TypeError, RecursionError):   # (a broken one: the Library says so)
                pass
    up = paths.UPLOADS_INDEX  # uploaded references (uploads.py)
    if os.path.exists(up):
        try:
            ids = [paths.as_id(x.get("id")) for x in json.load(open(up)).get("items", []) if isinstance(x, dict)]
            out |= {f"uploads/{i}" for i in ids if paths.is_id(i, "library/uploads/uploads.json")}
        except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
            pass
    return out

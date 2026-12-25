"""Work on Spliced boards from the command line: how Claude builds and edits boards while you watch.

A project in git can have several checkouts (its main checkout and git worktrees, which is what a Conductor
workspace is). Each keeps its own boards in its own library/state.json and its branch carries them home; every
checkout also lists the others' boards, marked with where they are.

If the toolbox is running (spliced open), changes go through it and appear in every open tab at once;
otherwise they're written to library/state.json and show up next time the app loads (a running toolbox also
picks up the file within ~2s). SPLICED_OFFLINE=1 forces the file path.

  spliced board boards                                  list boards, and those the project's other workspaces made
  spliced board show "Areas launch v1" [--md]           the board as a script (brief, beats, copy, timecode)
  spliced board bring "Areas launch v1" [--from <workspace>] [--replace]
                                                        bring another workspace's board into this one (git carries it from here);
                                                        changing a board kept in another workspace brings it first
  spliced board new "Areas launch v1" [--style acme] [--motion soft] [--folder branding-videos] [--news "..."] [--audience ..] [--aspect 16:9] [--length 40]
                                                        --style: the profile it is built in (spliced profile), none to recreate the
                                                        references as they are; without it, the project's default profile.
                                                        --motion (or --profile): its motion profile
                                                        (no --folder: the folder you are in, if you are in one of the project's)
  spliced board new "Study: Plan it together" --from-film acme-launch
                                                        a board of a whole reference film: one beat per scene, in order, each its length
  spliced board brief "Areas launch v1" [--news ..] [--audience ..] [--aspect ..] [--length ..] [--notes ..] [--style ..] [--motion ..]
  spliced board add "Areas launch v1" [film/s05] [--time 0:21.40] [--beat hook] [--copy "On-screen words"] [--vo "Voice-over line"] [--seconds 3] [--note ..] [--at 2]
  spliced board edit "Areas launch v1" 3 [--scene film/s07] [--time 0:21.40 | --time none] [--beat ..] [--copy ..] [--vo ..] [--seconds ..] [--note ..]
      --time is the moment inside the scene the beat borrows (seconds or m:ss.xx in the reference film); --at is the beat's position.
  spliced board rm "Areas launch v1" 3
  spliced board mv "Areas launch v1" 3 1
  spliced board rename "Old" "New"      |  delete "Name"
  spliced board folder "Areas launch v1" branding-videos  put it in one of the project's folders (- for none)
  spliced board review film/s05 [--fav | --unfav] [--verdict use|maybe|skip|none] [--note ..]
  spliced board moments                                 the moments the person saved (exact frames: film/sNN @ time)
  spliced board moment acme-launch/s12 0:42.51 ["note"] save a moment
  spliced board moment-rm <uid>                         remove one
  spliced board collections                             the person's collections: sets of scenes gathered as inspiration
  spliced board collection "Soft product shots"         one collection's scenes, each with its breakdown in a line
  spliced board collect "Soft product shots" film/s05 [--time 0:21.40]
                                                        save a scene to a collection (made if there is none)
  spliced board uncollect "Soft product shots" film/s05 take it out
  spliced board find "slot reel" [--tag motion=slot-reel] [--tag world=white-stage] [--steal 2] [--film globex] [--limit 15]
  spliced board scene film/s05                          one scene's breakdown, for writing a beat
  spliced board show-in-app "Areas launch v1" | film/s05 [--note "..."]   point the open app at it
  spliced board apply ops.json | -                      a batch of operations (see toolbox_state.py)
"""
import argparse, http.client, json, os, subprocess, sys, urllib.error, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hosted
import paths
import plugins
import profiles
import toolbox_state as ts
import trash

def _url():
    """Where this project's app runs: SPLICED_URL, else what the running server wrote in .cache/server.json, else 8765."""
    try:
        port = int(paths.read_json(paths.SERVER_FILE)["port"])
    except (OSError, ValueError, KeyError, TypeError):
        port = 8765
    return paths.env("URL", f"http://127.0.0.1:{port}")


URL = _url()


def open_url(path, data=None, timeout=10):
    """A request to the running app, as urlopen would make it: hosted, with the per-run key the server wrote into
    .cache/server.json (hosted.local_headers), since the engine's own commands carry no signature."""
    heads = {**({"Content-Type": "application/json"} if data is not None else {}), **hosted.local_headers(hosted.local_info())}
    return urllib.request.urlopen(urllib.request.Request(URL + path, data=data, headers=heads, method="POST" if data is not None else "GET"), timeout=timeout)
BY = paths.env("BY", "claude")                     # SPLICED_BY: who the changes are signed as


OTHER = [None]  # the project a running toolbox serves, when it isn't ours


def server():
    """The running toolbox, if it serves this project. One that serves another project or worktree is not ours:
    its boards are different boards, so we work on this project's state.json instead."""
    if paths.env("OFFLINE"):  # SPLICED_OFFLINE=1: never talk to a running toolbox, work on state.json
        return None
    try:
        with open_url("/api/info", timeout=1.5) as r:
            info = json.load(r)
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):   # (HTTPException: it stopped while answering)
        return None
    if os.path.realpath(str(info.get("root") or "")) != paths.ROOT:
        OTHER[0] = info.get("root")
        return None
    return info


def offline_note():
    if not OTHER[0]:
        return "toolbox not running"
    c = paths.checkout(os.path.realpath(OTHER[0]))
    if c:   # the app is open on another checkout of this project: it lists this workspace's boards too
        return f"Spliced has {paths.checkout_label(c)} open, where this shows under In other workspaces"
    return f"the toolbox at {URL} serves another project, {OTHER[0]}"


def bring_first(name):
    """Ops that bring board `name` here first when this checkout doesn't have it and another does (a change to a board
    kept in another workspace is made on a copy here, so this branch carries it). Says so. [] when it is here."""
    if not name or name in state()["boards"]:
        return []
    b, c = ts.find_elsewhere(name)
    if not b:
        return []
    print(f"{name!r} is kept in {paths.checkout_label(c)}: brought into this workspace first")
    return ts.bring_ops(name)


def post(path, payload):
    try:
        with open_url(path, json.dumps(payload).encode(), timeout=10) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"error: {json.load(e).get('error', e)}")


def state():
    if server():
        with open_url("/api/state", timeout=5) as r:
            return ts.normalise(json.load(r))
    return ts.load()


def run(ops, quiet=False):
    try:
        ops = ts.expand_bring(ops, state())
    except ts.OpError as e:
        sys.exit(f"error: {e}")
    gone = [(trash.DELETES[o["op"]], str(o.get("name"))) for o in ops if isinstance(o, dict) and o.get("op") in trash.DELETES]
    if gone:   # (`board delete`, `board apply`, the board_edit tool, `bring --replace`)
        import asks, person
        plugins.no_deleting()
        if len(gone) != len(ops) and not person.at_keyboard():
            sys.exit("Spliced: " + asks.mixed(gone))
        if not asks.agreed(gone):   # (an AI's: a question for the person, in the app)
            return None
    info = server()
    if info:
        res = _send(ops)
        where = f"live ({info['live_tabs']} tab{'s' if info['live_tabs'] != 1 else ''} open)"
    else:
        try:
            new, results, summary, kept = trash.change(ts.load(), ops, by=BY, known=ts.known_scenes())
            ts.save(new)
        except (ts.OpError, trash.Refused, paths.Unreadable, paths.LeadsOut) as e:
            sys.exit(f"error: {e}")
        except OSError as e:
            sys.exit(f"error: {ts.unsaved(e)}")
        res = {"rev": new["rev"], "results": results, "summary": summary, "trash": [e["id"] for e in kept]}
        where = f"saved to state.json ({offline_note()})"
    if not quiet:
        print(f"{res['summary']}  [rev {res['rev']}, {where}]")
        for t in res.get("trash") or []:
            print(f"In the trash: put it back with {paths.CLI} trash restore {t}")
    return res


def keep(ops):
    """Operations Spliced itself made (what a deleted or a restored film changes), saved without a word: by the app when it
    is running, so every open page follows. The ids of what they put in the trash."""
    if server():
        return _send(ops)["trash"]
    new, _, _, kept = trash.change(ts.load(), ops, by=BY)
    ts.save(new)
    return [e["id"] for e in kept]


def _send(ops):
    """Operations to the running app. It takes a command's delete only when the thing is in the trash already (trash.loose), so
    what they delete is put there first."""
    kept = trash.ahead(state(), ops, by=BY)
    try:
        res = post("/api/ops", {"by": BY, "client": "cli", "ops": ops})
    except SystemExit:
        for e in kept:   # (not taken: the thing is still where it was)
            trash.done(e["id"])
        raise
    return {**res, "trash": [e["id"] for e in kept] + (res.get("trash") or [])}


def style_of(b):
    """The profile a board is built in: (slug, words). "none" when it recreates its references as they are."""
    v = b.get("style") or profiles.default() or profiles.NONE
    if v == profiles.NONE:
        return v, "none (recreate the references as they are)"
    try:
        p = profiles.get(v)
        return v, f"{p['name']} ({v})" + ("" if b.get("style") else ", the default")
    except KeyError:
        return v, f"{v} (missing: no such profile now)"


def library():
    out = {}
    refs = paths.REFS
    for slug in sorted(os.listdir(refs) if os.path.isdir(refs) else []):
        p = os.path.join(refs, slug, "breakdown.json")
        if os.path.exists(p):
            b = json.load(open(p))
            for s in b["scenes"]:
                out[f"{slug}/{s['id']}"] = {**s, "film": slug, "film_title": b["title"], "brand": b.get("brand", "")}
    return out


def tc(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


def film_items(slug):
    """A reference film as board beats: every scene in order, the scene's role as the beat, its length as the seconds."""
    p = os.path.join(paths.REFS, slug, "breakdown.json")
    if not os.path.exists(p):
        sys.exit(f"no film called {slug} in the library (library/references/{slug}/breakdown.json)")
    b = json.load(open(p))
    items = [{"id": f"{slug}/{s['id']}", "beat": s.get("role", ""), "seconds": round(s["end"] - s["start"], 2)} for s in b["scenes"]]
    fmt = str(b.get("format", ""))
    return b, items, {"length": round(b.get("duration") or sum(i["seconds"] for i in items), 1), **({"aspect": fmt.replace("x", ":")} if "x" in fmt else {}),
                      "news": f"A study of {b.get('title', slug)}: every scene, in order, as close to the reference as we can make it."}


def tcf(t):
    return f"{int(t // 60)}:{t % 60:05.2f}"


def show_collection(name):
    """A collection as an agent reads it: what the person gathered, each scene with what it shows and how it moves."""
    cs = state().get("collections", {})
    if name not in cs:
        sys.exit(f"no collection called {name!r} (collections: {', '.join(cs) or 'none yet'})")
    lib, items = library(), cs[name]["items"]
    print(f"# {name}\n\n{len(items)} scene{'s' if len(items) != 1 else ''} the person gathered as inspiration. "
          f"Read the look they share; a scene's full breakdown is `{paths.CLI} board scene <id>`.\n")
    for it in items:
        s = lib.get(it["key"])
        at = f" @ {tcf(it['t'])}" if it.get("t") is not None else ""
        if not s:
            print(f"- {it['key']}{at}: an upload or a scene no longer in the library"); continue
        words = lambda v: ", ".join(x for x in (v if isinstance(v, list) else [v]) if x and x != "none")
        bits = [s.get("title", ""), words(s.get("world")), words(s.get("motion")), words(s.get("type_treatment"))]
        print(f"- {it['key']}{at} ({s['film_title']}): " + " · ".join(b for b in bits if b))


def show(name, md=False):
    st, lib = state(), library()
    away = None
    if name not in st["boards"]:
        b, c = ts.find_elsewhere(name)
        if not b:
            sys.exit(f"no board {name!r}; boards: {', '.join(st['boards']) or 'none'}")
        away = c
    else:
        b = st["boards"][name]
    br = b.get("brief", {})
    total = sum((it.get("seconds") or 0) for it in b["items"])
    L = [f"# {name}", "",
         *([f"In {paths.checkout_label(away)} (another workspace of this project): `{paths.CLI} board bring {json.dumps(name)}` brings it here", ""] if away else []),
         f"Profile: {style_of(b)[1]} · motion {b.get('profile', ts.DEFAULT_PROFILE)} · {len(b['items'])} beats · {total:.1f}s scripted" + (f" of {br['length']}s" if br.get("length") else "") + (f" · {br['aspect']}" if br.get("aspect") else ""),
         ""]
    for k in ("news", "audience", "notes"):
        if br.get(k):
            L.append(f"**{k.capitalize()}:** {br[k]}")
    L += ["", "| # | Time | Beat | Scene | On screen | Voice-over | Note |", "| --- | --- | --- | --- | --- | --- | --- |"]
    t = 0.0
    for i, it in enumerate(b["items"], 1):
        sc = lib.get(it.get("id"), {})
        sec = it.get("seconds")
        span = f"{tc(t)}–{tc(t + sec)}" if sec else f"{tc(t)}"
        t += sec or 0
        at = f" @ {tcf(it['t'])}" if it.get("t") is not None else ""
        L.append(f"| {i} | {span} | {it.get('beat', '')} | {f"`{it['id']}`{at} {sc.get('title', '?')[:48]}" if it.get('id') else ''} | {it.get('copy', '')} | {it.get('vo', '')} | {it.get('note', '')} |")
    vo = " ".join(it.get("vo", "") for it in b["items"] if it.get("vo"))
    if vo:
        words = len(vo.split())
        L += ["", f"Voice-over: {words} words, about {words / 2.5:.0f}s at a calm 150 words a minute" + (f" ({total:.0f}s scripted)" if total else "")]
    text = "\n".join(L)
    if not md:
        text = text.replace("**", "").replace("`", "")
    print(text)


def find(q, tags, steal, film, limit):
    lib, st = library(), state()
    words = q.lower().split() if q else []
    hits = []
    for key, s in lib.items():
        hay = " ".join([key, s["title"], s.get("on_screen", ""), s.get("how_it_moves", ""), s.get("recreate", ""), s["film_title"], s["brand"]]).lower()
        if any(w not in hay for w in words):
            continue
        if film and film not in s["film"]:
            continue
        if s.get("steal", 0) < steal:
            continue
        ok = True
        for t in tags:
            f, v = t.split("=", 1)
            vals = s.get(f, [])
            if v not in (vals if isinstance(vals, list) else [vals]):
                ok = False
        if ok:
            hits.append((s.get("steal", 0), key, s))
    hits.sort(key=lambda x: (-x[0], x[1]))
    for st_, key, s in hits[:limit]:
        r = st["reviews"].get(key, {})
        badge = ("♥ " if r.get("fav") else "") + (r.get("verdict", "") + " " if r.get("verdict") else "")
        print(f"{key:40} {'★' * st_:3} {badge}{s['title'][:70]}\n{'':40}     {s['world']} · {', '.join(s['motion'][:3])} · in: {s['transition_in']} · {s['end'] - s['start']:.1f}s")
    print(f"\n{len(hits)} match{'es' if len(hits) != 1 else ''}" + (f", showing {limit}" if len(hits) > limit else ""))


def scene(key):
    s = library().get(key)
    if not s:
        sys.exit(f"no scene {key!r}")
    r = state()["reviews"].get(key, {})
    print(f"{key}: {s['title']}\n{s['film_title']} ({s['brand']}) {tc(s['start'])}–{tc(s['end'])} · {'★' * s.get('steal', 0)}")
    print(f"role {s['role']} · world {s['world']} · camera {', '.join(s['camera'])} · motion {', '.join(s['motion'])} · in {s['transition_in']}")
    if r:
        print(f"review: {r}")
    for k in ("on_screen", "how_it_moves", "recreate"):
        print(f"\n{k.replace('_', ' ').capitalize()}: {s.get(k, '')}")
    try:   # made by film.py, which has the packages a picture needs
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "cli.py"), "film", "strip", key], capture_output=True, text=True, timeout=120)
        said = r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        said = ""
    if said:
        print("\nIn motion, frame by frame (open it): " + said)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("boards")
    x = sub.add_parser("show"); x.add_argument("board"); x.add_argument("--md", action="store_true")
    x = sub.add_parser("bring", help="bring another workspace's board into this one"); x.add_argument("board")
    x.add_argument("--from", dest="where", help="the workspace (its name or branch), when more than one has it")
    x.add_argument("--replace", action="store_true", help="replace this workspace's board of the same name")
    for name in ("new", "brief"):
        x = sub.add_parser(name); x.add_argument("board")
        for f in ("news", "audience", "aspect", "notes", "folder", "style"):
            x.add_argument(f"--{f}")
        x.add_argument("--profile", "--motion", dest="profile", help="its motion profile")
        x.add_argument("--length", type=float)
        if name == "new":
            x.add_argument("--from-film", metavar="SLUG", help="fill it with every scene of this reference film, in order")
    x = sub.add_parser("add"); x.add_argument("board"); x.add_argument("scene", nargs="?", default="", help="the Library scene it borrows, if any")
    for f in ("beat", "copy", "vo", "note"):
        x.add_argument(f"--{f}")
    x.add_argument("--seconds", type=float); x.add_argument("--at", type=int, help="position on the board (1-based)")
    x.add_argument("--time", help="the moment inside the scene: seconds or m:ss.xx in the reference film")
    x = sub.add_parser("edit"); x.add_argument("board"); x.add_argument("n", type=int); x.add_argument("--scene")
    for f in ("beat", "copy", "vo", "note"):
        x.add_argument(f"--{f}")
    x.add_argument("--seconds", type=float); x.add_argument("--time", help="the moment inside the scene; 'none' clears it")
    x = sub.add_parser("rm"); x.add_argument("board"); x.add_argument("n", type=int)
    x = sub.add_parser("mv"); x.add_argument("board"); x.add_argument("n", type=int); x.add_argument("to", type=int)
    x = sub.add_parser("rename"); x.add_argument("board"); x.add_argument("to")
    x = sub.add_parser("folder", help="put a board in one of the project's folders (- for none)"); x.add_argument("board"); x.add_argument("folder")
    x = sub.add_parser("delete"); x.add_argument("board")
    x = sub.add_parser("review"); x.add_argument("scene"); x.add_argument("--fav", action="store_true"); x.add_argument("--unfav", action="store_true")
    x.add_argument("--verdict"); x.add_argument("--note")
    sub.add_parser("moments")
    x = sub.add_parser("moment"); x.add_argument("scene"); x.add_argument("time"); x.add_argument("note", nargs="?", default="")
    x = sub.add_parser("moment-rm"); x.add_argument("uid")
    sub.add_parser("collections")
    x = sub.add_parser("collection"); x.add_argument("name")
    x = sub.add_parser("collect"); x.add_argument("name"); x.add_argument("scene")
    x.add_argument("--time", help="a frame inside the scene: seconds or m:ss.xx in the reference film")
    x = sub.add_parser("uncollect"); x.add_argument("name"); x.add_argument("scene")
    x = sub.add_parser("find"); x.add_argument("query", nargs="?", default=""); x.add_argument("--tag", action="append", default=[])
    x.add_argument("--steal", type=int, default=0); x.add_argument("--film"); x.add_argument("--limit", type=int, default=15)
    x = sub.add_parser("scene"); x.add_argument("scene")
    x = sub.add_parser("show-in-app"); x.add_argument("target"); x.add_argument("--note", default="")
    x = sub.add_parser("apply"); x.add_argument("file")
    if len(sys.argv) == 1:  # no command: the list of them, not an error
        print(__doc__.strip())
        return
    a = p.parse_args()

    if a.cmd == "boards":
        st = state()
        for n, b in st["boards"].items():
            tot = sum((it.get("seconds") or 0) for it in b["items"])
            print(f"{n:32} {b.get('profile', ts.DEFAULT_PROFILE):9} " + (f"{(b.get('folder') or '-'):20} " if paths.FOLDERS else "")
                  + f"{len(b['items']):3} beats  {tot:5.1f}s  updated {b.get('updated', '')}")
        other = ts.elsewhere(st)
        if other["boards"]:
            print("\nIn other workspaces (`board bring` brings one here):")
            for x in other["boards"]:
                b = x["board"]
                tot = sum((it.get("seconds") or 0) for it in b.get("items", []))
                print(f"{x['name']:32} {len(b.get('items', [])):3} beats  {tot:5.1f}s  in {x['workspace']['label']}  updated {b.get('updated', '')}")
        for x in other["newer"]:
            print(f"{x['name']!r} is newer in {x['workspace']['label']} ({x['updated']}): `{paths.CLI} board bring {json.dumps(x['name'])} --from {x['workspace']['name']} --replace` takes that one")
        info = server()
        print(f"\nrev {st['rev']} · " + (f"toolbox live at {URL} ({info['live_tabs']} tabs open), serving {info['root']}" if info else offline_note()))
    elif a.cmd == "show":
        show(a.board, a.md)
    elif a.cmd == "bring":
        try:
            ops = ts.bring_ops(a.board, a.where, a.replace, state())
        except ts.OpError as e:
            sys.exit(f"error: {e}")
        run(ops)
    elif a.cmd in ("new", "brief"):
        brief = {k: getattr(a, k) for k in ("news", "audience", "aspect", "notes", "length") if getattr(a, k) is not None}
        items = []
        if a.cmd == "new" and a.from_film:
            _, items, seeded = film_items(a.from_film)
            brief = {**seeded, **brief}
            a.style = a.style or profiles.NONE   # a study of one film: in its own look
        if a.cmd == "new":
            op = {"op": "board.create", "name": a.board, "brief": brief}
            if a.profile:
                op["profile"] = a.profile
            if a.style:
                op["style"] = a.style
            folder = a.folder if a.folder is not None else paths.here_folder()   # a board started inside a folder is that folder's
            if folder and folder != "-":
                op["folder"] = folder
        else:
            pre = bring_first(a.board)
            op = {"op": "board.set", "name": a.board, "brief": brief}
            if a.profile:
                op["profile"] = a.profile
            if a.style is not None:
                op["style"] = "" if a.style == "default" else a.style
            if a.folder is not None:
                op["folder"] = "" if a.folder == "-" else a.folder
        run((pre if a.cmd == "brief" else []) + [op] + [{"op": "item.add", "board": a.board, **it} for it in items])
    elif a.cmd == "add":
        op = {"op": "item.add", "board": a.board, **({"id": a.scene} if a.scene else {})}
        for f in ("beat", "copy", "vo", "note", "seconds", "at"):
            if getattr(a, f) is not None:
                op[f] = getattr(a, f)
        if a.time is not None:
            op["t"] = a.time
        run(bring_first(a.board) + [op])
    elif a.cmd == "edit":
        patch = {f: getattr(a, f) for f in ("beat", "copy", "vo", "note", "seconds") if getattr(a, f) is not None}
        if a.scene:
            patch["id"] = a.scene
        if a.time is not None:
            patch["t"] = "" if a.time.lower() in ("none", "") else a.time
        run(bring_first(a.board) + [{"op": "item.update", "board": a.board, "n": a.n, "patch": patch}])
    elif a.cmd == "rm":
        run(bring_first(a.board) + [{"op": "item.remove", "board": a.board, "n": a.n}])
    elif a.cmd == "mv":
        run(bring_first(a.board) + [{"op": "item.move", "board": a.board, "n": a.n, "to": a.to}])
    elif a.cmd == "folder":
        run(bring_first(a.board) + [{"op": "board.set", "name": a.board, "folder": "" if a.folder == "-" else a.folder}])
    elif a.cmd == "rename":
        run(bring_first(a.board) + [{"op": "board.rename", "name": a.board, "to": a.to}])
    elif a.cmd == "delete":
        run([{"op": "board.delete", "name": a.board}])
    elif a.cmd == "review":
        patch = {}
        if a.fav: patch["fav"] = True
        if a.unfav: patch["fav"] = False
        if a.verdict: patch["verdict"] = "" if a.verdict == "none" else a.verdict
        if a.note is not None: patch["note"] = a.note
        run([{"op": "review.set", "key": a.scene, "patch": patch}])
    elif a.cmd == "moments":
        ms = state().get("moments", [])
        for m in ms:
            print(f"{m['uid']}  {m['key']} @ {tcf(m['t'])}  {m.get('note', '')}  ({m.get('by', '')}, {m.get('at', '')[:16].replace('T', ' ')})")
        print(f"{len(ms)} moment{'s' if len(ms) != 1 else ''}")
    elif a.cmd == "moment":
        run([{"op": "moment.add", "key": a.scene, "t": a.time, "note": a.note}])
    elif a.cmd == "moment-rm":
        run([{"op": "moment.remove", "uid": a.uid}])
    elif a.cmd == "collections":
        cs = state().get("collections", {})
        for name, c in sorted(cs.items(), key=lambda kv: kv[1].get("updated", ""), reverse=True):
            n = len(c["items"])
            print(f"{name}  ({n} scene{'s' if n != 1 else ''}, updated {c.get('updated', '')[:10]})")
        if not cs:
            print("no collections yet: the person makes them in the Library, or save a scene with "
                  f"{paths.CLI} board collect \"<name>\" <film/sNN>")
    elif a.cmd == "collection":
        show_collection(a.name)
    elif a.cmd == "collect":
        run([{"op": "collection.add", "name": a.name, "key": a.scene, **({"t": a.time} if a.time else {})}])
    elif a.cmd == "uncollect":
        run([{"op": "collection.remove", "name": a.name, "key": a.scene}])
    elif a.cmd == "find":
        find(a.query, a.tag, a.steal, a.film, a.limit)
    elif a.cmd == "scene":
        scene(a.scene)
    elif a.cmd == "show-in-app":
        if not server():
            sys.exit("the toolbox isn't running: start it with `spliced open`")
        t = a.target
        is_scene = "/" in t and t.split("/")[-1][:1] == "s" and t.split("/")[-1][1:].isdigit()
        target = t if t.startswith("#/") else f"#/scene/{t}" if is_scene else f"#/boards/{urllib.parse.quote(t)}"
        post("/api/focus", {"by": BY, "target": target, "note": a.note})
        print(f"showing {target}")
    elif a.cmd == "apply":
        ops = json.load(sys.stdin if a.file == "-" else open(a.file))
        run(ops if isinstance(ops, list) else ops["ops"])


if __name__ == "__main__":
    main()

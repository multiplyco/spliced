"""Spliced's tools for an AI agent, over the Model Context Protocol (stdio).

  spliced mcp            started by the agent, not by you: `spliced agents install` registers it in the project

An agent with a shell can already do everything with the `spliced` command. This is for agents without one (a
desktop chat app), and for the common moves to be one typed call instead of a command line to get right:
searching the library, reading and editing boards, a film's plan and notes, the import queue.

Every tool is the command it names, run as its own process on this project, so a tool can never do more or
differently than the command line does, and whatever a command prints stays out of the protocol's channel.
Standard library only. Jobs that take minutes (a render, a download) are started and then asked about: they
outlive a tool call.
"""
import base64, json, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402
import film_plan as plan  # noqa: E402  (what film_start, film_write, film_plan, film_look and film_finish take)
import toolbox_state  # noqa: E402  (for the board operations' own description)

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
SLUG = r"[\w][\w.-]*"
SCENE = r"[a-z0-9][a-z0-9-]*/[\w-]+"
BY = paths.env("BY", "agent")
# The folder the agent was opened in, if it is one of the project's: films and boards it starts go there. (The
# commands run from the project's root, so they are told rather than left to find it from where they stand.)
HERE_FOLDER = paths.here_folder()
OPS = toolbox_state.__doc__[toolbox_state.__doc__.index("Operations ("):].strip()

INSTRUCTIONS = (
    f"Spliced, working on the project \"{paths.NAME}\"" + (f" (films for {paths.BRAND})" if paths.BRAND else "") + ". "
    "A library of reference films broken down scene by scene (scenes are `<film>/sNN`), boards that are scripts built from "
    "those scenes, and films in production with the person's notes. Start with project_info. Search before you assume a "
    "scene exists. Read a board back before discussing it: the person may have edited it in the app. "
    "When the person gives feedback on a render, file it with film_note; close every note you fix, in the same step.")


def run(*args, stdin=None, timeout=180):
    """One Spliced command on this project: (ok, what it printed)."""
    env = {**os.environ, "SPLICED_PROJECT": paths.ROOT, "SPLICED_BY": BY, **({"SPLICED_FOLDER": HERE_FOLDER} if HERE_FOLDER else {})}
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "cli.py"), *[str(a) for a in args]], input=stdin, capture_output=True, text=True, timeout=timeout, env=env, cwd=paths.ROOT)
    except subprocess.TimeoutExpired:
        return False, f"`spliced {' '.join(map(str, args[:2]))}` took longer than {timeout}s and was stopped"
    out = (r.stdout + ("\n" + r.stderr if r.stderr.strip() else "")).strip()
    return r.returncode == 0, out or ("done" if r.returncode == 0 else f"failed (exit {r.returncode})")


def data(tool, a):
    """A `spliced plan` call: its answer is an object, given as data and, for an app that shows only text, as the same JSON. Nothing
    else the command says is passed on."""
    env = {**os.environ, "SPLICED_PROJECT": paths.ROOT, "SPLICED_BY": BY, **({"SPLICED_FOLDER": HERE_FOLDER} if HERE_FOLDER else {})}
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "cli.py"), "plan", tool], input=json.dumps(a).encode(), capture_output=True, timeout=180, env=env, cwd=paths.ROOT)
        got = json.loads(r.stdout.decode("utf-8"))
        got["ok"]
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        got = plan.No("failed").answer
    pictures = []
    for n, f in enumerate(got.get("frames") or []):   # a look's frames go beside the data, as pictures, in the order `picture` says
        pictures.append({"type": "image", "data": f.pop("jpeg"), "mimeType": "image/jpeg"})
        f["picture"] = n
    return {"content": [{"type": "text", "text": json.dumps(got, ensure_ascii=False)}] + pictures, "structuredContent": got, "isError": not got["ok"]}


def text(ok, out):
    return {"content": [{"type": "text", "text": out}], "isError": not ok}


def image(path, limit=3_000_000):
    """A picture as MCP content, or None if it isn't there or is too big to send."""
    try:
        if os.path.getsize(path) > limit:
            return None
        with open(path, "rb") as f:
            return {"type": "image", "data": base64.b64encode(f.read()).decode(), "mimeType": "image/png" if path.lower().endswith(".png") else "image/jpeg"}
    except OSError:
        return None


class Bad(ValueError):
    """What the agent sent can't be a call to this tool: said back to it plainly."""


def need(a, key, pattern=None, what=None):
    v = a.get(key)
    if v in (None, ""):
        raise Bad(f"`{key}` is needed" + (f": {what}" if what else ""))
    if pattern and not re.fullmatch(pattern, str(v)):
        raise Bad(f"`{key}` should be {what or 'like ' + pattern}, got {v!r}")
    return str(v)


# ---------- the tools ----------
def project_info(a):
    parts = [run("doctor")[1], "Boards:\n" + run("board", "boards")[1], "Films in production:\n" + run("film", "list")[1]]
    ok, waiting = run("imports", "next")
    if "Nothing is waiting" not in waiting:
        parts.append("An import is waiting for you:\n" + waiting)
    return text(True, "\n\n".join(parts))


def library_search(a):
    args = ["board", "find", str(a.get("query") or "")]
    for field, tag in (a.get("tags") or {}).items():
        args += ["--tag", f"{field}={tag}"]
    if a.get("min_steal"):
        args += ["--steal", int(a["min_steal"])]
    if a.get("film"):
        args += ["--film", str(a["film"])]
    return text(*run(*args, "--limit", int(a.get("limit") or 15)))


def library_scene(a):
    scene = need(a, "scene", SCENE, "a scene id like acme-launch/s05")
    ok, out = run("board", "scene", scene)
    content = [{"type": "text", "text": out}]
    film, sid = scene.split("/", 1)
    strip = image(paths.strip_file(scene)) if ok and "In motion" in out else None   # how it moves, frame by frame (film.py)
    if ok and not strip and film != "uploads":
        strip = image(os.path.join(paths.REFS, film, "scenes", f"{sid}.jpg"))   # else its few kept stills
    if strip:
        content.append(strip)
    return {"content": content, "isError": not ok}


def board_read(a):
    return text(*(run("board", "show", a["board"], "--md") if a.get("board") else run("board", "boards")))


def collection_read(a):
    return text(*(run("board", "collection", a["collection"]) if a.get("collection") else run("board", "collections")))


def board_edit(a):
    ops = a.get("ops")
    if not isinstance(ops, list) or not ops:
        raise Bad("`ops` is a list of operations, each an object with an `op`")
    return text(*run("board", "apply", "-", stdin=json.dumps({"ops": ops})))


def show_in_app(a):
    args = ["board", "show-in-app", need(a, "target", what="a board's name or a scene id")]
    return text(*run(*args, *(["--note", str(a["note"])] if a.get("note") else [])))


def film_status(a):
    return text(*(run("film", "status", need(a, "film", SLUG)) if a.get("film") else run("film", "list")))


def film_compile(a):
    return text(*(run("film", "compile", need(a, "film", SLUG)) if a.get("film") else run("film", "scenes")))


def film_edit(a):
    edits = a.get("edits")
    if not isinstance(edits, (list, dict)) or not edits:
        return text(False, "edits: one edit or a list, each {\"op\": \"set\"|\"retime\"|\"move\"|\"add\"|\"remove\"|\"film\", ...}")
    return text(*run("film", "edit", need(a, "film", SLUG), "--file", "-", stdin=json.dumps(edits)))


def film_start(a):
    return data("start", a)


def film_write(a):
    return data("write", a)


def film_plan(a):
    return data("read", a)


def film_look(a):
    return data("look", a)


def film_finish(a):
    return data("finish", a)


def film_check(a):
    return text(*run("film", "check", need(a, "film", SLUG), *(["--all"] if a.get("all") else []), *(["--shapes"] if a.get("shapes") else []), timeout=660))


def film_guide(a):
    return text(*run("film", "guide", *[str(a[k]) for k in ("topic", "arg") if a.get(k)], *(["--film", str(a["film"])] if a.get("film") else [])))


def film_context(a):
    return text(*run("film", "context", need(a, "film", SLUG)))


def agents_context(a):
    return text(*run("agents", "context"))


def film_notes(a):
    return text(*run("film", "notes", need(a, "film", SLUG), *(["--all"] if a.get("include_closed") else [])))


def film_note(a):
    film, action = need(a, "film", SLUG), a.get("action") or "add"
    if action == "add":
        return text(*run("film", "note", film, need(a, "at", what="a film time (0:18.66) or a beat id"), need(a, "text"), "--by", "chat"))
    if action == "reply":
        return text(*run("film", "note-reply", film, need(a, "id"), need(a, "text"), "--by", BY))
    if action == "done":
        ids = a.get("ids") or ([a["id"]] if a.get("id") else [])
        if not ids:
            raise Bad("`ids` is needed: the notes this closes")
        return text(*run("film", "done", film, *map(str, ids), "--done", need(a, "text", what="what you changed")))
    raise Bad("`action` is add, reply or done")


def film_mark(a):
    if a.get("status") == "approved":
        return text(False, "Only the person locks or unlocks a scene, in the app. Set todo, wip or review as you work.")
    args = ["film", "mark", need(a, "film", SLUG), need(a, "beat"), need(a, "status", "todo|wip|review|changes", "todo, wip, review or changes"), "--agent"]
    gaps = a.get("gaps") or []
    if not isinstance(gaps, list) or not all(isinstance(g, str) and not g.startswith("-") for g in gaps):
        raise Bad("`gaps` is a list of sentences")
    return text(*run(*args, *(["--done", str(a["done"])] if a.get("done") else []), *([f"--render={a['render']}"] if a.get("render") else []), *(["--gaps", *gaps] if gaps else []), timeout=240))


def film_refs(a):
    args = ["film", "refs", need(a, "film", SLUG), need(a, "beat", what="the beat's id or number")]
    for key in ("set", "add", "remove"):
        v = a.get(key)
        if v is None:
            continue
        v = [v] if isinstance(v, str) else v
        if not isinstance(v, list) or not all(isinstance(x, str) and re.fullmatch(SCENE + r"|uploads/[\w-]+", x.strip()) for x in v if x.strip()):
            raise Bad(f"`{key}` is a list of library scenes like acme-launch/s04 or uploads/<id>")
        if key == "set":
            args += ["--set", ",".join(x.strip() for x in v)]
        else:
            for x in v:
                args += [f"--{key}", x.strip()]
    return text(*run(*args))


def film_new(a):
    film = need(a, "film", r"[a-z0-9][a-z0-9-]*", "a short kebab-case name")
    folder = ["--folder", str(a["folder"])] if a.get("folder") else []
    if a.get("cut"):
        return text(*run("film", "new", film, "--cut", *folder, *(["--title", str(a["title"])] if a.get("title") else []),
                         *(["--format", need(a, "format", r"\d+x\d+", "WIDTHxHEIGHT")] if a.get("format") else []),
                         *(["--fps", float(a["fps"])] if a.get("fps") else [])))
    return text(*run("film", "new", film, "--board", need(a, "board", what="the board's name (or cut: true for a film made as a cut)"), *folder))


SCENE_ID = r"[a-z0-9][a-z0-9-]{0,39}"


def film_cut(a):
    film = need(a, "film", SLUG)
    if not a.get("scene"):
        return text(*run("film", "cut", film))
    args = ["film", "cut", film, need(a, "scene", SCENE_ID, "a scene id: lowercase letters, digits and dashes")]
    for k, flag in (("title", "--title"), ("after", "--after"), ("in", "--in"), ("out", "--out"), ("prompt", "--prompt"),
                    ("blend", "--blend"), ("frames", "--frames"), ("note", "--note")):
        if a.get(k) is not None:
            v = str(a[k])
            if v.startswith("-"):
                raise Bad(f"`{k}` can't start with a dash")
            args += [flag, v]
    if a.get("len") is not None:
        args += ["--len", float(a["len"])]
    if a.get("refs") is not None:
        args += ["--refs", ",".join(map(str, a["refs"]))]
    for k in ("first", "drop"):
        if a.get(k):
            args.append("--" + k)
    return text(*run(*args))


def film_take(a):
    film = need(a, "film", SLUG)
    scene = need(a, "scene", r"[\w][\w.-]*", "a scene of the cut, or a sound track")
    action = a.get("action") or "list"
    if action == "list":
        return text(*run("film", "takes", film))
    if action == "use":
        return text(*run("film", "take-use", film, scene, need(a, "take", r"[\w][\w.-]*", "a take id, as list shows them")))
    if action != "add":
        raise Bad("`action` is list, add or use")
    file = need(a, "file", what="a clip or a folder of frames in the project")
    if file.startswith("-"):
        raise Bad("`file` can't start with a dash")
    args = ["film", "take", film, scene, file]
    for k in ("name", "note", "brief", "model", "via"):
        if a.get(k):
            args += ["--" + k, str(a[k])]
    for k in ("fps", "tokens", "seconds"):
        if a.get(k) is not None:
            args += ["--" + k, a[k] if k != "tokens" else int(a[k])]
    if a.get("use"):
        args.append("--use")
    return text(*run(*args, timeout=600))


def profile_tool(a):
    action = a.get("action") or "list"
    if action == "list":
        return text(*run("profile"))
    if action == "draft":   # files in the project, or websites Spliced reads; then the person's AI fills it in (an import)
        target = str(a.get("profile") or a.get("name") or "").strip()
        srcs = a.get("sources")
        srcs = [srcs] if isinstance(srcs, str) else srcs
        if not target or not isinstance(srcs, list) or not srcs or not all(isinstance(x, str) and x.strip() and not x.strip().startswith("-") for x in srcs):
            raise Bad("draft needs `profile` (or a new profile's `name`) and `sources`: files in the project, or websites (acme.com)")
        return text(*run("profile", "draft", target, *[x.strip() for x in srcs], timeout=300))
    prof = need(a, "profile", r"[a-z0-9][a-z0-9-]*", "a profile's name, as list shows it") if action != "new" else ""
    if action == "show":
        return text(*run("profile", "show", prof))
    if action == "learn":
        return text(*run("profile", "learn", prof, need(a, "text", what="the rule, in a sentence"), *(["--from", str(a["from"])] if a.get("from") else [])))
    if action in ("pin", "unpin"):
        return text(*run("profile", action, prof, need(a, "scene", what="a scene id (film/sNN)")))
    if action == "new":
        args = ["profile", "new", need(a, "name", what="the profile's name")]
        for k in ("motion", "about"):
            if a.get(k):
                args += [f"--{k}", str(a[k])]
        if a.get("from_film"):
            args += ["--from-film", str(a["from_film"])]
        return text(*run(*args))
    if action == "set":
        args = ["profile", "set", prof]
        for k in ("about", "palette", "font", "font_source", "text_font", "text_font_source", "type"):
            if a.get(k) is not None:
                args += [f"--{k.replace('_', '-')}", str(a[k])]
        return text(*run(*args))
    if action == "code":
        return text(*run("profile", "code"))
    if action in ("drafted", "move-home"):
        return text(*run("profile", action, prof))
    if action == "bring":
        return text(*run("profile", "bring", prof, *(["--from", str(a["workspace"])] if a.get("workspace") else []), *(["--replace"] if a.get("replace") is True else [])))
    if action == "digest":
        return text(*run("profile", "digest", prof, *(["--fetch"] if a.get("fetch") is True else []), timeout=1800))
    if action == "motion":
        args = ["profile", "motion", prof]
        if a.get("from"):
            args += ["--from", str(a["from"])]
        for k, flag in (("base", "base"), ("pace", "pace"), ("bounce", "bounce"), ("stagger", "stagger"), ("transition", "transition"), ("words", "text"), ("idle", "idle")):
            if a.get(k) is not None:
                args += [f"--{flag}", str(a[k])]
        return text(*run(*args))
    if action == "motion-import":   # a motion profile written as Remotion code, brought across once as data both engines read
        return text(*run("profile", "motion", "import", prof, *([f"--from={a['file']}"] if a.get("file") else []),
                         *([f"--entry={a['entry']}"] if a.get("entry") else []), *(["--force"] if a.get("force") is True else []),
                         *(["--dry-run"] if a.get("dry_run") is True else [])))
    raise Bad("`action` is list, show, set, learn, pin, unpin, motion, motion-import, drafted, new, draft, digest, code, move-home or bring")


def folders_tool(a):
    action = a.get("action") or "list"
    if action == "list":
        return text(*run("folders"))
    if action == "add":
        return text(*run("folders", "add", need(a, "folder", r"[\w][\w./ -]*", "a folder inside the project, e.g. branding-videos"),
                         *(["--name", str(a["name"])] if a.get("name") else [])))
    if action == "move":
        return text(*run("film", "move", need(a, "film", SLUG), str(a.get("folder") or "-")))
    raise Bad("action is list, add or move")


def film_sheet(a):
    film = need(a, "film", SLUG)
    os.makedirs(paths.CACHE, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="sheet-", dir=paths.CACHE) as d:   # (--out is a file in the project)
        out = os.path.join(d, "sheet.jpg")
        ok, said = run("film", "sheet", film, *(["--beat", str(a["beat"])] if a.get("beat") else []), *([f"--render={a['render']}"] if a.get("render") else []), "--tool", "--out", out, timeout=240)
        pic = image(out) if ok else None
        if ok and not pic:
            said += "\n(The sheet is too large to send here. Ask for one beat with `beat`.)"
        return {"content": [{"type": "text", "text": said}] + ([pic] if pic else []), "isError": not ok}


def film_render(a):
    film, action = need(a, "film", SLUG), a.get("action") or "start"
    if action == "status":
        return text(*run("film", "render-status", film))
    if action != "start":
        raise Bad("`action` is start or status")
    args = ["film", "render", film, "--background"]
    if a.get("beat"):
        args += ["--beat", str(a["beat"])]
    if a.get("scale"):
        args += ["--scale", float(a["scale"])]
    if a.get("note"):
        args += ["--note", str(a["note"])]
    if a.get("fixes"):
        args += ["--fixes", ",".join(map(str, a["fixes"]))]
    if a.get("quality"):
        args += ["--quality", str(a["quality"])]
    if a.get("variables") is not None:
        if not isinstance(a["variables"], dict):
            raise Bad("`variables` is an object: {\"title\": \"Hello\"}")
        args += ["--variables", json.dumps(a["variables"])]
    if a.get("batch"):
        args += ["--batch", str(a["batch"])]
    if a.get("shape"):
        args += ["--shape", str(a["shape"])]
    if a.get("format"):
        args += ["--format", str(a["format"])]
    if a.get("resolution"):
        args += ["--resolution", str(a["resolution"])]
    if a.get("test"):
        args.append("--test")
    if a.get("assemble") is False:
        args.append("--no-assemble")
    return text(*run(*args))


def reference_add(a):
    links = [str(x) for x in (a.get("links") or []) if str(x).strip()]
    if not links:
        raise Bad("`links` is needed: one or more links or file paths")
    args = ["imports", "add", *links]
    if a.get("name") and len(links) == 1:
        args += ["--slug", need(a, "name", r"[a-z0-9][a-z0-9-]*", "kebab-case, brand-what")]
    return text(*run(*args, *(["--no-breakdown"] if a.get("breakdown") is False else [])))


def reference_remove(a):
    film = need(a, "film", r"[a-z0-9]+(-[a-z0-9]+)*", "a reference film's slug, like acme-launch")
    if not isinstance(a.get("confirm"), bool):
        raise Bad("`confirm` is needed: false to see what would go and where it is still used, true to ask the person")
    if a["confirm"] is not True:   # only what would go and where it is still used
        ok, out = run("reference", "remove", film, "--dry-run")
        return text(ok, out + ("\n\nNothing was removed. Call again with confirm: true to ask the person, on a card in Spliced." if ok else ""))
    return text(*run("reference", "remove", film))


def film_delete(a):
    film = need(a, "film", SLUG)
    if not isinstance(a.get("confirm"), bool):
        raise Bad("`confirm` is needed: false to see what would go, true to ask the person")
    if a["confirm"] is not True:
        ok, out = run("film", "delete", film, "--dry-run")
        return text(ok, out + ("\n\nNothing was deleted. Call again with confirm: true to ask the person, on a card in Spliced." if ok else ""))
    return text(*run("film", "delete", film))


def delete(a):
    things = a.get("things") or []
    if not isinstance(things, list) or any(not isinstance(x, str) or not re.fullmatch(r"all|[a-z]+:.{1,200}", x) for x in things):
        raise Bad('`things` is a list of "<kind>:<name>" ("film:demo", "board:Launch", "board:*"), or ["all"]')
    return text(*run("delete", *things))


def film_rename(a):
    return text(*run("film", "rename", need(a, "film", SLUG), need(a, "title")))


def reference_restore(a):
    return text(*run("reference", "restore", need(a, "film", r"[a-z0-9]+(-[a-z0-9]+)*", "a removed film's slug")))


def trash_tool(a):
    return text(*run("trash"))


def trash_restore(a):
    return text(*run("trash", "restore", need(a, "what", r"[^-].{0,200}", "an id or a name from the trash")))


def film_kit(a):
    action = a.get("action") or "status"
    if action not in ("status", "install", "update", "starter", "film"):
        raise Bad("action is status, install, update, starter or film")
    if action == "film":   # a HyperFrames film written as code: start it, or bring its kit/ up to date
        args = ["film", "kit"] + (["--all"] if a.get("all") else [need(a, "film", r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", "the film's name")])
        for k in ("profile", "format", "board"):
            if a.get(k):
                args += [f"--{k}", str(a[k])]
        return text(*run(*args))
    if action in ("install", "update"):   # npm can take minutes: the packages go in the background, `status` says when they're in
        ok, out = run("kit", action, "--no-npm")
        if ok:
            out += "\n" + run("kit", "packages", "--background")[1]
        return text(ok, out)
    args = ["kit", action] + ([str(a["film"])] if action == "starter" and a.get("film") else [])
    return text(*run(*args, timeout=600 if action == "starter" else 180))


def film_model(a):
    f = str(a.get("file") or "").strip()
    return text(*run("model", *([f] if f else []), *(["--json"] if a.get("json") else [])))


def import_folder(a):
    folder = str(a.get("folder") or "").strip()
    if not folder:
        raise Bad("`folder` is needed: the path of a folder on this machine")
    args = ["import", folder]
    if a.get("clip_under") is not None:
        args += ["--clip-under", float(a["clip_under"])]
    if a.get("go"):
        args += ["--go"] + (["--no-reading"] if a.get("reading") is False else [])
    return text(*run(*args))


def imports(a):
    action = a.get("action") or "list"
    if action in ("list", "next"):
        return text(*run("imports", action))
    if action == "cancel":
        return text(*run("imports", "cancel", need(a, "id", r"\w+")))
    if action == "done":
        return text(*run("imports", "done", need(a, "id", r"\w+"), *(["--slug", need(a, "renamed_to", r"[a-z0-9][a-z0-9-]*")] if a.get("renamed_to") else [])))
    raise Bad("`action` is list, next, done or cancel")


def uploads(a):
    action = a.get("action") or "pending"
    if action in ("pending", "list"):
        return text(*run("uploads", action))
    if action == "set":
        analysis = a.get("analysis")
        if not isinstance(analysis, dict):
            raise Bad("`analysis` is an object: title, role, world, subject, camera, motion, type_treatment, pace, energy, production, on_screen, how_it_moves, recreate, steal")
        return text(*run("uploads", "set", need(a, "id", r"\w+"), json.dumps(analysis, ensure_ascii=False)))
    raise Bad("`action` is pending, list or set")


def library_build(a):
    return text(*run("library", *(["--check"] if a.get("check_only") else []), timeout=600))


def film_voice(a):
    film, action = need(a, "film", SLUG), a.get("action") or "status"
    if action == "status":
        return text(*run("voice", "status", film))
    if action == "lines":   # the hand-off: what your own voice connector reads, no key needed
        args = ["voice", "record", film, *map(str, a.get("lines") or []), "--agent", "--json"]
        if a.get("takes"):
            args += ["--takes", int(a["takes"])]
        if a.get("direction"):
            args += ["--direction", str(a["direction"])]
        return text(*run(*args))
    if action == "file":
        files = a.get("files") or []
        if not files:
            raise Bad("`files` is needed: the reads you downloaded, as absolute paths")
        args = ["voice", "file", film, need(a, "line"), *[os.path.expanduser(str(f)) for f in files]]
        if a.get("direction"):
            args += ["--direction", str(a["direction"])]
        if a.get("source"):
            args += ["--source", str(a["source"])]
        return text(*run(*args, *(["--plain"] if a.get("plain") else []), timeout=300))
    if action == "fit":
        return text(*run("voice", "fit", film, timeout=300))
    raise Bad("`action` is status, lines, file or fit")


MAKE_KINDS = ["voice", "music", "effect", "image", "video", "3d"]


def _make_args(a, keys):
    """The options `spliced make` takes, from a call's arguments: strings as they are (a value is never read as an
    option), numbers checked."""
    args = []
    for k, flag in keys:
        v = a.get(k)
        if v is None or v == "":
            continue
        if k in ("seconds", "cost"):
            if not isinstance(v, (int, float)) or isinstance(v, bool):
                raise Bad(f"`{k}` is a number")
        if k == "seed" and (not isinstance(v, int) or isinstance(v, bool)):
            raise Bad("`seed` is a whole number")
        args += [flag, str(v)]
    return args


def make_list(a):
    kind = a.get("kind")
    return text(*run("make", "list", *([need(a, "kind", "|".join(MAKE_KINDS), "one of " + ", ".join(MAKE_KINDS))] if kind else [])))


def make_tool(a):
    kind = need(a, "kind", "|".join(MAKE_KINDS), "one of " + ", ".join(MAKE_KINDS))
    args = ["make", kind, "--prompt", need(a, "prompt", what="what to make, in words")]
    args += _make_args(a, (("film", "--film"), ("provider", "--provider"), ("name", "--name"), ("model", "--model"), ("voice", "--voice"),
                           ("seconds", "--seconds"), ("size", "--size"), ("seed", "--seed")))
    for k, flag in (("instrumental", "--instrumental"), ("dry_run", "--dry-run"), ("go_ahead", "--go-ahead")):
        if a.get(k) is True:
            args.append(flag)
    ok, out = run(*args, timeout=900)
    return text(ok, out)


def make_file(a):
    kind = need(a, "kind", "|".join(MAKE_KINDS), "one of " + ", ".join(MAKE_KINDS))
    args = ["make", kind, "--file", os.path.expanduser(need(a, "file", what="the file to file, an absolute path"))]
    args += _make_args(a, (("film", "--film"), ("from", "--from"), ("name", "--name"), ("prompt", "--prompt"), ("model", "--model"),
                           ("seed", "--seed"), ("licence", "--licence"), ("licence_url", "--licence-url"), ("cost", "--cost")))
    return text(*run(*args, timeout=300))


def S(props=None, required=()):
    return {"type": "object", "properties": props or {}, "required": list(required), "additionalProperties": False}


STR, INT, BOOL = {"type": "string"}, {"type": "integer"}, {"type": "boolean"}
FILM = {"type": "string", "description": "The film's slug, as film_status lists them"}
PLAN = plan.schemas()
TOOLS = [
    ("project_info", project_info, "Start here. What this project is, what is set up on this machine, its boards, its films in production, and any import waiting for you.", S()),
    ("library_search", library_search, "Search the library's scenes by words and tags. Returns scene ids (`<film>/sNN`) with their title, world, motion and length; the best are marked ★★★.",
     S({"query": {"type": "string", "description": "Words to look for in titles, descriptions and tags. May be empty when filtering by tags."},
        "tags": {"type": "object", "description": "Field to tag, from the project's library/TAXONOMY.md, e.g. {\"motion\": \"slot-reel\", \"world\": \"white-stage\"}", "additionalProperties": STR},
        "min_steal": {"type": "integer", "minimum": 1, "maximum": 3, "description": "Only scenes rated at least this worth borrowing"},
        "film": {"type": "string", "description": "Only this film (its slug, or part of it)"}, "limit": {"type": "integer", "minimum": 1, "maximum": 60}})),
    ("library_scene", library_scene, "One scene's breakdown: what is on screen, how it moves (with numbers), how to recreate it, and its motion as a picture: frames in order with times, when it stands still. Read it before a beat that borrows it.",
     S({"scene": {"type": "string", "description": "A scene id like acme-launch/s05, or uploads/<id>"}}, ["scene"])),
    ("board_read", board_read, "A board as a script: its brief, motion profile and beats with copy, voice-over, seconds and notes. With no board, the list of boards. Read a board back before discussing it.",
     S({"board": {"type": "string", "description": "The board's exact name"}})),
    ("collection_read", collection_read, "A collection: a set of scenes the person gathered as inspiration (a look, a client, a mood), each with what it shows and how it moves. "
     "With no collection, the list of them. When the person names one as the look to aim for, read it before planning.",
     S({"collection": {"type": "string", "description": "The collection's exact name"}})),
    ("board_edit", board_edit, "Change boards, reviews, collections and saved moments with named operations, applied in order, all or nothing. With the app open the person sees each change at once.\n\n" + OPS,
     S({"ops": {"type": "array", "items": {"type": "object"}, "description": "e.g. [{\"op\": \"item.add\", \"board\": \"Launch\", \"id\": \"acme-launch/s05\", \"beat\": \"hook\", \"copy\": \"On-screen words\", \"seconds\": 3}]"}}, ["ops"])),
    ("show_in_app", show_in_app, "Point the person's open Spliced tab at a board or a scene (they see it change). Needs the app running.",
     S({"target": {"type": "string", "description": "A board's name, or a scene id"}, "note": {"type": "string", "description": "One line shown with it"}}, ["target"])),
    ("film_status", film_status, "A film in production, beat by beat: each beat's window, status, references and open notes, and its renders. With no film, the list of films.", S({"film": FILM})),
    ("film_context", film_context, "Start every new session on a film here, instead of reading its code: a short brief (about 3k tokens) of its plan, open notes by beat with their ids, "
     "cues, the latest render, a map of its files (what each holds and exports), assets, sound and the next commands. Then open only the files a note touches.", S({"film": FILM}, ["film"])),
    ("film_compile", film_compile, "Build a HyperFrames film from its film.json (videos/<slug>/film.json, a short scene spec) into index.html and one composition per scene. "
     "Write the spec instead of HyperFrames HTML; never edit what this writes. With no film: the scene types, their fields and the moves.", S({"film": FILM})),
    ("film_edit", film_edit, "Change a film.json film in small steps, then rebuild it: one call, any number of edits, all or none. "
     "set {scene, set: {field: value}} (null removes), retime {scene, dur}, move {scene, before|after: id | to: n}, add {scene: {id, type, dur, ...}, after}, "
     "remove {scene}, film {set: {title|format|profile|theme|motion|variables|audio: value}}. Replies in a line or two; never read or write index.html. "
     "A locked scene (approved: the person's) is refused: ask the person first, and with their yes add \"unlock\": true to that edit (the scene is then unlocked, wip).",
     S({"film": FILM, "edits": {"type": "array", "items": {"type": "object"}, "description": "The edits, in order"}}, ["film", "edits"])),
    ("film_start", film_start, "Start a new film from ready-made scenes you write: a title and a list of scenes, each with an id, a type and its seconds. "
     "Call film_plan with no film first for the scene types, their fields and limits. Pictures and clips are named from the library (uploads/<id>), never sent. "
     "With from and a film's name instead, it makes a copy of that film to change on its own. "
     "Answers with the film's name and version: change it with film_write.", PLAN["start"]),
    ("film_write", film_write, "Change a film's plan: any number of edits, all or none, made only if the film is still the version you read. "
     "If it answers moved_on, someone changed it meanwhile: read it again with film_plan. A scene the person locked is refused: ask them to unlock it in the app.", PLAN["write"]),
    ("film_plan", film_plan, "A film's plan as it is now: its scenes with every field, its version, which scenes are locked, and media that is missing. "
     "With no film: the scene types, their fields, formats, profiles and limits a plan may hold.", PLAN["read"]),
    ("film_look", film_look, "Look at a film from a plan before it is rendered: what is wrong (a code, the scene, the field and numbers) and a frame of each scene. "
     "Name the film and its version: it answers at once with a look's id. Then call it with only that id until its state is done or failed. "
     "The same version again gives the same look.", PLAN["look"]),
    ("film_finish", film_finish, "Render the whole of a film from a plan, once film_look shows it is right. Name the film and its version: it answers at once with a render's id. "
     "Then call it with only that id until its state is done or failed: it says how far it is, then the file's name, length and size. The same version again gives the same render.", PLAN["finish"]),
    ("film_check", film_check, "HyperFrames' check of a film (lint, runtime, layout, contrast, timing), cut to what to fix: errors first, each with its scene. "
     "Takes a minute. Run it after edits and before a render. shapes: true also looks at the words of a film written as code in all four shapes.", S({"film": FILM, "all": BOOL, "shapes": BOOL}, ["film"])),
    ("film_guide", film_guide, "One short section on making a HyperFrames film, instead of a manual: scenes, scene <type> (fields and an example), edits, "
     "motion (with film: that film's moves), variables (one film, many videos), check (what a finding means and the fix), craft [section], sound [section]. "
     "No topic lists them.", S({"topic": STR, "arg": {"type": "string", "description": "scene: the type; craft or sound: a section number or word; check: a finding's code"}, "film": FILM})),
    ("film_notes", film_notes, "The notes the person pinned to moments of a film, open ones first.", S({"film": FILM, "include_closed": BOOL}, ["film"])),
    ("film_note", film_note, "File, answer or close a note on a film. add: the person's feedback from the chat, pinned to its frame. reply: say what is done on a note that stays open. done: close the notes you fixed, with what you changed. Close every note you fix in the same step.",
     S({"film": FILM, "action": {"type": "string", "enum": ["add", "reply", "done"]}, "at": {"type": "string", "description": "add: a film time like 0:18.66, or a beat id"},
        "id": {"type": "string", "description": "reply: the note's id"}, "ids": {"type": "array", "items": STR, "description": "done: the notes' ids"},
        "text": {"type": "string", "description": "The note, the reply, or what you changed"}}, ["film", "action", "text"])),
    ("film_mark", film_mark, "Set a beat's status as you work: todo, wip (being built), review (rendered, waiting for the person). The person sets changes and approved. "
     "Approved is a lock, the person's \"this scene is done\". Only the person locks or unlocks a scene, in the app: this refuses to set approved or to change a locked scene's status. "
     "`done` files their open note with what you changed. `gaps`: what differs from its reference in `render`'s picture, or ['none']; compare after its last change, before review.",
     S({"film": FILM, "beat": {"type": "string", "description": "The beat's id"}, "status": {"type": "string", "enum": ["todo", "wip", "review", "changes"]}, "done": STR, "gaps": {"type": "array", "items": STR}, "render": STR}, ["film", "beat", "status"])),
    ("film_refs", film_refs, "The library scenes a beat borrows (its references, at most 6), as Build shows them beside the render. With no set, add or remove: read them with their titles. "
     "set: the whole list (empty for none); add: one or more more; remove: one or more it no longer borrows. Each must be a scene in the library (library_search) or an upload.",
     S({"film": FILM, "beat": {"type": "string", "description": "The beat's id or number"},
        "set": {"type": "array", "items": STR, "description": "The whole list, e.g. [\"acme-launch/s04\", \"uploads/<id>\"]"},
        "add": {"type": "array", "items": STR, "description": "Scenes to add"}, "remove": {"type": "array", "items": STR, "description": "Scenes to remove"}}, ["film", "beat"])),
    ("film_new", film_new, "Start a film from a board: writes its storyboard (one beat per board item) so the app can pair every render with it. "
     "Or, with cut: true, a film made as a cut: scenes that each play a take (a rendered clip or a folder of frames: Blender, footage, a generated clip), "
     "built with film_cut and film_take.",
     S({"film": {"type": "string", "description": "A new kebab-case slug"}, "board": {"type": "string", "description": "The board's exact name"},
        "cut": BOOL, "title": {"type": "string", "description": "cut: the film's title"}, "format": {"type": "string", "description": "cut: WIDTHxHEIGHT (default 1920x1080)"},
        "fps": {"type": "number", "description": "cut: frames a second (default 24)"},
        "folder": {"type": "string", "description": "One of the project's folders (folders lists them). Default: the board's folder"}}, ["film"])),
    ("film_cut", film_cut, "A film made as a cut: with only `film`, the cut as text (each scene, the take it plays, its in and out, where it sits). With `scene`, "
     "add that scene or change it: title, place (after, first), in and out (seconds into its take, m:ss, or frames like 132f), a gap's len and prompt "
     "(what should go there), a Blender source (blend, frames 1-168: film_render renders it), refs, or drop. The app plays every change at once; nothing is rendered.",
     S({"film": FILM, "scene": {"type": "string", "description": "The scene's id (lowercase, digits, dashes)"}, "title": STR,
        "after": {"type": "string", "description": "Put it after this scene"}, "first": BOOL,
        "in": {"type": "string", "description": "Where it starts in its take"}, "out": {"type": "string", "description": "Where it ends in its take (\"\" for the take's end)"},
        "len": {"type": "number", "description": "A gap: seconds"}, "prompt": {"type": "string", "description": "A gap: what should go there"},
        "blend": {"type": "string", "description": "Made in Blender: the .blend in the project"}, "frames": {"type": "string", "description": "The frames to render, e.g. 1-168"},
        "note": STR, "refs": {"type": "array", "items": STR, "description": "Library scenes it borrows (film/sNN)"}, "drop": BOOL}, ["film"])),
    ("film_take", film_take, "A scene's takes in a film made as a cut (or a sound track's). list: every take, the one the film plays marked. add: a clip or a "
     "folder of frames in the project as a new take, with what made it (brief, model, via, tokens, seconds); use: true to play it. use: make a take the one the film plays.",
     S({"film": FILM, "scene": {"type": "string", "description": "A scene of the cut (or a sound track)"}, "action": {"type": "string", "enum": ["list", "add", "use"]},
        "file": {"type": "string", "description": "add: a clip or a folder of frames, in the project"}, "take": {"type": "string", "description": "use: the take's id"},
        "name": STR, "note": STR, "brief": {"type": "string", "description": "add: the brief that made it (a file in the project, or the words)"},
        "model": {"type": "string", "description": "add: the model that made it"}, "via": {"type": "string", "description": "add: what ran it (codex, claude, blender)"},
        "tokens": INT, "seconds": {"type": "number"}, "fps": {"type": "number", "description": "add: a folder of frames' frame rate (default the film's)"},
        "use": BOOL}, ["film", "scene"])),
    ("film_rename", film_rename, "Give a film another title, as the app shows it. Its folder and name stay.",
     S({"film": {"type": "string", "description": "The film's name, as film list shows it"}, "title": {"type": "string", "description": "The new title"}}, ["film", "title"])),
    ("film_delete", film_delete, "Delete a film: its folder, assets, renders and versions, and its storyboard, go to the project's trash (trash_restore puts them back). First call with confirm false and tell the "
     "person what goes. With confirm true Spliced asks the person, on a card in the app, and deletes it only after their click. Several things at once: use delete.",
     S({"film": {"type": "string", "description": "The film's name, as film list shows it"},
        "confirm": {"type": "boolean", "description": "true asks the person, in Spliced. false only says what would go"}}, ["film", "confirm"])),
    ("delete", delete, "Ask the person to delete things: films, storyboards, collections, reference films, uploads, profiles, skills. One call is one question: name everything in it. Nothing is "
     "deleted by this call: a card in Spliced lists it all, and Spliced moves it to the project's trash once the person clicks yes there. Don't wait for it, and never delete "
     "any of it another way (rm, an edit of library/state.json). With no things: what is waiting, and what the person answered last.",
     S({"things": {"type": "array", "items": STR, "description": "\"<kind>:<name>\" each: film:<slug>, board:<name>, collection:<name>, reference:<slug>, upload:<id>, profile:<slug>, skill:<name>. "
                   "\"board:*\" is every storyboard, and [\"all\"] everything"}})),
    ("folders", folders_tool, "The project's folders: how its films, boards and assets are sorted (say one per kind of video, or per client). "
     "list: each folder with its films and boards. add: make one. move: put a film in a folder (no folder: out of its folder); its renders move with it. "
     "A board's folder is set with board_edit (board.create / board.set with folder). The library is shared by every folder.",
     S({"action": {"type": "string", "enum": ["list", "add", "move"]}, "folder": {"type": "string", "description": "The folder's path in the project, e.g. branding-videos"},
        "name": {"type": "string", "description": "add: the name the app shows (default: from the folder's name)"}, "film": FILM})),
    ("profile", profile_tool, "The project's profiles: the looks its films are made in (a company's own, or looks to explore), each with its motion, palette, type, "
     "its own text and the rules learned while making films. list: every profile, the default marked. show: everything to read before building in one (do this first when a "
     "prompt names a profile). learn: keep a lasting preference the person stated (\"never bounce the logo\") in the profile, with where it came from. pin / unpin: a scene "
     "that shows the look. set: its about line, palette (\"#hex name, #hex name\"), typefaces (font and text_font, each with a source: local or google) "
     "and how type is set. motion: change its motion (a base motion profile, and pace, bounce, stagger, transition, words, idle; \"base\" resets one; "
     "`from` starts again from a kit or saved motion). motion-import: a motion profile written as Remotion code (remotion/src/profiles.ts, or `file`; "
     "`entry`: its name there) brought across once as the profile's own motion data, which Remotion and HyperFrames films both read; it says what it "
     "couldn't carry over (functions, spreads), writes nothing when a role can't be read, and never replaces existing data without force (dry_run: only say). drafted: say a profile you filled in from its sources is done. "
     "new: a profile (from_film starts it from a reference film's look). draft: start or redo a profile from files (a brand book, logo, screenshots, "
     "a film) or a website: Spliced reads a site's colours, typefaces, motion and screenshots into the profile's sources, then queues the drafting "
     "for you (imports next). digest: its sources taken apart once into digest/ (a PDF's text and pages on one sheet, every picture "
     "measured: size, kind, subject box, a device's screen; logos as clean SVG; colours, typefaces, products and image URLs from JSON): "
     "read digest/README.md instead of opening the sources; fetch: true also downloads the image URLs listed, once. code: write every "
     "profile into remotion/src/profiles.generated.ts now (kept current anyway), so a film uses motion('<profile>') and profileTokens('<profile>'). list also shows the profiles the project's other workspaces (git worktrees) keep, marked "
     "with where; a film here can be made in one, and changing one brings a copy here first. bring: copy one into this workspace now "
     "(workspace: which one, replace: true to take its copy over this one's). move-home: with worktree_profiles \"main\", a profile a git "
     "worktree kept in its own profiles/ goes to the main checkout's. A build in no profile recreates its references as they are.",
     S({"action": {"type": "string", "enum": ["list", "show", "set", "learn", "pin", "unpin", "motion", "motion-import", "drafted", "new", "draft", "digest", "code", "move-home", "bring"]},
        "file": {"type": "string", "description": "motion-import: the file in the project to read (default remotion/src/profiles.ts)"},
        "entry": {"type": "string", "description": "motion-import: the motion profile's name in that file (default: the profile's motion base, or its own name)"},
        "force": {"type": "boolean", "description": "motion-import: replace the profile's motion data if it has some"},
        "dry_run": {"type": "boolean", "description": "motion-import: say what it would bring, write nothing"},
        "workspace": {"type": "string", "description": "bring: the workspace (git worktree) to bring it from, by name or branch"},
        "replace": {"type": "boolean", "description": "bring: replace this workspace's profile of the same name"},
        "fetch": {"type": "boolean", "description": "digest: also download the image URLs the sources list, once each (goes online)"},
        "sources": {"type": "array", "items": STR, "description": "draft: files in the project, or websites (acme.com, https://acme.com/about). For a file from elsewhere, ask the person to put it in the project or drop it on Profiles in the app"},
        "about": {"type": "string"}, "palette": {"type": "string", "description": "set: \"#hex name, #hex name\""},
        "font": {"type": "string", "description": "set: the headline typeface"}, "font_source": {"type": "string", "enum": ["local", "google"]},
        "text_font": {"type": "string", "description": "set: the text typeface"}, "text_font_source": {"type": "string", "enum": ["local", "google"]},
        "type": {"type": "string", "description": "set: how type is set"}, "profile": {"type": "string", "description": "The profile's name, as list shows it"},
        "text": {"type": "string", "description": "learn: the rule, in a sentence"}, "from": {"type": "string", "description": "learn: where it came from, e.g. launch-film note 3; motion: a kit or saved motion to start from"},
        "scene": {"type": "string", "description": "pin / unpin: a scene id like acme-launch/s05"}, "name": {"type": "string", "description": "new, draft: a new profile's name"},
        "motion": {"type": "string", "description": "new: its base motion profile"}, "base": {"type": "string", "description": "motion: the base motion profile"},
        "pace": {"type": ["number", "string"], "description": "motion: 0.5 to 2, how long moves take against the base (1 = the base's)"},
        "bounce": {"type": ["number", "string"], "description": "motion: 0 to 0.5 overshoot"}, "stagger": {"type": ["number", "string"], "description": "motion: seconds between grouped items"},
        "transition": {"type": "string", "description": "motion: one or more scene changes, comma-separated, the first leading (`spliced profile motion <profile>` lists them), or base"},
        "words": {"type": "string", "description": "motion: one or more word styles, comma-separated, the first leading, or base"}, "idle": {"type": ["number", "string"], "description": "motion: 0 to 1, how much held things float"},
        "about": {"type": "string", "description": "new: one line about it"}, "from_film": {"type": "string", "description": "new: a reference film's slug to start from"}})),
    ("film_sheet", film_sheet, "A film against its plan, as one picture: its newest render, or the one named in `render`. With `beat`: its reference in motion and ours under it, frame by frame. "
     "With `beat` and no `render`, a Blender scene that isn't rendered yet, or was tested since (film_render with test), gives its test frames, and says so.",
     S({"film": FILM, "beat": {"type": "string", "description": "One beat's id"},
        "render": {"type": "string", "description": "A render by name, e.g. station-v1.mp4, to see it and not the newest, or not a newer test"}}, ["film"])),
    ("film_render", film_render, "Render a film, or one beat of it, in the background (a render takes minutes): a Remotion film with Remotion, a HyperFrames film "
     "with the HyperFrames command line (its film.json compiled first when it changed), a cut by rendering its Blender scenes that changed (in order, "
     "going on from where a stopped one stopped; beat: only these scenes, comma-separated) and putting it together from the chosen takes. start returns at once; ask again with action status until it has "
     "finished, then look at it with film_sheet. `fixes` closes the notes this render fixes. HyperFrames only: `quality`, `variables` for this render, "
     "`batch` for one video per row, `shape` for the same film in other shapes, only when the person asks for them.",
     S({"film": FILM, "action": {"type": "string", "enum": ["start", "status"]}, "beat": {"type": "string", "description": "One beat's id, or a run: first..last"},
        "scale": {"type": "number", "description": "0.5 (the default) for a draft, 1 for full size"}, "shape": {"type": "string", "description": "wide, tall, square, portrait, several with commas, or all"},
        "format": {"type": "string", "enum": ["mp4", "gif"], "description": "gif, only when the person asks for one: made from the finished video, no sound"},
        "resolution": {"type": "string", "description": "720p, 1080p or 4k where the film's size allows; a GIF is 360p, 480p (the default) or 720p"}, "note": {"type": "string", "description": "What changed in this render"},
        "fixes": {"type": "array", "items": STR, "description": "Ids of the notes this render fixes"},
        "quality": {"type": "string", "enum": ["draft", "looks", "delivery"], "description": "HyperFrames: draft (the default), looks, or delivery for the final"},
        "variables": {"type": "object", "description": "HyperFrames: values for the film's variables in this render"},
        "batch": {"type": "string", "description": "HyperFrames: a JSON file of variable rows in the project, one video per row (renders/<film>-batch-N/)"},
        "test": {"type": "boolean", "description": "A cut: only the first, middle and last frame of its Blender scenes (or beat's), to look at with film_sheet and to time them"},
        "assemble": {"type": "boolean", "description": "A cut: false renders the Blender scenes that changed and stops there"}}, ["film"])),
    ("film_voice", film_voice, "A film's voice-over, read with a voice service you are connected to (ElevenLabs or another). status: every line, script against what was recorded. "
     "lines: the changed lines (or the ones named) with the provider, the exact prompt and the voice to generate each with; read the prompt as written (for ElevenLabs it starts with the "
     "line before as a lead-in, and comes with voice_id and model_id). file: give it the reads you downloaded for one line, with the arguments the line's `then` names; each is levelled "
     "(the lead-in cut away when there is one) and becomes a take (the crisper plays). fit: once every line is in, put the reads in the film's sound; it says when each line is spoken and which run past their beat.",
     S({"film": FILM, "action": {"type": "string", "enum": ["status", "lines", "file", "fit"]},
        "lines": {"type": "array", "items": STR, "description": "lines: only these line ids (default: the ones whose script changed)"},
        "takes": {"type": "integer", "minimum": 1, "maximum": 4, "description": "lines: reads to make of each (default 2)"},
        "direction": {"type": "string", "description": "lines and file: a delivery direction, the same for both, e.g. \"crisp, clear\""},
        "line": {"type": "string", "description": "file: the line's id"},
        "files": {"type": "array", "items": STR, "description": "file: the downloaded reads, absolute paths. Sound files only (mp3, wav, m4a, ogg, flac, aiff)"},
        "plain": {"type": "boolean", "description": "file: the reads are the line alone, with no lead-in to cut"},
        "source": {"type": "string", "description": "file: where the reads came from when it isn't the project's voice provider: a service's name, or \"recording\""}}, ["film"])),
    ("make_list", make_list, "What each kind of generated media can be made with here, in the order they are tried (a service Spliced calls, your own connector, "
     "a tool on this machine, a file the person brings), and why one isn't ready. Kinds: voice, music, effect (a sound effect), image, video, 3d.",
     S({"kind": {"type": "string", "enum": MAKE_KINDS}})),
    ("make", make_tool, "The one way to get a voice-over, music, a sound effect, a picture, a video clip or a 3D model: Spliced makes it with the first service "
     "that is ready (or `provider`) and files it in the film's folder with what made it. Use dry_run first to see the provider and the estimate. "
     "A call above the project's ceiling, or one whose price is unknown, is refused: ask the person, and set go_ahead only with their yes. "
     "When no service is ready it makes nothing and says the choices: make it with your own connector and file it with make_file, or ask "
     "the person for a file. Never use stock footage in place of what was asked for.",
     S({"kind": {"type": "string", "enum": MAKE_KINDS}, "prompt": {"type": "string", "description": "What to make, in words (for voice: the exact words to read)"},
        "film": FILM, "provider": {"type": "string", "description": "A provider's id, as make_list shows them (default: the first service that is ready)"},
        "name": {"type": "string", "description": "A name for the file (default: from the prompt)"}, "model": STR,
        "voice": {"type": "string", "description": "voice: the voice's id (default: the project's)"},
        "seconds": {"type": "number", "description": "music and effect: how long"}, "size": {"type": "string", "description": "image: WIDTHxHEIGHT"},
        "seed": INT, "instrumental": {"type": "boolean", "description": "music: no vocals"},
        "dry_run": {"type": "boolean", "description": "Only say the provider, the estimate and whether it would be refused"},
        "go_ahead": {"type": "boolean", "description": "Only once the person has said yes to this cost"}}, ["kind", "prompt"])),
    ("make_file", make_file, "File media you made with your own connector (from: the service's name), or a file the person brings (no from), into the film's "
     "folder with what made it: model, prompt, seed, licence and what it cost, as the service said. A 3D model is checked as it is filed.",
     S({"kind": {"type": "string", "enum": MAKE_KINDS}, "file": {"type": "string", "description": "The file, an absolute path"}, "film": FILM,
        "from": {"type": "string", "description": "The service your connector used (leave out for the person's own file)"},
        "name": STR, "prompt": STR, "model": STR, "seed": INT, "licence": {"type": "string", "description": "The terms it comes under"},
        "licence_url": STR, "cost": {"type": "number", "description": "What it cost in US dollars, as the service said"}}, ["kind", "file"])),
    ("reference_add", reference_add, "Queue reference films to add to the library from links (YouTube, Vimeo, X, LinkedIn) or file paths. Spliced downloads and analyses them; follow with imports to see progress.",
     S({"links": {"type": "array", "items": STR}, "name": {"type": "string", "description": "For one link: its slug, kebab-case brand-what"},
        "breakdown": {"type": "boolean", "description": "false: download and analyse only"}}, ["links"])),
    ("reference_remove", reference_remove, "Take a reference film out of the library, with all its scenes: its file, breakdown, stills and notes. "
     "With confirm false it changes nothing and says what would go and where its scenes are still used (boards, films, moments, profiles): tell the "
     "person. With confirm true Spliced asks them, on a card in the app, and removes it only after their click. Nothing that uses it is changed, and the film is kept to put back (reference_restore).",
     S({"film": {"type": "string", "description": "The reference film's slug, as library_search shows it before the /"},
        "confirm": {"type": "boolean", "description": "true asks the person, in Spliced. false only says what would go"}}, ["film", "confirm"])),
    ("reference_restore", reference_restore, "Put back a reference film removed from the library (the newest removal of it), with its scenes.",
     S({"film": {"type": "string", "description": "The removed film's slug"}}, ["film"])),
    ("trash", trash_tool, "What was deleted in this project and can be put back (films, storyboards, collections, uploads, reference films, profiles, skills), or was replaced by a plug-in, "
     "newest first, with the id, size, and when and by whom. Emptying it is the person's own, in the app's Settings.", S()),
    ("trash_restore", trash_restore, "Put something deleted back where it was. A film brings its storyboard and its places in collections along. It never writes over "
     "anything: when its name is taken again it says so. A replaced file is swapped with the one there now, which goes to the trash.",
     S({"what": {"type": "string", "description": "Its id in the trash, or its name (the newest of that name)"}}, ["what"])),
    ("film_kit", film_kit, "The film kit in the project's remotion/ folder (the motion library, specimens, craft and sound docs, UI sounds). status: installed and current? "
     "install / update: put this Spliced's kit in (files changed by hand are left alone and listed) and start installing its packages "
     "(Remotion, React, three.js) in the background; status says when they are in. starter: add the example films, to read, render and borrow from. "
     "film: a HyperFrames film written as code (spliced film kit): its folder, the kit in its kit/ (motion from the profile, 3D, the look), a first beat "
     "and STORYBOARD.md (with board: one beat per beat of that board, each paired with the scene it borrows); on a film that has it, the kit and the profile brought up to date.",
     S({"action": {"type": "string", "enum": ["status", "install", "update", "starter", "film"]},
        "film": {"type": "string", "description": "starter: just this example film. film: the HyperFrames film to start in code, or bring up to date"},
        "profile": {"type": "string", "description": "film: the profile a new film is made in"}, "format": {"type": "string", "description": "film: WIDTHxHEIGHT of a new film"},
        "board": {"type": "string", "description": "film: start the new film from this board, its beats paired with the scenes they borrow"},
        "all": {"type": "boolean", "description": "film: bring every HyperFrames film written as code up to date"}})),
    ("film_model", film_model, "3D models for films (a .glb exported from Blender, under remotion/public/). With no file: the project's models, their parts and clips. "
     "With a file: its parts by name (for <Model screen={{mesh}}>), its animation clips and their seconds (for clip and t), its size, and what would fail to load "
     "or render slowly, with the fix in Blender. Read this instead of opening a model file; remotion/docs/THREE.md says how a film shows one.",
     S({"file": {"type": "string", "description": "The model: a path on this machine, in the project, or under remotion/public/ as <Model src> names it"},
        "json": {"type": "boolean", "description": "Everything as JSON"}})),
    ("import_folder", import_folder, "Bring a folder of pictures, GIFs and videos the person already has into the library. Without `go` it only looks: how many of each, "
     "and what reading them will ask of you. Tell the person that count and bring it in (`go`: true) once they agree. Pictures and short videos become uploads to read "
     "(uploads pending), longer videos become films to break down (imports next). What is already in the library is skipped, so running it again takes only what is new.",
     S({"folder": {"type": "string", "description": "A folder on this machine: an absolute path, or one starting with ~"}, "go": {"type": "boolean", "description": "true: bring it in. Leave out to look first"},
        "clip_under": {"type": "number", "description": "Videos up to this many seconds are clips, longer ones films (default 15)"},
        "reading": {"type": "boolean", "description": "false: bring the files in but queue no reading"}}, ["folder"])),
    ("imports", imports, "The import queue. list: every job and its step. next: the job waiting for you to break down, with exactly what to do. done: you finished that reading, hand it back. cancel: stop one.",
     S({"action": {"type": "string", "enum": ["list", "next", "done", "cancel"]}, "id": STR, "renamed_to": {"type": "string", "description": "done: the film's new slug, if you renamed it"}}, ["action"])),
    ("uploads", uploads, "Uploaded images, GIFs and clips. pending: the ones not read yet, with the file to look at for each. set: store your reading of one (tags are checked against the taxonomy).",
     S({"action": {"type": "string", "enum": ["pending", "list", "set"]}, "id": STR, "analysis": {"type": "object"}}, ["action"])),
    ("agents_context", agents_context, "What a Claude Code session opened in this project loads (MCP servers by where they come from, claude.ai connectors, plugins, skills, "
     "the instruction files read on every call) and the steps that slim it. Names and counts only; it changes nothing.", S()),
    ("library_build", library_build, "Rebuild the library after a breakdown changed (scene strips, pages, the app's index), or with check_only just validate: every tag in the taxonomy, no gaps between scenes, no broken references.",
     S({"check_only": BOOL})),
]


# What each tool may do, said to the agent's app as MCP annotations (tools/list). An app asks the person before a call
# it can't tell is harmless: without these, a chat app asked before every search. A tool that reads or writes by
# its `action` (profile, folders, imports, a render's status) counts as a write.
READ_ONLY = {"make_list", "project_info", "library_search", "library_scene", "board_read", "collection_read", "film_status", "film_context",
             "film_check", "film_guide", "film_plan", "film_notes", "film_sheet", "film_model", "agents_context", "trash"}
ADDS_ONLY = {"make", "make_file", "show_in_app", "film_new", "film_start", "film_look", "film_finish", "film_render", "reference_add", "reference_restore", "trash_restore", "import_folder", "library_build"}  # changes nothing already there
ONLINE = {"reference_add", "profile", "film_kit", "make"}   # may reach the web: downloads, a website read, packages installed


def annotations(name):
    ro = name in READ_ONLY
    return {"title": name.replace("_", " ").capitalize(), "readOnlyHint": ro, "destructiveHint": not ro and name not in ADDS_ONLY,
            "idempotentHint": ro, "openWorldHint": name in ONLINE}


def _plugin_tool(spec):
    """An installed plug-in's tool (plugins.mcp_tools): the `spliced` command its function names, run like every other."""
    def call(a):
        try:
            argv = [str(x) for x in spec["command"](a)]
        except ValueError as e:
            raise Bad(str(e)) from None
        if not argv:
            raise Bad("that call names no command")
        ok, out = run(*argv, timeout=int(spec.get("timeout") or 180))
        return text(ok, out + ("\n\n" + spec["after"] if spec.get("after") else ""))
    return call


NO_PRICES = {   # the tools that speak of cost, where a plug-in says prices aren't said here (plugins.allows("prices"))
    "make": (("Use dry_run first to see the provider and the estimate. "
              "A call above the project's ceiling, or one whose price is unknown, is refused: ask the person, and set go_ahead only with their yes. ", ""),),
    "make_file": ((", licence and what it cost, as the service said.", " and licence."),),
}


def _without_prices(tools):
    """`make` and `make_file` with nothing about cost: no words on it, and no arguments for it."""
    import plugins
    if plugins.allows("prices"):
        return tools
    out = []
    for name, fn, said, schema in tools:
        if name in NO_PRICES:
            for words, instead in NO_PRICES[name]:
                said = said.replace(words, instead)
            props = {k: v for k, v in schema["properties"].items() if k not in ("go_ahead", "cost")}
            if "dry_run" in props:
                props["dry_run"] = {"type": "boolean", "description": "Only say the provider and whether it would be refused"}
            schema = {**schema, "properties": props}
        out.append((name, fn, said, schema))
    return out


def _with_plugins(tools):
    import plugins
    return tools + [(n, _plugin_tool(spec), d, s) for n, d, s, spec in plugins.mcp_tools(taken={t[0] for t in tools})]


OURS = {t[0] for t in TOOLS}   # a plug-in's tools carry no annotations: the app asks before each, as for any write
TOOLS = _with_plugins(_without_prices(TOOLS))
BY_NAME = {name: fn for name, fn, _, _ in TOOLS}


def handle(msg):
    """One JSON-RPC message in, its reply out (None for a notification)."""
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if method == "initialize":
        asked = params.get("protocolVersion")
        result = {"protocolVersion": asked if asked in VERSIONS else VERSIONS[0], "capabilities": {"tools": {}},
                  "serverInfo": {"name": "spliced", "title": "Spliced", "version": "0.0.1"}, "instructions": INSTRUCTIONS}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [{"name": n, "description": d, "inputSchema": s, **({"annotations": annotations(n)} if n in OURS else {})} for n, _, d, s in TOOLS]}
    elif method == "tools/call":
        fn = BY_NAME.get(params.get("name"))
        if not fn:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"no tool called {params.get('name')!r}"}}
        try:
            result = fn(params.get("arguments") or {})
        except Bad as e:
            result = text(False, str(e))
        except Exception as e:  # noqa: BLE001  (a tool that breaks tells the agent so; the server stays up)
            result = text(False, f"{type(e).__name__}: {e}")
    elif mid is None:
        return None  # a notification (initialized, cancelled): nothing to answer
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}
    return None if mid is None else {"jsonrpc": "2.0", "id": mid, "result": result}


def _nested(line):
    """How deep the JSON in a line goes, counted without reading it as JSON: its strings taken out, then its brackets."""
    deep = most = 0
    for c in re.findall(r"[\[\]{}]", re.sub(r'"[^"]*"', "", re.sub(r"\\.", "", line))):
        deep += 1 if c in "[{" else -1
        most = max(most, deep)
    return most


def main():
    out = sys.stdout
    sys.stdout = sys.stderr  # nothing but protocol messages may reach the real stdout
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            if _nested(line) > 100:
                raise ValueError
            reply = handle(json.loads(line))
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "that line is not JSON, or is nested too deep"}}
        if reply is not None:
            out.write(json.dumps(reply, ensure_ascii=False) + "\n")
            out.flush()


if __name__ == "__main__":
    main()

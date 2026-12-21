"""Skills a person adds to a project: from a file, from GitHub, from skills.sh, or from a folder on this computer,
and the ones their AI writes with them. Settings, Skills is where they are seen (`web/skills.js`, `/api/skills`).

A skill is a folder in the project's .claude/skills/ with a SKILL.md (a `name` and a `description` at its top, then
what the agent follows). Spliced's own skills are skillset.py's: this module never writes one of their names, and
never removes one.

Nothing from outside goes straight into the project. It is staged first, in .cache/skills-staging/<token>/: an
archive is unpacked there (never a path that leaves the folder, never a link, within a size), a repository is read
there, a folder is copied there. The page then shows what it is, its files and the scripts it brings, with a word on
trust, and only Install copies the chosen skills in. Where each came from is written in .claude/skills/.sources.json.
A skill that is removed, or replaced by a new copy, goes to the project's trash first, so nothing a person
had is lost.

Online only when the person asks: a GitHub download (codeload.github.com, kept ten minutes), a skills.sh search.
Standard library only, and no project module: everything takes the project's folder.
"""
import hashlib, io, json, os, re, secrets, shutil, stat, time, urllib.error, urllib.parse, urllib.request, zipfile

import paths
import skillset

NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
MAX_ARCHIVE = 100 * 1024 * 1024   # an upload or a repository's zip
MAX_SKILL = 25 * 1024 * 1024      # one skill, unpacked
MAX_FILES = 400                   # files in one skill
STAGE_TTL = 3600                  # a staged source is kept an hour
ZIP_TTL = 600                     # a repository's zip, ten minutes
SEARCH_URL = "https://skills.sh/api/search?q={q}"
SITE = "https://skills.sh"
AGENT = "Spliced"
# Files a skill can bring that its AI may run: said before it is installed
SCRIPT = re.compile(r"\.(py|sh|bash|zsh|fish|js|mjs|cjs|ts|tsx|rb|pl|php|ps1|bat|cmd|command|applescript|scpt|exe|bin|jar|go|rs|swift|lua)$", re.I)
SKIP = {"__MACOSX", ".DS_Store", ".git", "node_modules", "__pycache__"}
# Where skills live on a person's computer: [(folder under home, what it is called)]
LOCAL = [(".claude/skills", "Claude Code"), (".agents/skills", "Your agents"), (".codex/skills", "Codex"),
         (".cursor/skills", "Cursor"), (".config/opencode/skills", "OpenCode")]


class Refused(ValueError):
    """Something a person asked for that can't be done, said in a sentence."""


# ---------- reading a skill ----------

def front(text):
    """The `name` and `description` at the top of a SKILL.md (YAML front matter, read plainly): {} when it has none."""
    if not text.startswith("---"):
        return {}
    lines, out, key = text.splitlines()[1:], {}, None
    for line in lines:
        if line.strip() == "---":
            break
        m = re.match(r"^([A-Za-z_][\w-]*):(.*)$", line)   # (no \s* before .*: that runs slow on a long line of spaces)
        if m:
            key, v = m.group(1).lower(), m.group(2).strip()
            out[key] = "" if v in (">", "|", ">-", "|-") else v.strip("'\"")
        elif key and line.startswith((" ", "\t")):   # a folded or multi-line value
            out[key] = (out[key] + " " + line.strip()).strip()
    return {k: v for k, v in out.items() if isinstance(v, str)}


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")[:64].strip("-")
    return s if NAME.match(s) else ""


UPPER = {"ai", "ui", "ux", "hf", "seo", "api", "cli", "mcp", "css", "html", "js", "ts", "pr", "qa", "pdf", "svg", "3d", "sql", "url", "ios"}


def title(name):
    """A skill's name for people: make-film-hf is Make Film HF."""
    return " ".join(w.upper() if w in UPPER else w[:1].upper() + w[1:] for w in str(name).split("-") if w) or name


def _read(p, limit=200_000):
    try:
        with open(p, "rb") as f:
            return f.read(limit).decode("utf-8", "replace")
    except OSError:
        return ""


def _files(folder):
    """[(rel, size)] of a skill's folder: no dot names, no links."""
    out = []
    for d, dirs, files in os.walk(folder):
        dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x not in SKIP and not os.path.islink(os.path.join(d, x)))
        for f in sorted(files):
            p = os.path.join(d, f)
            if f.startswith(".") or os.path.islink(p):
                continue
            try:
                out.append((os.path.relpath(p, folder).replace(os.sep, "/"), os.path.getsize(p)))
            except OSError:
                pass
    return out


def scripts_of(files, folder=None):
    """The files of a skill an AI could run: code by its name, or marked executable."""
    out = []
    for rel, _ in files:
        runs = bool(SCRIPT.search(rel))
        if not runs and folder:
            try:
                runs = bool(os.stat(os.path.join(folder, rel)).st_mode & 0o111)
            except OSError:
                pass
        if runs:
            out.append(rel)
    return out


def describe(folder, name=None):
    """What a skill's folder is: {name, title, description, files, size, scripts}."""
    meta = front(_read(os.path.join(folder, "SKILL.md"), 64_000))
    if name is None:
        name = slug(meta.get("name")) or slug(os.path.basename(folder))
    files = _files(folder)
    return {"name": name, "title": title(name), "description": meta.get("description", "")[:600],
            "files": [r for r, _ in files][:200], "count": len(files), "size": sum(s for _, s in files),
            "scripts": scripts_of(files, folder)}


# ---------- the project's skills ----------

def _dir(project):
    return os.path.join(project, ".claude", "skills")


def _shipped():
    return {rel.split("/", 1)[0] for rel in skillset.shipped()}


def _sources(project):
    try:
        with open(os.path.join(_dir(project), ".sources.json")) as f:
            d = json.load(f).get("skills")
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError, AttributeError):
        return {}


def _write_sources(project, d):
    os.makedirs(_dir(project), exist_ok=True)
    path = os.path.join(_dir(project), ".sources.json")
    try:
        paths.to_change(path, lambda d: isinstance(d.get("skills"), dict))
    except paths.Unreadable as e:   # (it only says where a skill came from: the skill is in, and the file stays as it is)
        return paths.odd(".claude/skills/.sources.json", str(e))
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump({"_note": "Where each skill here came from, for Settings, Skills. Spliced writes it when it installs one.",
                   "skills": {k: d[k] for k in sorted(d)}}, f, indent=1)
        f.write("\n")
    os.replace(tmp, path)


def listing(project):
    """Every skill in the project, and Spliced's own even when missing: [{name, title, description, builtin, state,
    source: {kind, label, url}, count, scripts, added}], Spliced's own first, then by name."""
    ours, src, out = _shipped(), _sources(project), []
    states = skillset.status(project) if ours else {}
    root = _dir(project)
    names = set(ours)
    if os.path.isdir(root):
        names |= {n for n in os.listdir(root) if not n.startswith(".") and os.path.isfile(os.path.join(root, n, "SKILL.md")) and paths.is_id(n, ".claude/skills")}
    for n in names:
        folder, builtin = os.path.join(root, n), n in ours
        here = os.path.isfile(os.path.join(folder, "SKILL.md"))
        if builtin and not here:
            d = describe(os.path.join(skillset.SKILLS, n), n)
        else:
            d = describe(folder, n)
        rec = src.get(n) if isinstance(src.get(n), dict) else {}
        source = {"kind": "spliced", "label": "Spliced"} if builtin else {
            "kind": rec.get("kind") or "here", "label": rec.get("label") or "Added in this workspace", "url": rec.get("url") or ""}
        try:
            added = rec.get("at") or int(os.path.getmtime(os.path.join(folder, "SKILL.md")))
        except OSError:
            added = None
        out.append({**d, "files": d["files"][:40], "builtin": builtin, "installed": here,
                    "state": states.get(n, "current") if builtin else "current", "source": source, "added": added,
                    "path": f".claude/skills/{n}"})
    out.sort(key=lambda x: (not x["builtin"], x["name"]))
    return out


def detail(project, name):
    """One skill: what listing says, with its SKILL.md and every file."""
    if not NAME.match(name or ""):
        raise KeyError(name)
    one = next((x for x in listing(project) if x["name"] == name), None)
    if not one:
        raise KeyError(name)
    name = one["name"]   # the name as the folder has it, not as it was asked for
    folder = os.path.join(_dir(project), name) if one["installed"] else os.path.join(skillset.SKILLS, name)
    files = _files(folder)
    return {**one, "text": _read(os.path.join(folder, "SKILL.md")), "files": [{"path": r, "size": s} for r, s in files]}


def _put_away(project, name, by="someone"):
    """Move a skill of the project's out of the way, to the project's trash (trash.py): the entry it became."""
    import trash
    try:
        return trash.put("skill", name, title(name), [os.path.join(_dir(project), name)], {"source": _sources(project).get(name)}, by=by, root=project)
    except trash.Refused as e:
        raise Refused(str(e))


def remove(project, name, by="someone"):
    """Take a skill out of the project, to its trash. Spliced's own can't be: `spliced setup` would put them back, and
    the films need them."""
    if not NAME.match(name or ""):
        raise KeyError(name)
    if name in _shipped():
        raise Refused(f"{title(name)} is one of Spliced's own skills: your films need it")
    name = next((n for n in (os.listdir(_dir(project)) if os.path.isdir(_dir(project)) else []) if n == name), None)   # as the folder has it
    if not name or not os.path.isfile(os.path.join(_dir(project), name, "SKILL.md")):
        raise KeyError(name)
    e = _put_away(project, name, by)
    src = _sources(project)
    if src.pop(name, None) is not None:
        _write_sources(project, src)
    return {"name": name, "kept": e["kept"], "trash": e["id"]}


def untrash(e, state):
    """A removed skill put back (trash.restore). Refused when there is a skill of its name again."""
    import trash
    name, project = str(e["name"]), e["root"] or trash.paths.ROOT
    if not NAME.match(name):
        raise trash.Refused(f"{name!r} isn't a skill's name")
    if os.path.lexists(os.path.join(_dir(project), name)) and not trash.carrying_on(e):
        raise trash.Refused(f"there is a skill called {title(name)} again, so the removed one stays in the trash. Remove the new one first, then restore this one")
    trash.put_back(e)
    if e["data"].get("source") is not None:
        _write_sources(project, {**_sources(project), name: e["data"]["source"]})
    return {}


def restore_builtin(project):
    """Spliced's own skills put back, the way `spliced agents install` does it (skillset.install)."""
    done, saved = skillset.install(project)
    return {"done": [w for _, w in done if w != "current"], "kept": saved}


# ---------- staging what comes from outside ----------

def _stage_root(project):
    return os.path.join(project, ".cache", "skills-staging")


def _sweep(project):
    root, now = _stage_root(project), time.time()
    for n in os.listdir(root) if os.path.isdir(root) else []:
        p = os.path.join(root, n)
        try:
            if n != "zips" and now - os.path.getmtime(p) > STAGE_TTL:
                shutil.rmtree(p, ignore_errors=True)
        except OSError:
            pass


def _new_stage(project):
    _sweep(project)
    token = secrets.token_hex(8)
    d = os.path.join(_stage_root(project), token)
    os.makedirs(os.path.join(d, "src"))
    return token, d


def _unzip(data, into):
    """Unpack a zip into a folder: only plain files, only inside it, within MAX_ARCHIVE unpacked."""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise Refused("That isn't a zip file Spliced can open")
    total, base = 0, os.path.realpath(into)
    for info in z.infolist():
        name = info.filename.replace("\\", "/")
        segs = [s for s in name.split("/") if s]
        if info.is_dir() or not segs:
            continue
        if name.startswith("/") or any(s == ".." for s in segs) or ":" in segs[0]:
            raise Refused("That archive has a file that would land outside its folder, so it wasn't opened")
        if any(s in SKIP for s in segs):
            continue
        mode = info.external_attr >> 16
        if stat.S_ISLNK(mode):
            continue   # a link could point anywhere on this computer: left out
        total += info.file_size
        if total > MAX_ARCHIVE:
            raise Refused("That archive is too big to be skills (over 100 MB unpacked)")
        dst = os.path.realpath(os.path.join(into, *segs))
        if not dst.startswith(base + os.sep):
            raise Refused("That archive has a file that would land outside its folder, so it wasn't opened")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with z.open(info) as src, open(dst, "wb") as out:
            shutil.copyfileobj(src, out)
        if mode & 0o111:
            os.chmod(dst, 0o755)


def _found(src, under=""):
    """The skills in a staged folder: [(folder, where)], the outermost folder that holds a SKILL.md, never one inside
    another. `under` limits it to a path inside (a folder of a repository)."""
    top = os.path.join(src, *[s for s in under.split("/") if s]) if under else src
    if not os.path.isdir(top):
        raise Refused(f"There is no folder {under} in it")
    out = []
    for d, dirs, files in os.walk(top):
        dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x not in SKIP)
        if "SKILL.md" in files:
            out.append((d, os.path.relpath(d, src).replace(os.sep, "/")))
            dirs[:] = []
        elif os.path.relpath(d, top).count(os.sep) >= 6:
            dirs[:] = []
    return out


def _manifest(project, token, stage, source, under="", only=None):
    """Name each staged skill, check it, and write what the page shows (stage.json): {token, source, skills}."""
    ours, here, skills, seen = _shipped(), set(), [], set()
    if os.path.isdir(_dir(project)):
        here = {n for n in os.listdir(_dir(project)) if os.path.isfile(os.path.join(_dir(project), n, "SKILL.md"))}
    for folder, where in _found(os.path.join(stage, "src"), under):
        # (a SKILL.md at the very top: its folder is staging's own, so its name comes from it, or the file or repository)
        d = describe(folder, slug(front(_read(os.path.join(folder, "SKILL.md"), 64_000)).get("name")) or slug(source.get("hint"))
                     if where == "." else None)
        if only and only not in (d["name"], slug(os.path.basename(folder))):
            continue
        problem = ("It has no name: its SKILL.md needs a `name` at the top" if not d["name"]
                   else f"{d['name']} is the name of one of Spliced's own skills" if d["name"] in ours
                   else "It is too big for a skill (over 25 MB)" if d["size"] > MAX_SKILL
                   else f"It has more than {MAX_FILES} files" if d["count"] > MAX_FILES
                   else "Another skill in it has the same name" if d["name"] in seen else "")
        seen.add(d["name"])
        skills.append({**d, "where": where, "exists": d["name"] in here, "problem": problem})
    if not skills:
        raise Refused(f"There is no skill named {only} in it" if only else
                      "There is no skill in it: a skill is a folder with a SKILL.md")
    out = {"token": token, "source": {k: source.get(k, "") for k in ("kind", "label", "url")}, "skills": skills}
    with open(os.path.join(stage, "stage.json"), "w") as f:
        json.dump(out, f)
    return out


def stage_file(project, data, filename):
    """A file the person brought: a .zip or .skill (an archive of one or more skill folders), or a SKILL.md alone."""
    filename = os.path.basename(str(filename or "skill"))
    if len(data) > MAX_ARCHIVE:
        raise Refused("That file is too big to be a skill (over 100 MB)")
    token, stage = _new_stage(project)
    try:
        if filename.lower().endswith((".zip", ".skill")):
            _unzip(data, os.path.join(stage, "src"))
        elif filename.lower().endswith(".md"):
            text = data.decode("utf-8", "replace")
            name = slug(front(text).get("name"))
            if not name:
                raise Refused("That SKILL.md has no name: its top needs `name:` and `description:`")
            os.makedirs(os.path.join(stage, "src", name))
            with open(os.path.join(stage, "src", name, "SKILL.md"), "w", encoding="utf-8") as f:
                f.write(text)
        else:
            raise Refused("Bring a .zip, a .skill or a SKILL.md")
        return _manifest(project, token, stage, {"kind": "file", "label": filename, "hint": os.path.splitext(filename)[0]})
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise


GITHUB = re.compile(r"^(?:https?://)?(?:www\.)?github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?(?:/(?:tree|blob)/([^/]+)(/.*)?)?/?$")
SHORT = re.compile(r"^([\w.-]+)/([\w.-]+)((?:/[\w.-]+)*)/?$")
SKILLS_SH = re.compile(r"^(?:https?://)?(?:www\.)?skills\.sh/([\w.-]+)/([\w.-]+)(?:/([\w.:-]+))?/?$")


def parse_github(spec):
    """(owner, repo, ref or "", path inside or "", skill or None) from what a person pasted: owner/repo,
    owner/repo/folder, a github.com link (to a folder or a SKILL.md too), or a skills.sh page."""
    s = str(spec or "").strip()
    m = SKILLS_SH.match(s)
    if m:
        return m.group(1), m.group(2), "", "", m.group(3)
    m = GITHUB.match(s)
    if m:
        path = (m.group(4) or "").strip("/")
        if path.endswith("SKILL.md"):
            path = path[: -len("SKILL.md")].strip("/")
        return m.group(1), m.group(2), m.group(3) or "", path, None
    m = SHORT.match(s)
    if m and not s.startswith(("http", ".", "/")):
        return m.group(1), m.group(2), "", (m.group(3) or "").strip("/"), None
    raise Refused("Paste a GitHub repository (owner/repo) or a link to one, or to a folder in one")


def _get(url, limit, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read(limit + 1)
    except urllib.error.HTTPError as e:
        raise Refused("GitHub has no such repository, or it is private" if e.code == 404 and "github" in url
                      else f"{urllib.parse.urlsplit(url).netloc} said {e.code}")
    except (urllib.error.URLError, OSError) as e:
        raise Refused(f"Couldn't reach {urllib.parse.urlsplit(url).netloc}: is this computer online?") from e
    if len(data) > limit:
        raise Refused("That repository is too big to download for its skills (over 100 MB)")
    return data


def fetch_zip(project, owner, repo, ref=""):
    """A repository's files as a zip, from GitHub, kept ten minutes in .cache/skills-staging/zips/."""
    key = hashlib.sha256(f"{owner}/{repo}@{ref}".lower().encode()).hexdigest()[:20]
    p = os.path.join(_stage_root(project), "zips", key + ".zip")
    try:
        if time.time() - os.path.getmtime(p) < ZIP_TTL:
            with open(p, "rb") as f:
                return f.read()
    except OSError:
        pass
    url = f"https://codeload.github.com/{owner}/{repo}/zip/{urllib.parse.quote(ref, safe='') if ref else 'HEAD'}"
    data = _get(url, MAX_ARCHIVE, timeout=60)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "wb") as f:
        f.write(data)
    os.replace(p + ".tmp", p)
    return data


def stage_github(project, spec, skill=None):
    """A repository on GitHub (or a folder in one, or one skill of it, as skills.sh names them), read for its skills."""
    owner, repo, ref, path, only = parse_github(spec)
    only = slug(skill or only) or None
    data = fetch_zip(project, owner, repo, ref)
    token, stage = _new_stage(project)
    try:
        tmp = os.path.join(stage, "zip")
        _unzip(data, tmp)
        top = [n for n in os.listdir(tmp)]   # GitHub puts everything in one folder, <repo>-<ref>
        os.rmdir(os.path.join(stage, "src"))
        shutil.move(os.path.join(tmp, top[0]) if len(top) == 1 else tmp, os.path.join(stage, "src"))
        shutil.rmtree(tmp, ignore_errors=True)
        url = f"https://github.com/{owner}/{repo}" + (f"/tree/{ref or 'HEAD'}/{path}" if path else "")
        kind = "skills.sh" if SKILLS_SH.match(str(spec).strip()) else "github"
        return _manifest(project, token, stage, {"kind": kind, "label": f"{owner}/{repo}", "url": url, "hint": repo}, path, only)
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def find_local(project, home=None, others=None):
    """Skills already on this computer: in the folders agents keep them (~/.claude/skills and the like), Claude Code's
    plug-ins, and this person's other Spliced workspaces. [{path, name, title, description, where, exists}], one per
    skill (the first place it was found), never Spliced's own."""
    home = home or os.path.expanduser("~")
    ours = _shipped()
    here = {x["name"] for x in listing(project) if x["installed"]}
    places = [(os.path.join(home, *rel.split("/")), label) for rel, label in LOCAL]
    plug = os.path.join(home, ".claude", "plugins")
    for d, dirs, _ in os.walk(plug) if os.path.isdir(plug) else []:
        dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x not in SKIP and "~" not in x)
        if os.path.basename(d) == "skills":
            places.append((d, "Claude Code plug-ins"))
            dirs[:] = []
        elif os.path.relpath(d, plug).count(os.sep) >= 5:
            dirs[:] = []
    for root, name in others if others is not None else _other_workspaces(project):
        places.append((os.path.join(root, ".claude", "skills"), f"Workspace {name}"))
    out, seen = [], set()
    for folder, label in places:
        try:
            names = sorted(os.listdir(folder))
        except OSError:
            continue
        for n in names:
            p = os.path.join(folder, n)
            if n.startswith(".") or not os.path.isfile(os.path.join(p, "SKILL.md")):
                continue
            d = describe(p)
            if not d["name"] or d["name"] in ours or d["name"] in seen:
                continue
            seen.add(d["name"])
            out.append({"path": os.path.realpath(p), "name": d["name"], "title": d["title"], "description": d["description"],
                        "where": label, "exists": d["name"] in here, "scripts": d["scripts"]})
    return out


def _other_workspaces(project):
    try:
        import projects
        return [(p["root"], p["name"]) for p in projects.recent() if os.path.realpath(p["root"]) != os.path.realpath(project)]
    except Exception:   # (no projects noted on this machine, or the module can't be loaded here)
        return []


def stage_folder(project, folder, home=None, others=None):
    """A skill find_local found, copied into staging. Only a folder it found: a page can't name any folder at all."""
    asked = os.path.realpath(str(folder or ""))
    hit = next((x for x in find_local(project, home, others) if x["path"] == asked), None)
    if not hit:
        raise Refused("That folder isn't one of the skills found on this computer")
    real = hit["path"]   # the folder as Spliced found it, never as it was asked for
    token, stage = _new_stage(project)
    try:
        dst = os.path.join(stage, "src", hit["name"])
        total = 0
        for rel, size in _files(real):
            total += size
            if total > MAX_SKILL:
                raise Refused("It is too big for a skill (over 25 MB)")
            os.makedirs(os.path.dirname(os.path.join(dst, rel)), exist_ok=True)
            shutil.copy2(os.path.join(real, rel), os.path.join(dst, rel))
        return _manifest(project, token, stage, {"kind": "computer", "label": hit["where"], "url": ""})
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def install(project, token, names, replace=False):
    """Copy staged skills into the project. A skill of the same name already here is left unless `replace`; then it is
    kept in the project's trash first. Returns {installed: [names], skipped: [{name, why}]}."""
    if not re.fullmatch(r"[0-9a-f]{16}", str(token or "")):
        raise Refused("Nothing is waiting to be installed: try again")
    root = _stage_root(project)
    token = next((t for t in (os.listdir(root) if os.path.isdir(root) else []) if t == token), None)   # one Spliced made
    if not token:
        raise Refused("That was a while ago: bring the skill again")
    stage = os.path.join(root, token)
    try:
        with open(os.path.join(stage, "stage.json")) as f:
            st = json.load(f)
    except (OSError, ValueError):
        raise Refused("That was a while ago: bring the skill again")
    want = {str(n) for n in names or []}
    src, done, skipped = _sources(project), [], []
    for sk in st["skills"]:
        n = sk["name"]
        if n not in want:
            continue
        if sk["problem"]:
            skipped.append({"name": n, "why": sk["problem"]})
            continue
        dst = os.path.join(_dir(project), n)
        if os.path.exists(dst):
            if not replace:
                skipped.append({"name": n, "why": "A skill of that name is already here"})
                continue
            _put_away(project, n)
        os.makedirs(_dir(project), exist_ok=True)
        folder = os.path.join(stage, "src", *[s for s in sk["where"].split("/") if s and s != "."])
        shutil.copytree(folder, dst, symlinks=False, ignore=shutil.ignore_patterns(".*", *SKIP))
        url = st["source"].get("url") or ""
        if st["source"]["kind"] in ("github", "skills.sh") and sk["where"] not in (".", ""):
            base = re.sub(r"/tree/.*$", "", url)
            url = f"{base}/tree/HEAD/{sk['where']}"
        src[n] = {"kind": st["source"]["kind"], "label": st["source"]["label"], "url": url, "at": int(time.time())}
        done.append(n)
    if done:
        _write_sources(project, src)
    return {"installed": done, "skipped": skipped}


def note_made(project, name, label="Made with your AI"):
    """Say where a skill came from when it was written here (an agent, or the person)."""
    src = _sources(project)
    src[name] = {"kind": "made", "label": label, "url": "", "at": int(time.time())}
    _write_sources(project, src)


# ---------- skills.sh ----------

def search(q, limit=30):
    """Skills on skills.sh that match the words: [{id, name, title, repo, skill, installs, url}]. Its listing is
    anyone's: what comes back is only what that site says."""
    q = str(q or "").strip()[:100]
    if len(q) < 2:
        return []
    data = _get(SEARCH_URL.format(q=urllib.parse.quote(q)), 2_000_000, timeout=10)
    try:
        items = json.loads(data).get("skills") or []
    except (ValueError, AttributeError):
        raise Refused("skills.sh answered with something Spliced couldn't read")
    out = []
    for x in items[:limit]:
        repo, skill = str(x.get("source") or ""), str(x.get("skillId") or x.get("name") or "")
        if not SHORT.match(repo) or not skill:
            continue
        out.append({"id": f"{repo}/{skill}", "name": slug(skill) or skill, "title": title(slug(skill) or skill), "repo": repo,
                    "skill": skill, "installs": int(x.get("installs") or 0), "url": f"{SITE}/{repo}/{skill}"})
    return out

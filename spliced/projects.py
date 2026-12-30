"""The projects this person has opened, newest first: what lets one project's app offer the others. The app calls them
workspaces: Settings, Workspace lists these, and New workspace makes one in ~/Spliced (home(), place_for()).

  spliced projects                    the projects opened on this machine, and which are running now
  spliced projects check <folder>     whether that folder may be opened as a project here (or made one), and why not; --json
  spliced projects place <name>       the folder a new project of that name would get; --json {"folder"}

A project is noted when its app starts. The list is the person's, so it lives with their own settings
(~/.config/spliced/projects.json, or under XDG_CONFIG_HOME), never in Spliced's folders and never in a project.
A folder that is gone, or no longer a project, drops out by itself. (The Mac app keeps its own list of recent
projects for its menus; this one is what `spliced open` in a browser uses.)

Needs no project to be asked, and nothing but the standard library.
"""
import json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import locate, readfile, writefile

KEEP = 30
HERE = os.path.dirname(os.path.abspath(__file__))
NOBODY = ("This copy of Spliced looks after its projects itself, and the part of it that says which folders open didn't load. So nothing was opened, and nothing "
          "has been changed. Quit Spliced and open it again. If it says this again, install it again.")


def _file():
    home = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(home, "spliced", "projects.json")


def _read():
    try:
        with open(_file()) as f:
            d = json.load(f)
        return [x for x in d if isinstance(x, dict) and isinstance(x.get("root"), str)] if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def name_of(root):
    try:
        with open(os.path.join(root, locate.MARKER)) as f:
            return str(json.load(f).get("name") or "") or os.path.basename(root)
    except (OSError, ValueError, AttributeError):
        return os.path.basename(root)


def _sealed():
    """Whether this is the engine inside a Mac app that keeps its projects: SplicedKeepsProjects in its Info.plist, anything but a plain false."""
    res = os.path.dirname(os.path.dirname(HERE))   # <app>/Contents/Resources/engine/spliced
    if os.path.basename(res) != "Resources" or os.path.basename(os.path.dirname(res)) != "Contents":
        return False
    import plistlib
    try:
        with open(os.path.join(os.path.dirname(res), "Info.plist"), "rb") as f:
            return plistlib.load(f).get("SplicedKeepsProjects", False) is not False
    except (OSError, ValueError, AttributeError, plistlib.InvalidFileException):
        return False


def keeps():
    """Does this copy keep the projects itself, so that a folder opens only when a plug-in says yes? The Mac app says so to any engine it
    runs (SPLICED_KEEPS_PROJECTS), and the engine inside such an app knows by itself, whoever starts it. As Spliced comes: no."""
    return os.environ.get("SPLICED_KEEPS_PROJECTS", "").strip() not in ("", "0") or _sealed()


# Where a new workspace's folder goes when the person names it and nothing more (the switcher's New workspace): a
# workspace is a project, and its folder is Spliced's to keep, in ~/Spliced unless SPLICED_WORKSPACES says otherwise.
def library():
    """That folder as it is named, links on the way and all. A copy that keeps the projects has one place for them, whatever the setting says."""
    said = "" if keeps() else os.environ.get("SPLICED_WORKSPACES")
    if said:
        return os.path.abspath(os.path.expanduser(said))
    mine = os.path.expanduser("~")
    if os.name == "posix" and not os.environ.get("HOME", "/").startswith("/"):   # (a HOME that is no whole path would mean another place in each folder)
        import pwd
        mine = pwd.getpwuid(os.getuid()).pw_dir
    return os.path.abspath(os.path.join(mine, "Spliced"))


def home():
    return os.path.realpath(library())


def refusal(root=None, named=None, places=()):
    """Why a project isn't opened or made here where links may not lead out (bounds.why_not), or "": always "" as Spliced comes."""
    import bounds, plugins
    return "" if plugins.links_out() else bounds.why_not(root, named, library(), places)


def place_for(name):
    """A folder for a new workspace called `name`: ~/Spliced/<name>, or "<name> 2" and on when that is taken. ValueError
    for a name that can't be a folder's."""
    import plugins
    clean = plugins.plain(str(name or "").replace("/", " ").replace(":", " ")).lstrip(". ")[:60].strip()
    if not clean:
        raise ValueError("give the workspace a name")
    base = home()
    why = refusal(named=library())
    if why:
        raise ValueError(why)
    for n in range(1, 100):
        root = os.path.normpath(os.path.join(base, clean if n == 1 else f"{clean} {n}"))
        if not root.startswith(base + os.sep):   # a cleaned name can't leave ~/Spliced; held there all the same
            raise ValueError("give the workspace a plain name")
        if not os.path.lexists(root):   # (a link of that name is taken too, wherever it leads)
            return root
    raise ValueError(f"there are too many workspaces called {clean}")


def note(root):
    """This project was opened now. Never an error: a list that can't be written is only a shorter menu."""
    root = os.path.realpath(root)
    rows = [{"root": root, "opened": int(time.time())}] + [x for x in _read() if os.path.realpath(x["root"]) != root]
    try:
        os.makedirs(os.path.dirname(_file()), exist_ok=True)
        with writefile.writing(_file()) as f:
            json.dump(rows[:KEEP], f, indent=1)
    except OSError:
        pass


def _worktree(root):
    """(is it in a git worktree, the same project in the main checkout or None), read from git's own files: git isn't needed."""
    top = root
    while not os.path.lexists(os.path.join(top, ".git")):
        if os.path.dirname(top) == top:
            return False, None
        top = os.path.dirname(top)
    try:
        said = readfile.read_text(os.path.join(top, ".git")).strip()   # (a folder in an ordinary checkout: an OSError)
        kept = os.path.join(top, said.split(":", 1)[1].strip()) if said.startswith("gitdir:") else ""
    except (OSError, ValueError):
        return False, None
    if os.path.basename(os.path.dirname(kept)) != "worktrees":   # (a submodule's is in modules/)
        return False, None
    try:
        common = os.path.realpath(os.path.join(kept, readfile.read_text(os.path.join(kept, "commondir")).strip()))
    except (OSError, ValueError):
        return True, None
    main = os.path.normpath(os.path.join(os.path.dirname(common), os.path.relpath(root, top)))
    return True, main if os.path.isfile(os.path.join(main, locate.MARKER)) else None


def closed(root, named=None, new=False, places=()):
    """Why this folder isn't opened (or, `new`, made) as a project here: {"title", "said", "instead", "label"}, or None when it is. A
    plug-in's own answer first (may_open; in a copy that keeps the projects there has to be one), then the rule about links (refusal).
    As Spliced comes, any folder is."""
    import bounds, plugins
    if plugins.hooks("may_open"):
        named, real, lib = os.path.abspath(named or root), os.path.realpath(root), library()
        inside = real != os.path.realpath(lib) and bounds.within(real, os.path.realpath(lib))
        link = bounds.way(named) or (bounds.way(lib) if inside else None)
        tree, main_ = _worktree(real)
        no = plugins.may_open({"folder": named, "root": real, "new": bool(new), "library": lib, "library_root": os.path.realpath(lib), "in_library": inside, "worktree": tree, "main": main_,
                               "link": {"at": link[0], "to": link[1]} if link else None})
        if no:
            return no
    elif keeps():
        return {"title": "", "said": NOBODY, "instead": None, "label": ""}
    why = refusal(os.path.realpath(root), named or root, places)
    return {"title": "", "said": plugins.plain(why), "instead": None, "label": ""} if why else None


def check(folder):
    """What the Mac app asks before it opens a folder: the project it is (or is in), or that it would be a new one, and whether it may."""
    named = os.path.abspath(os.path.expanduser(folder))
    at = named
    while not os.path.isfile(os.path.join(at, locate.MARKER)) and os.path.dirname(at) != at:
        at = os.path.dirname(at)
    new = not os.path.isfile(os.path.join(at, locate.MARKER))
    at = named if new else at
    no = closed(at, at, new)
    return {"ok": not no, "folder": at, "new": new, **(no or {})}


def running(root, unsure=False):
    """Where this project's app is served right now ({port, url, pid}), or None. Its server wrote .cache/server.json.
    unsure: also when the system won't say whether it runs, as inside an agent's sandbox (for a caller that then asks the app itself)."""
    try:
        info = readfile.read_json(os.path.join(root, ".cache", "server.json"))
        try:
            os.kill(int(info["pid"]), 0)
        except PermissionError:
            if not unsure:
                return None
        return info if os.path.realpath(str(info.get("root") or "")) == os.path.realpath(root) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def recent():
    """[{root, name, opened, url}]: every noted folder that is still a project, newest first; url when it is running."""
    out = []
    for x in _read():
        root = x["root"]
        if os.path.isfile(os.path.join(root, locate.MARKER)):
            live = running(root)
            out.append({"root": root, "name": name_of(root), "opened": x.get("opened"), "url": live["url"] if live else None})
    return out


def main():
    args, as_json = sys.argv[1:], "--json" in sys.argv[1:]
    if as_json:   # one of them is the flag: the last, so a project may be called --json
        del args[len(args) - 1 - args[::-1].index("--json")]
    if args and args[0] in ("check", "place"):
        if len(args) != 2:
            sys.exit(f"spliced projects {args[0]}: name one {'folder' if args[0] == 'check' else 'project'}")
        try:
            got = check(args[1]) if args[0] == "check" else {"folder": place_for(args[1])}
            no = closed(got["folder"], new=True) if args[0] == "place" else None   # (asked before anything is made there)
            if no:
                got = {"error": no["said"]}
        except ValueError as e:
            got = {"error": str(e)}
        if as_json:
            return print(json.dumps(got))
        if got.get("error") or got.get("said"):
            sys.exit(f"Spliced: {got.get('error') or got['said']}")
        return print(got["folder"])
    if args:
        sys.exit(f"spliced projects: no {args[0]!r} here. It is `spliced projects`, or with check <folder>, place <name>")
    rows = recent()
    if as_json:
        return print(json.dumps(rows, indent=1))
    if not rows:
        return print("No project has been opened on this machine yet. Start one with: spliced setup <folder>")
    w = max(len(r["name"]) for r in rows)
    for r in rows:
        print(f"{r['name']:<{w}}  {r['root']}" + (f"   running at {r['url']}" if r["url"] else ""))


if __name__ == "__main__":
    main()

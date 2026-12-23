"""The projects this person has opened, newest first: what lets one project's app offer the others. The app calls them
workspaces: Settings, Workspace lists these, and New workspace makes one in ~/Spliced (home(), place_for()).

  spliced projects          the projects opened on this machine, and which are running now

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


# Where a new workspace's folder goes when the person names it and nothing more (the switcher's New workspace): a
# workspace is a project, and its folder is Spliced's to keep, in ~/Spliced unless SPLICED_WORKSPACES says otherwise.
def library():
    """That folder as it is named, links on the way and all."""
    return os.path.abspath(os.path.expanduser(os.environ.get("SPLICED_WORKSPACES") or os.path.join("~", "Spliced")))


def home():
    return os.path.realpath(library())


def refusal(root=None, named=None, places=()):
    """Why a project isn't opened or made here where links may not lead out (bounds.why_not), or "": always "" as Spliced comes."""
    import bounds, plugins
    return "" if plugins.links_out() else bounds.why_not(root, named, library(), places)


def place_for(name):
    """A folder for a new workspace called `name`: ~/Spliced/<name>, or "<name> 2" and on when that is taken. ValueError
    for a name that can't be a folder's."""
    clean = " ".join(str(name or "").replace("/", " ").replace(":", " ").split()).lstrip(".").strip()[:60]
    if not clean:
        raise ValueError("give the workspace a name")
    base = home()
    why = refusal(named=library())
    if why:
        raise ValueError(why)
    for n in range(1, 100):
        root = os.path.realpath(os.path.join(base, clean if n == 1 else f"{clean} {n}"))
        if not root.startswith(base + os.sep):   # a cleaned name can't leave ~/Spliced; held there all the same
            raise ValueError("give the workspace a plain name")
        if not os.path.exists(root):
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


def running(root):
    """Where this project's app is served right now ({port, url, pid}), or None. Its server wrote .cache/server.json."""
    try:
        info = readfile.read_json(os.path.join(root, ".cache", "server.json"))
        os.kill(int(info["pid"]), 0)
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
    rows = recent()
    if "--json" in sys.argv[1:]:
        return print(json.dumps(rows, indent=1))
    if not rows:
        return print("No project has been opened on this machine yet. Start one with: spliced setup <folder>")
    w = max(len(r["name"]) for r in rows)
    for r in rows:
        print(f"{r['name']:<{w}}  {r['root']}" + (f"   running at {r['url']}" if r["url"] else ""))


if __name__ == "__main__":
    main()

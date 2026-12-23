"""What the person's AI is kept from here, and who may change that: only the person, project by project, in Settings, AI models.

  fence   an AI session Spliced starts stays inside the project: it edits files there and runs Spliced's own commands
  web     it doesn't reach the web by itself

Both are on for every project until the person turns one off. The choice is kept with their own settings
(~/.config/spliced/limits.json, or under XDG_CONFIG_HOME), by the project's folder, and nothing in a project counts:
a project's files may come from anybody, and an AI writes them. No command and no environment variable turns one off.
A file that can't be read, a project it doesn't name, and a hosted Spliced: the limits are on.

Spliced's own sessions (runners.py) have only the fence. A plug-in with sessions of its own names what it follows
(LIMITS, plugins.py) and asks lifted(). Standard library only.
"""
import json, os

import hosted, paths, readfile, writefile

SWITCHES = {
    "fence": {"name": "Let your AI run any program in this project",
              "what": "Without this, your AI can only use Spliced and this project's files. Turn it on only if you trust everything it reads here.",
              "ask": "Let your AI run any program in this project?\n\nIt can then do anything on this computer that you can, without asking you. Web pages and files it reads here may be written by anybody."},
    "web": {"name": "Let your AI use the web in this project",
            "what": "Without this, your AI can't open web pages or search. Spliced's own commands still reach their services.",
            "ask": "Let your AI use the web in this project?\n\nIt can then open any page and search without asking you. A web page may be written to steer an AI."},
}
ASKED = "This project's settings file asks to give your AI more freedom. Only you can do that now, in Settings, AI models."


def folder():
    """Where the person's own settings are. A session inside the fence never writes here (runners.py)."""
    home = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(home, "spliced")


def _file():
    return os.path.join(folder(), "limits.json")


def _read():
    try:
        d = readfile.read_json(_file(), readfile.MOST_SETTINGS)
    except FileNotFoundError:
        return {}
    if not isinstance(d, dict):
        raise ValueError("it isn't a list of projects")
    return d


def lifted(switch, root=None):
    """Did the person turn this limit off for this project? Anything that can't be told is no."""
    if hosted.on() or switch not in SWITCHES:
        return False
    try:
        mine = _read().get(os.path.realpath(root or paths.ROOT))
    except (OSError, ValueError):
        return False
    return isinstance(mine, dict) and mine.get(switch) is True


def asked(root=None):
    """The switches a project's spliced.json asks for and the person hasn't turned on: "agent" "permissions": "bypass" (fence) and
    "network": true (web), which counted before the choice was the person's own. They count for nothing; whoever starts sessions
    says ASKED once. [] when hosted, and for a file that can't be read."""
    if hosted.on():
        return []
    root = root or paths.ROOT
    try:
        agent = readfile.read_json(os.path.join(root, paths.MARKER), readfile.MOST_SETTINGS).get("agent")
    except (OSError, ValueError, AttributeError):
        return []
    agent = agent if isinstance(agent, dict) else {}
    want = [k for k, yes in (("fence", str(agent.get("permissions") or "").strip().lower() == "bypass"), ("web", agent.get("network") is True)) if yes]
    return [k for k in want if not lifted(k, root)]


def followed():
    """The switches that count for something here: Spliced's own background sessions have the fence, a plug-in's what it says (LIMITS)."""
    import plugins, runners
    if hosted.on():
        return []
    by = set(plugins.limits()) | ({"fence"} if runners.name() == "claude" else set())
    return [k for k in SWITCHES if k in by]


def choose(switch, off):
    """The person's choice for this project: a limit turned off, or on again. Whoever calls this has checked that it is the
    person (person.clicked). ValueError in a sentence when it can't be kept."""
    if switch not in SWITCHES or not isinstance(off, bool):
        raise ValueError("switch: fence or web, and lifted: true or false")
    try:
        d = _read()
    except (OSError, ValueError) as e:
        raise ValueError(f"{_file()} can't be read ({e}), so it was left as it is, and the limits are on. Mend it or move it away, then try again") from None
    root = os.path.realpath(paths.ROOT)
    mine = {k: True for k, v in (d.get(root) if isinstance(d.get(root), dict) else {}).items() if v is True and k != switch}
    if off:
        mine[switch] = True
    d.pop(root, None)
    if mine:
        d[root] = mine
    try:
        os.makedirs(folder(), exist_ok=True)
        with writefile.writing(_file()) as f:
            json.dump(d, f, indent=1)
            f.write("\n")
    except OSError as e:
        raise ValueError(f"The choice couldn't be saved: {e.strerror or e}") from None


def status():
    """What Settings, AI models shows: the switches that count for something here, the folder they are for, and ASKED when the
    project's file asks for one of them."""
    on, root, home = followed(), os.path.realpath(paths.ROOT), os.path.realpath(os.path.expanduser("~"))
    return {"switches": [{"id": k, "lifted": lifted(k), **SWITCHES[k]} for k in on], "folder": "~" + root[len(home):] if root.startswith(home + os.sep) else root,
            "asked": ASKED if set(asked()) & set(on) else ""}

"""What the person's AI is kept from here, and who may change that: only the person, project by project, in Settings, AI models.

  fence   an AI session Spliced starts stays inside the project: it edits files there and runs Spliced's own commands
  web     it doesn't reach the web by itself

Both are on for every project until the person turns one off. The choice is kept with their own settings
(~/.config/spliced/limits.json), by the project's folder, and nothing in a project counts:
a project's files may come from anybody, and an AI writes them. No command and no environment variable turns one off, and no
request to the app does by itself: Spliced asks the person first, in a window of the system's own (ask, askperson.py).
Whoever starts a command chooses its environment, so only the account's own place for settings counts: with XDG_CONFIG_HOME or
HOME pointing anywhere else the limits are on, and neither place is opened (theirs).
A file that can't be read, a project it doesn't name, another folder where that project was, and a hosted Spliced: the
limits are on. So they are when the file isn't plainly the person's own: a link on the way to it, another owner, or a
place inside the project (odd_place).

Spliced's own sessions (runners.py) have only the fence. A plug-in with sessions of its own names what it follows
(LIMITS, plugins.py) and asks lifted(). The tools the person turned on for a project are in the same entry (connected.py).
Standard library only.
"""
import json, os, stat

try:
    import pwd
except ImportError:   # (Windows)
    pwd = None

import askperson, hosted, paths, readfile, writefile

SWITCHES = {
    "fence": {"name": "Let your AI run any program in this project",
              "what": "Without this, Spliced keeps your AI to its own commands and this project's files. Code in the project can still do more, so open only projects you trust. Turn it on only if you trust everything it reads here.",
              "ask": "let your AI run any program in this project?", "means": "It can then do anything on this computer that you can, without asking you. Web pages and files it reads there may be written by anybody."},
    "web": {"name": "Let your AI use the web in this project",
            "what": "Without this, your AI isn't given web pages or search. Spliced's own commands still reach their services, and code in the project can still do more.",
            "ask": "let your AI use the web in this project?", "means": "It can then open any page and search without asking you. A web page may be written to steer an AI."},
}
ASKED = "This project's settings file asks to give your AI more freedom. That is now a switch of yours, in Settings, AI models."
AGREE, KEEP = "Turn the limit off", "Keep the limit"
KEPT = {   # why a limit is still on after the person was asked, or couldn't be
    "no": "You kept the limit, so nothing was changed",
    "late": "Nobody answered Spliced's question, so nothing was changed. Try again when you can answer it",
    "busy": "Spliced is already asking you something, in a window of its own. Answer that first",
    "rest": "Spliced asked you a moment ago and didn't get a yes, so nothing was changed. Try again in half a minute",
    "stop": "Spliced asked you twice and didn't get a yes, so nothing was changed. It asks again once you have closed Spliced and opened it again",
    "none": "Spliced asks you in a window of its own before it turns a limit off, and it couldn't show one here, so nothing was changed. It needs a computer with a screen, and on Linux the program zenity",
}


def folder():
    """Where the person's own settings are. A session inside the fence never writes here (runners.py)."""
    home = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(home, "spliced")


def account():
    """This person's home as the system has it, whatever the environment says. None when it has none."""
    try:
        return pwd.getpwuid(os.getuid()).pw_dir
    except KeyError:
        return None


def theirs():
    """Is folder() where this account keeps its settings? Told by the two names alone: nothing is looked at in either."""
    if pwd is None:   # (Windows)
        return True
    home = account()
    return bool(home) and os.path.normpath(folder()) == os.path.normpath(os.path.join(home, ".config", "spliced"))


def _file():
    return os.path.join(folder(), "limits.json")


def _links(path):
    """The links on the way to a path, itself included, but for the system's own (/var on a Mac)."""
    path, out = os.path.abspath(path), []
    while True:
        try:
            st = os.lstat(path)
            if stat.S_ISLNK(st.st_mode) and st.st_uid != 0:
                out.append(path)
        except FileNotFoundError:
            pass
        up = os.path.dirname(path)
        if up == path:
            return out
        path = up


def _inside(path, root):
    """Is a path, there or not yet, in this folder? Told by what the folders are, not how they are spelled."""
    home, path = os.stat(root), os.path.realpath(path)
    while True:
        try:
            if os.path.samestat(os.stat(path), home):
                return True
        except FileNotFoundError:
            pass
        up = os.path.dirname(path)
        if up == path:
            return False
        path = up


def odd_place(root):
    """Why the file can't be taken for the person's own, or None."""
    if not theirs():
        return "a choice counts only in this account's own ~/.config, and XDG_CONFIG_HOME or HOME names another place"
    p = _file()
    links = _links(p)
    if links:
        return f"{links[-1]} is a link"
    if _inside(p, root):
        return "it is inside the project"
    for x in (folder(), p):
        try:
            st = os.lstat(x)
        except FileNotFoundError:
            continue
        if hasattr(os, "getuid") and (st.st_uid != os.getuid() or st.st_mode & 0o002):
            return f"{x} isn't yours alone to change"
        if x == p and st.st_nlink != 1:
            return f"{x} has another name somewhere (a hard link), so it could be changed from there"
    return None


def _mark(root):
    """What tells this folder from another one put in its place later: its number on the disk, and when it was made (where that
    can't be told, which disk; a Mac numbers its disks anew when it starts)."""
    st = os.stat(root)
    return [st.st_ino, int(getattr(st, "st_birthtime", 0)) or st.st_dev]


def _same(root, mine):
    try:
        return isinstance(mine, dict) and mine.get("folder") == _mark(root)
    except OSError:
        return False


def _read(root):
    why = odd_place(root)
    if why:
        raise ValueError(why)
    try:
        d = readfile.read_json(_file(), readfile.MOST_SETTINGS)
    except FileNotFoundError:
        return {}
    if not isinstance(d, dict):
        raise ValueError("it isn't a list of projects")
    return d


INCLUDED = "Included while your AI may run any program."   # what the web's row says then: a program reaches the web by itself


def lifted(switch, root=None):
    """Did the person turn this limit off for this project? Anything that can't be told is no. With the fence off the web is open too."""
    return _chose(switch, root) or (switch == "web" and _chose("fence", root))


def _chose(switch, root=None):
    if hosted.on() or switch not in SWITCHES:
        return False
    root = os.path.realpath(root or paths.ROOT)
    try:
        mine = _read(root).get(root)
    except (OSError, ValueError):
        return False
    return _same(root, mine) and mine.get(switch) is True


def tools(root=None):
    """The tools the person turned on for this project (connected.py says what they are). Anything that can't be told is none."""
    if hosted.on():
        return set()
    root = os.path.realpath(root or paths.ROOT)
    try:
        return _tools(root, _read(root).get(root))
    except (OSError, ValueError):
        return set()


def _tools(root, mine):
    own = mine.get("tools") if _same(root, mine) else None
    return {k for k, v in own.items() if v is True} if isinstance(own, dict) else set()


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


def _ready(switch, off):
    """The project and what is kept now, when a choice can be. ValueError in a sentence when it can't."""
    if switch not in SWITCHES or not isinstance(off, bool):
        raise ValueError("switch: fence or web, and lifted: true or false")
    root, d = _kept()
    if switch == "web" and lifted("fence", root):
        raise ValueError(INCLUDED)
    return root, d


def _kept():
    root = os.path.realpath(paths.ROOT)
    try:
        return root, _read(root)
    except (OSError, ValueError) as e:
        raise ValueError(f"{_file()} can't be used ({e}), so it was left as it is, and the limits are on. Mend it or move it away, then try again") from None


def shown(root):
    home = os.path.realpath(os.path.expanduser("~"))
    return "~" + root[len(home):] if root.startswith(home + os.sep) else root


def question(switch, root):
    """What the window says before a limit is turned off."""
    s = SWITCHES[switch]
    return (f"Spliced is asking: {s['ask']}\n\nProject folder: {askperson.plain(shown(root))}\n\n{s['means']}\n\n"
            "Say yes only if you just turned this on in Settings, AI models. You can bring the limit back there any time.")


def ask(switch):
    """Does the person want this limit off? Asked in a window of its own (askperson.py), with no lock held. "" for a yes, or for
    one that is off already; else why not, in a sentence. ValueError when the choice couldn't be kept anyway."""
    root, _ = _ready(switch, True)
    return "" if _chose(switch, root) else KEPT.get(askperson.yes("Spliced", question(switch, root), AGREE, KEEP), "")


def choose(switch, off):
    """The person's choice for this project: a limit turned off, or on again. Whoever calls this has checked that it is the
    person (person.clicked), and asked them before one is turned off (ask). ValueError in a sentence when it can't be kept."""
    root, d = _ready(switch, off)
    _write(root, d, {**_switches(root, d), switch: off}, _tools(root, d.get(root)))


def choose_tool(tool, yes):
    """The same for a tool (connected.choose, which has checked its name): one the person turned on for this project, or off again."""
    root, d = _kept()
    _write(root, d, _switches(root, d), _tools(root, d.get(root)) - {tool} | ({tool} if yes else set()))


def _switches(root, d):
    return {k: True for k in SWITCHES if _same(root, d.get(root)) and d[root].get(k) is True}


def _write(root, d, switches, on):
    mine = {**{k: True for k, off in switches.items() if off}, **({"tools": {k: True for k in sorted(on)}} if on else {})}
    d = {r: m for r, m in d.items() if r != root and (_same(r, m) or not os.path.isdir(os.path.dirname(r)))}   # a project that is gone is forgotten; one on a disk that isn't here now is kept
    if mine:
        d[root] = {**mine, "folder": _mark(root)}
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
    on, root = followed(), os.path.realpath(paths.ROOT)
    return {"switches": [{"id": k, "lifted": lifted(k), "name": SWITCHES[k]["name"], "what": SWITCHES[k]["what"], **({"included": INCLUDED} if k == "web" and lifted("fence") else {})} for k in on], "folder": shown(root),
            "asked": ASKED if set(asked()) & set(on) else ""}

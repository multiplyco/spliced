"""Whether a project may reach outside its own folder: through a link. (A folder of spliced.json's "layout" never may: paths.layout_out.)

It may, as Spliced comes: a person keeps their films on another disk and links the folder in. A plug-in that looks after the projects
itself says no (LINKS_OUT = False, plugins.links_out). Then this one module holds everything Spliced does in a project to the project:

  why_not(...)   a project whose own folders lead out, or that is itself reached through a link, isn't opened: the sentence says which
  hold(...)      whatever a tool then opens, lists, makes, moves or hands to a program is looked at where it is used, and a path in the
                 project that really is somewhere else is refused (Out), read or write
  leading_out()  everything in a project that leads out of it

With no such plug-in none of it runs. Not a wall around someone else's code: a program Spliced starts (a renderer, ffmpeg) opens what it
likes, and only the paths it is handed are looked at. Standard library only, and no project needed."""
import os, sys

import locate
from writefile import LeadsOut

SKIP = ("node_modules", ".git", ".venv", ".cache", ".trash")   # packages, git's own, and what Spliced keeps for itself: nothing a person looks for there
ONE = ("open", "os.listdir", "os.scandir", "os.mkdir", "os.truncate", "os.chmod", "os.utime", "os.chdir")   # what acts on what a link leads to
IN_OPEN = ("os.mkdir", "os.chmod", "os.utime")   # those whose last argument is an open folder the name is in
NAMES = {"os.remove": (0,), "os.rmdir": (0,), "os.rename": (0, 1), "os.link": (0, 1), "os.symlink": (1,)}      # and on the name itself, so on its folder


class Out(LeadsOut):
    """A path in the project that is really somewhere else, where links may not lead out."""

    def __init__(self, path, root, real):
        OSError.__init__(self, f"{os.path.relpath(path, root)} leads outside this project, to {tilde(real)}. Spliced keeps to what is in the "
                               "project, so it left that alone. Put a real file or folder in its place, then try again.")


def tilde(path):
    home = os.path.expanduser("~")
    return "~" + path[len(home):] if path == home or path.startswith(home + os.sep) else path


def within(path, root):
    """Is this real path the folder `root`, or in it?"""
    return path == root or path.startswith(os.path.join(root, ""))


def way(path):
    """The first link on the way to a path as it was named, itself included: (the link, where it leads), or None. The system's own
    (/tmp on a Mac) are part of the machine, not somewhere a person put a link."""
    at, todo = os.sep, [x for x in os.path.abspath(path).split(os.sep) if x]
    for i, name in enumerate(todo):
        at = os.path.join(at, name)
        try:
            if os.path.islink(at):
                if os.lstat(at).st_uid:
                    return at, os.path.realpath(at)
                return way(os.path.join(os.path.realpath(at), *todo[i + 1:]))
        except OSError:
            return None
    return None


def why_not(root=None, named=None, library=None, places=()):
    """Why a project isn't opened or made here, as a sentence, or "". `named`: its folder as it was named, before links were followed.
    `library`: the folder Spliced keeps projects in. `places`: [(what it is called, its path, whether spliced.json says so)]."""
    linked = way(library) if library else None
    if linked and any(p and within(os.path.realpath(p), os.path.realpath(library)) for p in (root, named)):
        return (f"The folder Spliced keeps projects in is reached through a link: {tilde(linked[0])} leads to {tilde(linked[1])}. Spliced opens and "
                "makes projects only in a real folder, so nothing was opened and nothing has been changed. Remove the link and put the real folder "
                "in its place, then try again.")
    for p in (named, root):
        hit = way(p) if p else None
        if hit and not (root and within(os.path.realpath(os.path.dirname(hit[0])), root)):   # (a link in the project to another place in it is fine)
            return (f"{tilde(hit[0])} is a link to another place, {tilde(hit[1])}. Spliced opens and makes projects only in a real folder, so nothing "
                    "was opened and nothing has been changed. Remove the link and put the real folder in its place, then try again.")
    for name, path, said in places:
        real = os.path.realpath(path)
        if root and not within(real, root):
            what = f"spliced.json keeps this project's {name} in {tilde(real)}" if said else f"{name} in this project is a link to another place, {tilde(real)}"
            do = f"Bring that folder into the project and take {name} out of \"layout\"" if said else "Remove the link and put the real one in its place"
            return f"{what}. Spliced keeps to what is in the project, so it wasn't opened, and nothing has been changed. {do}, then try again."
    return ""


def leading_out(root, places=()):
    """Everything in a project that leads out of it: [{"path" (in the project), "to", "layout": bool}]. Looks at names only, follows nothing."""
    root = os.path.realpath(root)
    out = [{"path": name, "to": os.path.realpath(p), "layout": True} for name, p, said in places if said and not within(os.path.realpath(p), root)]
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP]
        for n in sorted(dirs + files):
            p = os.path.join(d, n)
            if os.path.islink(p) and not within(os.path.realpath(p), root):
                out.append({"path": os.path.relpath(p, root).replace(os.sep, "/"), "to": os.path.realpath(p), "layout": False})
    return out


def told(found, most=None):
    """What leads out, for a person: "videos/launch leads to ~/Films/launch; …", each named, or the first `most` and how many more."""
    from plugins import plain
    each = [plain(f"{x['path']} leads to {tilde(x['to'])}") for x in found]
    return "; ".join(each[:most]) + (f"; and {len(each) - most} more" if most and len(each) > most else "")


_TOPS = []   # what gives the folders held to, once `hold` was called


def _look(path, name=False):
    """Refuse a path in one of the held folders that really is outside it. `name`: what acts on the name, so only its folder is followed."""
    if isinstance(path, bytes):
        path = os.fsdecode(path)
    elif hasattr(path, "__fspath__"):
        path = os.fspath(path)
    if not isinstance(path, str) or not path or "\0" in path:   # (a file that is open already is a number)
        return
    if not os.path.isabs(path):
        try:
            path = os.path.join(os.getcwd(), path)
        except OSError:
            return
    plain = os.path.normpath(path)
    for top in _TOPS[0]():
        if within(path, top):
            follow = lambda p: os.path.realpath(os.path.dirname(p.rstrip(os.sep)) if name and p.rstrip(os.sep) != top else p)
            real = follow(path)
            if not within(real, top) and (within(plain, top) or follow(plain) != real):   # (<project>/../.git says itself that it is outside: no link)
                raise Out(path, top, real)


def _hook(event, args):
    if event in ONE:   # (a name in a folder that is open already isn't a path: os.open doesn't say which it was given)
        if event == "open" and args[1] is None and isinstance(args[0], (str, bytes)) and not os.path.isabs(args[0]):
            return
        if event not in IN_OPEN or args[-1] in (-1, None):
            _look(args[0])
    elif event in NAMES:
        if all(x in (-1, None) for x in args[NAMES[event][-1] + 1:]):
            for i in NAMES[event]:
                _look(args[i], name=True)
    elif event == "subprocess.Popen":
        _, argv, cwd, _ = args
        if cwd:
            _look(cwd)
        for x in argv[1:] if isinstance(argv, (list, tuple)) else ():   # (the program itself may be anywhere: a venv's python is a link)
            x = os.fsdecode(x) if isinstance(x, (str, bytes, os.PathLike)) else ""
            if os.sep in x and len(x) < 4096 and "\n" not in x and not x.startswith("-"):
                _look(x if os.path.isabs(x) or not cwd else os.path.join(os.fspath(cwd), x))


def hold(tops):
    """From here on, everything this process does is held to the folders tops() gives. For good: a hook can't be taken out."""
    if not _TOPS:
        _TOPS.append(tops)
        sys.addaudithook(_hook)

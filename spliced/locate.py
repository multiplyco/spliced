"""Which folder is the project? Kept apart from paths.py so the command line can ask without needing an answer.

A project is a folder with a spliced.json in it. It is found in this order:
  1. --project <folder> on the command line, before the command's name and nowhere else (misplaced)
  2. the SPLICED_PROJECT environment variable
  3. the nearest folder at or above the current one that holds a spliced.json
"""
import os, sys

_back = os.environ.pop("SPLICED_STARTED_IN", "")   # (starts.py: where a tool uv started was asked for)
if _back:
    os.chdir(_back)

_named = os.environ.pop("SPLICED_COMMAND_LINE", "")   # (cli.py started this tool: it read --project itself, and what is left is the command's own)

MARKER = "spliced.json"
NO_PROJECT = ("Spliced: this folder isn't inside a project (no spliced.json here or above).\n"
              "Go to your project's folder, pass --project <folder>, or start a new one with: spliced init <folder>")


NAMED = ""   # the project's folder as it was named or stood in, before any link on the way was followed (bounds.py)


def flag(argv=None):
    """--project <folder> or --project=<folder> as the first argument, removed so each tool's own parsing never sees it. Only there:
    what comes after a command's name is the command's (a link, a note, a path somebody gave) and never says which project it is."""
    if argv is None:
        if _named:
            return None
        a, i = sys.argv, 1
    else:
        a, i = argv, 0
    if a[i:i + 1] == ["--project"] and i + 1 < len(a):
        v = a[i + 1]
        del a[i:i + 2]
        return v
    if a[i:] and a[i].startswith("--project="):
        return a.pop(i).split("=", 1)[1]
    return None


def misplaced(args):
    """What to say when --project is among a command's own arguments, or ""."""
    if any(x == "--project" or x.startswith("--project=") for x in args):
        return "Spliced: --project goes before the command's name, as in: spliced --project <folder> film list. Nothing was done."
    return ""


def find(explicit=None, start=None, env=None):
    """The project's root folder, or None when there is none. A folder that is named but doesn't exist is an error."""
    global NAMED
    env = os.environ if env is None else env
    named = explicit or env.get("SPLICED_PROJECT")
    if named:
        p = os.path.realpath(os.path.expanduser(named))
        if not os.path.isdir(p):
            sys.exit(f"Spliced: no project folder at {named}")
        NAMED = os.path.abspath(os.path.expanduser(named))
        return p
    d = os.path.realpath(start or os.getcwd())
    stood = env.get("PWD") or ""   # (the shell's own word for where it is still has the links in it)
    NAMED = start or (stood if os.path.isabs(stood) and os.path.realpath(stood) == d else d)
    while True:
        if os.path.isfile(os.path.join(d, MARKER)):
            return d
        up = os.path.dirname(d)
        if up == d:
            return None
        d = up

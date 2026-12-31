"""How Spliced starts uv, for its tools with packages of their own: uv chooses a Python by the folder it is started in and by the
environment, so it is started at the top of the disk, with this person's environment and nothing of the project's in it. The tool
goes back to the folder it was asked in as its first step (locate.py). Standard library only, and needs no project."""
import contextlib, os, re, tempfile

BACK = "SPLICED_STARTED_IN"
FROM = os.path.abspath(os.sep)


def within(p, d):
    return (os.path.realpath(p) + os.sep).startswith(os.path.join(os.path.realpath(d), ""))


def programs(path, root):
    """A PATH without what a project brings: folders in `root`, npm's, and ones named from the folder one happens to be in.
    With the person's home in `root` (a command run there), what is in it is the person's own."""
    theirs = not within(os.path.expanduser("~"), root)
    return os.pathsep.join(p for p in path.split(os.pathsep)
                           if os.path.isabs(p) and not (theirs and within(p, root)) and not os.path.normpath(p).endswith(os.path.join("node_modules", ".bin")))


def clean(env, root):
    """An environment without the project's programs and Pythons."""
    out = {k: v for k, v in env.items() if k not in ("VIRTUAL_ENV", BACK) and not (k == "CONDA_PREFIX" and within(v, root))}
    out["PATH"] = programs(out.get("PATH", ""), root)
    return out


@contextlib.contextmanager
def apart(root, env=None):
    """What subprocess needs to run a program of the person's that reads settings from the folder it is started in (yt-dlp): a new,
    empty folder outside the project, gone when the block ends, and an environment in which no place it reads settings or add-ons from
    is in the project. Its own settings, in the person's home, count as they do in a terminal. Give it whole paths only."""
    out = clean(os.environ if env is None else env, root)
    if not within(os.path.expanduser("~"), root):   # (as in `programs`: a home in the project is the person's own)
        for k in ("XDG_CONFIG_HOME", "APPDATA"):
            if k in out and within(out[k], root):
                del out[k]
        if "PYTHONPATH" in out:
            out["PYTHONPATH"] = os.pathsep.join(p for p in out["PYTHONPATH"].split(os.pathsep) if p and not within(p, root))
    at = next((d for d in (tempfile.gettempdir(), "/tmp") if not within(d, root)), None)
    with tempfile.TemporaryDirectory(prefix="spliced-apart-", dir=at) as d:
        yield {"cwd": d, "env": out}


def uv(script, *args, root, at=None, env=None):
    """What subprocess needs to run one of Spliced's tools with uv: subprocess.run(**starts.uv(paths.tool("sound"), "analyze", slug, root=ROOT)).
    `at`: the folder the tool works in (the current one)."""
    return {"args": ["uv", "run", "-q", os.path.abspath(script), *map(str, args)], "cwd": FROM,
            "env": {**clean(os.environ if env is None else env, root), BACK: os.path.abspath(at or os.getcwd())}}


HEADER = re.compile(r"^# /// script\n(?:#(?: .*)?\n)+?# ///$", re.M)   # a script's own packages, as uv reads them


def theirs(script, *args, root, at=None, env=None):
    """The same for a script of the project's own (remotion/scripts/score_sketch.py), which doesn't know the way back: uv is given its
    header and a few lines that go to the folder it was asked for in and run it there, as itself."""
    script = os.path.abspath(script)
    with open(script, encoding="utf-8") as f:
        header = HEADER.search(f.read())
    how = uv(script, *args, root=root, at=at, env=env)
    how["args"][how["args"].index(script)] = "-"
    return {**how, "text": True, "input": (header.group() + "\n" if header else "") + "import os, runpy, sys\n"
            f"os.chdir(os.environ.pop({BACK!r}))\nsys.argv[0] = {script!r}\nsys.path[0] = {os.path.dirname(script)!r}\nrunpy.run_path({script!r}, run_name='__main__')\n"}

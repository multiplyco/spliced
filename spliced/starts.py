"""How Spliced starts uv, for its tools with packages of their own: uv chooses a Python by the folder it is started in and by the
environment, so it is started at the top of the disk, with this person's environment and nothing of the project's in it. The tool
goes back to the folder it was asked in as its first step (locate.py). Standard library only, and needs no project."""
import os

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


def uv(script, *args, root, at=None, env=None):
    """What subprocess needs to run one of Spliced's tools with uv: subprocess.run(**starts.uv(paths.tool("sound"), "analyze", slug, root=ROOT)).
    `at`: the folder the tool works in (the current one)."""
    return {"args": ["uv", "run", "-q", os.path.abspath(script), *map(str, args)], "cwd": FROM,
            "env": {**clean(os.environ if env is None else env, root), BACK: os.path.abspath(at or os.getcwd())}}

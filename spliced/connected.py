"""Connected tools: the apps on this computer the person's AI may use, one switch a tool (Settings, Connected tools).

Off for every project until the person turns one on, with one click. The choice is theirs and never the project's: it is kept
with their limits (limits.py: the same file, by the project's folder, with the same checks), so an AI kept to the project can't
write it, it isn't synced, and nothing in a project, no command and no environment variable turns one on. A file that can't be
read, another folder where that project was, and a hosted Spliced: off.

blenderlock.may() asks on("blender") before an AI's render of a Blender scene; the person's own render doesn't need it.
Standard library only.
"""
import os, sys

import hosted, limits, paths

TOOLS = {
    "blender": {"name": "Blender", "logo": "brand/tools/blender.png", "get": "https://www.blender.org/download/",
                "what": "Your AI can render this project's Blender scenes. Blender then sees this project only, and has no web.",
                "missing": "Free 3D software. It isn't on this Mac.",
                "unsigned": "This copy of Blender isn't signed by the Blender Foundation, so Spliced can't start it. The one from blender.org works."},
}


def offered():
    """Are there switches here? On a person's own Mac only."""
    return sys.platform == "darwin" and not hosted.on()


def state(tool):
    """"ok", "missing", or "unsigned": here, but not the one its makers signed. Looked at, never started."""
    import blenderlock
    return {"blender": blenderlock.look}[tool]()


def on(tool, root=None):
    """Did the person turn this tool on for this project? Anything that can't be told is no."""
    return tool in TOOLS and offered() and tool in limits.tools(root)


def choose(tool, yes):
    """The person's choice for this project. Whoever calls this has checked that it is the person (person.whose). ValueError in a
    sentence when it can't be kept."""
    if not isinstance(tool, str) or tool not in TOOLS or not isinstance(yes, bool):
        raise ValueError(f"tool: {' or '.join(TOOLS)}, and on: true or false")
    if not offered():
        raise ValueError("Connected tools are for Spliced on your own Mac")
    is_ = state(tool) if yes else "ok"
    if is_ != "ok":
        raise ValueError(f"{TOOLS[tool]['name']} isn't on this Mac. Get it first, then turn it on" if is_ == "missing" else TOOLS[tool][is_])
    limits.choose_tool(tool, yes)


def status():
    """What the page shows: a row a tool, and the folder the choice is for. No rows where there are no switches."""
    rows = [{"id": k, "name": t["name"], "logo": t["logo"], "get": t["get"], "installed": is_ == "ok", "on": on(k), "what": t["what"] if is_ == "ok" else t[is_]}
            for k, t in TOOLS.items() for is_ in [state(k)]] if offered() else []
    return {"tools": rows, "folder": limits.shown(os.path.realpath(paths.ROOT)) if rows else ""}

"""Connected tools: the apps on this computer the person's AI may use, one switch a tool (Settings, Connected tools).

Off for every project until the person turns one on, with one click. The choice is theirs and never the project's: it is kept
with their limits (limits.py: the same file, by the project's folder, with the same checks), so an AI kept to the project can't
write it, it isn't synced, and nothing in a project, no command and no environment variable turns one on. A file that can't be
read, another folder where that project was, and a hosted Spliced: off.

blenderlock.may() asks on("blender") before an AI's render of a Blender scene; the person's own render doesn't need it.

Where the person let their AI run any program (limits.py, "fence"), every tool is on and its switch rests: a switch that said "off"
would be untrue. What they chose here is kept as it was, and counts again when that limit is back. The web's limit changes nothing here.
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


INCLUDED = "Your AI may run any program in this project, so it can use {}."   # what the row says then, and why its switch can't be turned


def offered():
    """Are there switches here? On a person's own Mac only."""
    return sys.platform == "darwin" and not hosted.on()


def state(tool):
    """"ok", "missing", or "unsigned": here, but not the one its makers signed. Looked at, never started."""
    import blenderlock
    return {"blender": blenderlock.look}[tool]()


def on(tool, root=None):
    """May the person's AI use this tool in this project: did they turn it on, or let it run any program? Anything that can't be told is no."""
    return tool in TOOLS and offered() and (limits.lifted("fence", root) or tool in limits.tools(root))


def choose(tool, yes):
    """The person's choice for this project. Whoever calls this has checked that it is the person (person.whose). ValueError in a
    sentence when it can't be kept."""
    if not isinstance(tool, str) or tool not in TOOLS or not isinstance(yes, bool):
        raise ValueError(f"tool: {' or '.join(TOOLS)}, and on: true or false")
    if not offered():
        raise ValueError("Connected tools are for Spliced on your own Mac")
    if limits.lifted("fence"):
        raise ValueError(INCLUDED.format(TOOLS[tool]["name"]) + " The limit is in Settings, AI models")
    is_ = state(tool) if yes else "ok"
    if is_ != "ok":
        raise ValueError(f"{TOOLS[tool]['name']} isn't on this Mac. Get it first, then turn it on" if is_ == "missing" else TOOLS[tool][is_])
    limits.choose_tool(tool, yes)


def _row(k, t, is_, free):
    said = INCLUDED.format(t["name"]) if free and is_ == "ok" else ""
    return {"id": k, "name": t["name"], "logo": t["logo"], "get": t["get"], "installed": is_ == "ok", "on": on(k), "what": said or t["what" if is_ == "ok" else is_], **({"included": said} if said else {})}


def status():
    """What the page shows: a row a tool (`included`: on because the AI may run any program, so not to be switched), the folder the choice
    is for, and whether Settings, AI models has the wider choice. No rows where there are no switches."""
    if not offered():
        return {"tools": [], "folder": "", "wider": False}
    free = limits.lifted("fence")
    return {"tools": [_row(k, t, state(k), free) for k, t in TOOLS.items()], "folder": limits.shown(os.path.realpath(paths.ROOT)), "wider": "fence" in limits.followed()}

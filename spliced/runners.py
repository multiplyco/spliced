"""Who does the reading: the agent that writes a film's breakdown or analyses uploads for an import job.

Spliced does no AI work itself. A job's download and machine pass run here; the part that needs judgement is handed
to the person's own agent, in one of these ways (spliced.json "agent": {"runner": ...}, or the SPLICED_RUNNER
environment variable):

  none     (the default) Nothing is started. The job waits as "needs your AI" with its prompt; the person's own
           agent session picks it up (`spliced imports next`), does the work and reports it done
           (`spliced imports done <id>`). Nothing runs that the person can't see.
  claude   A headless Claude Code session per job (`claude -p`), streamed into the job's activity.

Nobody is there to ask while a headless session runs, so it is fenced in: it may read, edit files in the project, and run
Spliced's own tools; anything else is refused. Only the person turns that off, in Settings, AI models (limits.py), and then
it may do anything (Claude Code's bypassPermissions). Nothing in the project does: a film's page or an uploaded file is
content from the internet, read by an agent that writes in the project.

So a fenced session starts with nothing of the project's that could widen it: not its Claude Code settings, hooks, skills, commands,
agents or MCP servers (ALONE). An import needs none of them: its prompt names the files to read. What the project's settings keep
Claude Code from still counts (theirs_kept_out), and what a later session would start with isn't written (next_time).
"""
import json, os, re, shutil, unicodedata

import limits, paths, readfile

RUNNERS = ("none", "claude")
NAME_MAX = 40   # characters in what the app calls the AI
# what a headless session needs for an import job and nothing more: to read, and Spliced's own tools. Edit and Write aren't here:
# acceptEdits lets it edit in the project, and naming them would let it edit anywhere
# (by the installed command, and by this checkout's own, since a prompt names whichever paths.CLI is). A profile job
# fills the profile in with these profile commands and no others: `profile draft` would have Spliced open any web
# address, which a page the agent reads must not be able to ask for.
FENCED_COMMANDS = ("library", "uploads", "reference", "analyze", "imports",
                   "profile show", "profile set", "profile motion", "profile learn", "profile drafted")


# only the person's own Claude Code settings are loaded; no skill or command, whoever's it is; no MCP server
ALONE = ["--setting-sources", "user", "--disable-slash-commands", "--strict-mcp-config"]
NOTES = "If this project has an AGENTS.md or a CLAUDE.md, read it before you start: it holds the project's own notes."   # (they come with the settings that aren't loaded)


def allowed():
    forms = sorted({"spliced", paths.CLI})
    return ["Read", "Glob", "Grep"] + [f"Bash({f} {c}:*)" for f in forms for c in FENCED_COMMANDS]


def _agent():
    a = paths.CONFIG.get("agent")
    return a if isinstance(a, dict) else {}


def name():
    """The runner in force: the environment, then the project, then none."""
    n = str(os.environ.get("SPLICED_RUNNER") or _agent().get("runner") or "none").strip().lower()
    return n if n in RUNNERS else "none"


def called():
    """What the app calls the person's AI: the project's own name for it (spliced.json "agent": {"name": ...}), "Claude"
    when it has Claude read its imports, and nothing otherwise (the app then says "your AI"). The file may be anybody's:
    a name is one short line, with no < or > and no control characters."""
    n = _agent().get("name")
    n = " ".join(n.split()) if isinstance(n, str) else ""
    n = "".join(c for c in n if c not in "<>" and unicodedata.category(c)[0] != "C")[:NAME_MAX].strip()
    return n or ("Claude" if name() == "claude" else "")


def bypass():
    """Is the fence off? Only when the person turned it off for this project (limits.py)."""
    return limits.lifted("fence")


def kept_out():
    """What no session's edit tools write, fenced or not, as Claude Code's deny rules: the person's own Spliced settings, their own
    Claude Code settings, and the settings the next session here would start with."""
    home = os.path.expanduser("~")
    theirs = [os.path.join(home, ".claude")] + ([os.path.join(paths.ROOT, os.environ["CLAUDE_CONFIG_DIR"])] if os.environ.get("CLAUDE_CONFIG_DIR") else [])
    files, own = [os.path.join(home, ".claude.json")], [limits.folder()]
    for d in theirs:
        if os.path.realpath(paths.ROOT).startswith(os.path.join(os.path.realpath(d), "")):   # (a project kept in there is still worked on)
            files += [os.path.join(d, "settings*.json"), os.path.join(d, ".claude.json")]
        else:
            own.append(d)

    def rule(p, tail=""):
        folder, name = os.path.split(p) if not tail else (p, "")
        return {f"Edit(/{re.sub(r'([][*?!#\\])', r'\\\1', x)}{tail or '/' + name})" for x in (os.path.abspath(folder), os.path.realpath(folder))}
    return sorted(set().union(*(rule(d, "/**") for d in own), *(rule(f) for f in files))) + ["Edit(./.claude/settings*.json)"]


def theirs_kept_out():
    """The deny rules in the project's own Claude Code settings, which a fenced session doesn't load, and always its keys."""
    out = ["Read(./.env)", "Read(./.env.*)"]
    for n in ("settings.json", "settings.local.json"):
        try:
            deny = readfile.read_json(os.path.join(paths.ROOT, ".claude", n), readfile.MOST_SETTINGS)["permissions"]["deny"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        out += [r for r in deny if isinstance(r, str) and len(r) <= 500 and r not in out] if isinstance(deny, list) else []
    return out[:200]   # (they go on a command line, which has room for no more than that)


def next_time():
    """What a fenced session doesn't write: what an AI's next session here, or git, would start with. An edit rule doesn't hold for a file
    that is moved or copied in, and an import moves none."""
    return [f"Edit(./{p})" for p in (".claude/**", ".codex/**", ".cursor/**", ".git/**", ".mcp.json")] + ["Bash(mv:*)", "Bash(cp:*)"]


def available(n=None):
    """Whether the runner's program is installed (none always is)."""
    n = n or name()
    return True if n == "none" else bool(shutil.which(n))


def argv(prompt):
    """The command that starts the runner on a prompt, or None when there is nothing to start (none)."""
    if name() != "claude":
        return None
    cmd = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose"]
    home = paths.profile_home()
    if home != paths.ROOT:   # a worktree: its profiles are the main checkout's, and a profile job writes there
        cmd += ["--add-dir", os.path.join(home, paths.LAYOUT["profiles"])]
    if bypass():
        return cmd + ["--settings", json.dumps({"permissions": {"deny": kept_out()}}), "--permission-mode", "bypassPermissions"]
    mine = {"permissions": {"deny": kept_out() + next_time() + theirs_kept_out()}, "disableSkillShellExecution": True}
    return cmd + ALONE + ["--append-system-prompt", NOTES, "--settings", json.dumps(mine), "--permission-mode", "acceptEdits", "--allowedTools", ",".join(allowed())]


def activity_of(c):
    """One line for what a Claude Code tool call is doing, for the job's activity."""
    tool, inp = c.get("name", ""), c.get("input", {}) or {}
    if tool == "Read":
        f = os.path.basename(str(inp.get("file_path", "")))
        return f"Looking at {f}" if f.endswith((".jpg", ".png")) else f"Reading {f}"
    if tool in ("Write", "Edit"):
        return f"Writing {os.path.basename(str(inp.get('file_path', '')))}"
    if tool == "Bash":
        return "Running " + (inp.get("description") or str(inp.get("command", ""))[:80])
    if tool == "Agent":
        return "Starting a breakdown agent"
    return tool


def read(line):
    """One line of the runner's output -> a list of events: ("text", str), ("tool", log line, activity),
    ("final", str, cost), or ("raw", line) for anything that isn't the runner's own format."""
    try:
        ev = json.loads(line)
    except ValueError:
        return [("raw", line)] if line.strip() else []
    out = []
    if ev.get("type") == "assistant":
        for c in ev.get("message", {}).get("content", []):
            if c.get("type") == "text" and c.get("text", "").strip():
                out.append(("text", c["text"].strip()))
            elif c.get("type") == "tool_use":
                out.append(("tool", f"{c.get('name')}: {json.dumps(c.get('input', {}), ensure_ascii=False)[:200]}", activity_of(c)))
    elif ev.get("type") == "result":
        out.append(("final", ev.get("result") or "", ev.get("total_cost_usd")))
    return out

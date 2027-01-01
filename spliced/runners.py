"""Who does the reading: the agent that writes a film's breakdown or analyses uploads for an import job.

A job's download and machine pass run here; the part that needs judgement is handed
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
import contextlib, json, os, re, shlex, shutil, sys, unicodedata

import limits, paths, readfile

RUNNERS = ("none", "claude")
NAME_MAX = 40   # characters in what the app calls the AI
# what a headless session needs for an import job and nothing more: to read, and Spliced's own tools. Edit and Write aren't here:
# acceptEdits lets it edit in the project, and naming them would let it edit anywhere
# (by the installed command, and by this copy's own, since a session is told command()). A profile job
# fills the profile in with these profile commands and no others: `profile draft` would have Spliced open any web
# address, which a page the agent reads must not be able to ask for.
FENCED_COMMANDS = ("library", "uploads", "reference", "analyze", "imports",
                   "profile show", "profile set", "profile motion", "profile learn", "profile drafted")


# only the person's own Claude Code settings are loaded; no skill or command, whoever's it is; no MCP server
ALONE = ["--setting-sources", "user", "--disable-slash-commands", "--strict-mcp-config"]
NOTES = "If this project has an AGENTS.md or a CLAUDE.md, read it before you start: it holds the project's own notes."   # (they come with the settings that aren't loaded)

SAID = "Write Spliced's commands as `{} <command>` here, also where a file or a page writes them another way."

FROM_TOP = re.compile(r"(Read|Edit|Write|MultiEdit|NotebookEdit|Glob|Grep)\((/(?!/).*)\)", re.S)
EXCEPTION = re.compile(r"\s*(\w+\s*\(\s*)?!")   # a rule whose pattern starts with "!"
MOST_RULES = 100_000   # characters of settings on the command line (Linux takes 128 KB in one piece)
UNREAD = "The background session wasn't started: {} can't be read, so Spliced can't tell what it keeps Claude Code from. Mend that file or move it away, then try the import again."
NAMED = ("The background session wasn't started: the rule {} in {} has a \"!\" in it, and Spliced can't pass that on. Change the rule so it has no \"!\" "
         "(if it names a file or folder, rename that too), or let your own AI read the import: set the runner to \"none\" in spliced.json.")
TOO_MANY = ("The background session wasn't started: this project's Claude Code settings have more deny and ask rules than Spliced can pass on. "
            "Shorten those lists in .claude/settings.json or .claude/settings.local.json and try the import again, or let your own AI read it: set the runner to \"none\" in spliced.json.")


def command():
    """How a session Spliced starts writes a Spliced command: the installed one, or this copy with the Python it runs on. Through npx or
    from a checkout, npx and uv would look in the project for what to run."""
    if not paths.VIA and not paths.CLI.startswith("uv run "):
        return paths.CLI
    return f"{shlex.quote(sys.executable)} {shlex.quote(paths.tool('cli'))}"


def environment():
    """What such a session starts with, so that what Spliced's commands print there names the same command."""
    mine = command()
    env = {k: v for k, v in os.environ.items() if k != "SPLICED_STARTED_BY"}   # (what the session runs, it starts itself: maclock.py)
    return {**env, "SPLICED_VIA": mine} if mine != paths.CLI else env


def allowed():
    forms = sorted({"spliced", command()})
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


def _plain(path):
    """A path as a rule writes it, so that nothing in its name is a pattern."""
    return re.sub(r'([][*?!#\\])', r'\\\1', path)


def _both(folder):
    """A folder as it was given and as it really is, links followed: a rule is held against either."""
    return sorted({os.path.abspath(folder), os.path.realpath(folder)})


def kept_out():
    """What no session's edit tools write, fenced or not, as Claude Code's deny rules: the person's own Spliced settings, their own
    Claude Code settings, and the settings the next session here would start with. Their Spliced settings are in two places when
    XDG_CONFIG_HOME or HOME names another than the account's own, which is where their choices about their AI are (limits.folder)."""
    home = os.path.expanduser("~")
    ours = [os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config"), "spliced")]
    with contextlib.suppress(OSError):   # (an account with no home has no choices to keep)
        ours.append(limits.folder())
    theirs = [os.path.join(home, ".claude")] + ([os.path.join(paths.ROOT, os.environ["CLAUDE_CONFIG_DIR"])] if os.environ.get("CLAUDE_CONFIG_DIR") else [])
    files, own = [os.path.join(home, ".claude.json")], ours
    for d in theirs:
        if os.path.realpath(paths.ROOT).startswith(os.path.join(os.path.realpath(d), "")):   # (a project kept in there is still worked on)
            files += [os.path.join(d, "settings*.json"), os.path.join(d, ".claude.json")]
        else:
            own.append(d)

    def rule(p, tail=""):
        folder, name = os.path.split(p) if not tail else (p, "")
        return {f"Edit(/{_plain(x)}{tail or '/' + name})" for x in _both(folder)}
    return sorted(set().union(*(rule(d, "/**") for d in own), *(rule(f) for f in files))) + ["Edit(./.claude/settings*.json)"]


def _repository(at):
    """The top folders of the git repository a folder is in: this checkout's, and the main checkout's when this is a worktree of it. Read from
    the files git keeps, so it doesn't rest on git being here. [] outside one."""
    at = os.path.realpath(at)
    while not os.path.lexists(os.path.join(at, ".git")):
        if os.path.dirname(at) == at:
            return []
        at = os.path.dirname(at)
    try:
        git = os.path.join(at, readfile.read_text(os.path.join(at, ".git"), 4096).partition("gitdir:")[2].strip())
        common = os.path.realpath(os.path.join(git, readfile.read_text(os.path.join(git, "commondir"), 4096).strip()))
    except (OSError, ValueError):   # (.git is a folder: this is the main checkout. Or a submodule, which has no other)
        return [at]
    return [at] + ([os.path.dirname(common)] if os.path.basename(common) == ".git" else [])


def theirs_kept_out():
    """What the project's own Claude Code settings keep it from, which a fenced session doesn't load, as deny rules: theirs, and what they
    would have it ask about, since nobody is there to say yes. Always the project's keys. A rule that starts with "!" is an exception and
    is left out. The local file is read where Claude Code keeps it, at the top of the main checkout, and beside the shared one, where it
    was kept before. ValueError when a file can't be read, or a rule has a "!" further in."""
    out, root = ["Read(./.env)", "Read(./.env.*)"], paths.ROOT
    files = [os.path.join(d, ".claude", n) for n, folders in (("settings.json", [root]), ("settings.local.json", [root, *_repository(root)])) for d in folders]
    for p in dict.fromkeys(files):
        try:
            rules = readfile.read_json(p, readfile.MOST_SETTINGS)
        except (FileNotFoundError, NotADirectoryError):
            continue
        except (OSError, ValueError):
            if os.path.isfile(p) and not os.path.getsize(p):   # (an empty one keeps it from nothing)
                continue
            raise ValueError(UNREAD.format(p)) from None
        rules = rules.get("permissions") if isinstance(rules, dict) else None
        for kind in ("deny", "ask"):
            theirs = rules.get(kind) if isinstance(rules, dict) else None
            for r in theirs if isinstance(theirs, list) else []:
                if isinstance(r, str) and not EXCEPTION.match(r):   # (only what refuses is passed on, never an exception)
                    if "!" in r:
                        raise ValueError(NAMED.format(" ".join(r.split())[:200], p))
                    m = FROM_TOP.fullmatch(r)   # ("/x" is counted from the file it is in, and these come from none)
                    out += [f"{m[1]}(/{_plain(x)}{m[2]})" for x in _both(root)] if m else [r]
    return list(dict.fromkeys(out))


def next_time():
    """What a fenced session doesn't write: what an AI's next session here, or git, would start with. An edit rule doesn't hold for a file
    that is moved or copied in, and an import moves none."""
    return [f"Edit(./{p})" for p in (".claude/**", ".codex/**", ".cursor/**", ".git/**", ".mcp.json")] + ["Bash(mv:*)", "Bash(cp:*)"]


def available(n=None):
    """Whether the runner's program is installed (none always is)."""
    n = n or name()
    return True if n == "none" else bool(shutil.which(n))


def argv(prompt):
    """The command that starts the runner on a prompt, or None when there is nothing to start (none). ValueError, in a sentence for the person,
    when what the project's settings keep it from can't be passed on."""
    if name() != "claude":
        return None
    mine, notes = command(), NOTES
    if mine != paths.CLI:
        prompt, notes = prompt.replace(paths.CLI, mine), f"{NOTES} {SAID.format(mine)}"
    cmd = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose"]
    home = paths.profile_home()
    if home != paths.ROOT:   # a worktree: its profiles are the main checkout's, and a profile job writes there
        cmd += ["--add-dir", os.path.join(home, paths.LAYOUT["profiles"])]
    if bypass():
        return cmd + ["--settings", json.dumps({"permissions": {"deny": kept_out()}}), "--permission-mode", "bypassPermissions"]
    held = json.dumps({"permissions": {"deny": kept_out() + next_time() + theirs_kept_out()}, "disableSkillShellExecution": True})
    if len(held) > MOST_RULES:
        raise ValueError(TOO_MANY)
    return cmd + ALONE + ["--append-system-prompt", notes, "--settings", held, "--permission-mode", "acceptEdits", "--allowedTools", ",".join(allowed())]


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

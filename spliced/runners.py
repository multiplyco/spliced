"""Who does the reading: the agent that writes a film's breakdown or analyses uploads for an import job.

Spliced does no AI work itself. A job's download and machine pass run here; the part that needs judgement is handed
to the person's own agent, in one of these ways (spliced.json "agent": {"runner": ..., "permissions": ...}, or the
SPLICED_RUNNER environment variable):

  none     (the default) Nothing is started. The job waits as "needs your AI" with its prompt; the person's own
           agent session picks it up (`spliced imports next`), does the work and reports it done
           (`spliced imports done <id>`). Nothing runs that the person can't see.
  claude   A headless Claude Code session per job (`claude -p`), streamed into the job's activity.

"permissions" says how much a headless session may do without asking, since nobody is there to ask:
  ask      (the default) It may read, edit files in the project, and run Spliced's own tools; anything else is refused.
  bypass   It may do anything (Claude Code's bypassPermissions). Only for a project you trust the prompts and
           sources of: a film's page or an uploaded file is content from the internet, read by an agent.

The app's own AI panel (agent.py) runs a session on the person's own Claude or Codex, whichever they are signed in to
(engines()), fenced in the same way unless "permissions" is bypass (session_argv()):
  claude   `claude -p` with an allowed list: read, search and edit files in the project, Spliced's own commands about
           the project (not `keys`, `connect`, `setup` or anything that reaches past it), and the film kit's `npm run`
           and `npx remotion`. Reading .env is refused, and so is any other tool: nobody is there to ask.
  codex    `codex exec` in a permission profile of Spliced's: its commands may read the machine (programs, caches)
           but never the project's .env, write only in the project (and the temp folders, and the uv and npm caches
           Spliced's commands fill), and reach no network unless spliced.json "agent": {"network": true}.
"""
import json, os, shutil, subprocess, time

import paths

RUNNERS = ("none", "claude")
# what a headless session needs for an import job and nothing more: files in the project, and Spliced's own tools
# (by the installed command, and by this checkout's own, since a prompt names whichever paths.CLI is). A profile job
# fills the profile in with these profile commands and no others: `profile draft` would have Spliced open any web
# address, which a page the agent reads must not be able to ask for.
FENCED_COMMANDS = ("library", "uploads", "reference", "analyze", "imports",
                   "profile show", "profile set", "profile motion", "profile learn", "profile drafted")


def allowed():
    forms = sorted({"spliced", paths.CLI})
    return ["Read", "Glob", "Grep", "Edit", "Write"] + [f"Bash({f} {c}:*)" for f in forms for c in FENCED_COMMANDS]


def _agent():
    a = paths.CONFIG.get("agent")
    return a if isinstance(a, dict) else {}


def name():
    """The runner in force: the environment, then the project, then none."""
    n = str(os.environ.get("SPLICED_RUNNER") or _agent().get("runner") or "none").strip().lower()
    return n if n in RUNNERS else "none"


def called():
    """What the app calls the person's AI: the project's own name for it (spliced.json "agent": {"name": ...}), "Claude"
    when it has Claude read its imports, and nothing otherwise (the app then says "your AI")."""
    n = str(_agent().get("name") or "").strip()
    return n or ("Claude" if name() == "claude" else "")


def bypass():
    return str(os.environ.get("SPLICED_PERMISSIONS") or _agent().get("permissions") or "ask").strip().lower() == "bypass"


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
        return cmd + ["--permission-mode", "bypassPermissions"]
    return cmd + ["--permission-mode", "acceptEdits", "--allowedTools", ",".join(allowed())]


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


# ---------- the person's own AI, run from the app (agent.py) ----------
# The agents the app can start, each on the person's own plan: what to call it, and how a person signs in to it.
ENGINES = {
    "claude": {"name": "Claude", "plan": "Claude Code, on your Claude plan", "sign_in": ["claude", "/login"],
               "how": "Run claude in a terminal, then type /login"},
    "codex": {"name": "Codex", "plan": "Codex, on your ChatGPT plan", "sign_in": ["codex login"],
              "how": "Run codex login in a terminal"},
}
# What an app session may run besides reading and writing the project's files: Spliced's commands about the project's
# films, boards, profiles and library. Never `keys` (the person's keys), `connect`, `agents`, `setup`, `init`,
# `projects`, `update`, `open` or `mcp`, which reach past the project or are the person's to run.
SESSION_COMMANDS = ("film", "board", "profile", "library", "folders", "reference", "imports", "import", "analyze", "uploads",
                    "stock", "sound", "soundkit", "voice", "kit", "motion", "moves", "doctor")
_SEEN = {}   # engine -> (when, signed in): asking a program takes a moment, so the answer is kept a minute


def signed_in(engine, fresh=False):
    """Is the person signed in to this agent here? Asked of the program itself (`claude auth status`, `codex login
    status`), which says yes or no: Spliced never reads a credential, and keeps nothing but the yes or no."""
    if engine not in ENGINES or not shutil.which(engine):
        return False
    when, ok = _SEEN.get(engine, (0, False))
    if not fresh and time.time() - when < 60:
        return ok
    cmd = ["claude", "auth", "status", "--json"] if engine == "claude" else ["codex", "login", "status"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=15, stdin=subprocess.DEVNULL)
        if engine == "claude":
            try:
                ok = r.returncode == 0 and json.loads(r.stdout or "{}").get("loggedIn") is True
            except (ValueError, AttributeError):
                ok = False
        else:
            ok = r.returncode == 0 and "not logged in" not in (r.stdout + r.stderr).lower()
    except (OSError, subprocess.SubprocessError):
        ok = False
    _SEEN[engine] = (time.time(), ok)
    return ok


def engines(fresh=False):
    """The agents the app can offer: [{id, name, plan, installed, signed_in, sign_in, how}], installed or not."""
    return [{"id": k, **{x: v[x] for x in ("name", "plan", "sign_in", "how")}, "installed": bool(shutil.which(k)),
             "signed_in": signed_in(k, fresh)} for k, v in ENGINES.items()]


def network():
    """May a Codex session's commands reach the network? Only when the project says so (spliced.json "agent": {"network": true})."""
    return _agent().get("network") is True


def session_allowed():
    forms = sorted({"spliced", paths.CLI})
    return (["Read", "Glob", "Grep", "Edit", "MultiEdit", "Write", "TodoWrite", "Skill"]
            + [f"Bash({f})" for f in forms] + [f"Bash({f} {c}:*)" for f in forms for c in SESSION_COMMANDS]
            + ["Bash(npm run:*)", "Bash(npx remotion:*)", "mcp__spliced"])   # (the project's own MCP server: Spliced's commands, and never keys)


def session_denied():
    forms = sorted({"spliced", paths.CLI})
    return (["Read(./.env)", "Read(./.env.*)", "WebFetch", "WebSearch"]
            + [f"Bash({f} {c}:*)" for f in forms for c in ("keys", "reference cookies")])


def _toml(d):
    """A dict as a TOML inline table, which is how Codex takes a whole table in one -c setting."""
    return "{" + ", ".join(f"{json.dumps(k)} = {_toml(v) if isinstance(v, dict) else json.dumps(v)}" for k, v in d.items()) + "}"


def codex_profile():
    """Spliced's permission profile for a Codex session, as -c settings (Codex's permission profiles: the filesystem
    table, read everywhere but .env, write only in the project and the caches; the network off; nobody to ask)."""
    fs = {":root": "read", ":workspace_roots": {".": "write", "**/.env": "deny", "**/.env.*": "deny"},
          ":tmpdir": "write", "/tmp": "write", "~/.cache/uv": "write", "~/.npm": "write"}
    main = paths.main_checkout()
    if main:   # a worktree: its renders and profiles are kept in the main checkout (paths.render_home, profile_home)
        fs[main] = "write"
    return ["-c", 'default_permissions="spliced"', "-c", f"permissions.spliced.filesystem={_toml(fs)}",
            "-c", f"permissions.spliced.network.enabled={'true' if network() else 'false'}", "-c", 'approval_policy="never"']


def session_argv(engine, prompt, resume=None):
    """The command for one turn of an app session: a new session, or the next turn of `resume` (the engine's own id)."""
    if engine == "claude":
        cmd = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose"] + (["--resume", resume] if resume else [])
        home = paths.profile_home()
        if home != paths.ROOT:   # a worktree: its profiles are the main checkout's
            cmd += ["--add-dir", os.path.join(home, paths.LAYOUT["profiles"])]
        if bypass():
            return cmd + ["--permission-mode", "bypassPermissions"]
        return cmd + ["--permission-mode", "acceptEdits", "--allowedTools", ",".join(session_allowed()),
                      "--disallowedTools", ",".join(session_denied())]
    if engine == "codex":
        fence = ["--dangerously-bypass-approvals-and-sandbox"] if bypass() else codex_profile()
        skip = "--skip-" + "git-repo-check"   # a project needn't be a repository: the profile is the fence
        if resume:
            return ["codex", "exec", "resume", "--json", skip, *fence, resume, prompt]
        return ["codex", "exec", "--json", skip, *fence, prompt]
    raise ValueError(f"no agent called {engine}: {', '.join(ENGINES)}")

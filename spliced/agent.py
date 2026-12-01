"""Your own AI, at work in the project from the app: a session on the person's own Claude Code or Codex (runners.py
says which are here and signed in, and how each is fenced in).

The app's AI panel (web/agent.js) starts one with a request ("Make a feature video for the new dashboard"), shows
what it does as plain steps (Reading the profile, Writing the plan, Rendering a draft), and sends it the next turn:
a follow-up, or the notes left on a film in Build. Spliced starts an agent only when the person asks here, on their
own plan, and never hands it a key.

Each turn runs as its own process (`agent.py turn <session> <n>`, started by the server), so a session carries on
when the server restarts for new code; the turn writes what the agent prints, as it comes, beside the session:

  .cache/agent/<id>/session.json      {id, engine, title, created, status, thread, film, turns: [{n, prompt, started, ended, exit}]}
  .cache/agent/<id>/turn-<n>.jsonl    the agent's own stream for that turn (Claude's stream-json, Codex's --json):
                                      the transcript, for the person, kept in the project's .cache and sent nowhere

The server reads them back as events (events(), Reader): {kind: you | step | text | end, text, ...}.
"""
import datetime as dt, json, os, re, secrets, shutil, signal, subprocess, sys, threading

import paths, runners

DIR = os.path.join(paths.CACHE, "agent")
ID = re.compile(r"[a-f0-9]{8}")
# What the agent is told before the person's first words: where it is and how the person sees its work. The rest is the
# project's own instructions (AGENTS.md, Spliced's skills), which both agents read for themselves.
PREAMBLE = """You are working in a Spliced project, asked from Spliced's app, where the person follows your work as steps and \
sees each film in Build as you make it. Follow the project's AGENTS.md and Spliced's skills in .claude/skills/ \
(make-film-hf for a film from a plan, make-film for a Remotion film). Run Spliced's commands as AGENTS.md writes them: \
`film list` lists the films, `film status <slug>` shows one. \
Say the film's slug when you start or change one. The project's service keys are the person's: never open .env. \
Keep your messages short: the person reads them in a narrow panel.

The request:
"""


def now():
    return dt.datetime.now().isoformat(timespec="seconds")


def folder(sid):
    """A session's folder in .cache/agent/: only for an id of ours (eight hex digits), and never anywhere else."""
    if not ID.fullmatch(str(sid)):
        raise KeyError(f"no session {sid}")
    base = os.path.normpath(DIR)
    p = os.path.normpath(os.path.join(base, str(sid)))
    if not p.startswith(base + os.sep):
        raise KeyError(f"no session {sid}")
    return p


def load(sid):
    try:
        with open(os.path.join(folder(sid), "session.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        raise KeyError(f"no session {sid}") from None


def save(s):
    d = folder(s["id"])
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, "session.json.tmp")
    with open(tmp, "w") as f:
        json.dump(s, f, indent=1, ensure_ascii=False)
    os.replace(tmp, os.path.join(d, "session.json"))


def alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, TypeError, ValueError):
        return False


def settle(s):
    """A turn whose process is gone without saying how it ended (the machine slept, it was killed): failed."""
    t = s["turns"][-1] if s.get("turns") else None
    if s.get("status") == "running" and t and not t.get("ended") and not alive(t.get("pid")):
        t.update(ended=now(), exit=t.get("exit", -1))
        s["status"] = "failed"
        s["said"] = s.get("said") or "The agent stopped without a word"
        save(s)
    return s


def summary(s):
    return {k: s.get(k) for k in ("id", "engine", "title", "created", "updated", "status", "film", "said")} | {"turns": len(s.get("turns", []))}


def sessions():
    """Every session in the project, newest first."""
    if not os.path.isdir(DIR):
        return []
    out = []
    for sid in os.listdir(DIR):
        try:
            out.append(summary(settle(load(sid))))
        except KeyError:
            pass
    return sorted(out, key=lambda s: s.get("updated") or s.get("created") or "", reverse=True)


def clean_env():
    """The agent's environment: the person's, without the project's keys or the server's own settings."""
    keys = {k["env"] for k in __import__("apikeys").KEYS}
    drop = {"SPLICED_RESTARTED", "SPLICED_PORT", "SPLICED_PARENT_PID", "SPLICED_PREVIEW_PORT", "SPLICED_PREVIEW_TOKEN", "SPLICED_FOLDER"}
    env = {k: v for k, v in os.environ.items() if k not in keys and k not in drop}
    env["SPLICED_PROJECT"] = paths.ROOT
    return env


def ready(engine):
    """Can this agent start here? None when it can, or a sentence that says what the person does first."""
    e = runners.ENGINES.get(engine)
    if not e:
        raise ValueError(f"no agent called {engine}: {', '.join(runners.ENGINES)}")
    if not shutil.which(engine):
        return f"{e['name']} isn't on this machine"
    if not runners.signed_in(engine, fresh=True):
        return f"{e['name']} isn't signed in here. {e['how']}"
    return None


def start(engine, prompt, film=None):
    """A new session on the person's own agent, its first turn started."""
    prompt = str(prompt or "").strip()
    if not prompt:
        raise ValueError("say what you'd like made")
    why = ready(engine)
    if why:
        raise PermissionError(why)
    s = {"id": secrets.token_hex(4), "engine": engine, "title": prompt.splitlines()[0][:120], "created": now(), "updated": now(),
         "status": "running", "thread": None, "film": film if film and re.fullmatch(r"[\w.-]+", str(film)) else None, "said": "", "turns": []}
    return _turn(s, prompt)


def send(sid, prompt, film=None):
    """The next turn of a session: a follow-up, or notes from Build. The agent carries on where it was."""
    s = settle(load(sid))
    prompt = str(prompt or "").strip()
    if not prompt:
        raise ValueError("say what to do next")
    if s["status"] == "running":
        raise ValueError("it is still working: wait for it, or stop it")
    if not s.get("thread"):
        raise ValueError("this session never got going, so there is nothing to carry on: start a new one")
    why = ready(s["engine"])
    if why:
        raise PermissionError(why)
    if film and re.fullmatch(r"[\w.-]+", str(film)):
        s["film"] = film
    return _turn(s, prompt)


def _turn(s, prompt):
    n = len(s["turns"]) + 1
    s["turns"].append({"n": n, "prompt": prompt, "started": now(), "ended": None, "pid": None, "exit": None})
    s.update(status="running", updated=now(), said="")
    save(s)
    d = folder(s["id"])
    with open(os.path.join(d, f"turn-{n}.err"), "w") as err:
        p = subprocess.Popen([sys.executable, os.path.abspath(__file__), "turn", s["id"], str(n)], cwd=paths.ROOT, env=clean_env(),
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=err, start_new_session=True)
    threading.Thread(target=p.wait, daemon=True).start()   # (reaped when it ends, so it never lingers as a zombie)
    s = load(s["id"])
    if not s["turns"][-1].get("pid"):
        s["turns"][-1]["pid"] = p.pid
        save(s)
    return s


def stop(sid):
    """Stop a session's turn: the agent and anything it started (the turn's whole process group)."""
    s = load(sid)
    t = s["turns"][-1] if s.get("turns") else None
    if s["status"] != "running" or not t:
        return s
    s.update(status="stopped", said="Stopped", updated=now())
    t.update(ended=now(), exit=t.get("exit") if t.get("exit") is not None else -15)
    save(s)
    try:
        os.killpg(int(t["pid"]), signal.SIGTERM)
    except (OSError, TypeError, ValueError):
        pass
    return s


def run_turn(sid, n):
    """`agent.py turn <id> <n>`, in its own process: run the agent on the turn's prompt, keep every line it prints,
    and note its own id for the next turn (Claude's session_id, Codex's thread_id) and how the turn ended."""
    s = load(sid)
    t = s["turns"][n - 1]
    t["pid"] = os.getpid()
    save(s)
    prompt = (PREAMBLE + t["prompt"]) if n == 1 else t["prompt"]
    out_path = os.path.join(folder(sid), f"turn-{n}.jsonl")
    last, failed, code = "", "", 1
    try:
        cmd = runners.session_argv(s["engine"], prompt, s.get("thread") if n > 1 else None)
        p = subprocess.Popen(cmd, cwd=paths.ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    except (OSError, ValueError) as e:
        p, failed = None, str(e)
    if p:
        with open(out_path, "a") as out:
            for line in p.stdout:
                out.write(line if line.endswith("\n") else line + "\n")
                out.flush()
                for ev in parse(s["engine"], line):
                    if ev["kind"] == "thread" and ev["id"] != s.get("thread"):
                        cur = load(sid)
                        cur["thread"] = s["thread"] = ev["id"]
                        save(cur)
                    elif ev["kind"] == "text":
                        last = ev["text"]
                    elif ev["kind"] == "failed":
                        failed = ev["text"]
        code = p.wait()
    s = load(sid)
    t = s["turns"][n - 1]
    if s["status"] == "stopped":   # stop() got there first and has said so
        return
    t.update(ended=now(), exit=code)
    ok = code == 0 and not failed
    s.update(status="done" if ok else "failed", updated=now(),
             said=(last.splitlines()[0][:200] if ok and last else "") if ok else (failed or last or f"The agent stopped (exit {code})")[:400])
    film = film_of(sid)
    if film:
        s["film"] = film
    save(s)


# ---------- what the agent did, in plain words ----------
def unwrap(command):
    """Codex runs each command through a shell (/bin/zsh -lc '...'): the command itself."""
    m = re.match(r"^\S*/(?:ba|z)?sh\s+-l?c\s+(['\"])(.*)\1\s*$", command.strip(), re.S)
    return m.group(2) if m else command.strip()


SPLICED_CMD = re.compile(r"(?:^|[\s;&|(/])(?:spliced|cli\.py|spliced-app)\s+([a-z][\w-]*)(?:\s+([a-z][\w-]*))?")
STEPS = {
    ("profile", "show"): "Reading the profile", ("profile", ""): "Looking at the profiles", ("profile", "learn"): "Keeping a rule in the profile",
    ("film", "new"): "Starting the film", ("film", "guide"): "Reading the guide", ("film", "compile"): "Building the film from the plan",
    ("film", "edit"): "Changing the plan", ("film", "check"): "Checking the film", ("film", "render"): "Rendering a draft",
    ("film", "render-status"): "Waiting for the render", ("film", "sheet"): "Looking at the render", ("film", "status"): "Reading where the film is",
    ("film", "notes"): "Reading the notes", ("film", "note"): "Filing a note", ("film", "done"): "Closing the notes it fixed",
    ("film", "mark"): "Marking a beat", ("film", "context"): "Reading the film's brief", ("film", "specimen"): "Looking at the kit's specimens",
    ("film", ""): "Looking at the films", ("board", ""): "Reading the board", ("library", ""): "Rebuilding the library",
    ("kit", ""): "Looking at the film kit", ("voice", ""): "Working on the voice-over", ("soundkit", ""): "Making the sound",
    ("sound", ""): "Listening to the sound", ("stock", ""): "Looking for footage", ("reference", ""): "Adding a reference film",
    ("uploads", ""): "Looking at the uploads", ("doctor", ""): "Checking what this machine can do", ("folders", ""): "Looking at the folders",
}
FILES = {"storyboard.json": "the storyboard", "film.json": "the plan", "AGENTS.md": "the project's instructions", "CLAUDE.md": "the project's instructions",
         "PROFILE.md": "the profile", "profile.json": "the profile", "review.json": "the notes", "breakdown.json": "a breakdown", "cues.json": "the cues"}


def command_step(command):
    c = unwrap(command)
    m = SPLICED_CMD.search(c)
    if not m and re.search(r"(?:^|[\s;&|(/])(?:spliced|cli\.py|spliced-app)(?:\s+(?:-h|--help))?(?:\s*$|\s*[;&|2>])", c):
        return "Reading Spliced's help"
    if m:
        group, sub = m.group(1), m.group(2) or ""
        return STEPS.get((group, sub)) or STEPS.get((group, "")) or f"Running {group}{' ' + sub if sub else ''}"
    if re.match(r"^npm run (typecheck|check)", c):
        return "Checking the film's code"
    if re.match(r"^npx remotion (still|render)", c):
        return "Rendering a still"
    return "Running " + (c if len(c) <= 60 else c[:58] + "…")


def file_step(path, writing):
    base = os.path.basename(str(path))
    if base == "SKILL.md":
        return f"Reading the {os.path.basename(os.path.dirname(str(path)))} skill"
    what = FILES.get(base, base)
    return f"{'Writing' if writing else 'Reading'} {what}"


def tool_step(name, inp):
    """A Claude Code tool call as one plain line."""
    inp = inp if isinstance(inp, dict) else {}
    if name == "Bash":
        return command_step(str(inp.get("command", "")))
    if name == "Read":
        f = str(inp.get("file_path", ""))
        return f"Looking at {os.path.basename(f)}" if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp")) else file_step(f, False)
    if name in ("Write", "Edit", "MultiEdit"):
        return file_step(inp.get("file_path", ""), True)
    if name in ("Glob", "Grep", "LS"):
        return "Looking through the project"
    if name == "TodoWrite":
        return "Planning the steps"
    if name.startswith("mcp__spliced__"):   # Spliced's own tools over MCP: each is a command
        return command_step("spliced " + name[len("mcp__spliced__"):].replace("_", " "))
    if name == "ToolSearch":
        return "Looking for a tool"
    if name == "Skill":
        return f"Following the {inp.get('skill') or inp.get('command') or ''} skill".replace("  ", " ")
    return f"Using {name}"


def parse(engine, line):
    """One line an agent printed -> events: {kind: thread, id} | {kind: step, text, detail} | {kind: text, text} |
    {kind: failed, text}. Anything that isn't the agent's own format is left out (the transcript keeps it)."""
    try:
        ev = json.loads(line)
    except ValueError:
        return []
    if not isinstance(ev, dict):
        return []
    out = []
    if engine == "claude":
        if ev.get("session_id") and ev.get("type") in ("system", "result"):
            out.append({"kind": "thread", "id": str(ev["session_id"])})
        if ev.get("type") == "assistant":
            for c in (ev.get("message") or {}).get("content") or []:
                if c.get("type") == "text" and str(c.get("text", "")).strip():
                    out.append({"kind": "text", "text": c["text"].strip()})
                elif c.get("type") == "tool_use":
                    out.append({"kind": "step", "text": tool_step(c.get("name", ""), c.get("input")),
                                "detail": json.dumps(c.get("input", {}), ensure_ascii=False)[:300]})
        elif ev.get("type") == "result" and (ev.get("is_error") or ev.get("subtype", "success") != "success"):
            out.append({"kind": "failed", "text": str(ev.get("result") or ev.get("subtype") or "The agent stopped")})
    else:
        typ, it = ev.get("type"), ev.get("item") or {}
        if typ == "thread.started" and ev.get("thread_id"):
            out.append({"kind": "thread", "id": str(ev["thread_id"])})
        elif typ == "item.started" and it.get("type") == "command_execution":
            out.append({"kind": "step", "text": command_step(str(it.get("command", ""))), "detail": unwrap(str(it.get("command", "")))[:300]})
        elif typ == "item.completed":
            k = it.get("type")
            if k == "agent_message" and str(it.get("text", "")).strip():
                out.append({"kind": "text", "text": it["text"].strip()})
            elif k == "file_change":
                for ch in it.get("changes") or []:
                    out.append({"kind": "step", "text": file_step(ch.get("path", ""), True), "detail": f"{ch.get('kind', '')} {ch.get('path', '')}".strip()})
            elif k == "mcp_tool_call":
                out.append({"kind": "step", "text": f"Using {it.get('tool') or it.get('server') or 'a tool'}"})
            elif k == "web_search":
                out.append({"kind": "step", "text": "Searching the web", "detail": str(it.get("query", ""))[:200]})
            elif k == "error" and it.get("message"):
                out.append({"kind": "failed", "text": str(it["message"])})
        elif typ in ("turn.failed", "error"):
            msg = (ev.get("error") or {}).get("message") if isinstance(ev.get("error"), dict) else ev.get("message")
            out.append({"kind": "failed", "text": str(msg or "The agent stopped")})
    return out


FILM_IN = re.compile(r"(?:film\s+(?:new|compile|render|check|edit|sheet|status|notes|context)\s+['\"]?([\w.-]+))|(?:videos/([\w.-]+)/)|(?:remotion/src/films/([\w.-]+)/)")


def film_in(text):
    """The film a step names, if any: `film render <slug>`, videos/<slug>/, remotion/src/films/<slug>/."""
    found = [next(g for g in m.groups() if g) for m in FILM_IN.finditer(str(text))]
    found = [f for f in found if not f.startswith("-") and f not in ("assets", "compositions")]
    return found[-1] if found else None


class Reader:
    """A session's events, read as they are written: next() gives the ones since the last call."""

    def __init__(self, sid):
        self.sid, self.offsets, self.turns_seen, self.ended, self.i = sid, {}, 0, set(), 0
        self.buf, self.film = {}, None

    def next(self):
        s = settle(load(self.sid))
        out = []
        for t in s["turns"]:
            n = t["n"]
            if n > self.turns_seen:
                out.append({"kind": "you", "text": t["prompt"], "at": t["started"], "turn": n})
                self.turns_seen = n
            path = os.path.join(folder(self.sid), f"turn-{n}.jsonl")
            try:
                with open(path) as f:
                    f.seek(self.offsets.get(n, 0))
                    chunk = f.read()
                    self.offsets[n] = f.tell()
            except OSError:
                chunk = ""
            data = self.buf.pop(n, "") + chunk
            lines = data.split("\n")
            if lines and lines[-1]:
                self.buf[n] = lines.pop()   # half a line: the rest comes with the next read
            for line in lines:
                for ev in parse(s["engine"], line):
                    if ev["kind"] in ("step", "text"):
                        out.append({**ev, "turn": n})
                    if ev["kind"] == "step":
                        self.film = film_in(ev.get("detail", "")) or self.film
            if t.get("ended") and n not in self.ended and (n < len(s["turns"]) or s["status"] != "running"):
                self.ended.add(n)
                last = n == len(s["turns"])
                state = s["status"] if last else ("done" if t.get("exit") == 0 else "failed")
                out.append({"kind": "end", "state": state, "text": s.get("said", "") if last else "", "turn": n})
        for ev in out:
            ev["i"] = self.i
            self.i += 1
        return s, out


def events(sid):
    """Everything a session has done so far: (session, [events])."""
    return Reader(sid).next()


def film_of(sid):
    """The film a session has been making: the last one its steps name."""
    try:
        rd = Reader(sid)
        rd.next()
    except KeyError:
        return None
    return rd.film


def view(sid):
    """A session as the app shows it: its summary and its events."""
    rd = Reader(sid)
    s, evs = rd.next()
    return {**summary(s), "film": rd.film or s.get("film"), "events": evs}


def main():
    a = sys.argv[1:]
    if a[:1] == ["turn"] and len(a) == 3:
        return run_turn(a[1], int(a[2]))
    sys.exit("usage: agent.py turn <session> <n>   (the app starts this; a session is begun from the app's AI panel)")


if __name__ == "__main__":
    main()

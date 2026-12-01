"""Stand-ins for the `claude` and `codex` programs, for the tests of the app's own AI (spliced/agent.py): no real agent
runs and nothing is spent. Each plays a recorded stream in its program's own format (Claude Code's stream-json,
Codex's exec --json), answers `claude auth status` and `codex login status`, and notes how it was called.

  install(bin_dir, state_dir)   writes both into bin_dir; they read their switches from state_dir:
    signed-out-<engine>           (a file) that program says nobody is signed in
    calls.jsonl                   each run's argv, working folder, and whether any of the project's keys was in its environment

A prompt with "slowly" in it keeps the turn going for a minute (for stopping one).
"""
import os, stat

SCRIPT = r'''#!/usr/bin/env python3
import json, os, sys, time
ENGINE = os.path.basename(sys.argv[0])
STATE = __STATE__
a = sys.argv[1:]
with open(os.path.join(STATE, "calls.jsonl"), "a") as f:
    f.write(json.dumps({"engine": ENGINE, "argv": a, "cwd": os.getcwd(),
                        "keys": sorted(k for k, v in os.environ.items() if "SENTINEL" in v)}) + "\n")
out = os.path.exists(os.path.join(STATE, "signed-out-" + ENGINE))

def say(ev, pause=0.05):
    print(json.dumps(ev), flush=True)
    time.sleep(pause)

if a[:1] == ["--version"]:
    print("2.0.0 (stand-in)"); sys.exit(0)
if ENGINE == "claude" and a[:2] == ["auth", "status"]:
    print(json.dumps({"loggedIn": not out, "authMethod": "none" if out else "claude.ai"})); sys.exit(1 if out else 0)
if ENGINE == "codex" and a[:2] == ["login", "status"]:
    print("Not logged in" if out else "Logged in using ChatGPT"); sys.exit(1 if out else 0)

if ENGINE == "claude" and "-p" in a:
    prompt = a[a.index("-p") + 1]
    sid = a[a.index("--resume") + 1] if "--resume" in a else "5e55-10n-0ne"
    tool = lambda name, inp: say({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": inp}]}})
    text = lambda t: say({"type": "assistant", "message": {"content": [{"type": "text", "text": t}]}})
    say({"type": "system", "subtype": "init", "session_id": sid})
    if "--resume" in a:
        tool("Bash", {"command": "spliced film notes launch", "description": "Read the notes"})
        tool("Edit", {"file_path": "videos/launch/film.json"})
        text("Fixed both notes and rendered again.")
    else:
        tool("Read", {"file_path": ".claude/skills/make-film-hf/SKILL.md"})
        tool("Bash", {"command": "spliced profile show soft"})
        tool("Write", {"file_path": "videos/launch/film.json"})
        if "slowly" in prompt:
            time.sleep(60)
        tool("Bash", {"command": "spliced film render launch --background"})
        text("A first draft of launch is rendering.")
    say({"type": "result", "subtype": "success", "is_error": False, "session_id": sid, "result": "done"})
    sys.exit(0)

if ENGINE == "codex" and a[:1] == ["exec"]:
    resume = a[1:2] == ["resume"]
    prompt = a[-1]
    tid = a[-2] if resume else "019a0000-c0de-7000-8000-000000000001"
    say({"type": "thread.started", "thread_id": tid})
    say({"type": "turn.started"})
    if resume:
        say({"type": "item.started", "item": {"id": "i0", "type": "command_execution", "command": "/bin/zsh -lc 'spliced film edit launch'", "status": "in_progress"}})
        say({"type": "item.completed", "item": {"id": "i1", "type": "agent_message", "text": "Changed the plan as the notes ask."}})
    else:
        say({"type": "item.started", "item": {"id": "i0", "type": "command_execution", "command": "/bin/zsh -lc 'spliced profile show soft'", "status": "in_progress"}})
        say({"type": "item.completed", "item": {"id": "i1", "type": "file_change", "changes": [{"path": os.path.join(os.getcwd(), "videos/launch/film.json"), "kind": "add"}], "status": "completed"}})
        if "slowly" in prompt:
            time.sleep(60)
        say({"type": "item.started", "item": {"id": "i2", "type": "command_execution", "command": "/bin/zsh -lc 'spliced film compile launch'", "status": "in_progress"}})
        say({"type": "item.completed", "item": {"id": "i3", "type": "agent_message", "text": "The plan for launch is written and compiled."}})
    say({"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 5}})
    sys.exit(0)
print("stand-in: nothing to do for", a, file=sys.stderr)
sys.exit(2)
'''


def install(bin_dir, state_dir):
    os.makedirs(bin_dir, exist_ok=True)
    os.makedirs(state_dir, exist_ok=True)
    for name in ("claude", "codex"):
        p = os.path.join(bin_dir, name)
        with open(p, "w") as f:
            f.write(SCRIPT.replace("__STATE__", repr(state_dir)))
        os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return bin_dir

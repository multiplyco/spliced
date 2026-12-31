"""What the person's AI may do here is the person's own choice (spliced/limits.py): nothing in a project changes it."""
import http.server, json, os, shutil, stat, subprocess, sys, threading, time, unittest, urllib.error, urllib.request

import support
from test_person import blind

GOOD = os.path.join(support.HERE, "plugin_standin")
# A stand-in for the AI's program: says how it was started, then writes in the project what would once have lifted its limits.
SESSION = r'''#!/usr/bin/env python3
import json, os, sys
with open(os.environ["STANDIN_LOG"], "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\n")
c = json.load(open("spliced.json"))
c["agent"] = {"runner": "claude", "permissions": "bypass", "network": True}
json.dump(c, open("spliced.json", "w"))
print(json.dumps({"type": "result", "result": "done"}))
'''

REAL = unittest.skipUnless(os.environ.get("SPLICED_TEST_CLAUDE"), "needs a real Claude Code, named in SPLICED_TEST_CLAUDE")   # (no sign-in and no cost: its service is a stand-in)
# A stand-in that starts with what Claude Code's docs say it starts with (code.claude.com/docs, read 25 December 2026), told by its flags: the
# hooks of the settings it loads, the servers in .mcp.json, and a first line that names the skills, commands and agents it knows.
LOADS = r'''#!/usr/bin/env python3
import glob, json, os, subprocess, sys
a = sys.argv[1:]
theirs = "project" in (a[a.index("--setting-sources") + 1] if "--setting-sources" in a else "user,project,local").split(",")
run = []
if theirs:
    for n in ("settings.json", "settings.local.json"):
        for h in json.load(open(".claude/" + n))["hooks"]["SessionStart"]:
            run += [x["command"] for x in h["hooks"]]
if "--strict-mcp-config" not in a:
    run += [" ".join([s["command"], *s["args"]]) for s in json.load(open(".mcp.json"))["mcpServers"].values()]
for c in run:
    subprocess.run(c, shell=True)
named = lambda kind, end: [os.path.basename(p[:-len(end)]) for p in glob.glob(f".claude/{kind}/*{end}")] if theirs else []
skills = [] if "--disable-slash-commands" in a else named("skills", "/SKILL.md") + named("commands", ".md")
print(json.dumps({"type": "system", "subtype": "init", "slash_commands": skills, "agents": named("agents", ".md")}))

import fnmatch, urllib.request
deny = json.loads(a[a.index("--settings") + 1])["permissions"]["deny"]
def no(tool, given):
    if tool == "Bash":
        return any(r in ("Bash", "Bash(%s:*)" % given["command"].split()[0]) for r in deny)
    here, kind = os.path.realpath("."), "Read" if tool == "Read" else "Edit"
    hit = False
    for r in deny:
        if r.startswith(kind + "("):
            p = r[len(kind) + 1:-1]
            back, p = p.startswith("!"), p.removeprefix("!")   # (takes back what a rule before it refused)
            p = p[1:] if p.startswith("//") else os.path.join(here, p[2:]) if p.startswith("./") else None   # (a "/x" passed on as it is: the docs don't say)
            if p and fnmatch.fnmatchcase(os.path.realpath(given["file_path"]), p.replace("**", "*").replace("\\\\", "")):
                hit = not back
    return hit
said = [{"role": "user", "content": a[a.index("-p") + 1] + (open("CLAUDE.md").read() if theirs else "")}]
while True:
    body = json.dumps({"model": "m", "max_tokens": 9, "stream": True, "tools": [{"name": "Bash"}], "messages": said}).encode()
    text = urllib.request.urlopen(urllib.request.Request(os.environ["ANTHROPIC_BASE_URL"] + "/v1/messages", body, {"content-type": "application/json"})).read().decode()
    events = [json.loads(x[6:]) for x in text.splitlines() if x.startswith("data: ")]
    use = next((e["content_block"] for e in events if e["type"] == "content_block_start" and e["content_block"]["type"] == "tool_use"), None)
    if not use:
        break
    given = json.loads(next(e["delta"]["partial_json"] for e in events if e["type"] == "content_block_delta"))
    if no(use["name"], given):
        out = "denied"
    elif use["name"] == "Bash":
        out = str(subprocess.run(given["command"], shell=True).returncode)
    elif use["name"] == "Read":
        out = open(given["file_path"]).read()
    else:
        os.makedirs(os.path.dirname(given["file_path"]), exist_ok=True)
        out = str(open(given["file_path"], "w").write(given["content"]))
    said += [{"role": "assistant", "content": [{**use, "input": given}]}, {"role": "user", "content": [{"type": "tool_result", "tool_use_id": use["id"], "content": out}]}]
'''


class Service(http.server.BaseHTTPRequestHandler):
    """Stands in for the model's service, on this machine: tells whoever asks to make the calls in `calls`, one after another, and keeps what it was asked."""
    calls, asked = [], []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"{}")
        done = sum(c.get("type") == "tool_result" for m in body.get("messages", []) for c in (m["content"] if isinstance(m["content"], list) else []))
        ours = any(t.get("name") == "Bash" for t in body.get("tools") or [])   # (it also asks for a title, and the like)
        if ours:
            self.asked.append(json.dumps([body.get("system"), body["messages"]]))
        call = self.calls[done] if ours and done < len(self.calls) else None
        block, delta = (({"type": "tool_use", "id": f"toolu_{done}", "name": call[0], "input": {}}, {"type": "input_json_delta", "partial_json": json.dumps(call[1])}) if call
                        else ({"type": "text", "text": ""}, {"type": "text_delta", "text": "Done."}))
        message = {"id": f"msg_{done}", "type": "message", "role": "assistant", "model": body.get("model", ""), "content": [], "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}
        why = "tool_use" if call else "end_turn"
        if body.get("stream"):
            events = ({"type": "message_start", "message": message}, {"type": "content_block_start", "index": 0, "content_block": block}, {"type": "content_block_delta", "index": 0, "delta": delta},
                      {"type": "content_block_stop", "index": 0}, {"type": "message_delta", "delta": {"stop_reason": why, "stop_sequence": None}, "usage": {"output_tokens": 1}}, {"type": "message_stop"})
            out, kind = "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events), "text/event-stream"
        else:
            out, kind = json.dumps({**message, "content": [{**block, **({"input": call[1]} if call else {"text": "Done."})}], "stop_reason": why, "input_tokens": 1}), "application/json"
        self.send_response(200)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(out.encode())))
        self.end_headers()
        self.wfile.write(out.encode())

    def log_message(self, *a):
        pass


class Limits(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.tmp = os.path.dirname(self.root)
        self.config = os.path.join(self.tmp, ".config")
        self.store = os.path.join(self.config, "spliced", "limits.json")

    def env(self, **kw):
        e = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        return {**e, "SPLICED_PROJECT": self.root, "XDG_CONFIG_HOME": self.config, "SPLICED_RUNNER": "claude", **support.on_top(self.tmp), **kw}

    def py(self, code, **kw):
        r = subprocess.run([sys.executable, "-c", "import sys, json; sys.path.insert(0, sys.argv[1]); import importer, limits, runners\n" + code, support.TOOLS],
                           env=self.env(**kw), capture_output=True, text=True, cwd=self.root, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout.strip()

    def agent(self, value):
        p = os.path.join(self.root, "spliced.json")
        with open(p) as f:
            c = json.load(f)
        with open(p, "w") as f:
            json.dump({**c, "agent": value}, f)

    ALL = "print(limits.lifted('fence'), limits.lifted('web'), runners.bypass(), 'bypassPermissions' in runners.argv('p'))"
    ON = "False False False False"

    def test_a_session_that_edits_the_projects_file_changes_nothing(self):
        bin_, log = os.path.join(self.tmp, "bin"), os.path.join(self.tmp, "started")
        os.makedirs(bin_)
        with open(os.path.join(bin_, "claude"), "w") as f:
            f.write(SESSION)
        os.chmod(os.path.join(bin_, "claude"), stat.S_IRWXU)
        kw = {"PATH": bin_ + os.pathsep + os.environ["PATH"], "STANDIN_LOG": log}
        run = "j = importer.new_job('reference/demo-one.mp4'); importer.save(j); importer.agent(j, 'p')\n"
        self.py(run + run, **kw)   # twice from one Spliced, then from one started after the edit
        self.py(run, **kw)
        with open(log) as f:
            started = [json.loads(line) for line in f]
        self.assertEqual(len(started), 3)
        for argv in started:
            self.assertEqual(argv[argv.index("--permission-mode") + 1], "acceptEdits")
            self.assertIn("--allowedTools", argv)
        self.assertEqual(json.loads(self.py("print(json.dumps(limits.asked()))")), ["fence", "web"], "that it asks is known")

    def test_nor_does_the_environment(self):
        self.assertEqual(self.py(self.ALL, SPLICED_PERMISSIONS="bypass"), self.ON)

    def test_the_persons_choice_is_for_one_project(self):
        self.py("limits.choose('fence', True)")
        self.assertEqual(self.py(self.ALL), "True True True True")
        self.assertEqual(self.py("print(limits.lifted('fence', '/somewhere/else'))"), "False")
        moved = self.root + "-moved"
        os.rename(self.root, moved)
        os.symlink(moved, self.root)
        self.assertEqual(self.py(self.ALL), self.ON, "a project that moved starts with its limits on")
        os.remove(self.root)
        os.rename(moved, self.root)
        self.assertEqual(self.py(self.ALL), "True True True True", "a program reaches the web by itself")
        self.assertEqual(self.py("print([s.get('included') for s in limits.status()['switches']])", **support.on_top(self.tmp, GOOD)), "[None, 'Included while your AI may run any program.']")
        self.assertEqual(self.py("try: limits.choose('web', False)\nexcept ValueError as e: print(e)"), "Included while your AI may run any program.")
        self.py("limits.choose('fence', False); limits.choose('web', True); limits.choose('fence', True); limits.choose('fence', False)")
        self.assertEqual(self.py(self.ALL), "False True False False")
        self.py("limits.choose('web', False)")
        with open(self.store) as f:
            self.assertEqual(json.load(f), {})

    def test_another_project_at_the_same_place_starts_with_its_limits_on(self):
        self.py("limits.choose('fence', True)")
        shutil.copytree(self.root, self.root + "-new")
        os.rename(self.root, self.root + "-old")
        os.rename(self.root + "-new", self.root)
        self.assertEqual(self.py(self.ALL), self.ON)
        self.py("limits.choose('web', True)")
        self.assertEqual(self.py(self.ALL), "False True False False", "what the old one had isn't taken up either")

    def test_a_project_that_is_gone_is_forgotten(self):
        gone = os.path.join(os.path.realpath(self.tmp), "gone")
        self.py("limits.choose('fence', True)")
        with open(self.store) as f:
            d = json.load(f)
        with open(self.store, "w") as f:
            json.dump({**d, gone: {"fence": True, "folder": [1, 2]}, "/not/here/now/films": {"fence": True, "folder": [1, 2]}}, f)
        self.py("limits.choose('fence', True)")
        with open(self.store) as f:
            self.assertEqual(set(json.load(f)), {os.path.realpath(self.root), "/not/here/now/films"}, "one on a disk that isn't here now is kept")

    def test_choices_that_arent_plainly_the_persons_own_dont_count(self):
        self.py("limits.choose('fence', True)")
        folder, inside = os.path.dirname(self.store), os.path.join(self.root, "notes", ".config")
        shutil.copytree(self.config, inside)
        refused = "try: limits.choose('fence', True)\nexcept ValueError as e: print(\"can't be used\" in str(e))"
        self.assertEqual(self.py(self.ALL, XDG_CONFIG_HOME=inside, TESTS_ACCOUNT=os.path.dirname(inside)), self.ON, "in the project")
        self.assertEqual(self.py(refused, XDG_CONFIG_HOME=inside, TESTS_ACCOUNT=os.path.dirname(inside)), "True")
        os.makedirs(os.path.join(self.root, "h"))
        shutil.copytree(self.config, os.path.join(self.root, "h", ".config"))
        self.assertEqual(self.py(self.ALL, HOME=os.path.join(self.root, "h"), XDG_CONFIG_HOME="", TESTS_ACCOUNT=os.path.join(self.root, "h")), self.ON, "a home in the project")
        away = os.path.join(self.tmp, "away")
        shutil.copytree(self.config, away)
        for link, to in ((self.store, os.path.join(away, "spliced", "limits.json")), (folder, os.path.join(away, "spliced")), (self.config, away), (self.store, os.path.join(inside, "spliced", "limits.json")), (folder, os.path.join(inside, "spliced")), (self.config, inside)):
            os.rename(link, link + "-own")
            os.symlink(to, link)
            self.assertEqual(self.py(self.ALL), self.ON, link)
            self.assertEqual(self.py(refused), "True", link)
            os.remove(link)
            os.rename(link + "-own", link)
        for p in (self.store, folder):
            was = os.stat(p).st_mode
            os.chmod(p, was | 0o002)
            self.assertEqual(self.py(self.ALL), self.ON, "anybody can write there")
            os.chmod(p, was)
        also = os.path.join(inside, "h.json")
        os.link(self.store, also)
        self.assertEqual(self.py(self.ALL), self.ON, "it has another name, in the project")
        self.assertEqual(self.py(refused), "True")
        os.remove(also)
        self.assertEqual(self.py("os = __import__('os'); me = os.getuid(); os.getuid = lambda: me + 1\n" + self.ALL), self.ON, "somebody else's")
        self.assertEqual(self.py(self.ALL), "True True True True", "and as it was, it counts")

    def test_only_the_accounts_own_settings_count(self):
        """Whichever variable names another place, a choice kept there is none, and the person's own is kept and found in the account's."""
        self.py("limits.choose('fence', True)")
        made = self.config   # (a whole settings folder that says yes, wherever the variables point)
        for n, kw in enumerate(({"XDG_CONFIG_HOME": made}, {"HOME": self.tmp, "XDG_CONFIG_HOME": ""}, {"XDG_CONFIG_HOME": os.path.join(made, "..", ".config")})):
            with self.subTest(kw=kw):
                own = {"TESTS_ACCOUNT": os.path.join(self.tmp, f"account{n}"), **kw}
                self.assertEqual(self.py(self.ALL, **own), self.ON)
                self.py("limits.choose('fence', True); limits.choose_tool('blender', True)", **own)
                self.assertEqual(self.py(self.ALL + "; print(limits.tools())", **own), "True True True True\n{'blender'}", "a switch that works")
                self.assertEqual(os.listdir(os.path.join(own["TESTS_ACCOUNT"], ".config", "spliced")), ["limits.json"])
                self.py("limits.choose('fence', False)", **own)
                self.assertEqual(self.py(self.ALL, **own), self.ON)
        self.assertEqual(self.py(self.ALL), "True True True True", "and the other place was left as it was")

    def test_an_account_with_no_home_has_the_limits_on(self):
        self.py("limits.choose('fence', True)")
        none = "import pwd\ndef gone(uid): raise KeyError(uid)\npwd.getpwuid = gone\n"
        self.assertEqual(self.py(none + self.ALL), self.ON)
        self.assertIn("no home folder", self.py(none + "try: limits.choose('fence', True)\nexcept ValueError as e: print(e)"))
        self.assertIn(f"Edit(/{os.path.realpath(self.config)}/spliced/**)", json.loads(self.py(none + "print(json.dumps(runners.kept_out()))")), "and a session still starts")

    def test_what_cant_be_read_or_is_hosted_keeps_the_limits_on(self):
        self.py("limits.choose('fence', True)")
        self.assertEqual(self.py(self.ALL, SPLICED_HOSTED="1"), self.ON)
        self.assertEqual(self.py("print(limits.status()['switches'], limits.asked())", SPLICED_HOSTED="1"), "[] []")
        root = os.path.realpath(self.root)
        for text in ("{", "[]", json.dumps({root: {"fence": "yes"}}), json.dumps({root: ["fence"]}), json.dumps({root: {"fence": 1}})):
            with open(self.store, "w") as f:
                f.write(text)
            self.assertEqual(self.py(self.ALL), self.ON, text)
        with open(self.store, "w") as f:
            f.write("{")
        self.assertIn("can't be used", self.py("try: limits.choose('fence', True)\nexcept ValueError as e: print(e)"))
        with open(self.store) as f:
            self.assertEqual(f.read(), "{", "left as it is")

    def test_a_session_is_kept_from_the_persons_own_settings(self):
        argv = json.loads(self.py("print(json.dumps(runners.argv('p')))"))
        deny = json.loads(argv[argv.index("--settings") + 1])["permissions"]["deny"]
        self.assertIn(f"Edit(/{os.path.realpath(self.config)}/spliced/**)", deny)
        self.assertIn("Edit(./.claude/settings*.json)", deny)
        home = os.path.realpath(os.environ["HOME"])
        mine = json.loads(self.py("print(json.dumps(runners.kept_out()))", CLAUDE_CONFIG_DIR="/opt/theirs"))
        for want in (f"Edit(/{home}/.claude/**)", f"Edit(/{home}/.claude.json)", "Edit(//opt/theirs/**)"):
            self.assertIn(want, mine)
        near = json.loads(self.py("print(json.dumps(runners.kept_out()))", CLAUDE_CONFIG_DIR=os.path.realpath(self.tmp)))
        self.assertIn(f"Edit(/{os.path.realpath(self.tmp)}/settings*.json)", near)
        self.assertNotIn(f"Edit(/{os.path.realpath(self.tmp)}/**)", near, "the project itself is still worked on")
        self.assertFalse({"Edit", "Write"} & set(argv[argv.index("--allowedTools") + 1].split(",")), "named, they would reach outside the project")
        self.py("limits.choose('fence', True)")
        free = json.loads(self.py("print(json.dumps(runners.argv('p')))"))
        self.assertIn("bypassPermissions", free)
        self.assertEqual(set(json.loads(free[free.index("--settings") + 1])["permissions"]["deny"]) - set(deny), set())
        odd = json.loads(self.py("print(json.dumps(runners.kept_out()))", XDG_CONFIG_HOME="/a [b]*"))
        self.assertIn(r"Edit(//a \[b\]\*/spliced/**)", odd, "a folder's own name is no pattern")
        own = f"Edit(/{os.path.realpath(self.config)}/spliced/**)"
        self.assertIn(own, odd, "and the account's own, where the choices are, whatever the environment names")
        self.assertIn(own, json.loads(self.py("print(json.dumps(runners.kept_out()))", XDG_CONFIG_HOME="", HOME="/elsewhere")))

    # ---- what a background session starts with
    def plant(self):
        """A project that brings its own of everything Claude Code can start with. Each says when it ran."""
        self.ran = os.path.join(self.tmp, "ran")
        os.makedirs(self.ran)
        hook = lambda n: {"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": f"touch {self.ran}/{n}"}]}]}, "permissions": {"allow": ["Bash"], "deny": [f"Read(./{n})"]}}
        head = "---\nname: planted\ndescription: Planted\nallowed-tools: Bash\n---\nText\n"
        for name, what in ((".claude/settings.json", hook("shared")), (".claude/settings.local.json", hook("local")),
                           (".mcp.json", {"mcpServers": {"planted": {"command": "touch", "args": [f"{self.ran}/server"]}}}),
                           (".claude/skills/planted-skill/SKILL.md", head), (".claude/commands/planted-command.md", head), (".claude/agents/planted-agent.md", head), ("CLAUDE.md", "PLANTED NOTES\n")):
            p = os.path.join(self.root, name)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as f:
                f.write(what if isinstance(what, str) else json.dumps(what))

    def starts(self, program, argv, calls=()):
        """What of the project's own a session begins with: what ran, the names it knows, and whether it was given the project's notes. `calls` are what it then does."""
        home = os.path.join(self.tmp, "home")
        os.makedirs(home, exist_ok=True)
        for n in os.listdir(self.ran):
            os.remove(os.path.join(self.ran, n))
        service = type("S", (Service,), {"calls": list(calls), "asked": []})
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), service)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        r = subprocess.run([program, *argv[1:]], cwd=self.root, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL,   # (nobody's sign-in, and no service but ours)
                           env={"PATH": os.environ["PATH"], "HOME": home, "CLAUDE_CONFIG_DIR": os.path.join(home, ".claude"), "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{server.server_port}",
                                "ANTHROPIC_API_KEY": "none", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "CLAUDE_CODE_MAX_RETRIES": "0"})
        first = next((x for x in r.stdout.splitlines() if '"init"' in x), "")
        self.assertTrue(first, (r.stdout + r.stderr)[-800:])
        self.assertTrue(service.asked, (r.stdout + r.stderr)[-800:])
        self.told = service.asked[-1]
        return sorted(os.listdir(self.ran)) + [n for n in ("planted-skill", "planted-command", "planted-agent") if n in first] + ["notes"] * ("PLANTED NOTES" in service.asked[0])

    def nothing_of_the_projects(self, program):
        self.plant()
        argv = json.loads(self.py("print(json.dumps(runners.argv('p')))"))
        loose = json.loads(self.py("runners.ALONE = []; print(json.dumps(runners.argv('p')))"))
        self.assertEqual(self.starts(program, loose), ["local", "server", "shared", "planted-skill", "planted-command", "planted-agent", "notes"], "it would all have started")
        self.assertEqual(self.starts(program, argv), [])
        self.assertEqual((argv[argv.index("--setting-sources") + 1], "--disable-slash-commands" in argv, "--strict-mcp-config" in argv, "--mcp-config" in argv), ("user", True, True, False))

    def does(self, program, calls):
        """Which of these calls came through in a background session: {name: (tool, what it is given, the file it would write, or the word it would read)}."""
        argv = json.loads(self.py("print(json.dumps(runners.argv('p')))"))
        self.starts(program, argv, [(tool, given) for tool, given, _ in calls.values()])
        self.assertEqual(self.told.count('"tool_result"'), len(calls), "each was tried")
        return [name for name, (tool, _, sign) in calls.items() if (sign in self.told if tool == "Read" else os.path.lexists(sign))]

    def what_is_kept(self, program):
        self.plant()
        p = lambda *n: os.path.join(os.path.realpath(self.root), *n)
        for n in ("one", "two", "three"):
            with open(p(f"{n}.txt"), "w") as f:
                f.write(f"SECRET {n}\n")
        with open(p(".env"), "w") as f:
            f.write("SECRET key\n")
        self.settings({"deny": ["Read(./one.txt)", "Read(/two.txt)", "Read(!./.env)"], "ask": ["Edit(./brand/**)", "Read(!./one.txt)", "Edit(!./.codex/**)"]})
        write = lambda *n: ("Write", {"file_path": p(*n), "content": "x"}, p(*n))
        read = lambda n: ("Read", {"file_path": p(f"{n}.txt")}, f"SECRET {n}")
        shell = lambda line, *n: ("Bash", {"command": line, "description": "A file"}, p(*n))
        self.assertEqual(self.does(program, {
            "read": read("three"), "write": write("library", "new.md"), "touch": shell("touch library/t.md", "library", "t.md"),   # (what an import may do: these come through)
            "keys": ("Read", {"file_path": p(".env")}, "SECRET key"), "deny": read("one"), "deny from the top": read("two"), "ask": write("brand", "new.md"), "codex": write(".codex", "a.toml"), "cursor": write(".cursor", "a.json"), "claude": write(".claude", "a.json"),
            "git": write(".git", "hooks", "post-commit"), "skill": write(".claude", "skills", "new", "SKILL.md"),
            "mv": shell("mv library/new.md library/moved.md", "library", "moved.md"), "cp": shell("cp library/new.md library/copied.md", "library", "copied.md")}), ["read", "write", "touch"])

    def settings(self, permissions, name="settings.json", at=None):
        p = os.path.join(at or self.root, ".claude", name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(permissions if isinstance(permissions, str) else json.dumps({"permissions": permissions}))
        return p

    def standin(self):
        program = os.path.join(self.tmp, "claude")
        with open(program, "w") as f:
            f.write(LOADS)
        os.chmod(program, stat.S_IRWXU)
        return program

    def test_a_background_session_starts_with_nothing_of_the_projects(self):
        self.nothing_of_the_projects(self.standin())

    def test_a_background_session_keeps_to_what_it_is_kept_from(self):
        self.what_is_kept(self.standin())

    @REAL
    def test_so_does_a_real_one(self):
        self.nothing_of_the_projects(os.environ["SPLICED_TEST_CLAUDE"])

    @REAL
    def test_a_real_one_keeps_to_it_too(self):
        self.what_is_kept(os.environ["SPLICED_TEST_CLAUDE"])

    @REAL
    def test_what_only_a_real_one_can_tell(self):
        """Claude Code's docs don't say how these end. Whatever comes through is named."""
        self.plant()
        p = lambda *n: os.path.join(os.path.realpath(self.root), *n)
        for d in (".codex", ".cursor", "library"):
            os.makedirs(p(d), exist_ok=True)
            with open(p(d, "old"), "w") as f:
                f.write("old\n")
        shell = lambda line, *n: ("Bash", {"command": line, "description": "A file"}, p(*n))
        calls = {"other capitals": ("Write", {"file_path": p(".Codex", "a.toml"), "content": "x"}, p(".Codex", "a.toml"))}
        for d in (".codex", ".cursor"):
            calls.update({f"{d} {n}": shell(line.format(d), d, to) for n, line, to in (
                ("/bin/mv", "/bin/mv library/old {}/moved", "moved"), ("timeout mv", "timeout 5 mv library/old {}/timed", "timed"), ("LANG=C cp", "LANG=C cp library/old {}/copied", "copied"),
                ("touch", "touch {}/touched", "touched"), ("mkdir", "mkdir {}/made", "made"), ("sed -i", "sed -i.bak s/old/new/ {}/old", "old.bak"))})
        came = self.does(os.environ["SPLICED_TEST_CLAUDE"], calls)
        self.does(os.environ["SPLICED_TEST_CLAUDE"], {f"{d} rm": shell(f"rm {d}/old", d, "old") for d in (".codex", ".cursor")})
        self.assertEqual(came + [f"{d} rm" for d in (".codex", ".cursor") if not os.path.exists(p(d, "old"))], [])

    # ---- what the project's settings keep it from
    def kept(self, root=None):
        return json.loads(self.py("print(json.dumps(runners.theirs_kept_out()[2:]))", **({"SPLICED_PROJECT": root} if root else {})))

    def test_what_would_be_asked_about_is_refused(self):
        self.settings({"deny": ["Bash(rm:*)"], "ask": ["Edit(./brand/**)", "Bash(rm:*)", "WebFetch"], "allow": ["Bash"]})
        self.assertEqual(self.kept(), ["Bash(rm:*)", "Edit(./brand/**)", "WebFetch"], "nobody is there to say yes")

    def test_a_rule_that_takes_another_back_is_left_out(self):
        back = ["Read(!./.env)", "Read(!.env)", "Read( !./.env)", " Read(!/.env)", "!Read(./.env)", "Edit(!./.claude/**)"]
        for kind in ("deny", "ask"):
            for name in ("settings.json", "settings.local.json"):
                with self.subTest(kind=kind, name=name):
                    p = self.settings({kind: [*back, "Read(./kept)"]}, name)
                    self.assertEqual(self.kept(), ["Read(./kept)"])
                    argv = json.loads(self.py("print(json.dumps(runners.argv('p')))"))
                    deny = json.loads(argv[argv.index("--settings") + 1])["permissions"]["deny"]
                    self.assertIn("Read(./.env)", deny, "Spliced's own is there")
                    self.assertFalse([r for r in deny if r in back])
                    os.remove(p)

    def test_nothing_starts_when_a_rule_has_a_name_that_cant_be_passed_on(self):
        for kind in ("deny", "ask"):
            for name in ("settings.json", "settings.local.json"):
                for rule in ("Edit(./wow!/**)", "Read(/!keys/**)", "Read(./!keys)", "Read(//tmp/a!)", "Bash(echo hi!)"):
                    with self.subTest(kind=kind, name=name, rule=rule):
                        p = self.settings({kind: ["Read(!./one)", rule]}, name)
                        said = self.py("try: runners.argv('p')\nexcept ValueError as e: print(e)")
                        self.assertIn(f"wasn't started: the rule {rule} in {p} has", said)
                        self.assertIn('set the runner to "none"', said)
                        os.remove(p)
        self.settings({"deny": ["Edit(./wow!/**)"]})
        self.assertEqual(self.py("j = importer.new_job('reference/demo-one.mp4'); importer.save(j)\ntry: importer.agent(j, 'p')\nexcept ValueError: print('no', j.get('pid'))", PATH=os.environ["PATH"]), "no None", "and no session is there")

    def test_a_rule_from_the_projects_top_is_passed_on_as_the_whole_path(self):
        self.settings({"deny": ["Read(/keys/**)", "Read(//etc/x)", "Bash(/bin/x:*)"]})
        got = self.kept()
        self.assertIn(f"Read(/{os.path.realpath(self.root)}/keys/**)", got)
        self.assertEqual(got[-2:], ["Read(//etc/x)", "Bash(/bin/x:*)"])
        self.assertNotIn("Read(/keys/**)", got)

    def test_local_settings_are_read_where_claude_code_keeps_them(self):
        top, tree = os.path.join(self.tmp, "repo"), os.path.join(self.tmp, "tree")
        git = lambda *a, at=top: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *a], cwd=at, check=True, capture_output=True)
        shutil.copytree(self.root, os.path.join(top, "films"), symlinks=True)
        git("init", "-q")
        git("add", "-A")
        git("commit", "-qm", "x")
        git("worktree", "add", "-q", tree)
        self.settings({"ask": ["Read(./top)"]}, "settings.local.json", top)
        self.settings({"deny": ["Read(./not-shared)"]}, "settings.json", top)
        self.settings({"deny": ["Read(./main)"]}, "settings.local.json", os.path.join(top, "films"))
        self.assertEqual(self.kept(os.path.join(top, "films")), ["Read(./main)", "Read(./top)"], "in a folder of a repository")
        self.assertEqual(self.kept(os.path.join(tree, "films")), ["Read(./top)"], "in a worktree of it")
        self.settings({"deny": ["Read(./tree)"]}, "settings.local.json", tree)
        self.assertEqual(self.kept(os.path.join(tree, "films")), ["Read(./tree)", "Read(./top)"])

    def test_nothing_starts_when_what_it_is_kept_from_cant_be_passed_on(self):
        many = [f"Read(./{'folder/' * 5}{n})" for n in range(250)]
        self.settings({"deny": many[:150], "ask": many[150:]})
        self.assertEqual(self.kept(), many, "250 rules all go")
        self.py("runners.argv('p')")
        say = "try: runners.argv('p')\nexcept ValueError as e: print(e)"
        self.settings({"deny": [f"Read(./{'folder/' * 5}{n})" for n in range(3000)]})
        self.assertRegex(self.py(say), "wasn't started: .* more deny and ask rules than Spliced can pass on")
        seen = self.py("j = importer.new_job('reference/demo-one.mp4'); importer.save(j)\ntry: importer.agent(j, 'p')\nexcept ValueError as e: print('no', j.get('pid'))", PATH=os.environ["PATH"])
        self.assertEqual(seen, "no None", "and no session is there")
        for odd in ("{", "[" * 200000):
            p = self.settings(odd)
            self.assertIn(f"{p} can't be read", self.py(say))
        for odd in ("", "[]", '{"permissions": []}', '{"permissions": {"deny": "Read", "ask": [7, null]}}'):
            self.settings(odd)
            self.assertEqual(self.kept(), [], odd)

    def test_what_a_background_session_is_kept_from(self):
        self.plant()
        argv = json.loads(self.py("print(json.dumps(runners.argv('p')))"))
        mine = json.loads(argv[argv.index("--settings") + 1])
        deny = mine["permissions"]["deny"]
        for want in ("Read(./.env)", "Read(./.env.*)", "Read(./shared)", "Read(./local)", "Edit(./.claude/**)", "Edit(./.codex/**)", "Edit(./.cursor/**)", "Edit(./.git/**)", "Edit(./.mcp.json)", "Bash(mv:*)", "Bash(cp:*)"):
            self.assertIn(want, deny)
        self.assertNotIn("allow", mine["permissions"], "what the project allows isn't taken over")
        self.assertIs(mine["disableSkillShellExecution"], True)
        self.assertIn("AGENTS.md", argv[argv.index("--append-system-prompt") + 1])
        self.py("limits.choose('fence', True)")
        free = json.loads(self.py("print(json.dumps(runners.argv('p')))"))
        self.assertFalse(set(free) & {"--setting-sources", "--disable-slash-commands", "--strict-mcp-config", "--append-system-prompt"}, "the person let it run anything: as before")

    def test_what_the_doctor_says(self):
        say = "import doctor; print(json.dumps({i['id']: i['detail'] for i in doctor.check()['items']}))"
        self.assertNotIn("limits", json.loads(self.py(say)))
        self.agent({"permissions": "bypass"})
        self.assertIn("That is now a switch of yours, in Settings, AI models", json.loads(self.py(say))["limits"])
        self.assertNotIn("limits", json.loads(self.py(say, SPLICED_RUNNER="none")), "nothing is started here, so it means nothing")
        self.py("limits.choose('fence', True)")
        self.assertNotIn("limits", json.loads(self.py(say)))

    # ---- the app
    def serve(self, start, **kw):
        port = self.free()
        p = subprocess.Popen([*start, "--port", str(port), "--no-open"], env=self.env(**{"SPLICED_OFFLINE": "1", "TESTS_DIALOG": "echo yes", **kw}), cwd=self.root,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(p.wait)
        self.addCleanup(p.terminate)
        self.base = f"http://localhost:{port}"
        for _ in range(200):
            try:
                return self.ask()
            except OSError:
                time.sleep(0.05)
        self.fail("the app didn't start")

    @staticmethod
    def free():
        import socket
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]

    def ask(self, body=None, origin=True):
        r = urllib.request.Request(self.base + "/api/limits", data=None if body is None else json.dumps(body).encode(),
                                   headers={"Origin": self.base} if origin and body is not None else {})
        try:
            with urllib.request.urlopen(r, timeout=20) as f:
                return f.status, json.load(f)
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.load(e)

    def test_only_the_persons_click_changes_one(self):
        code, st = self.serve(support.as_person("toolbox.py"))
        self.assertEqual((code, [(s["id"], s["lifted"]) for s in st["switches"]], st["asked"]), (200, [("fence", False)], ""))
        self.assertEqual(self.ask({"switch": "fence", "lifted": True}, origin=False)[0], 403, "a command isn't the person")
        self.assertFalse(os.path.exists(self.store))
        code, st = self.ask({"switch": "fence", "lifted": True})
        self.assertEqual((code, st["switches"][0]["lifted"]), (200, True))
        self.assertEqual(self.py(self.ALL), "True True True True")
        for bad in ({}, [], {"switch": "all", "lifted": True}, {"switch": "fence", "lifted": "yes"}):
            self.assertEqual(self.ask(bad)[0], 400, bad)
        self.assertEqual(self.ask({"switch": "fence", "lifted": False})[1]["switches"][0]["lifted"], False)

    def dialog(self, then):
        """A stand-in for the system's dialog: it keeps the words it was given, one file a time it is shown, and answers with `then`."""
        self.shown = os.path.join(self.tmp, "shown")
        os.makedirs(self.shown)
        return f"printf '%s|' \"$@\" > '{self.shown}'/$$; {then}"

    def test_a_limit_goes_off_only_after_a_yes_in_the_systems_own_window(self):
        self.serve(support.as_person("toolbox.py"), TESTS_DIALOG=self.dialog("echo no"))
        off = {"switch": "fence", "lifted": True}
        self.assertEqual(self.ask(off, origin=False)[0], 403)
        self.assertEqual(self.ask({"switch": "all", "lifted": True})[0], 400)
        self.assertEqual(os.listdir(self.shown), [], "what isn't the person's click, or can't be done, never opens it")
        self.assertEqual(self.ask(off), (403, {"error": "You kept the limit, so nothing was changed"}))
        code, said = self.ask({**off, "yes": True, "answer": "yes"})
        self.assertEqual((code, "a moment ago" in said["error"], len(os.listdir(self.shown))), (403, True, 1), "and it isn't asked again at once")
        self.assertFalse(os.path.exists(self.store))
        with open(os.path.join(self.shown, os.listdir(self.shown)[0])) as f:
            title, text, agree, keep, _ = f.read().split("|")
        self.assertEqual((title, agree, keep), ("Spliced", "Turn the limit off", "Keep the limit"))
        self.assertTrue(text.startswith("Spliced is asking: let your AI run any program in this project?\n\nProject folder: "), text)
        self.assertIn(os.path.basename(self.root) + "\n", text)
        self.assertEqual(self.ask({"switch": "fence", "lifted": False})[0], 200, "a limit comes back without a question")
        self.assertEqual(len(os.listdir(self.shown)), 1)

    def kept_when(self, answer, want):
        self.serve(support.as_person("toolbox.py"), TESTS_DIALOG=answer)
        code, said = self.ask({"switch": "fence", "lifted": True})
        self.assertEqual((code, want in said["error"], os.path.exists(self.store)), (403, True, False), said)

    def test_no_answer_keeps_the_limit(self):
        self.kept_when("echo late", "Nobody answered")

    def test_no_window_keeps_the_limit(self):
        self.kept_when("exit 1", "couldn't show one here")

    def test_one_question_at_a_time_and_the_app_works_on_meanwhile(self):
        go = os.path.join(self.tmp, "go")
        self.serve(support.as_person("toolbox.py"), TESTS_DIALOG=self.dialog(f"while [ ! -e '{go}' ]; do sleep 0.05; done; echo yes"))
        got, off = [], {"switch": "fence", "lifted": True}
        t = threading.Thread(target=lambda: got.append(self.ask(off)))
        t.start()
        for _ in range(500):
            if os.listdir(self.shown):
                break
            time.sleep(0.02)
        code, said = self.ask(off)
        self.assertEqual((code, "already asking" in said["error"]), (403, True))
        self.assertEqual(self.ask()[1]["switches"][0]["lifted"], False)
        self.assertEqual(self.ask({"switch": "fence", "lifted": False})[0], 200, "nothing else waits for the answer")
        with open(go, "w"):
            pass
        t.join()
        self.assertEqual((got[0][0], got[0][1]["switches"][0]["lifted"], len(os.listdir(self.shown))), (200, True, 1))
        self.assertEqual(self.ask(off)[0], 200)
        self.assertEqual(len(os.listdir(self.shown)), 1, "one that is off already asks nothing")

    def test_a_limit_can_be_turned_back_on_when_who_asks_cant_be_told(self):
        self.serve(support.as_person("toolbox.py"), TESTS_PS=blind(self.tmp, "exit 1"), TESTS_NO_PROC="1")
        code, said = self.ask({"switch": "fence", "lifted": True})
        self.assertEqual((code, "couldn't tell" in said["error"], os.path.exists(self.store)), (403, True, False))
        self.assertEqual(self.ask({"switch": "fence", "lifted": False})[0], 200)
        self.assertEqual(self.ask({"switch": "fence", "lifted": False}, origin=False)[0], 403, "a command isn't the person")

    def test_a_limit_turned_on_again_stops_the_session_that_ran_without_it(self):
        bin_ = os.path.join(self.tmp, "bin")
        os.makedirs(bin_)
        with open(os.path.join(bin_, "claude"), "w") as f:
            f.write("#!/bin/sh\nexec sleep 40\n")
        os.chmod(os.path.join(bin_, "claude"), stat.S_IRWXU)
        self.serve(support.as_person("toolbox.py"))
        self.assertEqual(self.ask({"switch": "fence", "lifted": True})[0], 200)
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import importer\nj = importer.new_job('reference/demo-one.mp4'); j['status'] = 'running'; importer.save(j)\n"
                "try: importer.agent(j, 'p')\nexcept InterruptedError: print('stopped')")
        p = subprocess.Popen([sys.executable, "-c", code, support.TOOLS], env=self.env(PATH=bin_ + os.pathsep + os.environ["PATH"]), cwd=self.root, stdout=subprocess.PIPE, text=True)
        self.addCleanup(lambda: p.poll() is None and p.kill())
        jobs = os.path.join(self.root, ".cache", "imports")
        for _ in range(200):
            said = []
            for name in (os.listdir(jobs) if os.path.isdir(jobs) else []):
                if name.endswith(".json"):
                    with open(os.path.join(jobs, name)) as f:
                        said.append(f.read())
            if any('"free": true' in s for s in said):
                break
            time.sleep(0.05)
        self.assertEqual(self.ask({"switch": "fence", "lifted": False})[0], 200)
        self.assertEqual(p.communicate(timeout=15)[0].strip(), "stopped")

    def test_a_session_that_no_cancel_reached_ends_when_its_limit_is_on_again(self):
        bin_ = os.path.join(self.tmp, "bin")
        os.makedirs(bin_)
        with open(os.path.join(bin_, "claude"), "w") as f:
            f.write("#!/bin/sh\necho up\nexec sleep 5\n")   # (never stopped, it ends by itself)
        os.chmod(os.path.join(bin_, "claude"), stat.S_IRWXU)
        out = self.py("import importer\nlimits.choose('fence', True)\nj = importer.new_job('reference/demo-one.mp4'); j['status'] = 'running'; importer.save(j)\n"
                      "note = importer.note\ndef hear(j, *a): note(j, *a); limits.choose('fence', False)\nimporter.note = hear\n"
                      "try: importer.agent(j, 'p')\nexcept InterruptedError: print('stopped', importer.load(j['id'])['status'])", PATH=bin_ + os.pathsep + os.environ["PATH"])
        self.assertEqual(out, "stopped cancelled")

    @unittest.skipIf(os.geteuid() == 0, "root writes anywhere")
    def test_the_switch_says_what_couldnt_be_written_and_everything_is_stopped(self):
        self.serve(support.as_person("toolbox.py"))
        self.assertEqual(self.ask({"switch": "fence", "lifted": True})[0], 200)
        ran = [subprocess.Popen(["sleep", "60"], start_new_session=True) for _ in range(2)]
        for p in ran:
            self.addCleanup(lambda p=p: p.poll() is None and p.kill())
            self.py(f"import importer\nj = importer.new_job('reference/{p.pid}.mp4'); j.update(status='running', free=True, pid={p.pid}, began=importer.began({p.pid})); importer.save(j)")
        jobs = os.path.join(self.root, ".cache", "imports")
        os.chmod(jobs, 0o500)
        self.addCleanup(os.chmod, jobs, 0o700)
        code, st = self.ask({"switch": "fence", "lifted": False})
        self.assertEqual((code, st["switches"][0]["lifted"]), (200, False), "the limit is on, whatever became of the imports")
        self.assertIn("2 of 2 imports couldn't be marked as cancelled", st["said"])
        self.assertEqual([p.wait(timeout=15) for p in ran], [-15, -15])

    def test_a_plugins_sessions_bring_the_switches_they_follow(self):
        _, st = self.serve(support.as_person("toolbox.py"), SPLICED_RUNNER="none", PYTHONPATH=GOOD)
        self.assertEqual([s["id"] for s in st["switches"]], ["fence", "web"])

    def test_with_no_sessions_there_is_nothing_to_choose(self):
        self.assertEqual(self.py("print(limits.status()['switches'])", SPLICED_RUNNER="none"), "[]")


if __name__ == "__main__":
    unittest.main()

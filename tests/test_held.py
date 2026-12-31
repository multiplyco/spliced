"""What a command is given stays what it is: a name is a name, a picture is written in the project, and --project is read only before
the command's name, so nothing a tool passes on can say which project a command works on."""
import concurrent.futures, json, os, shutil, subprocess, sys, unittest
from unittest import mock

import support
import locate, mcp_server, paths

CLI = os.path.join(support.TOOLS, "cli.py")
BAD = ("../away", "a/b", "/away", "..", ".hidden", "-x", "a..b", "a\\b", "")
# what a field of a tool is given while another one is tried
PLAIN = {"film": "demo", "scene": "s1", "beat": "hook", "board": "Fixture board", "kind": "image", "status": "wip", "profile": "acme", "folder": "acme-videos",
         "name": "acme", "id": "a1", "take": "t1", "what": "a1", "file": "a.png", "line": "l1", "text": "words", "at": "0:01", "title": "Acme",
         "target": "Fixture board", "prompt": "words", "collection": "Acme"}
SHAPES = {"string": "words", "integer": 1, "number": 1, "boolean": True, "object": {"words": "words"}}


def environ(**extra):
    return {**{k: v for k, v in os.environ.items() if not k.startswith("SPLICED_")}, "SPLICED_OFFLINE": "1", **extra}


def cli(*args, cwd=None, **extra):
    r = subprocess.run([sys.executable, CLI, *args], capture_output=True, text=True, timeout=120, env=environ(**extra), cwd=cwd, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def held(d):
    out = {}
    for at, _, files in os.walk(d):
        for f in files:
            with open(os.path.join(at, f), "rb") as x:
                out[os.path.relpath(os.path.join(at, f), d)] = x.read()
    return out


def handed_on(said):
    """{tool: [the command line it makes]} with `said` put in every field of every tool, one at a time."""
    out = {}
    for name, fn, _, schema in mcp_server.TOOLS:
        props = schema["properties"]

        def given(k, hostile=False):
            p = props[k]
            if p.get("type") == "array":
                item = p.get("items") or {}
                return [said if hostile else PLAIN.get(k.rstrip("s"), "words")] if item.get("type", "string") == "string" else [{"words": "words"}]
            return said if hostile else p["enum"][0] if p.get("enum") else PLAIN.get(k, SHAPES.get(str(p.get("type")), "words"))

        ways = (props.get("action") or {}).get("enum") or [None]
        for way in ways:
            for k, p in props.items():
                if k == "action" or p.get("type") in ("integer", "number", "boolean", "object"):
                    continue
                for rest in ([], [x for x in props if x not in ("action", k)], [x for x in schema.get("required") or [] if x != k]):
                    call = {**{x: given(x) for x in rest}, k: given(k, True), **({"action": way} if way else {})}

                    def run(*args, **_):
                        args = [str(x) for x in args]
                        if any(x.startswith(said) for x in args) and args not in out.setdefault(name, []):
                            out[name].append(args)
                        return True, "{}"

                    with mock.patch.object(mcp_server, "run", run), mock.patch.object(mcp_server, "data", lambda *a: {}):
                        try:
                            fn(call)
                        except (mcp_server.Bad, ValueError, TypeError, KeyError, AttributeError, OSError):
                            pass   # (the tool refuses it itself)
    return {k: v for k, v in out.items() if v}


class Project(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.other = os.path.join(os.path.dirname(self.root), "other")
        shutil.copytree(self.root, self.other)
        with open(os.path.join(self.other, "spliced.json"), "w") as f:
            json.dump({"format": 1, "name": "Globex"}, f)

    def test_only_before_the_commands_name(self):
        for first in (["--project", self.other], [f"--project={self.other}"]):
            code, out = cli(*first, "folders", cwd=self.root)
            self.assertEqual(code, 0, out)
            self.assertIn("Globex", cli(*first, cwd=self.root)[1])
        was = held(self.other)
        for late in (["board", "new", "Acme", "--project", self.other], ["board", f"--project={self.other}", "new", "Acme"], ["film", "list", f"--project={self.other}"],
                     ["agents", "install", f"--project={self.other}"], ["init", f"--project={self.other}"]):
            code, out = cli(*late, cwd=self.root)
            self.assertEqual(code, 1, out)
            self.assertIn("--project goes before the command's name", out)
        self.assertEqual(held(self.other), was)

    def test_a_tool_the_command_line_started_reads_none(self):
        """Even were one handed on: the command line has said which project it is."""
        code = "import sys; sys.argv = ['x', '--project', %r, 'boards']; import paths; print(paths.ROOT, sys.argv[1:])" % self.other
        ask = lambda **e: subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=environ(PYTHONPATH=support.TOOLS, SPLICED_PROJECT=self.root, **e)).stdout.strip()
        self.assertEqual(ask(SPLICED_COMMAND_LINE="1"), f"{self.root} {['--project', self.other, 'boards']}")
        self.assertEqual(ask(), f"{self.other} ['boards']", "a tool run by itself reads its first argument")

    def test_no_tool_can_point_a_command_at_another_project(self):
        said = f"--project={self.other}"
        calls = handed_on(said)
        for name in ("reference_add", "import_folder", "library_search", "board_read", "film_note", "make", "film_voice", "profile", "film_model"):
            self.assertIn(name, calls, "it passes on what it was given: this test has to reach it")
        was = held(self.other)
        every = [(n, args) for n, lines in calls.items() for args in lines]
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            for (name, args), (code, out) in zip(every, pool.map(lambda x: cli(*x[1], cwd=self.root, SPLICED_PROJECT=self.root), every)):
                with self.subTest(tool=name, args=args):
                    self.assertEqual(code, 1, out)
                    self.assertIn("--project goes before the command's name", out)
        self.assertEqual(held(self.other), was)


class Names(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)

    def test_a_name_is_a_name(self):
        for v in BAD + (None, 7, "a\n", "x" * 201):
            with self.assertRaises(SystemExit, msg=repr(v)):
                paths.name_of(v, "a film")
        for v in ("launch", "launch-2", "Launch_v1.2", "En film åt Acme", "日本", "a.b"):
            self.assertEqual(paths.name_of(v, "a film"), v)

    @unittest.skipUnless(shutil.which("uv"), "needs uv")
    def test_the_sound_tools_take_no_path_for_a_film(self):
        """Nothing is made and nothing is removed, in the project or beside it."""
        away = os.path.join(self.root, "remotion", "public", "away", "audio", "fx")
        for d in (away, os.path.join(self.root, "remotion", "src", "films", "x")):
            os.makedirs(d)
        with open(os.path.join(away, "mine.wav"), "w") as f:
            f.write("mine")
        video = os.path.join(self.root, "reference", "none.mp4")
        ways = (("soundkit", "sfx"), ("soundkit", "score"), ("soundkit", "takes"), ("voice", "status"), ("voice", "fit"), ("voice", "record"), ("sound", "analyze"),
                ("sound", "show"), ("analyze", "analyze", video))
        every = [(args, bad) for args in ways for bad in ("../away", "a/b", ".hidden")]
        was = held(self.root)
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            for (args, bad), (code, out) in zip(every, pool.map(lambda x: cli("--project", self.root, *x[0], x[1]), every)):
                with self.subTest(args=args, name=bad):
                    self.assertEqual(code, 1, out)
                    self.assertIn("is no name for a film", out)
        now = held(self.root)
        self.assertEqual({k: v for k, v in now.items() if not k.startswith(".cache" + os.sep)}, {k: v for k, v in was.items() if not k.startswith(".cache" + os.sep)})
        self.assertFalse(os.path.exists(os.path.join(self.root, ".cache", "away")))

    @unittest.skipUnless(shutil.which("uv"), "needs uv")
    def test_a_line_or_a_take_in_a_films_file_is_a_name_too(self):
        d = os.path.join(self.root, "remotion", "src", "films", "held")
        os.makedirs(d)
        line = {"id": "../../away", "at": 0, "src": "x.wav"}
        for doc, args, what in (({"film": {"voLines": [line]}}, ("voice", "status", "held"), "a voice line"),
                                ({"duration": 1, "music": {"takes": [{"id": "../../away"}]}}, ("soundkit", "score", "held"), "a take")):
            with open(os.path.join(d, "cues.json"), "w") as f:
                json.dump(doc, f)
            code, out = cli("--project", self.root, *args)
            self.assertEqual(code, 1, out)
            self.assertIn(f"is no name for {what}", out)

    def test_where_links_may_not_lead_out_the_folder_is_looked_at(self):
        with mock.patch.object(paths, "ROOT", self.root):
            films = os.path.join(self.root, "remotion", "src", "films")
            away = os.path.join(os.path.dirname(self.root), "away")
            os.makedirs(films, exist_ok=True); os.makedirs(away)
            os.symlink(away, os.path.join(films, "linked"))
            with mock.patch.object(paths, "links_held", lambda: False):
                self.assertEqual(paths.name_of("linked", "a film", films), "linked", "a person's own link is theirs to use")
                self.assertEqual(paths.out_file(os.path.join(films, "linked", "a.jpg")), os.path.join(films, "linked", "a.jpg"))
            with mock.patch.object(paths, "links_held", lambda: True):
                self.assertEqual(paths.name_of("demo", "a film", films), "demo")
                for ask in (lambda: paths.name_of("linked", "a film", films), lambda: paths.out_file(os.path.join(films, "linked", "a.jpg"))):
                    with self.assertRaises(SystemExit):
                        ask()


@unittest.skipUnless(shutil.which("uv") and shutil.which("ffmpeg"), "needs uv and ffmpeg")
class Pictures(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.away = os.path.join(os.path.dirname(self.root), "away.jpg")
        self.video = os.path.join(self.root, "remotion", "out", "demo-v1.mp4")

    def test_a_picture_is_written_in_the_project(self):
        for args in (("film", "sheet", "demo", "--out"), ("analyze", "strip", self.video, "0", "0.2", "2")):
            for out in (self.away, "../away.jpg", "library/../../away.jpg"):
                code, said = cli("--project", self.root, *args, out, cwd=self.root)
                self.assertEqual(code, 1, said)
                self.assertIn("is outside this project", said)
                self.assertFalse(os.path.exists(self.away))
            os.makedirs(os.path.join(self.root, ".context"), exist_ok=True)
            code, said = cli("--project", self.root, *args, ".context/look.jpg", cwd=self.root)
            self.assertEqual(code, 0, said)
            os.remove(os.path.join(self.root, ".context", "look.jpg"))

    def test_the_sheet_tool_still_sends_its_picture(self):
        ask = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
               {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "film_sheet", "arguments": {"film": "demo"}}}]
        r = subprocess.run([sys.executable, CLI, "--project", self.root, "mcp"], input="\n".join(map(json.dumps, ask)) + "\n", capture_output=True, text=True, timeout=120, env=environ())
        got = next(x for x in map(json.loads, r.stdout.splitlines()) if x.get("id") == 2)["result"]
        self.assertFalse(got["isError"], got)
        self.assertEqual([c["type"] for c in got["content"]], ["text", "image"])
        self.assertEqual([x for x in os.listdir(os.path.join(self.root, ".cache")) if x.startswith("sheet-")], [], "and leaves nothing")


class Settings(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)

    def layout(self, v):
        with open(os.path.join(self.root, "spliced.json"), "w") as f:
            json.dump({"format": 1, "name": "Mine", "layout": {"videos": v}}, f)
        return cli("--project", self.root, "film", "list")

    def test_a_layout_folder_is_in_the_project(self):
        away = os.path.join(os.path.dirname(self.root), "away")
        os.makedirs(away)
        for v in (away, "../away", "films/../../away", "/"):
            code, out = self.layout(v)
            self.assertEqual(code, 1, out)
            self.assertIn(f"keeps this project's videos in {v}, outside the project", out)
            self.assertNotIn("Traceback", out)
        for v in ("films", "made/films", os.path.join(self.root, "films"), 7, ""):
            code, out = self.layout(v)
            self.assertEqual(code, 0, (v, out))
        os.symlink(away, os.path.join(self.root, "linked"))
        self.assertEqual(self.layout("linked")[0], 0, "a link the person put there is followed")
        self.assertEqual(os.listdir(away), [])

    def test_the_file_names_no_other_runner(self):
        ask = "import runners; print(runners.name(), runners.argv('p'))"
        for v in ("codex", "/bin/sh", "claude --x", ["claude"], {"a": 1}):
            with open(os.path.join(self.root, "spliced.json"), "w") as f:
                json.dump({"format": 1, "agent": {"runner": v}}, f)
            r = subprocess.run([sys.executable, "-c", ask], capture_output=True, text=True, env=environ(PYTHONPATH=support.TOOLS, SPLICED_PROJECT=self.root))
            self.assertEqual(r.stdout.strip(), "none None", r.stderr)
            self.assertIn("isn't one of none, claude", r.stderr)


if __name__ == "__main__":
    unittest.main()

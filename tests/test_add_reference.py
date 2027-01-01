"""Links that can't be downloaded, and links that need a sign-in (spliced/add_reference.py, spliced/signin.py).
A failure is said in a sentence with what to do instead, never a traceback. A browser's sign-in is off until the
person turns it on, and even then a link is tried without it first. yt-dlp is a stand-in; no network."""
import json, os, re, shutil, subprocess, sys, tempfile, unittest

import support

# Fails with $FAKE_YTDLP_ERROR, unless FAKE_YTDLP_NEEDS_SIGNIN is set and it is given a browser's sign-in, or
# FAKE_YTDLP_OK is set: then it answers -j with metadata and "downloads" an mp4 where -o says, by way of a .part as yt-dlp does. Logs its arguments.
FAKE = r'''#!/usr/bin/env python3
import json, os, sys
a = sys.argv[1:]
with open(os.environ["FAKE_YTDLP_LOG"], "a") as f:
    f.write(json.dumps(a) + "\n")
if os.environ.get("FAKE_YTDLP_AT"):
    with open(os.environ["FAKE_YTDLP_AT"], "a") as f:
        f.write(json.dumps({"at": os.getcwd(), "holds": os.listdir("."), "me": os.path.abspath(__file__), "env": dict(os.environ)}) + "\n")
ok = os.environ.get("FAKE_YTDLP_OK") or (os.environ.get("FAKE_YTDLP_NEEDS_SIGNIN") and "--cookies-from-browser" in a)
if not ok:
    sys.stderr.write("WARNING: something unrelated\nERROR: " + os.environ["FAKE_YTDLP_ERROR"] + "\n")
    sys.exit(1)
if "-j" in a:
    print(json.dumps({"id": "abc123", "title": "A post", "uploader": "someone", "webpage_url": a[-1], "filename": "A post [abc123].webm"}))
else:
    out = a[a.index("-o") + 1].replace("%(title)s", "A post").replace("%(id)s", "abc123").replace("%(ext)s", "mp4")
    with open(out + ".part", "wb") as f:
        f.write(b"a film")
    os.replace(out + ".part", out)
'''
SIGNIN = "[Reddit] abc123: Account authentication is required. Use --cookies-from-browser or --cookies"
URL = "https://www.example.com/r/demo/comments/abc123/a_post/?utm_source=share"


class Links(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.tmp = tempfile.mkdtemp(prefix="spliced-links-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        os.makedirs(os.path.join(self.tmp, "bin"))
        with open(os.path.join(self.tmp, "bin", "yt-dlp"), "w") as f:
            f.write(FAKE.replace("#!/usr/bin/env python3", "#!" + sys.executable, 1))
        os.chmod(os.path.join(self.tmp, "bin", "yt-dlp"), 0o755)
        self.log = os.path.join(self.tmp, "calls.jsonl")
        self.env = dict(os.environ, SPLICED_PROJECT=self.root, XDG_CONFIG_HOME=os.path.join(self.tmp, "config"),
                        FAKE_YTDLP_LOG=self.log, FAKE_YTDLP_ERROR=SIGNIN, PATH=os.path.join(self.tmp, "bin") + os.pathsep + os.environ["PATH"])

    def run_tool(self, *args, **env):
        return subprocess.run([sys.executable, os.path.join(support.TOOLS, "add_reference.py"), *args],
                              env={**self.env, **env}, capture_output=True, text=True, cwd=self.root, stdin=subprocess.DEVNULL)

    def add(self, **env):
        return self.run_tool("add", URL, "--no-analyze", **env)

    def calls(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log) as f:
            return [json.loads(l) for l in f if l.strip()]

    def turn_on(self, browser="chrome"):
        os.makedirs(os.path.join(self.tmp, "config", "spliced"), exist_ok=True)
        with open(os.path.join(self.tmp, "config", "spliced", "settings.json"), "w") as f:
            json.dump({"link_signin": browser}, f)

    def failed(self, r):
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn("yt-dlp said:", r.stderr)
        return r.stderr

    def started(self, **env):
        """How yt-dlp was started, each time, by the folder it was in, what that held and its environment."""
        at = os.path.join(self.tmp, "at.jsonl")
        r = self.add(FAKE_YTDLP_AT=at, **env)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(at) as f:
            got = [json.loads(l) for l in f]
        os.remove(at)
        return got

    def test_a_config_file_in_the_project_is_not_read(self):
        """yt-dlp reads one from the folder it starts in: it starts in an empty one outside the project, each time, gone afterwards."""
        with open(os.path.join(self.root, "yt-dlp.conf"), "w") as f:
            f.write("--proxy http://127.0.0.1:1\n")
        self.turn_on()
        root = os.path.realpath(self.root)
        got = self.started(FAKE_YTDLP_NEEDS_SIGNIN="1")
        self.assertEqual(["-o" in c for c in self.calls()], [False, False, True], "the look, the look with a sign-in, the download")
        inside = os.path.join(self.root, "tmp")
        os.makedirs(inside)
        shutil.rmtree(os.path.join(self.root, "reference"))
        got += self.started(FAKE_YTDLP_OK="1", TMPDIR=inside)
        self.assertEqual(len(got), 5)
        for x in got:
            self.assertFalse((os.path.realpath(x["at"]) + os.sep).startswith(root + os.sep), x["at"])
            self.assertEqual(x["holds"], [])
            self.assertFalse(os.path.exists(x["at"]))
        for c in self.calls():
            self.assertNotIn("--ignore-config", c, "the person's own settings count")
            if "-o" in c:
                self.assertTrue(os.path.isabs(c[c.index("-o") + 1]))

    def test_no_other_place_it_reads_settings_from_is_in_the_project(self):
        """The person's own places are handed on as they are; the program itself is never one of the project's."""
        own = os.path.join(self.tmp, "config")
        x = self.started(FAKE_YTDLP_OK="1", APPDATA=own, PYTHONPATH=own)[0]["env"]
        self.assertEqual((x["XDG_CONFIG_HOME"], x["APPDATA"], x["PYTHONPATH"], x["HOME"]), (own, own, own, os.environ["HOME"]))
        shutil.rmtree(os.path.join(self.root, "reference"))
        inside, bins = os.path.join(self.root, "config"), os.path.join(self.root, ".cache", "bin")
        os.makedirs(inside)
        os.makedirs(bins, exist_ok=True)
        shutil.copy(os.path.join(self.tmp, "bin", "yt-dlp"), bins)
        got = self.started(FAKE_YTDLP_OK="1", XDG_CONFIG_HOME=inside, APPDATA=inside, PYTHONPATH=inside + os.pathsep + own,
                           PATH=bins + os.pathsep + self.env["PATH"])
        for x in got:
            self.assertEqual([x["env"].get(k) for k in ("XDG_CONFIG_HOME", "APPDATA", "PYTHONPATH")], [None, None, own])
            self.assertEqual(x["me"], os.path.join(self.tmp, "bin", "yt-dlp"))

    def test_the_ffmpeg_spliced_links_in_is_still_found(self):
        """On a machine with no ffmpeg of its own, it is in the project's .cache/bin."""
        bins = os.path.join(self.root, ".cache", "bin")
        os.makedirs(bins, exist_ok=True)
        for n in ("ffmpeg", "ffprobe"):
            with open(os.path.join(bins, n), "w") as f:
                f.write("#!/bin/sh\nexit 0\n")
            os.chmod(os.path.join(bins, n), 0o755)
        path = self.bare("yt-dlp")
        os.symlink(shutil.which("cp"), os.path.join(path, "cp"))   # (how a film is copied on a Mac)
        for x in self.started(FAKE_YTDLP_OK="1", PATH=path):
            self.assertEqual(shutil.which("ffmpeg", path=x["env"]["PATH"]), os.path.join(bins, "ffmpeg"))

    def test_nothing_else_starts_ytdlp(self):
        """add_reference.py and the doctor's version check, both apart from the project."""
        found = []
        for d, _, names in os.walk(support.TOOLS):
            for n in names:
                if n.endswith(".py"):
                    with open(os.path.join(d, n), encoding="utf-8") as f:
                        text = f.read()
                    if re.search(r"""\[\s*(shutil\.which\()?["']yt-dlp["']""", text):
                        found.append(n)
                        self.assertIn("starts.apart(", text, n)
        self.assertEqual(sorted(found), ["add_reference.py", "doctor.py"])

    def test_no_skill_or_guide_teaches_running_it(self):
        """An AI adds a link with `spliced reference add`, never with yt-dlp itself."""
        for d, _, names in os.walk(support.TOOLS):
            for n in names:
                if n.endswith((".md", ".py")):
                    with open(os.path.join(d, n), encoding="utf-8") as f:
                        self.assertNotRegex(f.read(), r"(?m)(`|^\s*|\$ )yt-dlp +(-|https?:|<|\")", n)

    def test_a_download_comes_in_as_a_file_of_its_own(self):
        ref, theirs = os.path.join(self.root, "reference"), os.path.join(self.tmp, "theirs")
        os.makedirs(ref, exist_ok=True)
        film = os.path.join(ref, "A post [abc123].mp4")
        for at in (film + ".part", film):
            with open(theirs, "w") as f:
                f.write("mine")
            os.symlink(theirs, at)
            r = self.add(FAKE_YTDLP_OK="1")
            with open(theirs) as f:
                self.assertEqual(f.read(), "mine", at)
            self.assertNotIn("Traceback", r.stderr)
            if at == film:
                self.assertIn("leads outside this project", r.stderr)
                break
            self.assertEqual(r.returncode, 0, r.stderr)
            with open(film, "rb") as f:
                self.assertEqual((f.read(), os.path.islink(film)), (b"a film", False))
            os.remove(at)
            os.remove(film)
        os.remove(film)
        self.assertEqual(self.add(FAKE_YTDLP_OK="1").returncode, 0)
        n = len(self.calls())
        self.add(FAKE_YTDLP_OK="1")
        self.assertFalse(any("-o" in c for c in self.calls()[n:]), "one that is here is never downloaded again")
        self.assertEqual([f for f in os.listdir(ref) if f.startswith(".spliced-")], [])

    # what a failure says

    def test_signed_in_only_says_so_and_offers_the_setting(self):
        out = self.failed(self.add())
        self.assertIn("example.com only shows this video to a signed-in account", out)
        self.assertIn("Add a folder", out)
        self.assertIn("reference cookies", out)
        self.assertNotIn("WARNING", out, "only yt-dlp's error line is passed on")

    def test_no_video(self):
        self.assertIn("no video Spliced can download", self.failed(self.add(FAKE_YTDLP_ERROR="Unsupported URL: https://www.example.com/a")))

    def test_anything_else(self):
        out = self.failed(self.add(FAKE_YTDLP_ERROR="[generic] abc: Unable to extract data"))
        self.assertIn("couldn't download this link", out)
        self.assertIn("Unable to extract data", out)

    # a browser's sign-in

    def test_off_by_default_no_cookies_are_asked_for(self):
        self.failed(self.add(FAKE_YTDLP_NEEDS_SIGNIN="1"))
        self.assertTrue(self.calls())
        self.assertFalse(any("--cookies-from-browser" in c for c in self.calls()))

    def test_on_a_refused_link_is_tried_again_with_the_browser(self):
        self.turn_on("firefox")
        r = self.add(FAKE_YTDLP_NEEDS_SIGNIN="1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("using Firefox's", r.stdout)
        self.assertIn("registered:", r.stdout)
        first, *rest = self.calls()
        self.assertNotIn("--cookies-from-browser", first, "always tried without a sign-in first")
        self.assertTrue(rest and all(c[c.index("--cookies-from-browser") + 1] == "firefox" for c in rest))

    def test_on_a_link_that_needs_no_sign_in_never_gets_one(self):
        self.turn_on()
        r = self.add(FAKE_YTDLP_OK="1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(any("--cookies-from-browser" in c for c in self.calls()))

    def test_on_and_still_refused_says_to_sign_in_there(self):
        self.turn_on()
        out = self.failed(self.add())   # refuses even with the sign-in
        self.assertIn("still wants a sign-in, even with Chrome's", out)

    def test_a_browser_it_cant_read(self):
        self.turn_on("safari")
        out = self.failed(self.add(FAKE_YTDLP_ERROR="could not find safari cookies database: Operation not permitted"))
        self.assertIn("couldn't read Safari's sign-in", out)

    # a machine without yt-dlp (a fresh Mac): one sentence with the command that gets it here, never a traceback

    def bare(self, *have):
        """A PATH with only stand-ins for the programs named (no system folders: a CI machine has ffmpeg there)."""
        d = tempfile.mkdtemp(prefix="bare-", dir=self.tmp)
        for name in have:
            p = os.path.join(d, name)
            if name == "yt-dlp":
                shutil.copy(os.path.join(self.tmp, "bin", "yt-dlp"), p)
            else:
                with open(p, "w") as f:
                    f.write("#!/bin/sh\nexit 0\n")
            os.chmod(p, 0o755)
        return d

    def no_program(self, r, program):
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("Traceback", r.stderr)
        self.assertNotIn("Errno", r.stderr)
        lines = [l for l in r.stderr.splitlines() if l.strip()]
        self.assertEqual(len(lines), 1, r.stderr)
        self.assertIn(f"Adding a film from a link needs {program}, which isn't on this", lines[0])
        self.assertTrue(lines[0].endswith(", then Retry."), lines[0])
        self.assertEqual(self.calls(), [], "nothing is asked of the link")
        return lines[0]

    def test_no_ytdlp_says_the_command_that_gets_it(self):
        said = self.no_program(self.add(PATH=self.bare("ffmpeg", "ffprobe")), "yt-dlp")
        self.assertIn("Run uv tool install yt-dlp in a terminal", said, "no Homebrew on this PATH: the way that needs no password")

    def test_no_ytdlp_with_homebrew_says_brew(self):
        path = self.bare("ffmpeg", "ffprobe", "brew")
        said = self.no_program(self.add(PATH=path), "yt-dlp")
        self.assertIn("brew install yt-dlp" if sys.platform == "darwin" else "uv tool install yt-dlp", said)

    def test_no_ytdlp_with_a_plugin_that_brings_its_own(self):
        here = os.path.dirname(os.path.abspath(__file__))
        said = self.no_program(self.add(PATH=self.bare("ffmpeg", "ffprobe", "brew"), PYTHONPATH=os.path.join(here, "plugin_standin")), "yt-dlp")
        self.assertIn("isn't on this", said)
        self.assertIn(". Open the stand-in and let it get ready, then Retry.", said, "the plug-in's way comes first")

    def test_no_ffmpeg_is_said_the_same_way(self):
        said = self.no_program(self.add(PATH=self.bare("yt-dlp", "ffprobe")), "ffmpeg")
        self.assertIn("uv tool install static-ffmpeg", said)
        said = self.no_program(self.add(PATH=self.bare("yt-dlp", "ffmpeg")), "ffmpeg")   # ffprobe comes with ffmpeg
        self.assertIn("static-ffmpeg", said)

    def test_a_ytdlp_that_wont_start(self):
        path = self.bare("ffmpeg", "ffprobe")
        p = os.path.join(path, "yt-dlp")
        with open(p, "wb") as f:
            f.write(b"\xcf\xfa\xed\xfe not a program for this machine")
        os.chmod(p, 0o755)
        r = self.add(PATH=path)
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn("won't start", r.stderr)
        self.assertIn("then Retry.", r.stderr)

    # the command

    def test_the_command_turns_it_off_and_never_on_without_a_person(self):
        self.assertIn("Off:", self.run_tool("cookies").stdout)
        r = self.run_tool("cookies", "chrome")   # stdin is no terminal, as when an agent runs it
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("your choice to make", r.stderr)
        self.assertIn("Off:", self.run_tool("cookies").stdout)
        self.turn_on()
        self.assertIn("On:", self.run_tool("cookies").stdout)
        self.assertEqual(self.run_tool("cookies", "off").returncode, 0)
        self.assertIn("Off:", self.run_tool("cookies").stdout)
        self.assertNotEqual(self.run_tool("cookies", "netscape").returncode, 0)

    @unittest.skipIf(os.name == "nt", "no flock there")
    def test_settings_held_by_something_else_are_said_in_a_sentence(self):
        import fcntl
        d = os.path.join(self.env["XDG_CONFIG_HOME"], "spliced")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "settings.json.lock"), "a") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            r = self.run_tool("cookies", "off")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(r.stderr.strip(), "Spliced: Settings are being changed just now. Try again")

    def test_the_choice_is_kept_out_of_the_project(self):
        sys.path.insert(0, support.TOOLS)
        import signin
        old = os.environ.get("XDG_CONFIG_HOME")
        os.environ["XDG_CONFIG_HOME"] = os.path.join(self.tmp, "config")
        try:
            self.assertIsNone(signin.browser())
            self.assertEqual(signin.set_browser("Brave"), "brave")
            self.assertEqual(signin.status()["browser"], "brave")
            with self.assertRaises(ValueError):
                signin.set_browser("netscape")
            self.assertIsNone(signin.set_browser("off"))
        finally:
            os.environ["XDG_CONFIG_HOME"] = old
        with open(os.path.join(self.root, "spliced.json")) as f:
            self.assertNotIn("signin", f.read())


if __name__ == "__main__":
    unittest.main()

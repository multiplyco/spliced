"""Links that can't be downloaded, and links that need a sign-in (spliced/add_reference.py, spliced/signin.py).
A failure is said in a sentence with what to do instead, never a traceback. A browser's sign-in is off until the
person turns it on, and even then a link is tried without it first. yt-dlp is a stand-in; no network."""
import json, os, shutil, subprocess, sys, tempfile, unittest

import support

# Fails with $FAKE_YTDLP_ERROR, unless FAKE_YTDLP_NEEDS_SIGNIN is set and it is given a browser's sign-in, or
# FAKE_YTDLP_OK is set: then it answers -j with metadata and "downloads" an empty mp4 where -o says. Logs its arguments.
FAKE = r'''#!/usr/bin/env python3
import json, os, sys
a = sys.argv[1:]
with open(os.environ["FAKE_YTDLP_LOG"], "a") as f:
    f.write(json.dumps(a) + "\n")
ok = os.environ.get("FAKE_YTDLP_OK") or (os.environ.get("FAKE_YTDLP_NEEDS_SIGNIN") and "--cookies-from-browser" in a)
if not ok:
    sys.stderr.write("WARNING: something unrelated\nERROR: " + os.environ["FAKE_YTDLP_ERROR"] + "\n")
    sys.exit(1)
if "-j" in a:
    print(json.dumps({"id": "abc123", "title": "A post", "uploader": "someone", "webpage_url": a[-1]}))
else:
    out = a[a.index("-o") + 1].replace("%(title)s", "A post").replace("%(id)s", "abc123").replace("%(ext)s", "mp4")
    open(out, "wb").close()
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

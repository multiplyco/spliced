"""Check for Updates in the Mac app (mac/Sources/Spliced/Updates.swift), with its own code and a stand-in for the place that
names the newest version: a check that didn't go through says so, and never that this Spliced is the newest. No window opens."""
import http.server, json, os, plistlib, re, shutil, socket, subprocess, sys, tempfile, threading, unittest

import support

MAIN = r"""import AppKit
enum Engine { static let environment: [String: String] = [:] }
extension Bundle { var shortVersion: String { infoDictionary?["CFBundleShortVersionString"] as? String ?? "dev" } }
let u = Updates.shared
u.check()
let until = Date().addingTimeInterval(25)
while u.state == .checking && Date() < until { RunLoop.main.run(until: Date().addingTimeInterval(0.02)) }
var said = u.summary
if u.available == nil { said["title"] = u.nothing.title; said["text"] = u.nothing.text }
print(String(decoding: try! JSONSerialization.data(withJSONObject: said), as: UTF8.self))
exit(0)
"""


@unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "the Mac app's own code, on a Mac")
class Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.top = os.path.realpath(tempfile.mkdtemp(prefix="spliced-updates-"))
        cls.addClassCleanup(shutil.rmtree, cls.top, ignore_errors=True)
        with open(os.path.join(cls.top, "main.swift"), "w") as f:
            f.write(MAIN)
        cls.exe = os.path.join(cls.top, "updates")
        subprocess.run(["swiftc", "-o", cls.exe, os.path.join(cls.top, "main.swift"), os.path.join(support.REPO, "mac", "Sources", "Spliced", "Updates.swift")],
                       check=True, timeout=300)

    def check(self, url=None, **info):
        """What a copy of version 1.0.0 says after a check."""
        d = tempfile.mkdtemp(dir=self.top, suffix=".app")
        os.makedirs(os.path.join(d, "Contents", "MacOS"))
        with open(os.path.join(d, "Contents", "Info.plist"), "wb") as f:
            plistlib.dump({"CFBundleIdentifier": "com.example.updates", "CFBundleExecutable": "updates", "CFBundleShortVersionString": "1.0.0",
                           "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True}, **info}, f)
        exe = shutil.copy(self.exe, os.path.join(d, "Contents", "MacOS", "updates"))
        env = {k: v for k, v in os.environ.items() if not k.startswith("SPLICED_")}
        r = subprocess.run([exe], capture_output=True, text=True, timeout=60,
                           env={**env, "HOME": self.top, "CFFIXED_USER_HOME": self.top, **({"SPLICED_RELEASES_URL": url} if url else {})})
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def answering(self, code, body):
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(code)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return f"http://127.0.0.1:{srv.server_port}/latest"

    def couldnt(self, got, why):
        self.assertEqual(got["title"], "Couldn't check for updates")
        self.assertEqual(got["text"], got["unchecked"], "the window and the page say the same")
        self.assertIn(why, got["text"])
        self.assertEqual(got["state"], "current", "the button in the page stays as it was: nothing failed to go in")

    def test_nothing_newer_is_up_to_date(self):
        for tag in ("v1.0.0", "v0.9.0"):
            got = self.check(self.answering(200, json.dumps({"tag_name": tag}).encode()))
            self.assertEqual((got["title"], got["text"], got["state"]), ("Spliced is up to date", "Version 1.0.0 is the newest.", "current"))
            self.assertNotIn("unchecked", got)

    def test_a_newer_one_is_offered(self):
        got = self.check(self.answering(200, json.dumps({"tag_name": "v1.1.0"}).encode()))
        self.assertEqual((got["state"], got["version"]), ("available", "1.1.0"))
        self.assertNotIn("unchecked", got)

    def test_no_answer(self):
        with socket.socket() as s:   # (a port nobody listens on)
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        self.couldnt(self.check(f"http://127.0.0.1:{port}/latest"), "internet connection")

    def test_an_answer_that_names_no_version(self):
        for code, body in ((500, b"{}"), (404, b'{"message": "Not Found"}'), (403, b'{"message": "rate limit"}'), (200, b"<html>"), (200, b"{}"), (200, b"[]")):
            self.couldnt(self.check(self.answering(code, body)), "couldn't be used")

    def test_a_version_that_cant_be_compared(self):
        for tag in ("nightly", "v1.2.0-beta", "", "v", "v1.x", "v1..2"):
            with self.subTest(tag=tag):
                self.couldnt(self.check(self.answering(200, json.dumps({"tag_name": tag}).encode())), "couldn't be used")
        for own in ("dev", ""):   # this copy's own
            with self.subTest(own=own):
                self.couldnt(self.check(self.answering(200, b'{"tag_name": "v1.1.0"}'), CFBundleShortVersionString=own), "couldn't be used")

    def test_a_newer_one_is_told_by_its_numbers(self):
        for tag, own, state in (("v0.10.0", "0.9.2", "available"), ("v1.1", "1.0.9", "available"), ("v1.0", "1.0.0", "current")):
            with self.subTest(tag=tag, own=own):
                got = self.check(self.answering(200, json.dumps({"tag_name": tag}).encode()), CFBundleShortVersionString=own)
                self.assertEqual(got["state"], state)
                self.assertNotIn("unchecked", got)

    def test_a_copy_with_nowhere_to_ask(self):
        self.couldnt(self.check(), "where new versions are")

    def test_a_copy_built_from_a_checkout(self):
        far, near = (os.path.join(tempfile.mkdtemp(dir=self.top), x) for x in ("far", "near"))
        git = lambda *a: subprocess.run(["git", "-c", "user.name=Ada", "-c", "user.email=ada@example.com", *a], check=True, capture_output=True, env={**os.environ, "GIT_CONFIG_NOSYSTEM": "1"})
        git("init", "-q", "-b", "main", far)
        os.makedirs(os.path.join(far, "mac"))
        open(os.path.join(far, "mac", "build.sh"), "w").close()
        git("-C", far, "add", "."), git("-C", far, "commit", "-qm", "one"), git("clone", "-q", far, near)
        got = self.check(SplicedCheckout=near)
        self.assertEqual((got["kind"], got["title"], got["text"]), ("checkout", "Spliced is up to date", "Your checkout has every change on its branch."))
        os.rename(far, far + "-away")
        self.couldnt(self.check(SplicedCheckout=near), "internet connection")
        os.rename(far + "-away", far)
        git("-C", far, "commit", "-q", "--allow-empty", "-m", "two"), git("-C", near, "fetch", "-q")
        os.rename(far, far + "-away")
        got = self.check(SplicedCheckout=near)
        self.assertEqual((got["state"], got["version"]), ("available", "1 new change"), "one an earlier check brought is still offered")

    def test_the_window_says_what_it_found(self):
        with open(os.path.join(support.REPO, "mac", "Sources", "Spliced", "AppDelegate.swift")) as f:
            code = f.read()
        self.assertEqual(len(re.findall(r"\(a\.messageText, a\.informativeText\) = u\.nothing", code)), 1)
        self.assertNotIn("up to date", code, "the words are in Updates.swift, where they are checked")


if __name__ == "__main__":
    unittest.main()

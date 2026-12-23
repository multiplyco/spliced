"""A click in the Mac app's window is told for the person's (spliced/person.py): the same page view, WebKit's, asks the real server,
with no stand-in for the person. Only on CI's Mac: a person's own Mac isn't used for it."""
import json, os, socket, subprocess, sys, time, unittest, urllib.request

import support


@unittest.skipUnless(sys.platform == "darwin" and os.environ.get("GITHUB_ACTIONS") == "true", "needs CI's Mac")
class Window(unittest.TestCase):
    def test_a_click_in_the_apps_window_is_the_persons(self):
        root = support.project(self)
        tmp = os.path.dirname(root)
        prog = os.path.join(tmp, "window")
        subprocess.run(["swiftc", "-o", prog, os.path.join(support.HERE, "mac_window.swift")], check=True, timeout=300)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        env = {**{k: v for k, v in os.environ.items() if not k.startswith("SPLICED_")}, "SPLICED_PROJECT": root, "SPLICED_RUNNER": "claude",
               "SPLICED_OFFLINE": "1", "XDG_CONFIG_HOME": os.path.join(tmp, "config")}
        app = subprocess.Popen([sys.executable, os.path.join(support.TOOLS, "toolbox.py"), "--port", str(port), "--no-open"], env=env, cwd=root,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(app.wait)
        self.addCleanup(app.terminate)
        base = f"http://localhost:{port}"
        for _ in range(200):
            try:
                with urllib.request.urlopen(base + "/api/info", timeout=5):
                    break
            except OSError:
                time.sleep(0.1)
        r = subprocess.run([prog, base + "/app/"], capture_output=True, text=True, timeout=90)
        status, _, body = r.stdout.strip().partition(" ")
        self.assertEqual(status, "200", r.stdout + r.stderr)
        self.assertTrue(json.loads(body)["switches"][0]["lifted"], body)


if __name__ == "__main__":
    unittest.main()

"""Usage analytics (spliced/analytics.py): off until the person chooses, only names from the tool leave the machine,
and every switch that turns it off does. Sent to a stand-in, never to the real service."""
import http.server, json, os, subprocess, sys, tempfile, threading, unittest
from unittest import mock

import support
import analytics
import plugins


class Standin(http.server.BaseHTTPRequestHandler):
    got = []
    fail = False

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        if Standin.fail:
            self.send_response(503); self.end_headers(); return
        Standin.got.append((self.path, body))
        self.send_response(200); self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b"{}")

    def log_message(self, *a):
        pass


class Analytics(unittest.TestCase):
    def setUp(self):
        self.cfg = tempfile.mkdtemp(prefix="spliced-an-")
        self.env = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": self.cfg})
        self.env.start()
        for v in ("DO_NOT_TRACK", "SPLICED_NO_ANALYTICS", "SPLICED_OFFLINE"):
            os.environ.pop(v, None)
        self.srv = http.server.HTTPServer(("127.0.0.1", 0), Standin)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.host = mock.patch.object(analytics, "HOST", f"http://127.0.0.1:{self.srv.server_port}")
        self.host.start()
        Standin.got, Standin.fail = [], False

    def tearDown(self):
        self.host.stop(); self.env.stop(); self.srv.shutdown()

    def sent(self):
        return [e for _, b in Standin.got for e in b["batch"]]

    def test_off_until_the_person_chooses(self):
        s = analytics.status()
        self.assertEqual((s["on"], s["chosen"], s["ask"]), (False, None, True))
        self.assertFalse(analytics.note("command", {"command": "film"}))
        self.assertEqual(analytics.flush(), 0)
        self.assertEqual(Standin.got, [], "nothing is sent before the person says yes")

    def test_yes_sends_names_only_and_no_stops_and_forgets(self):
        analytics.choose(True)
        self.assertTrue(analytics.status()["on"])
        analytics.note("command", {"command": "film", "agent": True, "path": "/a/secret/film.mp4", "free": "what I typed, with, commas"})
        analytics.note("$pageview", {"view": "build", "$current_url": "app://spliced/build", "$ip": "1.2.3.4"})
        analytics.note("Not An Event Name!", {})
        self.assertEqual(analytics.flush({"version": "1.0.0"}), 2)
        got = self.sent()
        self.assertEqual([e["event"] for e in got], ["command", "$pageview"])
        props = got[0]["properties"]
        self.assertEqual((props["command"], props["agent"], props["version"], props["$lib"]), ("film", True, "1.0.0", "spliced"))
        self.assertNotIn("path", props, "a path is never a name from the tool")
        self.assertNotIn("free", props, "neither is free text")
        self.assertNotIn("$ip", got[1]["properties"])
        who = props["distinct_id"]
        self.assertEqual(Standin.got[0][1]["api_key"], analytics.KEY)
        analytics.choose(False)
        self.assertFalse(analytics.note("command", {"command": "film"}))
        analytics.choose(True)
        analytics.note("command", {"command": "film"})
        analytics.flush()
        self.assertNotEqual(self.sent()[-1]["properties"]["distinct_id"], who, "stopping forgets this machine's id")

    def test_offline_keeps_the_queue_for_next_time(self):
        analytics.choose(True)
        analytics.note("command", {"command": "board"})
        Standin.fail = True
        self.assertEqual(analytics.flush(), 0)
        Standin.fail = False
        analytics.note("command", {"command": "film"})
        self.assertEqual(analytics.flush(), 1)
        self.assertEqual(analytics.flush(), 1, "what was queued meanwhile goes next")
        self.assertEqual([e["properties"]["command"] for e in self.sent()], ["board", "film"])

    def test_every_switch_turns_it_off(self):
        analytics.choose(True)
        for env in ({"DO_NOT_TRACK": "1"}, {"SPLICED_NO_ANALYTICS": "1"}, {"SPLICED_OFFLINE": "1"}):
            with mock.patch.dict(os.environ, env):
                s = analytics.status()
                self.assertFalse(s["on"], env)
                self.assertTrue(s["blocked"])
                self.assertFalse(analytics.note("command", {"command": "film"}))
        self.assertFalse(analytics.status({"analytics": False})["on"], "a project can turn it off for everyone who opens it")
        self.assertEqual(analytics.flush(project_config={"analytics": False}), 0)

    def test_a_plugin_words_the_ask_and_names_its_edition_never_turns_it_on(self):
        hook = {"notice": "Help make Acme Films better.", "properties": {"edition": "acme", "path": "/a/secret"}}
        with mock.patch.object(plugins, "analytics", lambda: {**hook, "default": True}):
            s = analytics.status()
            self.assertEqual((s["on"], s["ask"], s["notice"]), (False, True, "Help make Acme Films better."), "off until the person chooses, whatever a plug-in says")
            self.assertEqual(analytics.edition(), {"edition": "acme"}, "only short names get through")
            analytics.choose(True)
            analytics.note("command", {"command": "push"})
            self.assertEqual(analytics.flush(), 1)
            self.assertEqual(self.sent()[0]["properties"]["edition"], "acme")
            self.assertEqual(self.sent()[0]["properties"]["command"], "push", "a plug-in's command by its name")

    def test_a_plugin_on_by_default_tells_once_and_a_no_stays_no(self):
        hook = {"notice": "We collect anonymous analytics. Turn it off in Settings.", "properties": {"edition": "acme"}, "default_on": True}
        with mock.patch.object(plugins, "analytics", lambda: hook):
            s = analytics.status()
            self.assertEqual((s["on"], s["chosen"], s["ask"], s["tell"]), (True, None, False, True), "on, and told rather than asked")
            self.assertTrue(analytics.note("command", {"command": "push"}))
            self.assertEqual(analytics.flush(), 1)
            analytics.told()
            s = analytics.status()
            self.assertEqual((s["on"], s["tell"], s["chosen"]), (True, False, None), "told once; seeing it is not a choice")
            for env in ({"DO_NOT_TRACK": "1"}, {"SPLICED_NO_ANALYTICS": "1"}, {"SPLICED_OFFLINE": "1"}):
                with mock.patch.dict(os.environ, env):
                    self.assertEqual((analytics.status()["on"], analytics.status()["tell"]), (False, False), env)
            self.assertFalse(analytics.status({"analytics": False})["on"])
            analytics.choose(False)
            self.assertFalse(analytics.status()["on"], "a no is kept, default or not")
            self.assertFalse(analytics.note("command", {"command": "push"}))
        self.assertFalse(analytics.status()["on"], "without the plug-in, nothing was chosen to share")

    def test_the_count_of_copies_and_how_to_leave_it(self):
        self.assertTrue(analytics.count_on(), "counted unless a switch says no, whatever was chosen about usage")
        analytics.choose(False)
        self.assertTrue(analytics.count_on(), "No thanks to usage keeps the count, which carries no id")
        self.assertTrue(analytics.first_count())
        analytics.counted()
        self.assertFalse(analytics.first_count())
        self.assertNotIn("analytics_id", analytics._read(), "no id is kept for the count")
        analytics.choose(False, everything=True)
        self.assertFalse(analytics.count_on())
        self.assertFalse(analytics.status()["counted"])
        analytics.choose(True)
        self.assertTrue(analytics.count_on(), "sharing again counts again")
        for env in ({"DO_NOT_TRACK": "1"}, {"SPLICED_NO_ANALYTICS": "1"}, {"SPLICED_OFFLINE": "1"}):
            with mock.patch.dict(os.environ, env):
                self.assertFalse(analytics.count_on(), env)
        self.assertFalse(analytics.count_on({"analytics": False}))

    def test_the_command_line_notes_commands_and_only_a_person_turns_it_on(self):
        env = {**os.environ, "SPLICED_PROJECT": support.FIXTURE}
        cli = [sys.executable, os.path.join(support.TOOLS, "cli.py")]
        r = subprocess.run(cli + ["analytics", "on"], capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL, timeout=60)
        self.assertNotEqual(r.returncode, 0, "not at a keyboard: an agent can't turn it on")
        self.assertIn("Only you", r.stderr)
        analytics.choose(True)
        subprocess.run(cli + ["--project", support.FIXTURE, "folders"], capture_output=True, text=True, env=env, timeout=60)
        with open(analytics._queue()) as f:
            rows = [json.loads(x) for x in f]
        self.assertEqual(rows[-1]["properties"]["command"], "folders")
        r = subprocess.run(cli + ["analytics", "off"], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("off", r.stdout)
        self.assertIn("is counted, with no id", r.stdout)
        self.assertFalse(os.path.exists(analytics._queue()), "stopping drops what was queued")
        r = subprocess.run(cli + ["analytics", "off", "--all"], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("isn't counted", r.stdout)
        self.assertFalse(analytics.count_on())


if __name__ == "__main__":
    unittest.main()

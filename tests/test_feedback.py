"""Share feedback (feedback.py): what the server adds to a report, and that Send sends only known fields, cut to size,
to where reports go. Against a stand-in in this process, never the real one."""
import json, os, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import support  # noqa: F401  (the tools on the path, the fixture as the project)


class Receiver(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        self.server.got.append((self.headers.get("User-Agent"), json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")))
        code, answer = self.server.answer
        data = json.dumps(answer).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class Feedback(unittest.TestCase):
    def setUp(self):
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), Receiver)
        self.srv.got, self.srv.answer = [], (201, {"ok": True, "message": "Sent. Thank you"})
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        import feedback
        self.fb = feedback
        old = feedback.URL
        feedback.URL = f"http://127.0.0.1:{self.srv.server_address[1]}/api/feedback"
        self.addCleanup(setattr, feedback, "URL", old)

    def test_only_known_fields_go_each_cut_to_its_size(self):
        r = self.fb.report({"text": "  It broke\nmore ", "email": "not an address", "logs": {"Server log": "x" * 90_000}, "errors": ["e"] * 50,
                            "screenshot": "https://elsewhere.example/a.png", "secret": "never", "details": {"Spliced": "1.7.0"}})
        self.assertEqual((r["text"], r["title"], r["email"]), ("It broke\nmore", "It broke", ""))
        self.assertEqual(len(r["logs"]["Server log"]), 30_000)
        self.assertEqual(len(r["errors"]), 20)
        self.assertIsNone(r["screenshot"], "only a picture the app took, as a data URL")
        self.assertNotIn("secret", r)
        self.assertEqual(r["details"]["Spliced"], "1.7.0")
        self.assertIn("Installed", r["details"], "the server says how this copy was installed")
        self.assertIsNone(self.fb.report({"text": "   "}))

    def test_send_goes_to_where_reports_go_and_says_so(self):
        code, answer = self.fb.send({"text": "Update failed", "email": "a@example.com", "where": "#/build", "screenshot": "data:image/jpeg;base64,AAAA"})
        self.assertEqual((code, answer["ok"]), (200, True))
        agent, body = self.srv.got[0]
        self.assertTrue(agent.startswith("spliced/"))
        self.assertEqual((body["text"], body["email"], body["where"], body["screenshot"]), ("Update failed", "a@example.com", "#/build", "data:image/jpeg;base64,AAAA"))

    def test_a_refusal_or_no_connection_is_a_sentence(self):
        self.srv.answer = (429, {"ok": False, "error": "Too many reports from here. Try again in an hour."})
        self.assertEqual(self.fb.send({"text": "x"}), (502, {"error": "Too many reports from here. Try again in an hour."}))
        self.fb.URL = "http://127.0.0.1:9/api/feedback"   # nothing listens there
        code, answer = self.fb.send({"text": "x"})
        self.assertEqual(code, 502)
        self.assertIn("offline", answer["error"])
        self.assertEqual(self.fb.send({"text": ""})[0], 400)

    def test_where_reports_go_taking_too_long_is_said_as_that_and_never_hangs(self):
        import socket, time
        held = socket.socket(); held.bind(("127.0.0.1", 0)); held.listen(1)   # takes the connection, never answers
        self.addCleanup(held.close)
        self.fb.URL = f"http://127.0.0.1:{held.getsockname()[1]}/api/feedback"
        old = self.fb.TIMEOUT
        self.fb.TIMEOUT = 0.5
        self.addCleanup(setattr, self.fb, "TIMEOUT", old)
        t = time.monotonic()
        code, answer = self.fb.send({"text": "x"})
        self.assertLess(time.monotonic() - t, 5)
        self.assertEqual(code, 504)
        self.assertIn("too long", answer["error"])
        self.assertNotIn("offline", answer["error"])


if __name__ == "__main__":
    unittest.main()

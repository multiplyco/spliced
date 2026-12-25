"""A board command and the running app (spliced/board.py): one that stops while it answers is no running app."""
import json, os, socket, subprocess, sys, threading, unittest

import support


class CutOff(unittest.TestCase):
    def test_an_app_that_stops_while_answering(self):
        root = support.project(self)
        with socket.create_server(("127.0.0.1", 0)) as s:
            def answer():
                c, _ = s.accept()
                with c:
                    c.recv(65536)
                    c.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 313\r\n\r\n")
            t = threading.Thread(target=answer, daemon=True)
            t.start()
            env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
            r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "board.py"), "new", "Made meanwhile"], capture_output=True, text=True, cwd=root, timeout=60,
                               env={**env, "SPLICED_PROJECT": root, "SPLICED_URL": f"http://127.0.0.1:{s.getsockname()[1]}"})
            t.join(5)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        with open(os.path.join(root, "library", "state.json")) as f:
            self.assertIn("Made meanwhile", json.load(f)["boards"])


if __name__ == "__main__":
    unittest.main()

"""spliced runtime: Spliced's own Node.js, HyperFrames, its Chrome and ffmpeg, in a folder of its own. Never online here:
a stand-in nodejs.org on 127.0.0.1 serves a made-up Node, and the checksum checks are what is tested."""
import hashlib, http.server, io, json, os, shutil, subprocess, sys, tarfile, tempfile, threading, unittest

import support

sys.path.insert(0, support.TOOLS)
import runtime  # noqa: E402


def fake_node(version, machine):
    """A Node.js release archive as nodejs.org lays it out, whose bin/node only says its version."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        top = f"node-v{version}-{machine}"
        for name, body, mode in ((f"{top}/bin/node", f"#!/bin/sh\necho v{version}\n", 0o755), (f"{top}/lib/node_modules/npm/bin/npm-cli.js", "", 0o644)):
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(body), mode
            tf.addfile(info, io.BytesIO(body.encode()))
        link = tarfile.TarInfo(f"{top}/bin/npm")
        link.type, link.linkname = tarfile.SYMTYPE, "../lib/node_modules/npm/bin/npm-cli.js"
        tf.addfile(link)
    return buf.getvalue()


class Runtime(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="spliced-rt-")
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.env = {k: os.environ.get(k) for k in ("SPLICED_SUPPORT_DIR", "SPLICED_OFFLINE", "PATH", "HYPERFRAMES_CACHE_DIR")}
        self.addCleanup(self.restore)
        os.environ["SPLICED_SUPPORT_DIR"] = self.dir
        os.environ.pop("SPLICED_OFFLINE", None)
        os.environ.pop("HYPERFRAMES_CACHE_DIR", None)
        self.saved = (runtime.NODE_DIST, dict(runtime.NODE_SHA256))
        self.machine = runtime.machine()
        if not self.machine:
            self.skipTest("nodejs.org has no Node for this machine")

    def restore(self):
        for k, v in self.env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        runtime.NODE_DIST, runtime.NODE_SHA256 = self.saved[0], self.saved[1]

    def serve(self, files):
        """A stand-in nodejs.org: {path: bytes}."""
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(s):
                body = files.get(s.path)
                s.send_response(200 if body is not None else 404)
                s.send_header("Content-Length", str(len(body or b"")))
                s.end_headers()
                s.wfile.write(body or b"")

            def log_message(s, *a):
                pass
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        runtime.NODE_DIST = f"http://127.0.0.1:{srv.server_address[1]}/dist"

    def release(self, published=None, pinned=None):
        v, m = runtime.NODE_VERSION, self.machine
        archive = fake_node(v, m)
        sha = hashlib.sha256(archive).hexdigest()
        name = f"node-v{v}-{m}.tar.gz"
        self.serve({f"/dist/v{v}/{name}": archive, f"/dist/v{v}/SHASUMS256.txt": f"{published or pinned or sha}  {name}\n".encode()})
        runtime.NODE_SHA256[m] = pinned or sha

    def test_where_it_lives_and_what_is_missing(self):
        w = runtime.where()
        self.assertEqual(w["root"], os.path.join(self.dir, "runtime"))
        rows = {r["id"]: r for r in runtime.status()}
        self.assertEqual(list(rows), ["node", "hyperframes", "chrome", "ffmpeg"])
        self.assertFalse(any(rows[k]["ready"] for k in ("node", "hyperframes", "chrome")))
        self.assertFalse(os.path.exists(w["root"]), "asking makes nothing")

    def test_node_is_installed_when_its_checksum_matches_both(self):
        self.release()
        events = []
        runtime.install_node(lambda f: events.append(f))
        node = os.path.join(runtime.where()["bin"], "node")
        self.assertEqual(subprocess.run([node], capture_output=True, text=True).stdout.strip(), f"v{runtime.NODE_VERSION}")
        self.assertTrue(os.path.islink(os.path.join(runtime.where()["bin"], "npm")), "npm comes with it")
        self.assertTrue(next(r for r in runtime.status() if r["id"] == "node")["ready"])
        self.assertEqual(events[-1], 1.0)
        self.assertEqual([n for n in os.listdir(runtime.where()["root"]) if n.startswith(".node-")], [], "nothing half-done is left")

    def test_a_download_that_doesnt_match_is_refused(self):
        self.release(pinned="0" * 64)
        with self.assertRaises(runtime.Failed) as e:
            runtime.install_node()
        self.assertIn("doesn't match its checksum", str(e.exception))
        self.assertFalse(os.path.exists(runtime.where()["node"]), "nothing is installed")

    def test_a_published_checksum_that_differs_from_the_pin_is_refused(self):
        self.release(published="f" * 64)
        with self.assertRaises(runtime.Failed) as e:
            runtime.install_node()
        self.assertIn("different checksum", str(e.exception))
        self.assertFalse(os.path.exists(runtime.where()["node"]))

    def test_offline_means_offline(self):
        os.environ["SPLICED_OFFLINE"] = "1"
        self.release()
        with self.assertRaises(runtime.Failed) as e:
            runtime.install_node()
        self.assertIn("offline", str(e.exception))

    def test_activate_puts_its_tools_first(self):
        env = {"PATH": "/usr/bin:/bin"}
        runtime.activate(env)
        self.assertEqual(env["PATH"], "/usr/bin:/bin", "nothing to add while the folder is empty")
        w = runtime.where()
        os.makedirs(w["bin"])
        os.makedirs(os.path.join(w["cache"], "chrome"))
        runtime.activate(env)
        runtime.activate(env)
        self.assertEqual(env["PATH"].split(os.pathsep), [w["bin"], "/usr/bin", "/bin"], "first, once")
        self.assertEqual(env["HYPERFRAMES_CACHE_DIR"], w["cache"])

    def test_install_says_each_step_and_stops_at_the_first_that_fails(self):
        os.environ["SPLICED_OFFLINE"] = "1"
        events = []
        self.assertFalse(runtime.install(events.append))
        steps = [e for e in events if e["event"] == "step"]
        self.assertEqual([(e["id"], e["state"]) for e in steps], [("node", "working"), ("node", "failed")])
        self.assertEqual((steps[0]["n"], steps[0]["of"]), (1, 4))
        self.assertEqual(events[-1]["event"], "end")
        self.assertFalse(events[-1]["ok"])
        self.assertIn("offline", events[-1]["error"])

    def test_the_command_needs_no_project_and_answers_in_json(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CUTTING_ROOM_",)) and k != "SPLICED_PROJECT"}
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "runtime", "--json"], env=env, capture_output=True, text=True, cwd=self.dir)
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads(r.stdout)
        self.assertEqual((d["root"], d["ready"]), (os.path.join(self.dir, "runtime"), False))
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "runtime", "install", "--json"],
                           env={**env, "SPLICED_OFFLINE": "1"}, capture_output=True, text=True, cwd=self.dir)
        self.assertEqual(r.returncode, 1)
        lines = [json.loads(l) for l in r.stdout.splitlines()]
        self.assertEqual(lines[-1]["event"], "end")


if __name__ == "__main__":
    unittest.main()

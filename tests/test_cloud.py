"""spliced cloud, push and pull, against a stand-in Spliced Cloud in this process: a team's library (records with
versions) and a file store on another address, the way the real one hands out signed links."""
import hashlib, json, os, shutil, stat, subprocess, sys, tempfile, threading, unittest, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import support


class Store(BaseHTTPRequestHandler):
    """The file store: bodies by their sha256, reached only through the links the cloud hands out."""
    def log_message(self, *a):
        pass

    def do_PUT(self):
        s = self.server
        s.saw_auth |= bool(self.headers.get("Authorization"))
        h = self.path.split("?")[0].rsplit("/", 1)[-1]
        if "sig=ok" not in self.path:
            return self._send(403)
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if hashlib.sha256(body).hexdigest() != h:
            return self._send(400)
        s.blobs[h] = body
        self._send(200)

    def do_GET(self):
        s = self.server
        s.saw_auth |= bool(self.headers.get("Authorization"))
        h = self.path.split("?")[0].rsplit("/", 1)[-1]
        if "sig=ok" not in self.path or h not in s.blobs:
            return self._send(404)
        body = s.tamper.get(h, s.blobs[h])
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send(self, code):
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.end_headers()


class Cloud(BaseHTTPRequestHandler):
    """The API a Spliced Cloud answers (the same one spliced-pro's cloud/ serves)."""
    def log_message(self, *a):
        pass

    def _json(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def _who(self):
        a = self.headers.get("Authorization") or ""
        return self.server.tokens.get(a[7:]) if a.startswith("Bearer ") else None

    def do_POST(self):
        s, path = self.server, self.path
        if path == "/api/device/start":
            s.started = self._body()
            return self._json(200, {"device_code": "dc-1", "user_code": "ABCD-EFGH", "verification_uri": "/device",
                                    "verification_uri_complete": "/device?code=ABCD-EFGH", "interval": 1, "expires_in": 30})
        if path == "/api/device/token":
            s.polls += 1
            if s.polls < 2:
                return self._json(400, {"error": "authorization_pending"})
            s.tokens["tok-login"] = s.approve_as
            return self._json(200, {"token": "tok-login", "email": s.approve_as, "device": {"id": "dev-1"}})
        email = self._who()
        if not email:
            return self._json(401, {"error": "unauthorized"})
        team = path.split("/")[3]
        if team != "acme":
            return self._json(404, {"error": "not_found"})
        if path.endswith("/uploads"):
            files = self._body()["files"]
            return self._json(200, {"uploads": [{"hash": f["hash"], "method": "PUT", "url": f"{s.store_url}/b/{f['hash']}?sig=ok"}
                                                for f in files if f["hash"] not in s.store.blobs],
                                    "present": [f["hash"] for f in files if f["hash"] in s.store.blobs]})
        if path.endswith("/commit"):
            if s.roles.get(email) == "viewer":
                return self._json(403, {"error": "forbidden", "message": "a viewer can't push"})
            changes = self._body()["changes"]
            s.commits.append(changes)
            clash = [s.items[c["path"]] for c in changes if c["base"] != (s.items.get(c["path"]) or {}).get("version", 0)]
            if clash:
                return self._json(409, {"error": "conflict", "conflicts": clash})
            missing = [c["hash"] for c in changes if c.get("stored") and not c.get("deleted") and c["hash"] not in s.store.blobs]
            if missing:
                return self._json(400, {"error": "missing", "hashes": missing})
            out = []
            for c in changes:
                cur = s.items.get(c["path"]) or {"version": 0}
                it = {**cur, **{k: c[k] for k in ("path", "kind", "hash", "size", "stored", "deleted") if k in c},
                      "version": cur["version"] + 1, "updated_by": email}
                s.items[c["path"]] = it
                out.append(it)
            return self._json(200, {"items": out})
        self._json(404, {"error": "not_found"})

    def do_GET(self):
        s = self.server
        email = self._who()
        if not email:
            return self._json(401, {"error": "unauthorized"})
        if self.path == "/api/me":
            return self._json(200, {"email": email, "teams": [{"slug": "acme", "name": "Acme", "role": s.roles.get(email, "editor")}]})
        u = urllib.parse.urlparse(self.path)
        if u.path == "/api/teams/acme/manifest":
            return self._json(200, {"team": {"slug": "acme", "name": "Acme", "role": s.roles.get(email, "editor")}, "items": list(s.items.values())})
        if u.path == "/api/teams/acme/download":
            h = urllib.parse.parse_qs(u.query)["hash"][0]
            return self._json(200, {"url": f"{s.store_url}/b/{h}?sig=ok"}) if h in s.store.blobs else self._json(404, {"error": "not_found"})
        self._json(404, {"error": "not_found"})

    def do_DELETE(self):
        if self.path == "/api/device":
            self.server.tokens.pop((self.headers.get("Authorization") or "")[7:], None)
            return self._json(200, {"ok": True})
        self._json(404, {})


def serve(handler):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


class CloudSync(unittest.TestCase):
    def setUp(self):
        self.store, store_url = serve(Store)
        self.store.blobs, self.store.saw_auth, self.store.tamper = {}, False, {}
        self.srv, self.url = serve(Cloud)
        self.srv.store, self.srv.store_url = self.store, store_url
        self.srv.tokens = {"tok-owner": "owner@example.com", "tok-mate": "mate@example.com"}
        self.srv.items, self.srv.commits, self.srv.roles, self.srv.polls, self.srv.approve_as = {}, [], {}, 0, "owner@example.com"
        for s in (self.srv, self.store):
            self.addCleanup(s.server_close)
            self.addCleanup(s.shutdown)
        self.cfg = tempfile.mkdtemp(prefix="spliced-cloud-cfg-")
        self.addCleanup(shutil.rmtree, self.cfg, ignore_errors=True)
        self.a = support.project(self)          # the owner's project
        self.b = os.path.join(os.path.dirname(self.a), "teammate")
        self.run_in(None, "init", self.b, "--name", "Teammate", project=False)
        self.shape_owner()

    # ---- helpers
    def write(self, root, rel, text):
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(text if isinstance(text, bytes) else text.encode())
        return p

    def read(self, root, rel):
        with open(os.path.join(root, rel)) as f:
            return f.read()

    def config(self, root):
        with open(os.path.join(root, "spliced.json")) as f:
            return json.load(f)

    def set_config(self, root, **kw):
        c = self.config(root)
        c.update(kw)
        with open(os.path.join(root, "spliced.json"), "w") as f:
            json.dump(c, f, indent=1)

    def sign_in(self, token):
        os.makedirs(os.path.join(self.cfg, "spliced"), exist_ok=True)
        with open(os.path.join(self.cfg, "spliced", "cloud.json"), "w") as f:
            json.dump({"servers": {self.url: {"token": token, "email": self.srv.tokens.get(token)}}}, f)

    def run_in(self, root, *args, project=True, ok=True, stdin=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        env.update(XDG_CONFIG_HOME=self.cfg, SPLICED_CLOUD_URL=self.url, SPLICED_NO_BROWSER="1")
        cmd = [sys.executable, os.path.join(support.TOOLS, "cli.py"), *(["--project", root] if project else []), *args]
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, input=stdin, timeout=120)
        if ok is not None:
            self.assertEqual(r.returncode == 0, ok, f"{args}: {r.stdout}{r.stderr}")
        return r.stdout + r.stderr

    def shape_owner(self):
        a = self.a
        self.write(a, "profiles/house/profile.json", json.dumps({"name": "House", "palette": ["#112233 ink"]}))
        self.write(a, "profiles/house/PROFILE.md", "# House\nNever bounce the logo.\n")
        self.write(a, "profiles/house/digest/README.md", "What the sources hold.\n")
        self.write(a, "templates/feature-video/template.json", "{\"kind\": \"feature video\"}\n")
        self.write(a, ".claude/skills/house-voice/SKILL.md", "---\nname: house-voice\n---\nWrite short.\n")
        self.write(a, ".claude/skills/make-film/SKILL.md", "Spliced's own skill: every Spliced installs it\n")
        self.write(a, ".claude/skills/.spliced.json", "{}")
        self.write(a, "music/bed.mp3", b"ID3 not really music" * 50)
        self.write(a, "music/node_modules/x.js", "nope")
        self.write(a, ".cache/library.json", "{}")
        self.write(a, "profiles/house/.env", "LEAK=" + support.SENTINEL)
        self.write(a, "profiles/house/notes.pem", "-----BEGIN PRIVATE KEY-----")
        self.write(a, "videos/teaser/renders/teaser.mp4", b"render")
        self.set_config(a, default_profile="house", voice={"provider": "any"}, folders=["clients/globex"],
                        agent={"runner": "a command this machine runs"}, cloud={"team": "acme"})

    # ---- the tests
    def test_signing_in_keeps_a_token_in_your_settings_never_in_the_project(self):
        out = self.run_in(self.a, "cloud", "login")
        self.assertIn("ABCD-EFGH", out)
        self.assertIn(self.url + "/device?code=ABCD-EFGH", out)
        self.assertIn("Signed in to", out)
        self.assertIn("owner@example.com", out)
        self.assertNotIn("tok-login", out, "the token is never printed")
        self.assertTrue(self.srv.started["device"], "the device says its name")
        p = os.path.join(self.cfg, "spliced", "cloud.json")
        self.assertEqual(stat.S_IMODE(os.stat(p).st_mode), 0o600)
        with open(p) as f:
            self.assertEqual(json.load(f)["servers"][self.url]["token"], "tok-login")
        for d, _, names in os.walk(self.a):
            for n in names:
                if n.endswith((".json", ".md")):
                    with open(os.path.join(d, n), errors="replace") as f:
                        self.assertNotIn("tok-login", f.read(), os.path.join(d, n))
        status = self.run_in(self.a, "cloud", "status")
        self.assertIn("owner@example.com", status)
        self.assertIn("Acme (editor)", status)
        self.assertIn("Signed out", self.run_in(self.a, "cloud", "logout"))
        self.assertNotIn("tok-login", self.srv.tokens, "the server forgot the device")
        self.assertIn("cloud login", self.run_in(self.a, "push", "--dry-run", ok=False))

    def test_a_teammate_starts_with_the_owners_house_style(self):
        self.sign_in("tok-owner")
        dry = self.run_in(self.a, "push", "--dry-run")
        self.assertIn("profiles/house/PROFILE.md", dry)
        self.assertEqual((self.srv.commits, self.store.blobs), ([], {}), "a dry run sends nothing")
        self.assertIn("A push is a person's decision", self.run_in(self.a, "push", ok=False, stdin=""))
        self.assertEqual(self.srv.commits, [])
        out = self.run_in(self.a, "push", "--yes")
        self.assertIn("Pushed to Acme", out)
        sent = set(self.srv.items)
        for want in ("spliced.json", "profiles/house/profile.json", "profiles/house/PROFILE.md", "profiles/house/digest/README.md",
                     "templates/feature-video/template.json", ".claude/skills/house-voice/SKILL.md", "music/bed.mp3",
                     "library/TAXONOMY.md", "reference/demo-one.mp4"):
            self.assertIn(want, sent)
        for never in (".env", "profiles/house/.env", "profiles/house/notes.pem", ".cache/library.json", "music/node_modules/x.js",
                      ".claude/skills/make-film/SKILL.md", ".claude/skills/.spliced.json", "videos/teaser/renders/teaser.mp4", "remotion/out/demo-v1.mp4"):
            self.assertNotIn(never, sent)
        self.assertFalse(any(support.SENTINEL.encode() in b for b in self.store.blobs.values()), "no key left the machine")
        self.assertFalse(self.store.saw_auth, "the device's token never goes to the file store")
        ref = self.srv.items["reference/demo-one.mp4"]
        self.assertFalse(ref["stored"], "a reference film is listed, not uploaded, unless asked")
        settings = json.loads(self.store.blobs[self.srv.items["spliced.json"]["hash"]])
        self.assertEqual(settings["default_profile"], "house")
        self.assertNotIn("agent", settings)
        self.assertNotIn("cloud", settings)
        self.assertIn("Nothing to push", self.run_in(self.a, "push", "--yes"))

        # the teammate
        self.sign_in("tok-mate")
        self.set_config(self.b, cloud={"team": "acme"})
        self.set_config(self.b, agent={"runner": "mine"})
        out = self.run_in(self.b, "pull")
        self.assertIn("2 reference films", out)
        self.assertIn("push --references", out, "listed, not uploaded: says who can send them")
        self.assertNotIn("both kept", out, "what `spliced init` wrote is no change of the teammate's")
        self.assertEqual(self.read(self.b, "profiles/house/PROFILE.md"), "# House\nNever bounce the logo.\n")
        self.assertTrue(os.path.isfile(os.path.join(self.b, "templates/feature-video/template.json")))
        self.assertTrue(os.path.isfile(os.path.join(self.b, ".claude/skills/house-voice/SKILL.md")))
        self.assertFalse(os.path.exists(os.path.join(self.b, "reference/demo-one.mp4")))
        c = self.config(self.b)
        self.assertEqual((c["default_profile"], c["folders"], c["voice"], c["name"]), ("house", ["clients/globex"], {"provider": "any"}, "Teammate"))
        self.assertEqual(c["agent"], {"runner": "mine"}, "what runs on this machine is never taken from the team")
        self.assertIn("nothing new", self.run_in(self.b, "pull"))

        # films on demand, once someone has sent them
        self.sign_in("tok-owner")
        self.run_in(self.a, "push", "--references", "--yes")
        self.assertTrue(self.srv.items["reference/demo-one.mp4"]["stored"])
        self.sign_in("tok-mate")
        self.run_in(self.b, "pull", "reference/demo-one.mp4")
        with open(os.path.join(self.a, "reference/demo-one.mp4"), "rb") as x, open(os.path.join(self.b, "reference/demo-one.mp4"), "rb") as y:
            self.assertEqual(x.read(), y.read())

    def test_a_change_on_both_sides_keeps_both_and_says_so(self):
        self.sign_in("tok-owner")
        self.run_in(self.a, "push", "--yes")
        self.sign_in("tok-mate")
        self.set_config(self.b, cloud={"team": "acme"})
        self.run_in(self.b, "pull")
        # the owner changes the profile, the teammate changes it too
        self.sign_in("tok-owner")
        self.write(self.a, "profiles/house/PROFILE.md", "# House\nNever bounce the logo. Ever.\n")
        self.run_in(self.a, "push", "--yes")
        self.sign_in("tok-mate")
        self.write(self.b, "profiles/house/PROFILE.md", "# House\nBounce is fine.\n")
        out = self.run_in(self.b, "push", "--yes", ok=False)
        self.assertIn("Pull first", out)
        self.assertEqual(self.srv.items["profiles/house/PROFILE.md"]["version"], 2, "a push never writes over the team's newer copy")
        out = self.run_in(self.b, "pull")
        self.assertIn("both kept", out)
        self.assertIn("profiles/house/PROFILE.md.theirs", out)
        self.assertEqual(self.read(self.b, "profiles/house/PROFILE.md"), "# House\nBounce is fine.\n", "yours is as it was")
        self.assertEqual(self.read(self.b, "profiles/house/PROFILE.md.theirs"), "# House\nNever bounce the logo. Ever.\n")
        self.assertIn("cloud resolve", self.run_in(self.b, "pull"))
        self.assertNotIn("PROFILE.md.theirs", " ".join(c["path"] for cs in self.srv.commits for c in cs))
        # keep mine: a push sends it over the team's
        self.run_in(self.b, "cloud", "resolve", "profiles/house/PROFILE.md", "mine")
        self.assertFalse(os.path.exists(os.path.join(self.b, "profiles/house/PROFILE.md.theirs")))
        self.run_in(self.b, "push", "--yes")
        it = self.srv.items["profiles/house/PROFILE.md"]
        self.assertEqual((it["version"], it["updated_by"]), (3, "mate@example.com"))
        # the owner gets it on their next pull, as it is unchanged there
        self.sign_in("tok-owner")
        self.run_in(self.a, "pull")
        self.assertEqual(self.read(self.a, "profiles/house/PROFILE.md"), "# House\nBounce is fine.\n")

    def test_theirs_takes_the_teams_copy_and_settings_merge_key_by_key(self):
        self.sign_in("tok-owner")
        self.run_in(self.a, "push", "--yes")
        self.sign_in("tok-mate")
        self.set_config(self.b, cloud={"team": "acme"})
        self.run_in(self.b, "pull")
        self.sign_in("tok-owner")
        self.set_config(self.a, default_profile="soft")
        self.write(self.a, "profiles/house/PROFILE.md", "team\n")
        self.run_in(self.a, "push", "--yes")
        self.sign_in("tok-mate")
        self.set_config(self.b, google_fonts=False)            # another key: both changes are kept
        self.write(self.b, "profiles/house/PROFILE.md", "mine\n")
        self.run_in(self.b, "pull")
        c = self.config(self.b)
        self.assertEqual((c["default_profile"], c["google_fonts"]), ("soft", False))
        self.run_in(self.b, "cloud", "resolve", "profiles/house/PROFILE.md", "theirs")
        self.assertEqual(self.read(self.b, "profiles/house/PROFILE.md"), "team\n")
        self.assertIn("To push:       1", self.run_in(self.b, "cloud", "status"), "only the settings this side changed")

    def test_a_server_can_write_nothing_outside_what_is_shared(self):
        self.sign_in("tok-mate")
        self.set_config(self.b, cloud={"team": "acme"})
        bad = b"echo owned"
        h = hashlib.sha256(bad).hexdigest()
        self.store.blobs[h] = bad
        for p in ("../outside.txt", ".env", ".git/hooks/pre-commit", ".claude/settings.json", ".mcp.json", "AGENTS.md",
                  ".claude/skills/make-film/SKILL.md", "profiles/../.env", "/etc/x", "profiles/x/.env"):
            self.srv.items[p] = {"path": p, "kind": "profile", "hash": h, "size": len(bad), "version": 1, "stored": True, "deleted": False}
        out = self.run_in(self.b, "pull")
        self.assertIn("refused", out)
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(self.b), "outside.txt")))
        for p in (".env", ".git/hooks/pre-commit", ".claude/settings.json", ".mcp.json", "AGENTS.md", ".claude/skills/make-film/SKILL.md"):
            path = os.path.join(self.b, p)
            self.assertFalse(os.path.exists(path) and open(path, "rb").read() == bad, p)

    def test_a_file_that_isnt_what_its_record_says_is_not_written(self):
        self.sign_in("tok-owner")
        self.run_in(self.a, "push", "--yes")
        h = self.srv.items["profiles/house/PROFILE.md"]["hash"]
        self.store.tamper[h] = b"# House\nSomething else entirely\n"[:len(self.store.blobs[h])]
        self.sign_in("tok-mate")
        self.set_config(self.b, cloud={"team": "acme"})
        out = self.run_in(self.b, "pull", ok=False)
        self.assertIn("doesn't match", out)
        self.assertFalse(os.path.exists(os.path.join(self.b, "profiles/house/PROFILE.md")))

    def test_a_viewer_pulls_but_cannot_push(self):
        self.srv.roles["mate@example.com"] = "viewer"
        self.sign_in("tok-mate")
        self.set_config(self.b, cloud={"team": "acme"})
        self.write(self.b, "profiles/mine/PROFILE.md", "mine\n")
        self.assertIn("viewer", self.run_in(self.b, "push", "--yes", ok=False))
        self.assertEqual(self.srv.items, {})

    def test_an_agent_over_mcp_only_sees_what_a_push_would_send(self):
        self.sign_in("tok-owner")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        env.update(XDG_CONFIG_HOME=self.cfg, SPLICED_CLOUD_URL=self.url)
        msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "push", "arguments": {}}},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "cloud_status", "arguments": {}}}]
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.a, "mcp"], env=env,
                           input="".join(json.dumps(m) + "\n" for m in msgs), capture_output=True, text=True, timeout=120)
        replies = [json.loads(l) for l in r.stdout.splitlines() if l.strip()]
        push = replies[1]["result"]["content"][0]["text"]
        self.assertIn("profiles/house/PROFILE.md", push)
        self.assertIn("the person's to do", push)
        self.assertEqual(self.srv.commits, [], "nothing was sent")
        self.assertIn("owner@example.com", replies[2]["result"]["content"][0]["text"])

    def test_only_https_carries_a_sign_in(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        env.update(XDG_CONFIG_HOME=self.cfg)
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.a, "cloud", "login", "http://cloud.example.com"],
                           env=env, capture_output=True, text=True, timeout=60)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("isn't https", r.stderr)


if __name__ == "__main__":
    unittest.main()

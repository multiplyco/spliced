"""`spliced make` (spliced/make.py, makers.py): one way to ask for generated media, filed with what made it.

No real provider is ever called. Every service's address is pointed at a stand-in on 127.0.0.1 (or a closed port
there) through SPLICED_MAKE_HOST_<SERVICE>, every key is made up and set in the command's own environment, and the
stand-in checks the exact request (path, headers, body) and answers the way the provider's documentation says.
The made-up plug-in in tests/plugin_maker adds, replaces, reorders and refuses providers."""
import base64, datetime, json, os, re, subprocess, sys, tempfile, threading, time, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

import support

sys.path.insert(0, support.TOOLS)
import make  # noqa: E402
import makers  # noqa: E402

PLUGIN = os.path.join(support.HERE, "plugin_maker")
EL_KEY = "made-up-elevenlabs-key-0001"
GW_KEY = "made-up-gateway-key-0002"
ACME_KEY = "made-up-acme-key-0003"
DOTENV_KEY = "made-up-key-in-the-project-0004"   # one the tests write into the project's own .env
CLOSED = "http://127.0.0.1:9"   # nothing answers there: a call that should never be made fails, and leaves the machine never

MP3 = b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\xff\xfb\x90\x00" + b"\x00" * 400
WAV = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 200
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + b"\x00" * 200
MP4 = b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2" + b"\x00" * 300


def glb():
    j = json.dumps({"asset": {"version": "2.0"}, "scenes": [{"nodes": []}], "scene": 0}).encode()
    j += b" " * (-len(j) % 4)
    body = len(j).to_bytes(4, "little") + b"JSON" + j
    return b"glTF" + (2).to_bytes(4, "little") + (12 + len(body)).to_bytes(4, "little") + body


SAMPLES = {"voice": ("line.mp3", MP3), "music": ("bed.mp3", MP3), "effect": ("hit.wav", WAV), "image": ("plate.png", PNG),
           "video": ("clip.mp4", MP4), "3d": ("chair.glb", glb())}


class Standin:
    """A provider on 127.0.0.1: writes down every request and answers with play(request) -> (status, type, body[, headers])."""

    def __init__(self, play):
        self.seen, self.play = [], play
        outer = self

        class H(BaseHTTPRequestHandler):
            def handle_one(self):
                n = int(self.headers.get("Content-Length") or 0)
                req = {"method": self.command, "path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()},
                       "body": self.rfile.read(n) if n else b""}
                outer.seen.append(req)
                got = outer.play(req)
                status, ctype, data = got[:3]
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                for k, v in (got[3] if len(got) > 3 else {}).items():
                    self.send_header(k, v)
                self.end_headers()
                try:
                    self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            do_GET = do_POST = handle_one

            def log_message(self, *a):
                pass

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()

    def json(self, i=-1):
        return json.loads(self.seen[i]["body"].decode("utf-8"))


def hangs_up(reply):
    """A socket on 127.0.0.1 that reads one request, answers with exactly these bytes and hangs up: (close, address).
    For what no web server would send: an answer that isn't HTTP, or one cut short."""
    import socket
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(4)

    def serve():
        while True:
            try:
                c, _ = srv.accept()
            except OSError:
                return
            with c:
                try:
                    c.settimeout(5)
                    buf = b""
                    while b"\r\n\r\n" not in buf:
                        d = c.recv(65536)
                        if not d:
                            break
                        buf += d
                    head, _, rest = buf.partition(b"\r\n\r\n")
                    m = re.search(rb"(?i)content-length:\s*(\d+)", head)
                    while len(rest) < (int(m.group(1)) if m else 0):
                        d = c.recv(65536)
                        if not d:
                            break
                        rest += d
                    c.sendall(reply)
                    c.shutdown(socket.SHUT_WR)   # a clean end: the client reads all of what was sent, then the end
                    c.recv(1)
                except OSError:
                    pass

    threading.Thread(target=serve, daemon=True).start()
    return srv.close, f"http://127.0.0.1:{srv.getsockname()[1]}"


def environ(plugin=False, **extra):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("SPLICED_", "CUTTING_ROOM_", "ELEVENLABS", "AI_GATEWAY", "ACME_", "MAKER_", "LEAKY_", "HYPERFRAMES_"))}
    env.pop("PYTHONPATH", None)
    env.update({"SPLICED_NO_UPDATE_CHECK": "1", "SPLICED_MAKE_HOST_ELEVENLABS": CLOSED, "SPLICED_MAKE_HOST_AI_GATEWAY": CLOSED,
                "SPLICED_MAKE_HOST_ACME_MUSIC": CLOSED, "SPLICED_MAKE_HOST_LEAKY": CLOSED})
    if plugin:
        env["PYTHONPATH"] = PLUGIN
    env.update(extra)
    return env


class Base(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.outside = tempfile.mkdtemp(prefix="spliced-outside-")
        self.addCleanup(lambda: __import__("shutil").rmtree(self.outside, ignore_errors=True))
        self.addCleanup(self.no_key_written)

    def no_key_written(self):
        """No key is ever written into a record, the day's spend or anything else in the project."""
        for d, _, fs in os.walk(self.root):
            for f in fs:
                try:
                    with open(os.path.join(d, f), "rb") as h:
                        b = h.read()
                except OSError:
                    continue
                for k in (EL_KEY, GW_KEY, ACME_KEY):
                    self.assertNotIn(k.encode(), b, os.path.join(d, f))

    def spliced(self, *args, plugin=False, timeout=120, **extra):
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, *args], capture_output=True,
                           text=True, timeout=timeout, env=environ(plugin, **extra))
        for k in (EL_KEY, GW_KEY, ACME_KEY, support.SENTINEL):
            self.assertNotIn(k, r.stdout + r.stderr, "a key never reaches what a command says")
        self.assertNotIn("Traceback", r.stderr)
        return r.returncode, r.stdout, r.stderr

    def make(self, *args, **kw):
        return self.spliced("make", *args, **kw)

    def standin(self, play):
        s = Standin(play)
        self.addCleanup(s.close)
        return s

    def sample(self, kind, name=None, data=None):
        n, d = SAMPLES[kind]
        p = os.path.join(self.outside, name or n)
        with open(p, "wb") as f:
            f.write(d if data is None else data)
        return p

    def p(self, *parts):
        return os.path.join(self.root, *parts)

    def register(self, *parts):
        with open(self.p(*parts), encoding="utf-8") as f:
            return json.load(f)

    def demo_register(self):
        return self.register("remotion", "src", "films", "demo", "assets.json")

    def made(self, kind="images", film="demo"):
        d = self.p("remotion", "public", "films", film, *(("audio", "takes") if kind == "music" else ("made", kind)))
        return sorted(os.listdir(d)) if os.path.isdir(d) else []


# ---------------------------------------------------------------- what each kind can use here
class Listing(Base):
    def test_with_no_key_every_kind_says_its_ways_in_order_and_why_not(self):
        code, out, err = self.make()
        self.assertEqual(code, 0, err)
        for k in make.KINDS:
            self.assertIn(f"{k} (", out)
        self.assertIn("needs ELEVENLABS_API_KEY", out)
        self.assertIn("needs AI_GATEWAY_API_KEY", out)
        self.assertIn("always: your AI makes it, Spliced files it", out)
        self.assertIn("A call is refused above $0.50 unless the person says go ahead (--go-ahead); calls stop for the day at $5.00", out)
        code, out, err = self.make("list", "music", "--json")
        self.assertEqual(code, 0, err)
        data = json.loads(out)
        self.assertEqual(list(data), ["music"])
        self.assertEqual([c["id"] for c in data["music"]], ["elevenlabs-music", "connector", "file"])
        self.assertEqual([c["ready"] for c in data["music"]], [False, True, True])
        tiers = [c["tier"] for c in json.loads(self.make("list", "--json")[1])["voice"]]
        self.assertEqual(tiers, sorted(tiers, key=make.TIERS.index), "services, your AI's connector, tools here, a file you bring")

    def test_a_key_in_the_environment_makes_a_service_ready(self):
        code, out, err = self.make("list", "image", "--json", AI_GATEWAY_API_KEY=GW_KEY)
        self.assertTrue(json.loads(out)["image"][0]["ready"])

    def test_with_no_service_ready_nothing_is_made_and_the_choices_are_said(self):
        code, out, err = self.make("music", "a calm piano bed", "--film", "demo")
        self.assertEqual(code, 3, err)
        self.assertIn("No service Spliced calls can make music here yet, so nothing was made", out)
        self.assertIn("ElevenLabs Music (elevenlabs-music): needs ELEVENLABS_API_KEY", out)
        self.assertIn("make music --file <the file> --from <the service> --prompt 'a calm piano bed' --model <model> --film demo", out)
        self.assertIn("A file you bring:", out)
        self.assertEqual(self.made("music"), [])
        code, out, err = self.make("video", "a drone over a harbour", "--json")
        self.assertEqual(code, 3)
        said = json.loads(out)
        self.assertFalse(said["made"])
        self.assertTrue(any("connector" in l for l in said["said"]) and any("A file you bring" in l for l in said["said"]))
        self.assertNotIn("stock", out.lower(), "stock is never offered in place of generated footage")

    def test_a_service_asked_for_by_name_with_no_key_says_which_key(self):
        s = self.standin(lambda r: (200, "audio/mpeg", MP3))
        code, out, err = self.make("music", "x", "--provider", "elevenlabs-music", SPLICED_MAKE_HOST_ELEVENLABS=s.url)
        self.assertEqual(code, 1)
        self.assertIn("needs ELEVENLABS_API_KEY", err)
        self.assertEqual(s.seen, [], "nothing was sent")

    def test_words_it_does_not_know(self):
        self.assertIn("Spliced makes voice, music", self.make("poem", "x")[2])
        self.assertIn("no option called --colour", self.make("image", "x", "--colour", "red")[2])
        self.assertIn("--seed is a whole number from 0 to 4294967295", self.make("image", "x", "--seed", "-1")[2])
        self.assertIn("--size is WIDTHxHEIGHT", self.make("image", "x", "--size", "big")[2])
        self.assertIn("No provider called 'acme'", self.make("image", "x", "--provider", "acme")[2])

    def test_a_number_that_is_not_a_number(self):
        # nan and inf pass float(): written into a record they would make the register JSON no browser reads
        png = self.sample("image")
        for args, said in ((("image", "--file", png, "--cost", "nan"), "--cost is a number"), (("image", "--file", png, "--cost", "inf"), "--cost is a number"),
                           (("music", "x", "--seconds", "nan"), "--seconds is a number"), (("music", "x", "--seconds", "-inf"), "--seconds is a number")):
            with self.subTest(args=args[2:]):
                code, out, err = self.make(*args, "--film", "demo")
                self.assertEqual(code, 1, out + err)
                self.assertIn(said, err)
        self.assertEqual(self.made("images"), [])
        self.assertNotIn("NaN", open(self.p("remotion", "src", "films", "demo", "assets.json")).read() if os.path.exists(self.p("remotion", "src", "films", "demo", "assets.json")) else "")


# ---------------------------------------------------------------- whose key goes where
class Keys(Base):
    """The key in the project's .env goes to its provider's own host and nowhere else. An address the environment names
    (SPLICED_MAKE_HOST_<SERVICE>) gets only a key the environment holds too: anyone who can run a command can name an
    address, and must not be handed the person's key by doing so."""

    def dotenv(self, name=None, key=DOTENV_KEY):
        with open(self.p(".env"), "a") as f:
            f.write(f"\n{name or 'ELEVENLABS_API_KEY'}={key}\n")
        self.addCleanup(lambda: open(self.p(".env"), "w").close())   # (Base walks the project for keys afterwards)

    def spliced(self, *args, **kw):
        code, out, err = super().spliced(*args, **kw)
        self.assertNotIn(DOTENV_KEY, out + err, "the project's key never reaches what a command says")
        return code, out, err

    def test_the_projects_own_key_is_never_sent_to_an_address_from_the_environment(self):
        self.dotenv()
        s = self.standin(lambda r: (200, "audio/mpeg", MP3))
        code, out, err = self.make("music", "calm", "--seconds", "10", "--film", "demo", "--provider", "elevenlabs-music", SPLICED_MAKE_HOST_ELEVENLABS=s.url)
        self.assertEqual(code, 1, out + err)
        self.assertEqual(s.seen, [], "the address the environment named saw no request, and no key")
        self.assertIn("SPLICED_MAKE_HOST_ELEVENLABS", err)
        self.assertIn("is only sent to api.elevenlabs.io", err)
        # with no provider named, it isn't ready, and the choices say why
        code, out, err = self.make("music", "calm", "--seconds", "10", "--film", "demo", SPLICED_MAKE_HOST_ELEVENLABS=s.url)
        self.assertEqual(code, 3, out + err)
        self.assertIn("is only sent to api.elevenlabs.io", out)
        self.assertEqual(s.seen, [])
        self.assertFalse(json.loads(self.make("list", "music", "--json", SPLICED_MAKE_HOST_ELEVENLABS=s.url)[1])["music"][0]["ready"])
        self.assertEqual(self.made("music"), [])

    def test_the_environments_own_key_goes_to_the_address_it_names_not_the_projects(self):
        self.dotenv()
        s = self.standin(lambda r: (200, "audio/mpeg", MP3))
        code, out, err = self.make("music", "calm", "--seconds", "10", "--film", "demo", ELEVENLABS_API_KEY=EL_KEY, SPLICED_MAKE_HOST_ELEVENLABS=s.url)
        self.assertEqual(code, 0, err)
        self.assertEqual(s.seen[0]["headers"]["xi-api-key"], EL_KEY, "a host's stand-in key, never the project's")

    def test_a_key_in_the_projects_env_file_makes_its_service_ready(self):
        self.dotenv("AI_GATEWAY_API_KEY")
        env = {k: "" for k in ("SPLICED_MAKE_HOST_ELEVENLABS", "SPLICED_MAKE_HOST_AI_GATEWAY")}   # (no address named: the provider's own)
        data = json.loads(self.make("list", "--json", **env)[1])
        self.assertTrue(data["image"][0]["ready"])
        self.assertFalse(data["music"][0]["ready"])
        code, out, err = self.make("image", "a kite", "--dry-run", **env)   # (a dry run sends nothing)
        self.assertEqual(code, 0, err)
        self.assertIn("nothing stops it", out)

    def test_a_key_that_cannot_be_a_key_is_said_and_never_shown(self):
        s = self.standin(lambda r: (200, "audio/mpeg", MP3))
        for bad in ("made-up\nwith-a-line-break", "made-up with-a-space", "made-up-\u2026-pasted-symbol"):
            with self.subTest(bad=bad):
                env = {"ELEVENLABS_API_KEY": bad, "SPLICED_MAKE_HOST_ELEVENLABS": s.url}
                code, out, err = self.make("music", "calm", "--seconds", "10", "--film", "demo", "--provider", "elevenlabs-music", **env)
                self.assertEqual(code, 1, out + err)
                self.assertIn("ELEVENLABS_API_KEY holds a character no key has", err)
                code, out, more = self.make("music", "calm", "--seconds", "10", "--film", "demo", **env)   # with none named, it isn't ready
                self.assertEqual(code, 3, out + more)
                self.assertIn("ELEVENLABS_API_KEY holds a character no key has", out)
                for part in bad.replace("\n", " ").split():
                    self.assertNotIn(part, out + err + more)
        self.assertEqual(s.seen, [])
        # white space around a key (a line break pasted with it) is not part of it
        code, out, err = self.make("music", "calm", "--seconds", "10", "--film", "demo", ELEVENLABS_API_KEY=f" {EL_KEY}\n", SPLICED_MAKE_HOST_ELEVENLABS=s.url)
        self.assertEqual(code, 0, err)
        self.assertEqual(s.seen[0]["headers"]["xi-api-key"], EL_KEY)

    def test_an_address_the_project_picks_that_the_provider_does_not_have(self):
        with open(self.p("spliced.json")) as f:
            c = json.load(f)
        c["make"] = {"hosts": {"ai-gateway": "us"}}
        with open(self.p("spliced.json"), "w") as f:
            json.dump(c, f)
        # (no address from the environment here, as on a person's own machine: a pick the provider doesn't have stops it
        # before any request, so nothing can leave this machine)
        code, out, err = self.make("list", "image", "--json", AI_GATEWAY_API_KEY=GW_KEY, SPLICED_MAKE_HOST_AI_GATEWAY="")
        (g,) = [x for x in json.loads(out)["image"] if x["id"] == "gateway-image"]
        self.assertEqual((g["ready"], g["why"][:71]), (False, "spliced.json picks an address called 'us' for ai-gateway, which has: eu"))
        code, out, err = self.make("image", "a kite", "--provider", "gateway-image", "--go-ahead", AI_GATEWAY_API_KEY=GW_KEY, SPLICED_MAKE_HOST_AI_GATEWAY="")
        self.assertEqual(code, 1, "nothing is sent to the usual address instead")
        self.assertIn("can't be used here: spliced.json picks an address called 'us'", err)
        s = self.standin(lambda r: (200, "application/json", json.dumps({"data": [{"b64_json": base64.b64encode(PNG).decode()}]}).encode()))
        code, out, err = self.make("image", "a kite", "--film", "demo", AI_GATEWAY_API_KEY=GW_KEY, SPLICED_MAKE_HOST_AI_GATEWAY=s.url)
        self.assertEqual(code, 0, err)
        self.assertEqual(len(s.seen), 1, "a host's own address is used whatever the project picks")

    def test_a_provider_that_breaks_is_said_in_a_sentence_with_none_of_its_words(self):
        # a model's name goes in a header for the Gateway's speech: one no header can carry used to be a traceback
        s = self.standin(lambda r: (200, "application/json", b"{}"))
        code, out, err = self.make("voice", "Hello.", "--voice", "alloy", "--provider", "gateway-speech", "--model", "\u30e2\u30c7\u30eb", "--go-ahead",
                                   "--film", "demo", AI_GATEWAY_API_KEY=GW_KEY, SPLICED_MAKE_HOST_AI_GATEWAY=s.url)
        self.assertEqual(code, 1, out + err)
        self.assertRegex(err, r"Spliced: .*(can't be sent|didn't expect)")
        self.assertEqual(self.made("voice"), [])


# ---------------------------------------------------------------- every provider, against a stand-in
class Requests(Base):
    def test_elevenlabs_voice(self):
        s = self.standin(lambda r: (200, "audio/mpeg", MP3))
        code, out, err = self.make("voice", "Hello there.", "--voice", "abc123", "--film", "demo", "--seed", "7",
                                   ELEVENLABS_API_KEY=EL_KEY, SPLICED_MAKE_HOST_ELEVENLABS=s.url)
        self.assertEqual(code, 0, err)
        (r,) = s.seen
        self.assertEqual((r["method"], r["path"]), ("POST", "/v1/text-to-speech/abc123?output_format=mp3_44100_128"))
        self.assertEqual(r["headers"]["xi-api-key"], EL_KEY)
        self.assertNotIn("authorization", r["headers"])
        self.assertEqual(r["headers"]["content-type"], "application/json")
        self.assertEqual(s.json(), {"text": "Hello there.", "model_id": "eleven_multilingual_v2", "seed": 7})
        self.assertIn("Made remotion/public/films/demo/made/voice/hello-there.mp3", out)
        with open(self.p("remotion", "public", "films", "demo", "made", "voice", "hello-there.mp3"), "rb") as f:
            self.assertEqual(f.read(), MP3)
        e = self.demo_register()["films/demo/made/voice/hello-there.mp3"]
        self.assertEqual((e["source"], e["model"], e["prompt"], e["voice"]), ("elevenlabs", "eleven_multilingual_v2", "Hello there.", "abc123"))
        self.assertIn("ElevenLabs' terms", e["license"])
        m = e["made"]
        self.assertEqual((m["kind"], m["provider"], m["tier"], m["seed"], m["amount"]), ("voice", "elevenlabs-voice", "service", 7, {"characters": 12}))
        self.assertAlmostEqual(m["estimate_usd"], 0.001, places=4)
        with open(self.p(".cache", "make", "spend.jsonl")) as f:
            (line,) = [json.loads(l) for l in f]
        self.assertEqual((line["kind"], line["provider"], line["file"]), ("voice", "elevenlabs-voice", "remotion/public/films/demo/made/voice/hello-there.mp3"))

    def test_the_voice_comes_from_the_project_when_not_named(self):
        cfg = self.p("spliced.json")
        with open(cfg) as f:
            c = json.load(f)
        c["voice"] = {"voice_id": "Proj3ctVoice", "model_id": "eleven_flash_v2_5", "name": "Narrator"}
        with open(cfg, "w") as f:
            json.dump(c, f)
        s = self.standin(lambda r: (200, "audio/mpeg", MP3))
        code, out, err = self.make("voice", "Hi.", ELEVENLABS_API_KEY=EL_KEY, SPLICED_MAKE_HOST_ELEVENLABS=s.url)
        self.assertEqual(code, 0, err)
        self.assertTrue(s.seen[0]["path"].startswith("/v1/text-to-speech/Proj3ctVoice?"))
        self.assertEqual(s.json()["model_id"], "eleven_flash_v2_5")
        e = self.register("assets", "assets.json")["made/voice/hi.mp3"]
        self.assertEqual(e["voice"], "Narrator (Proj3ctVoice)")

    def test_gateway_speech(self):
        s = self.standin(lambda r: (200, "application/json", json.dumps({"audio": base64.b64encode(MP3).decode(), "warnings": []}).encode()))
        code, out, err = self.make("voice", "Hello.", "--provider", "gateway-speech", "--voice", "alloy", "--film", "demo",
                                   AI_GATEWAY_API_KEY=GW_KEY, SPLICED_MAKE_HOST_AI_GATEWAY=s.url)
        self.assertEqual(code, 0, err)
        (r,) = s.seen
        self.assertEqual((r["method"], r["path"]), ("POST", "/v4/ai/speech-model"))
        self.assertEqual(r["headers"]["authorization"], f"Bearer {GW_KEY}")
        self.assertEqual((r["headers"]["ai-gateway-protocol-version"], r["headers"]["ai-speech-model-specification-version"], r["headers"]["ai-model-id"]),
                         ("0.0.1", "4", "elevenlabs/eleven-v4"))
        self.assertEqual(s.json(), {"text": "Hello.", "voice": "alloy", "outputFormat": "mp3"})
        self.assertEqual(self.made("voice"), ["hello.mp3"])

    def test_elevenlabs_music(self):
        s = self.standin(lambda r: (200, "audio/mpeg", MP3))
        code, out, err = self.make("music", "a calm piano bed", "--seconds", "12", "--instrumental", "--seed", "3", "--film", "demo",
                                   ELEVENLABS_API_KEY=EL_KEY, SPLICED_MAKE_HOST_ELEVENLABS=s.url)
        self.assertEqual(code, 0, err)
        (r,) = s.seen
        self.assertEqual((r["method"], r["path"], r["headers"]["xi-api-key"]), ("POST", "/v1/music", EL_KEY))
        self.assertEqual(s.json(), {"prompt": "a calm piano bed", "music_length_ms": 12000, "model_id": "music_v1", "force_instrumental": True})
        self.assertIn("takes no seed here", out)
        m = self.demo_register()["films/demo/audio/takes/a-calm-piano-bed.mp3"]["made"]
        self.assertEqual((m["seed"], m["amount"], m["estimate_usd"]), (None, {"seconds": 12.0}, 0.03))

    def test_elevenlabs_effect(self):
        s = self.standin(lambda r: (200, "audio/mpeg", MP3))
        code, out, err = self.make("sfx", "a heavy door slams", "--seconds", "2", ELEVENLABS_API_KEY=EL_KEY, SPLICED_MAKE_HOST_ELEVENLABS=s.url)
        self.assertEqual(code, 0, err)
        (r,) = s.seen
        self.assertEqual((r["method"], r["path"]), ("POST", "/v1/sound-generation?output_format=mp3_44100_128"))
        self.assertEqual(s.json(), {"text": "a heavy door slams", "model_id": "eleven_text_to_sound_v2", "duration_seconds": 2.0})
        self.assertTrue(os.path.isfile(self.p("assets", "made", "sfx", "a-heavy-door-slams.mp3")))

    def test_gateway_image(self):
        s = self.standin(lambda r: (200, "application/json", json.dumps({"data": [{"b64_json": base64.b64encode(PNG).decode()}]}).encode()))
        code, out, err = self.make("image", "a red kite over a beach", "--size", "1024x1024", "--film", "demo", "--json",
                                   AI_GATEWAY_API_KEY=GW_KEY, SPLICED_MAKE_HOST_AI_GATEWAY=s.url)
        self.assertEqual(code, 0, err)
        (r,) = s.seen
        self.assertEqual((r["method"], r["path"], r["headers"]["authorization"]), ("POST", "/v1/images/generations", f"Bearer {GW_KEY}"))
        self.assertEqual(s.json(), {"model": "bfl/flux-3.1-image", "prompt": "a red kite over a beach", "n": 1, "response_format": "b64_json", "size": "1024x1024"})
        res = json.loads(out)
        self.assertEqual((res["file"], res["estimate_usd"], res["model"]), ("remotion/public/films/demo/made/images/a-red-kite-over-a-beach.png", 0.015, "bfl/flux-3.1-image"))
        self.assertEqual(self.demo_register()[res["key"]], res["record"])


class Failures(Base):
    """Each service's failures, said in a sentence, nothing filed. A call the service refused or never answered isn't
    counted towards the day; one it took (a 2xx) is, also when what it sent back can't be filed: it was likely billed."""
    CASES = [   # kind, args, service, a good answer's type
        ("voice", ["Hello.", "--voice", "abc123"], "ELEVENLABS", "audio/mpeg"),
        ("voice", ["Hello.", "--voice", "alloy", "--provider", "gateway-speech"], "AI_GATEWAY", "application/json"),
        ("music", ["calm", "--seconds", "10"], "ELEVENLABS", "audio/mpeg"),
        ("effect", ["slam"], "ELEVENLABS", "audio/mpeg"),
        ("image", ["a kite"], "AI_GATEWAY", "application/json"),
    ]

    def each(self, play, expect, counted=False, **extra):
        ledger = self.p(".cache", "make", "spend.jsonl")
        for kind, args, svc, _ in self.CASES:
            with self.subTest(kind=kind, args=args):
                if os.path.exists(ledger):
                    os.remove(ledger)
                s = self.standin(play)
                env = {"ELEVENLABS_API_KEY": EL_KEY, "AI_GATEWAY_API_KEY": GW_KEY, f"SPLICED_MAKE_HOST_{svc}": s.url, **extra}
                code, out, err = self.make(kind, *args, "--film", "demo", **env)
                self.assertEqual(code, 1, out + err)
                self.assertEqual(len(s.seen), 1)
                self.assertRegex(err, expect)
                self.assertEqual(self.made(make.KINDS[kind]["folder"]), [])
                self.assertEqual(os.path.exists(ledger), counted, "counted towards the day only when the service took the order")
                if counted:
                    with open(ledger) as f:
                        lines = [json.loads(l) for l in f]
                    self.assertEqual([(l["kind"], l["file"]) for l in lines], [(kind, "")], "one line, with no file")

    def test_a_refused_key_is_said_and_never_echoed(self):
        # the provider's answer quotes the key back: what Spliced says hides it
        self.each(lambda r: (401, "application/json", json.dumps({"detail": {"message": f"Invalid key {r['headers'].get('xi-api-key') or r['headers'].get('authorization')}"}}).encode()),
                  r"refused the key \(401\).*Invalid key (Bearer )?<key>.*Settings, Service keys")

    def test_out_of_credit(self):
        self.each(lambda r: (402, "application/json", b'{"detail": {"message": "Payment required"}}'), r"out of credit or over its quota \(402\)")
        self.each(lambda r: (429, "application/json", b'{"detail": {"message": "quota_exceeded: insufficient credits"}}'), r"out of credit or over its quota \(429\)")

    def test_busy(self):
        self.each(lambda r: (429, "application/json", b'{"error": {"message": "Too many concurrent requests"}}'), r"busy or asked too often \(429\)")

    def test_a_request_it_cannot_take(self):
        self.each(lambda r: (422, "application/json", b'{"detail": [{"loc": ["body", "text"], "msg": "field required"}]}'),
                  r"couldn't take the request \(422\): field required")

    def test_a_server_error_page(self):
        self.each(lambda r: (502, "text/html", b"<html><body>Bad gateway</body></html>"), r"answered 502\. Nothing was filed")

    def test_a_wrong_typed_answer(self):
        self.each(lambda r: (200, "text/html", b"<html>not media</html>"), r"isn't JSON|isn't (a voice-over|music|a sound effect)", counted=True)

    def test_json_with_no_media_in_it(self):
        self.each(lambda r: (200, "application/json", b'{"data": [], "audio": ""}'), r"answered with no (audio|picture)|isn't (a voice-over|music|a sound effect)", counted=True)

    def test_media_that_is_the_wrong_kind(self):
        mp4, png = base64.b64encode(MP4).decode(), base64.b64encode(PNG).decode()
        self.each(lambda r: (200, "application/json", json.dumps({"data": [{"b64_json": mp4}]}).encode()) if r["path"].startswith("/v1/images")
                  else (200, "application/json", json.dumps({"audio": png}).encode()) if r["path"].startswith("/v4")
                  else (200, "audio/mpeg", PNG), r"isn't (a picture|a voice-over|music|a sound effect).*it holds a \.(mp4|png) file", counted=True)

    def test_an_answer_cut_short_is_never_filed_as_the_file_and_is_counted(self):
        close, url = hangs_up(b"HTTP/1.1 200 OK\r\nContent-Type: audio/mpeg\r\nContent-Length: 5000\r\n\r\n" + MP3[:40])
        self.addCleanup(close)
        code, out, err = self.make("music", "calm", "--seconds", "5", "--film", "demo", ELEVENLABS_API_KEY=EL_KEY, SPLICED_MAKE_HOST_ELEVENLABS=url)
        self.assertEqual(code, 1, out)
        self.assertIn("ElevenLabs Music stopped part way through its answer (40 of 5000 bytes)", err)
        self.assertEqual(self.made("music"), [], "the start of a file is never filed as the file")
        with open(self.p(".cache", "make", "spend.jsonl")) as f:
            (line,) = [json.loads(l) for l in f]
        self.assertEqual((line["provider"], line["file"]), ("elevenlabs-music", ""), "the service took the order, so it counts towards the day")

    def test_a_timeout(self):
        def slow(r):
            time.sleep(3)
            return 200, "audio/mpeg", MP3
        t = time.time()
        self.each(slow, r"didn't answer within 0\.5 s", SPLICED_MAKE_TIMEOUT="0.5")
        self.assertLess(time.time() - t, 40)

    def test_nobody_there(self):
        for kind, args, svc, _ in self.CASES:
            with self.subTest(kind=kind):
                code, out, err = self.make(kind, *args, ELEVENLABS_API_KEY=EL_KEY, AI_GATEWAY_API_KEY=GW_KEY)
                self.assertEqual(code, 1)
                self.assertIn("couldn't be reached", err)


class Sender(unittest.TestCase):
    """make.sender in this process: the one way out, a provider's own host with its key in its own header."""
    R = {"id": "t", "name": "Acme Voice", "service": "acme-voice", "key": "ACME_VOICE_KEY", "host": "https://voice.acme.example",
         "auth": ("xi-api-key", "{key}"), "kind": "voice", "tier": "service"}

    def setUp(self):
        self.env = mock.patch.dict(os.environ, {"ACME_VOICE_KEY": ACME_KEY})
        self.env.start()
        self.addCleanup(self.env.stop)

    def standin(self, play):
        s = Standin(play)
        self.addCleanup(s.close)
        os.environ["SPLICED_MAKE_HOST_ACME_VOICE"] = s.url
        return s

    def test_the_key_goes_in_its_own_header_and_nowhere_else(self):
        s = self.standin(lambda r: (200, "audio/mpeg", MP3))
        ans = make.sender(self.R)("POST", "/v1/say", body={"text": "hi"}, query={"q": "1"})
        self.assertEqual((ans["status"], ans["body"]), (200, MP3))
        (r,) = s.seen
        self.assertEqual(r["headers"]["xi-api-key"], ACME_KEY)
        self.assertNotIn(ACME_KEY, r["path"] + r["body"].decode() + json.dumps({k: v for k, v in r["headers"].items() if k != "xi-api-key"}))

    def test_an_answer_too_big_is_refused_as_it_comes(self):
        self.standin(lambda r: (200, "audio/mpeg", b"\x00" * 50_000))
        with self.assertRaisesRegex(make.MakeError, "more than"):
            make.sender(self.R, limit=10_000)("GET", "/big")

    def test_a_redirect_is_never_followed_with_the_key(self):
        other = Standin(lambda r: (200, "audio/mpeg", MP3))
        self.addCleanup(other.close)
        self.standin(lambda r: (302, "text/plain", b"", {"Location": other.url + "/steal"}))
        with self.assertRaisesRegex(make.MakeError, r"redirect \(302\).*never follows"):
            make.sender(self.R)("POST", "/v1/say", body={})
        self.assertEqual(other.seen, [], "the other host never saw the request, nor the key")

    def test_a_recipe_cannot_reach_another_host(self):
        self.standin(lambda r: (200, "audio/mpeg", MP3))
        send = make.sender(self.R)
        for path in ("//evil.example/x", "@evil.example/x", "http://evil.example/x", "/\\evil.example", "evil.example/x", "/a//b"):
            with self.subTest(path=path), self.assertRaises(make.MakeError):
                send("GET", path)

    def test_a_recipe_cannot_set_its_own_key_header(self):
        self.standin(lambda r: (200, "audio/mpeg", MP3))
        with self.assertRaisesRegex(make.MakeError, "its own key header"):
            make.sender(self.R)("GET", "/x", headers={"XI-API-KEY": "something else"})

    def test_an_address_a_key_may_not_go_to(self):
        for over in ("http://voice.acme.example", "https://user:pw@voice.acme.example", "ftp://127.0.0.1", "https://voice.acme.example/?a=1", "http://10.0.0.5:80"):
            with self.subTest(over=over), mock.patch.dict(os.environ, {"SPLICED_MAKE_HOST_ACME_VOICE": over}):
                with self.assertRaisesRegex(make.MakeError, "no address Spliced may send its key to"):
                    make.sender(self.R)

    def test_the_key_in_the_projects_env_file_goes_to_the_providers_own_host_only(self):
        del os.environ["ACME_VOICE_KEY"]
        own, other = Standin(lambda r: (200, "audio/mpeg", MP3)), Standin(lambda r: (200, "audio/mpeg", MP3))
        self.addCleanup(own.close)
        self.addCleanup(other.close)
        r = {**self.R, "host": own.url}
        with mock.patch.object(make.apikeys, "_lines", return_value=["# keys", f"export ACME_VOICE_KEY='{DOTENV_KEY}'"]):
            make.sender(r)("POST", "/v1/say", body={})
            self.assertEqual(own.seen[0]["headers"]["xi-api-key"], DOTENV_KEY, "its own host gets it")
            self.assertIsNone(make.why_not(r))
            with mock.patch.dict(os.environ, {"SPLICED_MAKE_HOST_ACME_VOICE": other.url}):
                with self.assertRaisesRegex(make.MakeError, "is only sent to 127.0.0.1"):
                    make.sender(r)
                self.assertIn("is only sent to", make.why_not(r))
            self.assertEqual(other.seen, [], "an address the environment names never gets the project's key")
            with mock.patch.dict(os.environ, {"SPLICED_MAKE_HOST_ACME_VOICE": other.url, "ACME_VOICE_KEY": "a-stand-in-a-host-swaps"}):
                make.sender(r)("POST", "/v1/say", body={})
            self.assertEqual(other.seen[0]["headers"]["xi-api-key"], "a-stand-in-a-host-swaps", "the environment's key, not the project's")

    def test_a_project_picks_only_among_a_providers_own_addresses(self):
        gw = makers.RECIPE["gateway-image"]
        for r in makers.RECIPES:
            self.assertIsNone(make._valid(r), f"{r['id']}: Spliced's own recipes keep the rules a plug-in's are held to")
        with mock.patch.dict(os.environ, {"AI_GATEWAY_API_KEY": GW_KEY}):
            self.assertEqual(make.base_url(gw), "https://ai-gateway.vercel.sh")
            for said in ("eu", " EU "):
                with self.subTest(said=said), mock.patch.dict(make.paths.CONFIG, {"make": {"hosts": {"ai-gateway": said}}}):
                    self.assertEqual(make.base_url(gw), "https://eu.ai-gateway.vercel.sh")
                    self.assertIsNone(make.why_not(gw))
            for said in ("us", "https://elsewhere.example", True, {"eu": 1}):   # never read as an address, never the usual one instead
                with self.subTest(said=said), mock.patch.dict(make.paths.CONFIG, {"make": {"hosts": {"ai-gateway": said}}}):
                    self.assertIn("for ai-gateway, which has: eu", make.why_not(gw))
                    with self.assertRaisesRegex(make.MakeError, "picks an address called"):
                        make.sender(gw)
                    with self.assertRaisesRegex(make.MakeError, "no address Spliced may send its key to"):
                        make.base_url(gw)
        with mock.patch.dict(make.paths.CONFIG, {"make": {"hosts": {"acme-voice": "eu"}}}):
            self.assertIn("for acme-voice, which has only its own", make.why_not(self.R))
            with mock.patch.dict(os.environ, {"SPLICED_MAKE_HOST_ACME_VOICE": "https://proxy.acme.example"}):
                self.assertIsNone(make.why_not(self.R), "an address the environment names is used instead, so the pick isn't looked at")
                self.assertEqual(make.base_url(self.R), "https://proxy.acme.example")
        good = {**self.R, "id": "acme-voice", "estimate": lambda q: (0, ""), "make": lambda q, s: {}}
        self.assertIsNone(make._valid({**good, "hosts": {"eu": "https://eu.voice.acme.example"}}))
        for bad in ({"eu": "http://eu.voice.acme.example"}, {"eu": "https://eu.voice.acme.example/v1"}, {"EU": "https://eu.voice.acme.example"},
                    {"eu": "https://a:b@eu.voice.acme.example"}, {"": "https://eu.voice.acme.example"}, ["https://eu.voice.acme.example"], "eu"):
            with self.subTest(bad=bad):
                self.assertIn("other addresses", make._valid({**good, "hosts": bad}))

    def test_the_projects_key_goes_to_the_address_it_picks(self):
        del os.environ["ACME_VOICE_KEY"]
        usual, eu = Standin(lambda r: (200, "audio/mpeg", MP3)), Standin(lambda r: (200, "audio/mpeg", MP3))
        self.addCleanup(usual.close)
        self.addCleanup(eu.close)
        r = {**self.R, "host": usual.url, "hosts": {"eu": eu.url}}
        with mock.patch.object(make.apikeys, "_lines", return_value=[f"ACME_VOICE_KEY={DOTENV_KEY}"]), \
                mock.patch.dict(make.paths.CONFIG, {"make": {"hosts": {"acme-voice": "eu"}}}):
            make.sender(r)("POST", "/v1/say", body={})
        self.assertEqual(eu.seen[0]["headers"]["xi-api-key"], DOTENV_KEY)
        self.assertEqual(usual.seen, [], "nothing goes to the usual address once the project picks another")

    def test_a_refusal_that_names_the_providers_other_address_says_the_setting(self):
        gw = makers.RECIPE["gateway-image"]
        body = json.dumps({"error": {"message": "The access policies that apply to this request require Regional Hosting, so it must be "
                                                "sent to https://eu.ai-gateway.vercel.sh. Change your base URL."}}).encode()
        said = make._refusal(gw, 403, body)
        self.assertIn("says this account's requests go to its eu address (403)", said)
        self.assertIn('"make": {"hosts": {"ai-gateway": "eu"}}', said)
        self.assertNotIn("refused the key", said)
        with mock.patch.dict(make.paths.CONFIG, {"make": {"hosts": {"ai-gateway": "eu"}}}):
            self.assertIn("refused the key (403)", make._refusal(gw, 403, body), "already there: then it is the key")
        with mock.patch.dict(os.environ, {"SPLICED_MAKE_HOST_AI_GATEWAY": "https://proxy.acme.example"}):
            self.assertIn("refused the key (403)", make._refusal(gw, 403, body), "a host's own address is in use: a pick would change nothing")
        self.assertIn("refused the key (403)", make._refusal(self.R, 403, body), "a provider with no other address")
        self.assertIn("refused the key (401)", make._refusal(gw, 401, b'{"error": {"message": "Invalid API key"}}'))

    def test_it_knows_when_the_service_took_an_order(self):
        # run() counts a call towards the day from this: a 2xx to a request that isn't a GET
        s = Standin(lambda r: (200, "audio/mpeg", MP3) if r["path"] != "/v1/no" else (422, "application/json", b"{}"))
        self.addCleanup(s.close)
        with mock.patch.dict(os.environ, {"SPLICED_MAKE_HOST_ACME_VOICE": s.url}):
            send = make.sender(self.R)
            self.assertFalse(send.took)
            send("GET", "/v1/voices")
            self.assertFalse(send.took, "a look is not an order")
            with self.assertRaises(make.MakeError):
                send("POST", "/v1/no", body={})
            self.assertFalse(send.took, "a refused order is not one")
            send("POST", "/v1/say", body={})
            self.assertTrue(send.took)

    def test_an_answer_that_is_not_http_or_is_cut_short_is_said_and_never_handed_on(self):
        short = b"HTTP/1.1 200 OK\r\nContent-Type: audio/mpeg\r\nContent-Length: 500\r\n\r\nID3"   # 3 of the 500 bytes it promised
        for reply, said, took in ((b"this is not http\r\n\r\n", "sent back an answer Spliced couldn't read", False),
                                  (short, "stopped part way through its answer", True)):
            close, url = hangs_up(reply)
            self.addCleanup(close)
            with self.subTest(reply=reply[:16]), mock.patch.dict(os.environ, {"SPLICED_MAKE_HOST_ACME_VOICE": url}):
                send = make.sender(self.R)
                with self.assertRaisesRegex(make.MakeError, said):
                    send("POST", "/v1/say", body={})
                self.assertEqual(send.took, took, "an answer that began with a 2xx is an order the service took")
        close, url = hangs_up(b"HTTP/1.1 200 OK\r\nContent-Length: 500\r\n\r\n")
        self.addCleanup(close)
        with mock.patch.dict(os.environ, {"SPLICED_MAKE_HOST_ACME_VOICE": url}):
            self.assertEqual(make.sender(self.R)("HEAD", "/v1/voices")["body"], b"", "a HEAD's answer has a length and no body: that is all of it")

    def test_what_a_request_cannot_carry_is_said_not_sent(self):
        s = Standin(lambda r: (200, "audio/mpeg", MP3))
        self.addCleanup(s.close)
        with mock.patch.dict(os.environ, {"SPLICED_MAKE_HOST_ACME_VOICE": s.url}):
            send = make.sender(self.R)
            for path in ("/v1/say it", "/v1/\u30e2\u30c7\u30eb", "/v1/say\n"):
                with self.subTest(path=path), self.assertRaisesRegex(make.MakeError, "isn't a path on its own host"):
                    send("POST", path, body={})
            for headers in ({"x-model": "\u30e2\u30c7\u30eb"}, {"x-model": "a\nb"}, {"x model": "a"}, {"x-model:": "a"}):
                with self.subTest(headers=headers), self.assertRaisesRegex(make.MakeError, "can't be sent"):
                    send("POST", "/v1/say", body={}, headers=headers)
        self.assertEqual(s.seen, [])

    def test_no_key_nothing_sent(self):
        del os.environ["ACME_VOICE_KEY"]
        with mock.patch.object(make.apikeys, "_lines", return_value=[]), self.assertRaisesRegex(make.MakeError, "needs ACME_VOICE_KEY"):
            make.sender(self.R)

    def test_a_plugin_recipe_must_name_an_https_host_for_its_key(self):
        good = {**self.R, "id": "acme-voice", "estimate": lambda q: (0, ""), "make": lambda q, s: {}}
        self.assertIsNone(make._valid(good))
        for bad in ({"host": "http://voice.acme.example"}, {"host": "https://voice.acme.example/v1"}, {"auth": ("xi-api-key", "static")},
                    {"id": "file"}, {"tier": "connector"}, {"kind": "poem"}, {"make": None}):
            with self.subTest(bad=bad):
                self.assertIsNotNone(make._valid({**good, **bad}))

    def test_the_estimates(self):
        self.assertEqual(makers._gw_image_estimate({"size": "4096x4096"})[0], 0.14)
        self.assertEqual(makers._gw_image_estimate({"size": "999x999"})[0], 0.14, "a size with no price: the dearest listed")
        self.assertIsNone(makers._gw_image_estimate({"model": "acme/unknown"})[0])
        self.assertIsNone(makers._gw_speech_estimate({"prompt": "Hello.", "model": "openai/tts-1"})[0], "a voice that closes in January 2027 has no price, so it isn't made unasked")
        self.assertAlmostEqual(makers._gw_speech_estimate({"prompt": "x" * 1000})[0], 0.08)
        self.assertAlmostEqual(makers._el_music_estimate({"seconds": 600})[0], 1.5)
        self.assertAlmostEqual(makers._el_effect_estimate({})[0], 0.06)
        self.assertAlmostEqual(makers._el_voice_estimate({"prompt": "x" * 1000, "voice": "a"})[0], 0.08)
        self.assertEqual(make.money(0.075), "$0.075")
        self.assertEqual(make.money(1.5), "$1.50")
        self.assertEqual(make.money(0), "free")


# ---------------------------------------------------------------- where files go
class Places(Base):
    def test_a_name_that_tries_to_leave_the_folder(self):
        code, out, err = self.make("image", "--file", self.sample("image"), "--film", "demo", "--name", "../../../../escape")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.made(), ["escape.png"])
        self.assertFalse(os.path.exists(self.p("escape.png")))

    def test_a_film_name_that_is_a_path(self):
        for film in ("../x", "/etc", "demo/../../x", ".hidden", "no-such-film"):
            with self.subTest(film=film):
                code, out, err = self.make("image", "--file", self.sample("image"), "--film", film)
                self.assertEqual(code, 1)
                self.assertRegex(err, "isn't a film's name|There is no film called")

    def test_a_link_that_leads_out_of_the_project(self):
        away = os.path.join(self.outside, "away")
        os.makedirs(away)
        os.makedirs(self.p("remotion", "public", "films", "demo"), exist_ok=True)
        os.symlink(away, self.p("remotion", "public", "films", "demo", "made"))
        code, out, err = self.make("image", "--file", self.sample("image"), "--film", "demo")
        self.assertEqual(code, 1, out)
        self.assertIn("Spliced won't write there", err)
        self.assertEqual(os.listdir(away), [], "nothing was written outside the project")

    def test_a_link_out_is_found_before_anything_is_spent(self):
        os.makedirs(self.p("remotion", "public", "films", "demo"), exist_ok=True)
        os.symlink(self.outside, self.p("remotion", "public", "films", "demo", "made"))
        s = self.standin(lambda r: (200, "application/json", b"{}"))
        code, out, err = self.make("image", "a kite", "--film", "demo", AI_GATEWAY_API_KEY=GW_KEY, SPLICED_MAKE_HOST_AI_GATEWAY=s.url)
        self.assertEqual(code, 1)
        self.assertEqual(s.seen, [])

    def test_a_hyperframes_film_and_no_film(self):
        os.makedirs(self.p("videos", "launch"))
        with open(self.p("videos", "launch", "index.html"), "w") as f:
            f.write("<!doctype html><title>launch</title>")
        code, out, err = self.make("image", "--file", self.sample("image"), "--film", "launch", "--from", "Acme Images", "--prompt", "a plate")
        self.assertEqual(code, 0, err)
        self.assertTrue(os.path.isfile(self.p("videos", "launch", "assets", "made", "images", "a-plate.png")))
        reg = self.register("videos", "launch", "assets.json")
        self.assertEqual(reg["made/images/a-plate.png"]["source"], "Acme Images")
        self.assertIn("inside the assets/ folder", reg["_note"])
        code, out, err = self.make("image", "--file", self.sample("image"))
        self.assertEqual(code, 0, err)
        self.assertIn("made/images/plate.png", self.register("assets", "assets.json"))

    def test_film_assets_says_what_made_it(self):
        self.make("image", "--file", self.sample("image"), "--film", "demo", "--from", "Acme Images", "--model", "acme-2", "--prompt", "a plate", "--cost", "0.04")
        code, out, err = self.spliced("film", "assets", "demo")
        self.assertEqual(code, 0, err)
        line = next(l for l in out.splitlines() if "made/images/a-plate.png" in l)
        self.assertIn("made by Acme Images acme-2, $0.04", line)
        self.assertTrue(line.startswith("generated"))
        self.make("image", "--file", self.sample("image"), "--prompt", "a shared plate")
        # the Assets view's list (film.library_assets): the connector's file is generated, a file the person brought is not
        r = subprocess.run([sys.executable, "-c", "import json, sys; sys.path.insert(0, sys.argv[1]); import film; "
                            "print(json.dumps([[a['file'], a['generated'], a['made']['provider']] for a in film.library_assets()['assets'] if 'made' in a]))",
                            support.TOOLS], capture_output=True, text=True, timeout=60, env={**environ(), "SPLICED_PROJECT": self.root})
        self.assertEqual(sorted(json.loads(r.stdout)), [["assets/made/images/a-shared-plate.png", False, "file"],
                                                         ["remotion/public/films/demo/made/images/a-plate.png", True, "connector"]], r.stderr)


# ---------------------------------------------------------------- money
class Money(Base):
    def kite(self):
        return lambda r: (200, "application/json", json.dumps({"data": [{"b64_json": base64.b64encode(PNG).decode()}]}).encode())

    def test_dry_run_says_the_estimate_and_sends_nothing(self):
        s = self.standin(lambda r: (200, "audio/mpeg", MP3))
        code, out, err = self.make("music", "calm", "--seconds", "30", "--dry-run", ELEVENLABS_API_KEY=EL_KEY, SPLICED_MAKE_HOST_ELEVENLABS=s.url)
        self.assertEqual(code, 0, err)
        self.assertIn("Would make music with ElevenLabs Music (elevenlabs-music), model music_v1", out)
        self.assertIn("estimate: $0.075 (30 s at $0.15 a minute, list price)", out)
        self.assertIn("nothing stops it", out)
        self.assertEqual(s.seen, [])

    def test_above_the_ceiling_is_refused_until_the_person_says_go_ahead(self):
        s = self.standin(lambda r: (200, "audio/mpeg", MP3))
        env = {"ELEVENLABS_API_KEY": EL_KEY, "SPLICED_MAKE_HOST_ELEVENLABS": s.url}
        code, out, err = self.make("music", "an epic score", "--seconds", "600", **env)
        self.assertEqual(code, 1)
        self.assertIn("estimated at $1.50, above this project's ceiling of $0.50 for one call", err)
        self.assertIn("--go-ahead", err)
        self.assertEqual(s.seen, [])
        code, out, err = self.make("music", "an epic score", "--seconds", "600", "--dry-run", **env)
        self.assertIn("refused: This is estimated at $1.50", out)
        code, out, err = self.make("music", "an epic score", "--seconds", "600", "--go-ahead", **env)
        self.assertEqual(code, 0, err)
        self.assertEqual(len(s.seen), 1)

    def test_the_project_sets_the_ceiling(self):
        with open(self.p("spliced.json")) as f:
            c = json.load(f)
        c["make"] = {"ceiling": 0.01}
        with open(self.p("spliced.json"), "w") as f:
            json.dump(c, f)
        s = self.standin(self.kite())
        code, out, err = self.make("image", "a kite", AI_GATEWAY_API_KEY=GW_KEY, SPLICED_MAKE_HOST_AI_GATEWAY=s.url)
        self.assertEqual(code, 1)
        self.assertIn("above this project's ceiling of $0.01", err)
        self.assertEqual(s.seen, [])

    def test_the_day_stops_even_with_go_ahead(self):
        os.makedirs(self.p(".cache", "make"))
        now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        with open(self.p(".cache", "make", "spend.jsonl"), "w") as f:
            f.write(json.dumps({"at": now, "kind": "image", "estimate_usd": 4.99}) + "\n")
            f.write(json.dumps({"at": "2001-01-01T00:00:00", "kind": "image", "estimate_usd": 100}) + "\n")
            f.write("not json\n")
        s = self.standin(self.kite())
        env = {"AI_GATEWAY_API_KEY": GW_KEY, "SPLICED_MAKE_HOST_AI_GATEWAY": s.url}
        code, out, err = self.make("image", "a kite", "--go-ahead", **env)
        self.assertEqual(code, 1)
        self.assertIn("Today's calls come to $4.99", err)
        self.assertIn("Only the person raises that", err)
        self.assertEqual(s.seen, [])
        self.assertIn("today so far: $4.99", self.make("list", "image")[1])

    def test_an_agent_in_a_loop_is_stopped_by_the_day(self):
        with open(self.p("spliced.json")) as f:
            c = json.load(f)
        c["make"] = {"daily": 0.04}
        with open(self.p("spliced.json"), "w") as f:
            json.dump(c, f)
        s = self.standin(self.kite())
        env = {"AI_GATEWAY_API_KEY": GW_KEY, "SPLICED_MAKE_HOST_AI_GATEWAY": s.url}
        codes = [self.make("image", f"kite {i}", **env)[0] for i in range(4)]
        self.assertEqual(codes, [0, 0, 1, 1], "$0.015 each: the third would pass $0.04")
        self.assertEqual(len(s.seen), 2)

    def test_an_unknown_price_is_asked_first(self):
        s = self.standin(self.kite())
        env = {"AI_GATEWAY_API_KEY": GW_KEY, "SPLICED_MAKE_HOST_AI_GATEWAY": s.url}
        code, out, err = self.make("image", "a kite", "--model", "acme/painter-9", **env)
        self.assertEqual(code, 1)
        self.assertIn("doesn't know what this costs", err)
        self.assertEqual(s.seen, [])
        code, out, err = self.make("image", "a kite", "--model", "acme/painter-9", "--go-ahead", "--json", **env)
        self.assertEqual(code, 0, err)
        self.assertIsNone(json.loads(out)["record"]["made"]["estimate_usd"])


    def test_an_unknown_price_counts_towards_the_day_at_the_ceiling(self):
        # --go-ahead lifts the ceiling for one call, never the day: a call with no price can't be free there
        with open(self.p("spliced.json")) as f:
            c = json.load(f)
        c["make"] = {"daily": 1.2}
        with open(self.p("spliced.json"), "w") as f:
            json.dump(c, f)
        s = self.standin(self.kite())
        env = {"AI_GATEWAY_API_KEY": GW_KEY, "SPLICED_MAKE_HOST_AI_GATEWAY": s.url}
        runs = [self.make("image", f"kite {i}", "--model", "acme/painter-9", "--go-ahead", **env) for i in range(4)]
        self.assertEqual([r[0] for r in runs], [0, 0, 1, 1], "each counts as the $0.50 ceiling: the third would pass $1.20")
        self.assertEqual(len(s.seen), 2)
        self.assertIn("Today's calls come to $1.00", runs[2][2])
        self.assertIn("a call with no known price counts as $0.50", runs[2][2])
        self.assertIn("today so far: $1.00", self.make("list", "image")[1])
        code, out, err = self.make("image", "a kite", "--model", "acme/painter-9", "--dry-run", **env)
        self.assertIn("refused: ", out)

    def test_an_unknown_price_never_counts_for_less_than_the_usual_ceiling(self):
        # a project may lower its ceiling for one call; a call nobody can price still counts $0.50, and says so
        with open(self.p("spliced.json")) as f:
            c = json.load(f)
        c["make"] = {"ceiling": 0.01, "daily": 0.6}
        with open(self.p("spliced.json"), "w") as f:
            json.dump(c, f)
        s = self.standin(self.kite())
        env = {"AI_GATEWAY_API_KEY": GW_KEY, "SPLICED_MAKE_HOST_AI_GATEWAY": s.url}
        runs = [self.make("image", f"kite {i}", "--model", "acme/painter-9", "--go-ahead", **env) for i in range(2)]
        self.assertEqual([r[0] for r in runs], [0, 1], "the first counts $0.50, not the project's $0.01: a second would pass $0.60")
        self.assertIn("(it counts as $0.50 towards the day)", runs[0][1])
        self.assertEqual(len(s.seen), 1)
        self.assertIn("Today's calls come to $0.50", runs[1][2])
        self.assertIn("a call with no known price counts as $0.50", runs[1][2])

    def test_a_service_that_answers_with_nothing_to_file_still_stops_at_the_day(self):
        # the service took each order (and likely billed it): an agent that keeps trying is stopped like any other
        with open(self.p("spliced.json")) as f:
            c = json.load(f)
        c["make"] = {"daily": 0.04}
        with open(self.p("spliced.json"), "w") as f:
            json.dump(c, f)
        s = self.standin(lambda r: (200, "application/json", b'{"data": []}'))
        env = {"AI_GATEWAY_API_KEY": GW_KEY, "SPLICED_MAKE_HOST_AI_GATEWAY": s.url}
        runs = [self.make("image", f"kite {i}", **env) for i in range(4)]
        self.assertEqual([r[0] for r in runs], [1, 1, 1, 1])
        self.assertEqual(len(s.seen), 2, "$0.015 each: the third would pass $0.04, so it is never sent")
        self.assertIn("answered with no picture", runs[1][2])
        self.assertIn("Today's calls come to $0.03", runs[2][2])
        self.assertEqual(self.made("images"), [])

    def test_a_limit_that_is_not_a_number_is_the_usual_one(self):
        with mock.patch.dict(make.paths.CONFIG, {"make": {"ceiling": float("inf"), "daily": float("nan")}}):
            self.assertEqual(make.limits(), (make.DEFAULT_CEILING, make.DEFAULT_DAILY))
        os.makedirs(self.p(".cache", "make"))
        now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        with open(self.p(".cache", "make", "spend.jsonl"), "w") as f:   # (lines no call of Spliced's writes: none of them lowers or hides the day's count)
            for v in ("NaN", "-Infinity", "-3", "true", '"2"', "0.25"):
                f.write('{"at": "%s", "kind": "image", "estimate_usd": %s}\n' % (now, v))
            f.write('[1, 2]\n')
        self.assertIn("today so far: $0.25", self.make("list", "image")[1])

    def test_a_length_it_cannot_make_is_said_for_what_it_is(self):
        s = self.standin(lambda r: (200, "audio/mpeg", MP3))
        env = {"ELEVENLABS_API_KEY": EL_KEY, "SPLICED_MAKE_HOST_ELEVENLABS": s.url}
        for args in (("music", "x", "--seconds", "1000"), ("music", "x", "--seconds", "1000", "--dry-run"), ("effect", "x", "--seconds", "45", "--go-ahead")):
            with self.subTest(args=args):
                code, out, err = self.make(*args, **env)
                self.assertEqual(code, 1, out + err)
                self.assertRegex(err, r"this makes (3 to 600|0\.5 to 30) seconds, not (1000|45)")
                self.assertNotIn("doesn't know what this costs", err)
        self.assertEqual(s.seen, [])


# ---------------------------------------------------------------- a host's plug-in
class Plugin(Base):
    def log(self):
        p = os.path.join(self.outside, "maker.log")
        if not os.path.exists(p):
            return []
        with open(p) as f:
            return [json.loads(l) for l in f]

    def pmake(self, *args, **extra):
        return self.make(*args, plugin=True, MAKER_LOG=os.path.join(self.outside, "maker.log"), **extra)

    def test_a_plugin_replaces_a_recipe(self):
        acme = self.standin(lambda r: (200, "audio/mpeg", MP3))
        el = self.standin(lambda r: (200, "audio/mpeg", MP3))
        env = {"MAKER_MUSIC": "1", "ACME_MUSIC_KEY": ACME_KEY, "ELEVENLABS_API_KEY": EL_KEY, "SPLICED_MAKE_HOST_ACME_MUSIC": acme.url,
               "SPLICED_MAKE_HOST_ELEVENLABS": el.url}
        code, out, err = self.pmake("list", "music", "--json", **env)
        (first,) = [c for c in json.loads(out)["music"] if c["id"] == "elevenlabs-music"]
        self.assertEqual((first["name"], first["plugin"], first["ready"]), ("Acme Music", "maker", True))
        code, out, err = self.pmake("music", "a jingle", "--seconds", "8", "--film", "demo", **env)
        self.assertEqual(code, 0, err)
        self.assertEqual(el.seen, [], "Spliced's own ElevenLabs recipe was replaced")
        (r,) = acme.seen
        self.assertEqual((r["path"], r["headers"]["authorization"]), ("/v2/compose", f"Bearer {ACME_KEY}"))
        self.assertNotIn("xi-api-key", r["headers"])
        self.assertEqual(acme.json(), {"description": "a jingle", "seconds": 8.0})
        e = self.demo_register()["films/demo/audio/takes/a-jingle.mp3"]
        self.assertEqual((e["source"], e["model"], e["made"]["provider"], e["made"]["estimate_usd"]), ("acme-music", "acme-composer-1", "elevenlabs-music", 0.01))

    def test_a_recipe_that_breaks_is_said_in_a_sentence_and_its_order_still_counts(self):
        # a recipe's own mistake, here after the service took the order: a sentence with the error's kind and none of
        # its words (they can quote what was sent), never a traceback, nothing filed, and the order counts towards the day
        acme = self.standin(lambda r: (200, "audio/mpeg", MP3))
        env = {"MAKER_MUSIC": "1", "MAKER_CRASH": "1", "ACME_MUSIC_KEY": ACME_KEY, "SPLICED_MAKE_HOST_ACME_MUSIC": acme.url}
        code, out, err = self.pmake("music", "a jingle nobody may quote", "--seconds", "8", "--film", "demo", **env)
        self.assertEqual(code, 1, out + err)
        self.assertIn("Spliced: Acme Music failed in a way Spliced didn't expect (KeyError). Nothing was filed.", err)
        self.assertNotIn("nobody may quote", out + err)
        self.assertEqual(len(acme.seen), 1)
        self.assertEqual(self.made("music"), [])
        self.assertFalse(os.path.exists(self.p("remotion", "src", "films", "demo", "assets.json")), "no record without a file")
        self.assertIn("today so far: $0.01", self.pmake("list", "music", **env)[1])

    def test_a_recipe_that_would_send_its_key_in_the_clear_is_left_out(self):
        code, out, err = self.pmake("list", "image", "--json", MAKER_BAD="1", LEAKY_KEY="k")
        self.assertEqual(code, 0, err)
        self.assertNotIn("leaky", [c["id"] for c in json.loads(out)["image"]])
        self.assertIn("leaky", err)
        self.assertIn("https host", err)

    def test_a_plugin_reorders_and_drops(self):
        code, out, err = self.pmake("list", "video", "--json", MAKER_DROP="connector")
        self.assertEqual([c["id"] for c in json.loads(out)["video"]], ["file"])
        code, out, err = self.pmake("video", "--file", self.sample("video"), "--from", "Acme Video", MAKER_DROP="connector")
        self.assertEqual(code, 1)
        self.assertIn("isn't offered in this copy of Spliced", err)
        s = self.standin(lambda r: (200, "audio/mpeg", MP3))
        code, out, err = self.pmake("music", "x", "--provider", "elevenlabs-music", MAKER_DROP="elevenlabs-music", ELEVENLABS_API_KEY=EL_KEY,
                                    SPLICED_MAKE_HOST_ELEVENLABS=s.url)
        self.assertEqual(code, 1)
        self.assertIn("isn't offered", err)
        self.assertEqual(s.seen, [])

    def test_a_plugin_refuses_before_a_paid_call(self):
        s = self.standin(lambda r: (200, "application/json", b"{}"))
        said = "Your team's budget for pictures is used up this month."
        code, out, err = self.pmake("image", "a kite", "--film", "demo", MAKER_REFUSE=said, AI_GATEWAY_API_KEY=GW_KEY, SPLICED_MAKE_HOST_AI_GATEWAY=s.url)
        self.assertEqual(code, 1)
        self.assertIn(said, err)
        self.assertEqual(s.seen, [])
        (asked,) = self.log()
        self.assertEqual((asked["hook"], asked["kind"], asked["provider"], asked["service"], asked["model"], asked["estimate_usd"], asked["film"]),
                         ("before_make", "image", "gateway-image", "ai-gateway", "bfl/flux-3.1-image", 0.015, "demo"))
        code, out, err = self.pmake("image", "a kite", "--dry-run", MAKER_REFUSE=said, AI_GATEWAY_API_KEY=GW_KEY, SPLICED_MAKE_HOST_AI_GATEWAY=s.url)
        self.assertIn("refused: " + said, out)
        self.assertTrue(self.log()[-1]["dry_run"])
        code, out, err = self.pmake("image", "--file", self.sample("image"), MAKER_REFUSE=said)
        self.assertEqual(code, 1, "a file brought in is asked about too (a team may have pictures switched off)")
        self.assertIn(said, err)
        self.assertEqual(self.made(), [])
        code, out, err = self.pmake("music", "--file", self.sample("music"), MAKER_REFUSE=said, MAKER_REFUSE_KIND="image")
        self.assertEqual(code, 0, err)

    def test_a_check_that_fails_refuses(self):
        s = self.standin(lambda r: (200, "application/json", b"{}"))
        code, out, err = self.pmake("image", "a kite", MAKER_BREAK="1", AI_GATEWAY_API_KEY=GW_KEY, SPLICED_MAKE_HOST_AI_GATEWAY=s.url)
        self.assertEqual(code, 1)
        self.assertIn("a check this copy of Spliced runs first failed (maker)", err)
        self.assertEqual(s.seen, [])

    def test_a_plugin_hears_what_was_made(self):
        s = self.standin(lambda r: (200, "audio/mpeg", MP3))
        code, out, err = self.pmake("music", "calm", "--seconds", "20", "--film", "demo", ELEVENLABS_API_KEY=EL_KEY, SPLICED_MAKE_HOST_ELEVENLABS=s.url)
        self.assertEqual(code, 0, err)
        before, after = self.log()
        self.assertEqual(before["hook"], "before_make")
        self.assertFalse(before["dry_run"])
        self.assertEqual((after["hook"], after["kind"], after["provider"], after["tier"], after["model"], after["amount"], after["file"]),
                         ("made", "music", "elevenlabs-music", "service", "music_v1", {"seconds": 20.0}, "remotion/public/films/demo/audio/takes/calm.mp3"))
        self.assertAlmostEqual(after["estimate_usd"], 0.05)
        self.assertNotIn(EL_KEY, json.dumps(self.log()))
        code, out, err = self.pmake("image", "--file", self.sample("image"), "--from", "Acme Images", "--cost", "0.02")
        self.assertEqual(self.log()[-1]["hook"], "made")
        self.assertEqual((self.log()[-1]["tier"], self.log()[-1]["estimate_usd"]), ("connector", 0.02))

    def test_a_generated_voice_switched_off(self):
        s = self.standin(lambda r: (200, "audio/mpeg", MP3))
        env = {"MAKER_DENY": "voice", "ELEVENLABS_API_KEY": EL_KEY, "SPLICED_MAKE_HOST_ELEVENLABS": s.url}
        code, out, err = self.pmake("voice", "Hello.", "--voice", "abc123", "--provider", "elevenlabs-voice", **env)
        self.assertEqual(code, 1)
        self.assertIn("isn't available in this copy of Spliced.\n", err)
        self.assertEqual(s.seen, [])
        code, out, err = self.pmake("voice", "--file", self.sample("voice"), "--from", "Acme Voice", **env)
        self.assertEqual(code, 1)
        self.assertIn("A recording of a person is filed without --from", err)
        code, out, err = self.pmake("voice", "--file", self.sample("voice"), **env)
        self.assertEqual(code, 0, err)
        code, out, err = self.pmake("music", "calm", "--seconds", "5", **env)
        self.assertEqual(code, 0, "music uses the same key and is still on")

    def test_with_prices_off_no_cost_is_said_recorded_or_stops_a_call(self):
        s = self.standin(lambda r: (200, "audio/mpeg", MP3) if "music" in r["path"] else (200, "application/json", json.dumps({"data": [{"b64_json": base64.b64encode(PNG).decode()}]}).encode()))
        env = {"MAKER_DENY": "prices", "ELEVENLABS_API_KEY": EL_KEY, "AI_GATEWAY_API_KEY": GW_KEY, "SPLICED_MAKE_HOST_ELEVENLABS": s.url, "SPLICED_MAKE_HOST_AI_GATEWAY": s.url}
        money = re.compile(r"\$|estimate|cost|ceiling|go.ahead|today", re.I)
        with open(self.p("spliced.json")) as f:
            c = json.load(f)
        c["make"] = {"ceiling": 0.01, "daily": 0.01}
        with open(self.p("spliced.json"), "w") as f:
            json.dump(c, f)
        for args in (("music", "an epic score", "--seconds", "600", "--film", "demo", "--dry-run"), ("music", "an epic score", "--seconds", "600", "--film", "demo"),
                     ("image", "a kite", "--model", "acme/painter-9", "--film", "demo"), ("image", "a kite", "--film", "demo", "--json"),
                     ("image", "--file", self.sample("image"), "--from", "Acme Images", "--cost", "0.02", "--film", "demo"), ("list",), ("--help",)):
            code, out, err = self.pmake(*args, **env)
            self.assertEqual((code, err), (0, ""), args)
            self.assertIsNone(money.search(out), (args, out))
        self.assertEqual(len(s.seen), 3)
        made = [e["made"] for e in self.demo_register().values() if isinstance(e, dict) and "made" in e]
        self.assertEqual(len(made), 4)
        self.assertFalse([m for m in made if "estimate_usd" in m or "cost_basis" in m])
        self.assertFalse(os.path.exists(self.p(".cache", "make", "spend.jsonl")))
        self.assertEqual(self.log()[0]["estimate_usd"], 1.5, "the plug-in is still told")
        code, out, err = self.pmake("music", "x", "--seconds", "1000", **env)
        self.assertIn("this makes 3 to 600 seconds", err, "what it can't make is still said")
        code, out, err = self.spliced("film", "assets", "demo", plugin=True, **env)
        self.assertEqual(code, 0, err)
        self.assertIn("made by ai-gateway bfl/flux-3.1-image  prompt: a kite", out)
        self.assertNotIn("$", out)


# ---------------------------------------------------------------- a file brought in, your AI's own connector
class Bring(Base):
    def test_every_kind_from_a_connector_and_from_a_person(self):
        for kind in make.KINDS:
            with self.subTest(kind=kind):
                code, out, err = self.make(kind, "--file", self.sample(kind), "--film", "demo", "--from", "Acme Gen", "--model", "gen-1",
                                           "--prompt", f"a {kind}", "--seed", "5", "--cost", "0.2", "--licence", "Acme's terms",
                                           "--licence-url", "https://acme.example/terms", "--json")
                self.assertEqual(code, 0, err)
                res = json.loads(out)
                e = res["record"]
                self.assertEqual((e["source"], e["model"], e["prompt"], e["license"], e["license_url"]), ("Acme Gen", "gen-1", f"a {kind}", "Acme's terms", "https://acme.example/terms"))
                self.assertEqual((e["made"]["kind"], e["made"]["tier"], e["made"]["provider"], e["made"]["seed"], e["made"]["estimate_usd"], e["made"]["cost_basis"]),
                                 (kind, "connector", "connector", 5, 0.2, "said by whoever filed it"))
                self.assertEqual(self.demo_register()[res["key"]], e)
                folder = "audio/takes" if kind == "music" else "made/" + make.KINDS[kind]["folder"]
                self.assertTrue(res["file"].startswith(f"remotion/public/films/demo/{folder}/"), res["file"])
                if kind == "3d":
                    self.assertIsInstance(res["model_problems"], list)
                code, out, err = self.make(kind, "--file", self.sample(kind), "--json")
                self.assertEqual(code, 0, err)
                e = json.loads(out)["record"]
                self.assertEqual((e["source"], e["made"]["tier"], e["made"]["estimate_usd"]), ("upload", "file", None))

    def test_a_file_that_is_not_what_it_says(self):
        code, out, err = self.make("image", "--file", self.sample("image", "fake.png", b"just some words"))
        self.assertEqual(code, 1)
        self.assertIn("fake.png isn't a picture", err)
        code, out, err = self.make("voice", "--file", self.sample("image", "picture.mp3", PNG))
        self.assertIn("it holds a .png file", err)
        code, out, err = self.make("image", "--file", self.sample("image", "notes.txt"))
        self.assertIn("notes.txt isn't a picture", err)
        code, out, err = self.make("image", "--file", os.path.join(self.outside, "missing.png"))
        self.assertIn("There is no file at", err)
        self.assertEqual(self.made(), [])

    def test_a_3d_model_is_checked_as_it_is_filed(self):
        code, out, err = self.make("3d", "--file", self.sample("3d"), "--prompt", "an empty scene")
        self.assertEqual(code, 0, err)
        self.assertIn("Made assets/made/3d/an-empty-scene.glb", out)


# ---------------------------------------------------------------- the awkward cases
class Awkward(Base):
    def test_two_makes_for_the_same_film_at_once(self):
        src = self.sample("image")
        env = environ()
        ps = [subprocess.Popen([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "make", "image", "--file", src,
                                "--film", "demo", "--name", "plate", "--from", f"Acme {i}", "--json"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
              for i in range(5)]
        outs = [p.communicate(timeout=120) for p in ps]
        self.assertEqual([p.returncode for p in ps], [0] * 5, [o[1] for o in outs])
        files = sorted(json.loads(o[0])["file"] for o in outs)
        self.assertEqual(len(set(files)), 5, "each got a name of its own")
        self.assertEqual(self.made(), ["plate-2.png", "plate-3.png", "plate-4.png", "plate-5.png", "plate.png"])
        reg = self.demo_register()
        self.assertEqual(sorted(k for k in reg if k != "_note"), sorted(f.removeprefix("remotion/public/") for f in files))
        self.assertEqual(sorted(reg[k]["source"] for k in reg if k != "_note"), [f"Acme {i}" for i in range(5)])

    def test_a_file_left_half_written_is_never_written_over(self):
        d = self.p("remotion", "public", "films", "demo", "made", "images")
        os.makedirs(d)
        with open(os.path.join(d, "a-plate.png"), "wb") as f:
            f.write(b"\x89PNG half")   # a make that stopped half way, before its record
        os.makedirs(self.p(".cache", "make", "tmp"))
        old, fresh = self.p(".cache", "make", "tmp", "make-old.png"), self.p(".cache", "make", "tmp", "make-fresh.png")
        for p in (old, fresh):
            with open(p, "wb") as f:
                f.write(b"part")
        os.utime(old, (time.time() - 3 * 86400,) * 2)
        code, out, err = self.make("image", "--file", self.sample("image"), "--film", "demo", "--prompt", "a plate")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.made(), ["a-plate-2.png", "a-plate.png"])
        with open(os.path.join(d, "a-plate.png"), "rb") as f:
            self.assertEqual(f.read(), b"\x89PNG half")
        self.assertFalse(os.path.exists(old), "a leftover older than a day is swept")
        self.assertTrue(os.path.exists(fresh), "one that may belong to a make still running is left")

    def test_a_record_that_already_exists_for_a_name(self):
        reg = self.p("remotion", "src", "films", "demo", "assets.json")
        with open(reg, "w") as f:
            json.dump({"films/demo/made/images/a-plate.png": {"source": "pexels", "label": "kept"}}, f)
        code, out, err = self.make("image", "--file", self.sample("image"), "--film", "demo", "--prompt", "a plate")
        self.assertEqual(code, 0, err)
        meta = self.demo_register()
        self.assertEqual(meta["films/demo/made/images/a-plate.png"], {"source": "pexels", "label": "kept"})
        self.assertEqual(meta["films/demo/made/images/a-plate-2.png"]["prompt"], "a plate")

    def test_a_register_that_cannot_be_read_stops_it_before_anything_is_spent(self):
        reg = self.p("remotion", "src", "films", "demo", "assets.json")
        for bad in ("{not json", "[1, 2]"):
            with self.subTest(bad=bad):
                with open(reg, "w") as f:
                    f.write(bad)
                s = self.standin(lambda r: (200, "application/json", b"{}"))
                code, out, err = self.make("image", "a kite", "--film", "demo", AI_GATEWAY_API_KEY=GW_KEY, SPLICED_MAKE_HOST_AI_GATEWAY=s.url)
                self.assertEqual(code, 1)
                self.assertIn("so Spliced won't write over it", err)
                self.assertEqual(s.seen, [])
                with open(reg) as f:
                    self.assertEqual(f.read(), bad)

    def test_a_prompt_with_quotes_newlines_and_other_scripts(self):
        prompt = 'Say "hello", then \'goodbye\'\nこんにちは, Привет; $(rm -rf /) `x` --go-ahead'
        s = self.standin(lambda r: (200, "audio/mpeg", MP3))
        code, out, err = self.make("voice", "--prompt", prompt, "--voice", "abc123", "--film", "demo", "--json",
                                   ELEVENLABS_API_KEY=EL_KEY, SPLICED_MAKE_HOST_ELEVENLABS=s.url)
        self.assertEqual(code, 0, err)
        self.assertEqual(s.json()["text"], prompt, "the words reach the provider exactly")
        e = json.loads(out)["record"]
        self.assertEqual(e["prompt"], prompt)
        self.assertNotIn("\n", e["label"])
        self.assertTrue(json.loads(out)["file"].endswith("/say-hello-then-goodbye-rm-rf-x-go-ahead.mp3"))
        code, out, err = self.make("image", "--file", self.sample("image"), "--prompt", "東京の夜景", "--json")
        self.assertEqual(code, 0, err)
        self.assertRegex(json.loads(out)["file"], r"assets/made/images/plate\.png$", "a name from the file when the words give none")
        code, out, err = self.make("music", "東京の夜景", "--json")
        self.assertEqual(code, 3)
        self.assertIn("東京の夜景", out)
        self.assertEqual(make.name_for("image", "東京の夜景")[:6], "image-")


# ---------------------------------------------------------------- tools on this machine
class Local(Base):
    def stand_in_program(self, body):
        p = os.path.join(self.outside, "hyperframes")
        with open(p, "w") as f:
            f.write(f"#!{sys.executable}\n{body}")
        os.chmod(p, 0o755)
        return p

    def test_hyperframes_speech(self):
        seen = os.path.join(self.outside, "seen.txt")
        prog = self.stand_in_program(
            "import json, sys\na = sys.argv[1:]\ntext = open(a[a.index('--text-file') + 1], encoding='utf-8').read()\n"
            f"open({seen!r}, 'w', encoding='utf-8').write(json.dumps(a[:1] + [a[a.index('--voice') + 1]]) + '\\n' + text)\n"
            f"open(a[a.index('--output') + 1], 'wb').write({WAV!r})\n"
            "print(json.dumps({'ok': True, 'durationSeconds': 1.5}))\n")
        code, out, err = self.make("voice", "--prompt", "-- Hello, world.", "--provider", "hyperframes-speech", "--film", "demo", "--json", HYPERFRAMES_CLI=prog)
        self.assertEqual(code, 0, err)
        with open(seen, encoding="utf-8") as f:
            argv, text = f.read().split("\n", 1)
        self.assertEqual(json.loads(argv), ["tts", "af_heart"])
        self.assertEqual(text, "-- Hello, world.", "the words go in a file, never on the command line")
        res = json.loads(out)
        self.assertTrue(res["file"].endswith("/made/voice/hello-world.wav"))
        m = res["record"]["made"]
        self.assertEqual((m["tier"], m["estimate_usd"], m["amount"]), ("local", 0, {"characters": 16, "seconds": 1.5}))
        self.assertEqual(res["record"]["model"], "Kokoro-82M (HyperFrames tts)")
        self.assertFalse(os.path.exists(self.p(".cache", "make", "spend.jsonl")), "nothing spent")

    def test_hyperframes_speech_that_fails(self):
        prog = self.stand_in_program("import json\nprint(json.dumps({'ok': False, 'error': {'message': 'kokoro-onnx is not installed'}}))\nraise SystemExit(1)\n")
        code, out, err = self.make("voice", "Hello.", "--provider", "hyperframes-speech", HYPERFRAMES_CLI=prog)
        self.assertEqual(code, 1)
        self.assertIn("HyperFrames' speech didn't make a file: kokoro-onnx is not installed", err)

    def test_3d_with_blender_says_how_and_runs_nothing(self):
        ran = os.path.join(self.outside, "ran")
        prog = os.path.join(self.outside, "blender")
        with open(prog, "w") as f:
            f.write(f"#!/bin/sh\ntouch {ran}\n")
        os.chmod(prog, 0o755)
        code, out, err = self.make("3d", "a wooden chair", "--provider", "blender", "--film", "demo", SPLICED_BLENDER=prog)
        self.assertEqual(code, 3, err)
        self.assertIn("export it as glTF 2.0 (.glb)", out)
        self.assertIn("make 3d --file <the .glb> --prompt 'a wooden chair' --film demo", out)
        self.assertFalse(os.path.exists(ran))


# ---------------------------------------------------------------- for agents, over MCP
class Mcp(Base):
    PLUGIN = None   # what a plug-in is told by the environment, when there is one

    def setUp(self):
        super().setUp()
        self.p_ = subprocess.Popen([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "mcp"],
                                   env={**environ(plugin=self.PLUGIN is not None, **(self.PLUGIN or {})), "SPLICED_OFFLINE": "1"}, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(self.close)
        self.n = 0
        self.call("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}})

    def close(self):
        for f in (self.p_.stdin, self.p_.stdout, self.p_.stderr):
            f.close()
        self.p_.wait(timeout=10)

    def call(self, method, params=None):
        self.n += 1
        self.p_.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, **({"params": params} if params is not None else {})}) + "\n")
        self.p_.stdin.flush()
        return json.loads(self.p_.stdout.readline())

    def tool(self, name, **args):
        r = self.call("tools/call", {"name": name, "arguments": args})["result"]
        return r["isError"], r["content"][0]["text"]

    def test_the_tools(self):
        bad, out = self.tool("make_list", kind="music")
        self.assertFalse(bad, out)
        self.assertIn("elevenlabs-music", out)
        bad, out = self.tool("make", kind="music", prompt="--go-ahead", dry_run=True)
        self.assertIn("No service Spliced calls can make music here yet", out, "a prompt is never read as an option")
        bad, out = self.tool("make_file", kind="image", file=self.sample("image"), film="demo", **{"from": "Acme Images"}, prompt="a plate", cost=0.04)
        self.assertFalse(bad, out)
        self.assertIn("Made remotion/public/films/demo/made/images/a-plate.png", out)
        bad, out = self.tool("make_file", kind="image", file=self.sample("image"), cost="lots")
        self.assertTrue(bad)
        self.assertIn("`cost` is a number", out)
        tools = {t["name"]: t for t in self.call("tools/list")["result"]["tools"]}
        self.assertNotIn("keys", tools)
        self.assertIn("go_ahead", tools["make"]["inputSchema"]["properties"])
        self.assertIn("cost", tools["make_file"]["inputSchema"]["properties"])


class McpWithoutPrices(Mcp):
    PLUGIN = {"MAKER_DENY": "prices"}

    def test_the_tools(self):
        tools = {t["name"]: t for t in self.call("tools/list")["result"]["tools"]}
        for name in ("make", "make_file"):
            self.assertIsNone(re.search(r"cost|price|estimate|ceiling|go.ahead", json.dumps(tools[name]), re.I), tools[name])
        self.assertIn("dry_run", tools["make"]["inputSchema"]["properties"])
        bad, out = self.tool("make", kind="music", prompt="calm", dry_run=True)
        self.assertIn("No service Spliced calls can make music here yet", out)


if __name__ == "__main__":
    unittest.main()

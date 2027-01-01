"""Usage analytics (spliced/analytics.py): off until the person chooses, only names from the tool leave the machine,
and every switch that turns it off does. Sent to a stand-in, never to the real service."""
import contextlib, http.server, json, os, subprocess, sys, tempfile, threading, unittest
from unittest import mock

import support
import analytics
import plugins
import signin


class Standin(http.server.BaseHTTPRequestHandler):
    got = []
    fail = False
    slow = None   # (begun, go on): two events, for a post that takes its time

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        if Standin.slow:
            Standin.slow[0].set(); Standin.slow[1].wait(5)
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
        Standin.got, Standin.fail, Standin.slow = [], False, None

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

    def queued(self, n=250):
        """Usage on, with n events waiting: three batches."""
        analytics.choose(True)
        for i in range(n):
            analytics.note("command", {"command": f"old{i}"})

    def left(self):
        return [f for f in (analytics._queue(), analytics._queue() + ".sending") if os.path.exists(f)]

    def during(self, what, ok=True):
        """A stand-in for the post: what happens while the first batch is on its way, and whether the post goes through."""
        batches = []

        def send(batch):
            batches.append([e["properties"]["command"] for e in batch])
            if len(batches) == 1:
                what()
            return ok
        return batches, send

    def test_off_while_a_slow_post_is_on_its_way_sends_no_more(self):
        for fail in (False, True):
            with self.subTest(the_post_fails=fail):
                Standin.got, Standin.fail = [], fail
                self.queued()
                begun, go = Standin.slow = threading.Event(), threading.Event()
                t = threading.Thread(target=analytics.flush, daemon=True)
                t.start()
                self.assertTrue(begun.wait(5))
                # as a person does it in a terminal: another process than the one that sends
                r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "analytics", "off"], capture_output=True,
                                   text=True, env=dict(os.environ), stdin=subprocess.DEVNULL, timeout=60)
                go.set(); t.join(20)
                Standin.slow, Standin.fail = None, False
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertFalse(t.is_alive())
                self.assertEqual(len(self.sent()), 0 if fail else 100, "only the batch already on its way")
                self.assertEqual(self.left(), [], "nothing is kept to send later")
                analytics.choose(True)
                self.assertEqual(analytics.flush(), 0, "and turned on again, nothing old goes out")

    def test_off_and_on_again_while_sending_carries_nothing_over(self):
        def off_and_on():
            analytics.choose(False)
            analytics.choose(True)
            analytics.note("command", {"command": "new"})
        for ok in (True, False):
            with self.subTest(the_post_goes_through=ok):
                self.queued()
                batches, send = self.during(off_and_on, ok)
                analytics.flush(send=send)
                self.assertEqual(len(batches), 1, "the rest was queued before the off")
                Standin.got = []
                analytics.flush()
                analytics.flush()
                self.assertEqual([e["properties"]["command"] for e in self.sent()], ["new"])
                analytics.choose(False)

    def test_off_and_on_again_as_the_queue_is_read_sends_nothing_old(self):
        self.queued(3)
        real = analytics._lines

        def lines(path):
            rows = real(path)
            analytics.choose(False)
            analytics.choose(True)
            return rows
        with mock.patch.object(analytics, "_lines", lines):
            self.assertEqual(analytics.flush(), 0)
        self.assertEqual(self.sent(), [])

    def test_an_off_as_the_queue_is_written_back_leaves_nothing(self):
        self.queued()
        real = analytics.writefile.writing

        def writing(path, *a, **k):
            if path.endswith(".sending"):
                analytics.choose(False)
            return real(path, *a, **k)
        with mock.patch.object(analytics.writefile, "writing", writing):
            analytics.flush(send=lambda batch: False)
        self.assertEqual(self.left(), [])

    def test_a_send_from_before_the_off_leaves_what_a_later_one_holds(self):
        def off_on_and_another_begins():
            analytics.choose(False)
            analytics.choose(True)
            with open(analytics._queue() + ".sending", "w") as f:
                f.write(json.dumps({"event": "command", "properties": {"command": "new"}}) + "\n")
        for ok in (True, False):
            with self.subTest(the_post_goes_through=ok):
                Standin.got = []
                self.queued(3)
                analytics.flush(send=self.during(off_on_and_another_begins, ok)[1])
                self.assertEqual(analytics.flush(), 1)
                self.assertEqual([e["properties"]["command"] for e in self.sent()], ["new"])

    def test_a_no_in_the_settings_is_enough_to_stop(self):
        self.queued()

        def no():
            analytics._write({**analytics._read(), "analytics": False})   # the id still there
        batches, send = self.during(no)
        self.assertEqual(analytics.flush(send=send), 100)
        self.assertEqual(len(batches), 1)

    def test_the_no_is_written_before_the_queue_goes(self):
        self.queued(3)
        real, on = os.remove, []

        def remove(path, *a, **k):
            if path.startswith(analytics._queue()):
                on.append(analytics.status()["on"])
            return real(path, *a, **k)
        with mock.patch.object(os, "remove", remove):
            analytics.choose(False)
        self.assertEqual(on, [False, False], "a send that looks meanwhile sees the no")

    def test_turning_it_on_starts_with_nothing_queued(self):
        self.queued(1)
        with open(analytics._queue()) as f:
            line = f.read()
        analytics.choose(False)
        for f in (analytics._queue(), analytics._queue() + ".sending"):   # an event noted just as the person said no
            with open(f, "w") as out:
                out.write(line)
        analytics.choose(True)
        self.assertEqual(analytics.flush() + analytics.flush(), 0)
        self.assertEqual(self.sent(), [])

    def while_locked(self, writer, meanwhile):
        """Another process holds the settings' lock: `writer` begins, `meanwhile` is saved, and the lock is let go."""
        import fcntl
        real, waiting = fcntl.flock, threading.Event()

        def flock(f, how):
            try:
                return real(f, how)
            except BlockingIOError:
                waiting.set()
                raise
        os.makedirs(analytics._dir(), exist_ok=True)
        with open(analytics._file() + ".lock", "a") as held, mock.patch.object(fcntl, "flock", flock):
            real(held, fcntl.LOCK_EX)
            t = threading.Thread(target=writer, daemon=True)
            t.start()
            self.assertTrue(waiting.wait(5), "it waits its turn")
            analytics._write({**analytics._read(), **meanwhile})
            real(held, fcntl.LOCK_UN)
            t.join(5)
        self.assertFalse(t.is_alive())
        return analytics._read()

    @unittest.skipIf(os.name == "nt", "no flock there")
    def test_a_no_survives_every_other_writer_of_the_settings(self):
        for name, writer in (("told", analytics.told), ("counted", analytics.counted), ("the id", analytics._id),
                             ("a browser", lambda: signin.set_browser("firefox"))):
            with self.subTest(name):
                if os.path.exists(analytics._file()):
                    os.remove(analytics._file())
                self.assertIs(self.while_locked(writer, {"analytics": False}).get("analytics"), False)
        self.assertEqual(signin.browser(), "firefox", "and what the other one wrote is there too")
        d = self.while_locked(lambda: analytics.choose(False), {"analytics_told": True, "link_signin": "safari"})
        self.assertEqual((d["analytics"], d["analytics_told"], d["link_signin"]), (False, True, "safari"), "nor does a no take anything with it")

    def test_no_id_is_made_after_a_no(self):
        analytics.choose(False)
        self.assertEqual(analytics._id(), "")
        self.assertNotIn("analytics_id", analytics._read())

    def test_a_lock_that_cant_be_had_never_stops_a_write(self):
        lock = analytics._file() + ".lock"
        self.assertFalse(os.path.exists(analytics._dir()))
        analytics.told()   # a folder that isn't there yet is made
        self.assertTrue(analytics._read()["analytics_told"])
        self.assertTrue(os.path.exists(lock), "and the first write is locked like any other")
        # one that ended without letting go
        r = subprocess.run([sys.executable, "-c", "import fcntl, os, sys; f = open(sys.argv[1], 'a'); fcntl.flock(f, fcntl.LOCK_EX); os._exit(3)", lock],
                           timeout=30)
        self.assertEqual(r.returncode, 3)
        with mock.patch.object(analytics.time, "sleep", side_effect=AssertionError("it waited")):
            analytics.choose(False)
        self.assertIs(analytics._read()["analytics"], False)
        # one that can't be opened
        os.remove(lock); os.mkdir(lock)
        analytics.choose(False)
        self.assertIs(analytics._read()["analytics"], False)

    def test_a_disk_that_cant_lock_is_written_to_as_ever(self):
        import fcntl
        with mock.patch.object(fcntl, "flock", side_effect=OSError("no locks here")):
            analytics.told(); analytics.counted(); analytics._id(); signin.set_browser("firefox")
        d = analytics._read()
        self.assertEqual((d["analytics_told"], d["counted"], bool(d["analytics_id"]), d["link_signin"]), (True, True, True, "firefox"))

    @contextlib.contextmanager
    def stuck(self):
        """Something holds the settings' lock and never lets go."""
        import fcntl
        os.makedirs(analytics._dir(), exist_ok=True)
        with open(analytics._file() + ".lock", "a") as held, mock.patch.object(analytics, "LOCK_WAIT", 0.1):
            fcntl.flock(held, fcntl.LOCK_EX)
            yield

    @unittest.skipIf(os.name == "nt", "no flock there")
    def test_with_a_holder_that_is_stuck_only_the_persons_choice_is_written(self):
        with self.stuck():
            analytics.told()
            analytics.counted()
            self.assertEqual(analytics._id(), "")
            with self.assertRaisesRegex(ValueError, "^Settings are being changed just now. Try again$"):
                signin.set_browser("firefox")
            self.assertEqual(analytics._read(), {})
            analytics.choose(True)
            self.assertTrue(analytics.status()["on"])
            analytics.choose(False)
            self.assertIs(analytics._read()["analytics"], False)
        analytics.told(); analytics.counted()
        self.assertEqual((analytics._read()["analytics_told"], analytics._read()["counted"]), (True, True), "each is written the next time")

    @unittest.skipIf(os.name == "nt", "no flock there")
    def test_an_off_wins_whoever_else_gave_up_waiting(self):
        writers = (("told", analytics.told), ("counted", analytics.counted), ("the id", analytics._id),
                   ("a browser", lambda: signin.set_browser("firefox")))
        for name, writer, nth in [(*w, n) for w in writers for n in (1, 2)]:
            with self.subTest(name, just_after_its_read=nth):
                analytics._write({"analytics": True, **({} if name == "the id" else {"analytics_id": "old"})})
                real, reads = analytics._read, []

                def read():
                    d = real()
                    reads.append(1)
                    if len(reads) == nth:
                        with mock.patch.object(analytics, "_read", real):
                            analytics.choose(False)
                    return d
                with self.stuck(), mock.patch.object(analytics, "_read", read), contextlib.suppress(ValueError):
                    writer()
                if len(reads) < nth:   # (it gave up before that)
                    analytics.choose(False)
                d = analytics._read()
                self.assertIs(d["analytics"], False)
                self.assertNotIn("analytics_id", d)

    def test_nothing_is_sent_without_an_id_and_the_queue_waits(self):
        hook = {"notice": "We collect anonymous analytics.", "default_on": True}
        with mock.patch.object(plugins, "analytics", lambda: hook):
            analytics.note("command", {"command": "push"})
            with self.stuck():
                self.assertEqual(analytics.flush(), 0)
            self.assertEqual(self.sent(), [])
            self.assertEqual(analytics.flush(), 1)
            self.assertTrue(self.sent()[0]["properties"]["distinct_id"])

    def test_a_home_that_cant_be_written_in(self):
        self.queued(1)
        os.chmod(analytics._dir(), 0o500)
        try:
            if os.access(analytics._dir(), os.W_OK):
                self.skipTest("this user may write anywhere")
            analytics.counted()   # silent, as before
            self.assertFalse(analytics._read().get("counted"))
            with self.assertRaises(PermissionError):   # a choice that wasn't saved is never taken for one that was
                analytics.choose(False)
            self.assertEqual(analytics.flush(send=lambda batch: True), 0)
        finally:
            os.chmod(analytics._dir(), 0o700)

    def test_a_no_that_cant_be_saved_still_drops_the_queue(self):
        self.queued(1)
        with mock.patch.object(analytics, "_write", side_effect=OSError("no room")), self.assertRaises(OSError):
            analytics.choose(False)
        self.assertEqual(self.left(), [])

    def test_an_off_while_the_queue_is_trimmed_leaves_nothing(self):
        self.queued(analytics.QUEUE_MAX + 1)
        analytics.trim()
        self.assertEqual(len(analytics._lines(analytics._queue())), analytics.QUEUE_MAX)
        analytics.note("command", {"command": "film"})
        real = analytics._lines

        def lines(path):
            rows = real(path)
            analytics.choose(False)
            return rows
        with mock.patch.object(analytics, "_lines", lines):
            analytics.trim()
        self.assertEqual(self.left(), [])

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

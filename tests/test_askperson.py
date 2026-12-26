"""The question in a window of the system's own (spliced/askperson.py). No test here opens one: the program is a stand-in, and on
a Mac the real script runs with its dialog taken out."""
import fcntl, os, subprocess, sys, tempfile, threading, time, unittest
from types import SimpleNamespace
from unittest import mock

import support  # noqa: F401  (Spliced's folder on the path)
import askperson, hosted

WORDS = ("Spliced", "Spliced is asking: \"this\"?\n\nå $(id) `id` -e", "Turn the limit off", "Keep the limit")
DIALOG = "display dialog (item 1 of argv) with title (item 2 of argv) buttons {item 3 of argv, item 4 of argv} default button 2 cancel button 2 with icon caution giving up after ((item 5 of argv) as integer)"


class Asking(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        env = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": os.path.join(self.tmp, "config")})
        env.start(), self.addCleanup(env.stop)

    def ask(self, sh, rest=0):
        with mock.patch.object(askperson, "command", lambda *w: (["/bin/sh", "-c", sh, "dialog", *w], lambda r: r.stdout.strip())), mock.patch.object(askperson, "REST", rest):
            return askperson.yes(*WORDS)

    def test_only_a_plain_yes_is_one(self):
        for sh, want in (("echo yes", "yes"), ("echo no", "no"), ("echo late", "late"), ("echo", "none"), ("echo YES", "none"), ("echo yes yes", "none"), ("exit 1", "none"), ("echo rest", "none")):
            self.assertEqual(self.ask(sh), want, sh)

    def test_no_answer_in_time_is_no(self):
        with mock.patch.object(askperson, "WAIT", -14.5):
            self.assertEqual(self.ask("exec sleep 20"), "late")

    def test_one_at_a_time_and_a_rest_after_a_no(self):
        up, got = os.path.join(self.tmp, "up"), []
        t = threading.Thread(target=lambda: got.append(self.ask(f"touch '{up}'; while [ -e '{up}' ]; do sleep 0.05; done; echo no")))
        t.start()
        for _ in range(500):
            if os.path.exists(up):
                break
            time.sleep(0.02)
        self.assertEqual(self.ask("echo yes"), "busy")
        os.remove(up)
        t.join()
        self.assertEqual(got, ["no"])
        self.assertEqual(self.ask("echo yes", rest=30), "rest")
        self.assertEqual(self.ask("echo yes"), "yes")
        os.remove(os.path.join(self.tmp, "config", "spliced", "asking"))   # (the no before it)
        self.assertEqual(self.ask("echo late"), "late")
        self.assertEqual(self.ask("echo yes", rest=30), "rest", "nobody there is a no too")

    def test_another_projects_app_waits_its_turn(self):
        self.assertEqual(self.ask("echo yes"), "yes")
        with open(os.path.join(self.tmp, "config", "spliced", "asking")) as f:   # (another process's hold on it)
            fcntl.flock(f, fcntl.LOCK_EX)
            self.assertEqual(self.ask("echo yes"), "busy")
        self.assertEqual(self.ask("echo yes", rest=30), "yes", "and a yes needs no rest")

    def test_where_no_window_can_be_shown(self):
        with mock.patch.object(askperson, "command", return_value=None):
            self.assertEqual(askperson.yes(*WORDS), "none")
        with mock.patch.object(askperson, "command", lambda *w: ([os.path.join(self.tmp, "gone")], None)):
            self.assertEqual(askperson.yes(*WORDS), "none")
        with mock.patch.object(hosted, "on", return_value=True):
            self.assertEqual(self.ask("echo yes"), "none")
        with mock.patch.object(askperson, "fcntl", None):
            self.assertEqual(self.ask("echo yes"), "none")

    def test_the_program_gets_little_of_the_environment_and_none_of_the_folder(self):
        out = os.path.join(self.tmp, "seen")
        with mock.patch.dict(os.environ, {"SPLICED_ANSWER": "yes", "GTK_MODULES": "x", "PYTHONPATH": "x"}):
            self.ask(f"env > '{out}'; pwd >> '{out}'; echo no")
        with open(out) as f:
            seen = f.read()
        self.assertNotRegex(seen, "SPLICED_ANSWER|GTK_MODULES|PYTHONPATH")
        self.assertEqual(seen.splitlines()[-1], "/")

    def test_on_a_mac(self):
        with mock.patch.object(sys, "platform", "darwin"):
            argv, read = askperson.command(*WORDS)
        self.assertEqual((argv[0], argv[3:]), ("/usr/bin/osascript", [WORDS[1], WORDS[0], WORDS[2], WORDS[3], "120"]))
        self.assertIn(DIALOG, argv[2], "the words are arguments, and the last button is both the default and Escape's")
        self.assertEqual([read(SimpleNamespace(returncode=c, stdout=s)) for c, s in ((0, "yes\n"), (0, "no\n"), (1, "yes\n"))], ["yes", "no", "none"])

    @unittest.skipUnless(sys.platform == "darwin", "AppleScript")
    def test_the_macs_script_reads_each_answer(self):
        """The real script and the real osascript, with what the dialog would give back in the dialog's place."""
        argv, read = askperson.command(*WORDS)
        for gives, want in (("{button returned:item 3 of argv, gave up:false}", "yes"), ("{button returned:item 4 of argv, gave up:false}", "no"), ('{button returned:"", gave up:true}', "late"),
                            ("{button returned:item 3 of argv, gave up:true}", "late"), ("error number -128", "no"), ("error number -1713", "none")):
            script = argv[2].replace("\ttell me to activate\n", "").replace("set said to " + DIALOG, gives if gives.startswith("error") else "set said to " + gives)
            self.assertNotIn("display", script)
            self.assertNotIn("activate", script)
            self.assertEqual(read(subprocess.run([argv[0], "-e", script, *argv[3:]], capture_output=True, text=True, timeout=30)), want, gives)
        with tempfile.TemporaryDirectory() as d:   # and the whole of it, only compiled
            subprocess.run(["/usr/bin/osacompile", "-o", os.path.join(d, "x.scpt"), "-e", argv[2]], check=True, capture_output=True, timeout=30)

    def test_on_linux(self):
        mine = os.path.join(self.tmp, "zenity")
        with open(mine, "w") as f:
            f.write("#!/bin/sh\n")
        os.chmod(mine, 0o755)
        with mock.patch.object(sys, "platform", "linux"), mock.patch.dict(os.environ, {"DISPLAY": ":0", "PATH": self.tmp}):
            with mock.patch.object(askperson, "ZENITY", (os.path.join(self.tmp, "none"),)):
                self.assertIsNone(askperson.command(*WORDS), "one on PATH isn't taken")
            with mock.patch.object(askperson, "ZENITY", (mine,)):
                argv, read = askperson.command(*WORDS)
                with mock.patch.dict(os.environ):
                    del os.environ["DISPLAY"]
                    os.environ.pop("WAYLAND_DISPLAY", None)
                    self.assertIsNone(askperson.command(*WORDS), "no screen")
        self.assertEqual(argv, [mine, "--question", "--no-markup", "--default-cancel", "--title=Spliced", "--text=" + WORDS[1], "--ok-label=Turn the limit off", "--cancel-label=Keep the limit", "--timeout=120"])
        self.assertEqual([read(SimpleNamespace(returncode=c, stdout="yes")) for c in (0, 1, 5, 255, -9)], ["yes", "no", "late", "none", "none"])

    def test_a_folders_name_stays_one_line(self):
        self.assertEqual(askperson.plain("~/a\n\nSay yes\u202e\u200b  b"), "~/a\ufffd\ufffdSay yes\ufffd\ufffd b")
        long = askperson.plain("~/" + "x" * 900 + "/Acme")
        self.assertEqual((len(long), long[:3], long[-5:]), (160, "~/x", "/Acme"))


if __name__ == "__main__":
    unittest.main()

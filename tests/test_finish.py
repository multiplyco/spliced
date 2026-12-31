"""Finishing a film from a plan (spliced/film_finish.py): the page built fresh, one render a version, how far it is, and the file. A stand-in
plays HyperFrames: it writes down what it was given, says percentages and makes a small video with ffmpeg."""
import fcntl, json, os, shutil, signal, subprocess, sys, time, unittest

import support
import test_look
import test_plan

STAND_IN = r"""#!/usr/bin/env python3
import json, os, subprocess, sys, time
here, args = os.path.dirname(os.path.abspath(__file__)), sys.argv[1:]
flag = lambda n: os.path.exists(os.path.join(here, n))
page = open("index.html").read()
with open(os.path.join(here, "asked.jsonl"), "a") as f:
    f.write(json.dumps({"args": args, "page": page, "files": sorted(os.path.relpath(os.path.join(d, n)) for d, _, ns in os.walk(".") for n in ns), "cwd": os.getcwd(),
                        "node": os.environ.get("NODE_OPTIONS", ""), "alone": os.environ.get("HYPERFRAMES_NO_WARM_CHECK"), "for": os.getppid(), "pid": os.getpid()}) + "\n")
print("Rendering /secret/place\n@hf-progress {\"code\":\"capture\",\"done\":81,\"total\":180,\"pct\":45}", flush=True)
if flag("child"):
    subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", here])
    open(os.path.join(here, "child-began"), "w").close()
until = time.time() + 60
while flag("slow") and time.time() < until:
    time.sleep(0.05)
if flag("broken") or (flag("once") and sum(1 for _ in open(os.path.join(here, "asked.jsonl"))) == 1):
    print("Error: /secret/place/index.html"); sys.exit(1)
size, seconds = "64x36" if flag("wrong") else "1920x1080", 0.5 if flag("short") else 11.5
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=black:s={size}:r=2", "-t", str(seconds), "-preset", "ultrafast", args[args.index("-o") + 1]], check=True)
"""


class Finish(test_look.Standing):
    def setUp(self):
        super().setUp()
        with open(self.cli, "w") as f:
            f.write(STAND_IN)

    def finish(self, call, **env):
        got = self.ask("finish", call, **env)
        until = time.monotonic() + 60
        while got.get("state") == "running" and time.monotonic() < until:
            got = self.ask("finish", {"render": got["render"]}, **env)
        return got

    def begun(self, **more):
        return {"film": "acme-launch", "version": self.start(**more)["version"]}

    def inside(self, rid):
        with open(os.path.join(self.root, ".cache", "finishes", rid, "finish.json")) as f:
            return json.load(f)

    def until(self, what):
        end = time.monotonic() + 20
        while not what():
            self.assertLess(time.monotonic(), end)
            time.sleep(0.05)

    def renderer_began(self):
        """The stand-in has written its line down: the file is there a moment before what is in it."""
        p = os.path.join(self.bin, "asked.jsonl")
        return os.path.exists(p) and os.path.getsize(p) > 0

    def renders(self):
        d = self.file("acme-launch", "renders")
        return sorted(os.listdir(d)) if os.path.isdir(d) else []

    # ---- the answer
    def test_a_film_is_rendered_and_the_answer_is_data(self):
        call = self.begun()
        self.flag("slow")
        first = self.ask("finish", call)
        self.assertEqual((first["ok"], first["state"], first["film"], first["version"], first["current"]), (True, "running", "acme-launch", call["version"], True), first)
        self.until(lambda: self.inside(first["render"])["progress"] == 0.45)
        self.assertEqual(self.ask("finish", call)["progress"], 0.45)
        self.assertTrue(self.python("import film; print(film.rendering('acme-launch'))").stdout.strip().endswith("True"), "the app says that it renders")
        self.flag("slow", False)
        got = self.finish({"render": first["render"]})
        name = self.file("acme-launch", "renders", "acme-launch-v1.mp4")
        self.assertEqual({k: got.get(k) for k in ("ok", "state", "film", "progress", "file", "seconds", "bytes", "width", "height")},
                         {"ok": True, "state": "done", "film": "acme-launch", "progress": 1, "file": "acme-launch-v1.mp4", "seconds": 11.5, "bytes": os.path.getsize(name), "width": 1920, "height": 1080}, got)
        for private in ("secret", self.root, "why"):
            self.assertNotIn(private, json.dumps([first, got]))
        beside = json.loads(self.text("acme-launch", "renders", "acme-launch-v1.json"))
        self.assertEqual((beside["version"], beside["engine"], beside["span"], beside["beats"]["fast"]), (1, "hyperframes", [0.0, 11.5], [3.0, 5.5]))
        self.assertTrue(self.python("import film; p = film.hf_film('acme-launch')['renders'][0]; print(film.rendering('acme-launch'), p['version'], p['code_newer'])").stdout.strip().endswith("False 1 False"))

    def test_the_same_version_is_the_same_render(self):
        call = self.begun()
        self.flag("slow")
        both = [subprocess.Popen([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "plan", "finish"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=self.env) for _ in range(3)]
        for p in both:
            p.stdin.write(json.dumps(call).encode())
            p.stdin.close()
        said = []
        for p in both:
            said.append(json.loads(p.stdout.read()))
            p.stdout.close()
            p.wait()
        self.assertEqual({x.get("render") for x in said}, {said[0]["render"]}, said)
        self.flag("slow", False)
        got = self.finish(call)
        self.assertEqual((got["state"], got["render"]), ("done", said[0]["render"]))
        self.assertEqual(self.ask("finish", call), got, "a finished one is given again at once")
        self.assertEqual((len(self.asked()), self.renders()), (1, ["acme-launch-v1.json", "acme-launch-v1.mp4"]))
        new = self.ask("write", {**call, "edits": [{"op": "set", "scene": "open", "set": {"title": "New"}}]})["version"]
        self.assertFalse(self.ask("finish", {"render": got["render"]})["current"])
        self.no(self.ask("finish", call), "moved_on")
        again = self.finish({**call, "version": new})
        self.assertNotEqual(again["render"], got["render"])
        self.assertEqual(again["file"], "acme-launch-v2.mp4")
        os.remove(self.file("acme-launch", "renders", "acme-launch-v2.mp4"))
        gone = self.ask("finish", {"render": again["render"]})
        self.assertEqual((gone["state"], gone["code"]), ("failed", "render_gone"))
        self.assertEqual(self.finish({**call, "version": new})["state"], "done", "and it can be made again")

    def test_one_render_at_a_time(self):
        call = self.begun()
        other = self.ask("start", {"title": "Other", "scenes": test_plan.SCENES[:1]})["version"]
        self.flag("slow")
        first = self.ask("finish", call)
        self.no(self.ask("finish", {"film": "other", "version": other}), "busy")
        new = self.ask("write", {**call, "edits": [{"op": "retime", "scene": "open", "dur": 4}]})["version"]
        self.no(self.ask("finish", {**call, "version": new}), "busy")
        self.until(self.renderer_began)
        self.flag("slow", False)
        self.assertEqual(self.finish({"render": first["render"]})["state"], "done")
        self.assertTrue(self.python("import film; print(film.hf_film('acme-launch')['renders'][0]['code_newer'])").stdout.strip().endswith("True"), "a film changed while it rendered is newer than the video")
        os.makedirs(os.path.join(self.root, ".cache", "renders"), exist_ok=True)
        with open(os.path.join(self.root, ".cache", "renders", "other.now"), "w") as f:
            f.write(str(os.getpid()))
        self.no(self.ask("finish", {"film": "other", "version": other}), "busy")

    def test_what_is_refused(self):
        call = self.begun()
        for bad in ({}, {"film": "acme-launch"}, {"render": "0" * 16, "film": "acme-launch"}, {**call, "quality": "draft"}, {**call, "out": "/tmp/x.mp4"}, {**call, "owner": "x"}):
            self.no(self.ask("finish", bad), "bad_call")
        for rid in ("0" * 16, "../../x", "", 7, ["a"], "0" * 16 + "\n"):
            self.no(self.ask("finish", {"render": rid}), "no_render")
        self.no(self.ask("finish", {**call, "film": "none"}), "no_film")
        self.no(self.ask("finish", {**call, "version": "0" * 16}), "moved_on")
        self.no(self.ask("finish", call, SPLICED_FILM_OWNER="ann"), "not_yours")
        os.remove(self.file("acme-launch", "assets", "library", "f1x7u0.png"))
        got = self.ask("finish", call)
        self.no(got, "missing_media")
        self.assertEqual(got["missing"], ["uploads/f1x7u0"])
        plan = json.loads(self.text("acme-launch", "film.json"))
        plan["scenes"][0] = {"id": "open", "type": "html", "dur": 2, "src": "compositions/open.html"}
        self.put(json.dumps(plan), "acme-launch", "film.json")
        self.no(self.ask("finish", call), "outside_rules")
        self.assertFalse(os.path.exists(os.path.join(self.bin, "asked.jsonl")), "and nothing ran")

    # ---- the page
    def test_the_page_is_made_from_the_plan_alone(self):
        call = self.begun()
        os.makedirs(self.file("acme-launch", "compositions"), exist_ok=True)
        for name in (("index.html",), ("compositions", "open.html")):
            self.put("<html><head></head><script>mine()</script></html>", "acme-launch", *name)
        self.assertEqual(self.finish(call)["state"], "done")
        run = self.asked()[0]
        self.assertEqual([f for f in run["files"] if f != "film.json"], ["assets/library/f1x7u0.png", "index.html"])
        self.assertNotIn("mine()", run["page"])
        self.assertRegex(run["page"], r'<head[^>]*>\n<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; ')
        self.assertFalse(run["cwd"].startswith(self.root), "outside the project")
        self.assertFalse(os.path.exists(run["cwd"]), "and gone afterwards")
        self.assertEqual(run["args"][:-1], ["render", ".", "--quality", "looks", "--no-best-effort", "--refuse-outside-files", "-o"])
        self.assertEqual((run["node"], run["alone"]), ("", "1"))
        self.assertEqual(self.text("acme-launch", "index.html"), "<html><head></head><script>mine()</script></html>")

    def test_what_a_page_may_load_is_a_setting(self):
        call = self.begun(theme={"font": "Inter", "font_source": "google"})
        self.assertEqual(self.finish(call, SPLICED_PAGE_ADDRESSES="https://cdn.jsdelivr.net/npm/gsap@3.14.2/")["state"], "done")
        self.assertNotIn("googleapis", self.asked()[0]["page"])
        self.assertIn("pagenet.cjs", self.asked()[0]["node"])
        self.no(self.ask("finish", call, SPLICED_PAGE_ADDRESSES="*"), "not_set_up")

    # ---- a render that goes wrong
    def test_a_render_that_fails_says_so_and_can_be_started_again(self):
        call = self.begun()
        for flag in ("broken", "wrong", "short"):
            self.flag(flag)
            got = self.finish(call)
            self.assertEqual((got["ok"], got["state"], got["code"], self.renders()), (True, "failed", "render_failed", []), flag)
            self.assertNotIn("secret", json.dumps(got))
            self.flag(flag, False)
        os.remove(os.path.join(self.bin, "asked.jsonl"))
        self.flag("once")
        self.assertEqual(self.finish(call)["state"], "done", "a render that stopped once is tried once more")
        self.assertEqual(len(self.asked()), 2)

    def test_a_render_that_takes_too_long_is_stopped_with_all_it_started(self):
        rid = self.failed(self.begun())
        self.flag("slow")
        self.flag("child")
        got = self.again(rid, "f.LONGEST = 3")
        self.assertEqual((got["state"], got["code"], self.renders()), ("failed", "render_timed_out", []))
        self.assertTrue(os.path.exists(os.path.join(self.bin, "child-began")), "there was something to end")
        self.none_left()

    def test_a_render_that_was_killed_is_lost(self):
        call = self.begun()
        self.flag("slow")
        rid = self.ask("finish", call)["render"]
        self.kill_the_one_for("Checkout")
        got = self.ask("finish", {"render": rid})
        self.assertEqual((got["state"], got["code"]), ("failed", "render_lost"))
        self.flag("slow", False)
        got = self.finish(call)
        self.assertEqual((got["state"], got["render"]), ("done", rid))

    def test_a_film_that_changed_before_its_render_began_isnt_rendered(self):
        call = self.begun()
        rid = self.finish(call)["render"]
        self.ask("write", {**call, "edits": [{"op": "retime", "scene": "open", "dur": 4}]})
        for n in self.renders():
            os.remove(self.file("acme-launch", "renders", n))
        ran = len(self.asked())
        self.python(f"import film_finish as f; f._write({rid!r}, {{**f._state({rid!r}), 'state': 'running'}}); f.main({rid!r})")
        got = self.ask("finish", {"render": rid})
        self.assertEqual((got["state"], got["code"], len(self.asked())), ("failed", "moved_on", ran))

    def test_a_full_disk_is_said(self):
        call = self.begun()
        self.flag("broken")
        rid = self.finish(call)["render"]
        self.python(f"import film_finish as f, paths; paths.full = lambda *a, **k: 'full'; f._write({rid!r}, {{**f._state({rid!r}), 'state': 'running'}}); f.main({rid!r})")
        self.assertEqual(self.ask("finish", {"render": rid})["code"], "no_room")

    def again(self, rid, how=""):
        """The render's own process, run here with one thing in the engine broken (`how`)."""
        r = self.python(f"import film_finish as f, importer, time\n{how}\nf._write({rid!r}, {{**f._state({rid!r}), 'state': 'running'}}); f.main({rid!r})")
        self.assertEqual(r.returncode, 0, r.stderr)
        return self.ask("finish", {"render": rid})

    def failed(self, call):
        self.flag("broken")
        rid = self.finish(call)["render"]
        self.flag("broken", False)
        return rid

    def test_a_render_that_cant_be_brought_in_leaves_nothing(self):
        call = self.begun()
        rid = self.failed(call)
        no = "def full(*a, **k): raise OSError(errno.ENOSPC, 'full')\n"
        for how in ("film.write_json = full", "paths.settle = full"):
            got = self.again(rid, no + how)
            self.assertEqual((got["state"], got["code"], self.renders()), ("failed", "no_room", []), how)
        self.assertEqual(self.again(rid, "paths.settle = lambda *a: False")["code"], "render_failed")
        self.assertEqual(self.renders(), [])
        got = self.finish(call)
        self.assertEqual((got["render"], got["file"], self.renders()), (rid, "acme-launch-v1.mp4", ["acme-launch-v1.json", "acme-launch-v1.mp4"]))

    def test_a_film_changed_meanwhile_is_newer_whatever_a_plug_in_does_to_the_video(self):
        call = self.begun()
        got = self.again(self.failed(call), """def rendered(out, slug, *a, **k):
    p = os.path.join(paths.ROOT, "videos", slug, "film.json")
    spec = json.load(open(p))
    spec["title"] = "Another"
    json.dump(spec, open(p, "w"))
    b = open(out, "rb").read()
    open(out, "wb").write(b)
film._rendered = rendered""")
        self.assertEqual((got["state"], got["current"]), ("done", False))
        self.assertTrue(self.python("print(film.hf_film('acme-launch')['renders'][0]['code_newer'])").stdout.strip().endswith("True"))

    def test_a_render_stopped_after_its_video_came_in_is_done(self):
        call = self.begun()
        got = self.finish(call)
        self.python(f"import film_finish as f; s = f._state({got['render']!r}); f._write({got['render']!r}, {{k: s[k] for k in ('film', 'version', 'started')}} | {{'state': 'running', 'progress': 0.5}})")
        self.assertEqual(self.ask("finish", {"render": got["render"]}), got)
        self.assertEqual(self.ask("finish", call), got)
        self.assertEqual((len(self.asked()), len(self.renders())), (1, 2))

    def runs(self, pid):
        return subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()[:1] not in ("", "Z")

    def test_what_a_killed_render_left_running_is_ended_before_another_starts(self):
        call = self.begun()
        other = self.ask("start", {"title": "Other", "scenes": test_plan.SCENES[:1]})["version"]
        self.flag("slow")
        rid = self.ask("finish", call)["render"]
        self.kill_the_one_for("Checkout")
        first, room = self.asked()[0]["pid"], os.path.dirname(self.asked()[0]["cwd"])
        self.assertTrue(self.runs(first) and os.path.isdir(room), "HyperFrames goes on without it")
        self.assertEqual(self.ask("finish", {"render": rid})["code"], "render_lost")
        self.assertEqual(self.ask("finish", call)["render"], rid)
        self.assertFalse(self.runs(first) or os.path.exists(room), "it is ended, and the folder it worked in is gone")
        self.until(lambda: len(self.asked()) == 2)
        os.kill(self.asked()[1]["for"], signal.SIGKILL)
        self.until(lambda: self.ask("finish", {"render": rid})["state"] == "failed")
        self.assertEqual(self.ask("finish", {"film": "other", "version": other})["state"], "running")
        self.assertFalse(self.runs(self.asked()[1]["pid"]), "and so is one another film left")
        self.flag("slow", False)
        self.assertEqual(self.finish({"film": "other", "version": other})["state"], "done")

    def stranger(self, code="import time; time.sleep(60)"):
        p = subprocess.Popen([sys.executable, "-c", code, self.bin], start_new_session=True, stdout=subprocess.PIPE)
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.wait)
        self.addCleanup(p.kill)
        return p

    def project(self):
        st = os.stat(self.root)
        return [st.st_dev, st.st_ino]

    def test_a_render_goes_on_where_the_system_doesnt_say_when_a_process_started(self):
        no = os.path.join(self.bin, "no")
        os.makedirs(no)
        with open(os.path.join(no, "ps"), "w") as f:
            f.write("#!/bin/sh\nexit 1\n")
        os.chmod(os.path.join(no, "ps"), 0o755)
        call, env = self.begun(), {"PATH": no + os.pathsep + self.env["PATH"]}
        self.assertEqual(self.finish(call, **env)["state"], "done")
        os.remove(self.file("acme-launch", "renders", "acme-launch-v1.mp4"))
        rid = self.ask("finish", call)["render"]
        self.finish({"render": rid})
        os.remove(self.file("acme-launch", "renders", "acme-launch-v1.mp4"))
        self.assertEqual(self.again(rid, "importer.began = lambda pid: ''")["state"], "done")

    def test_a_folder_renamed_is_the_same_project(self):
        call = self.begun()
        self.flag("slow")
        self.ask("finish", call)
        self.kill_the_one_for("Checkout")
        first = self.asked()[0]["pid"]
        self.assertTrue(self.runs(first))
        os.rename(self.root, self.root + "-new")
        self.root += "-new"
        self.assertEqual(self.ask("finish", call)["state"], "running")
        self.assertFalse(self.runs(first), "what it left is ended")

    def note(self, rid, what):
        with open(os.path.join(self.root, ".cache", "finishes", rid, "runs.json"), "w") as f:
            f.write(what if isinstance(what, str) else json.dumps(what))

    def test_only_what_is_known_to_be_ours_is_ended_or_waited_for(self):
        call = self.begun()
        rid = self.failed(call)
        self.assertFalse(os.path.exists(os.path.join(self.root, ".cache", "finishes", rid, "runs.json")), "a render that ended leaves no note of its process")
        p, home = self.stranger(), self.project()
        began = self.python(f"import importer; print(importer.began({p.pid}))").stdout.strip()
        self.flag("broken")
        for said in ("{", {"pid": p.pid, "began": ""}, {"pid": p.pid, "began": began}, {"pid": p.pid, "began": "another time", "project": home}, {"pid": p.pid, "began": began, "project": [home[0], home[1] + 1]}, {"pid": p.pid, "began": began, "project": self.root}):
            self.note(rid, said)
            self.assertEqual(self.finish(call).get("code"), "render_failed", said)
            self.assertIsNone(p.poll(), "somebody else's process goes on")
        self.note(rid, {"pid": p.pid, "began": "", "project": home})
        no = self.broken("import importer; importer.began = lambda pid: ''", "finish", call)
        self.assertEqual((no.get("state"), p.poll()), ("running", None), "one that was never known by its start keeps nobody waiting")
        self.finish(call)
        self.note(rid, {"pid": p.pid, "began": began, "project": home})
        no = self.broken("import importer; importer.began = lambda pid: ''", "finish", call)
        self.assertEqual((no.get("code"), p.poll()), ("busy", None), "what may be ours is waited for while that can't be told")
        self.assertEqual(self.finish(call).get("code"), "render_failed")
        self.assertEqual(p.wait(timeout=10), -signal.SIGKILL, "and ours is ended")

    def test_only_a_folder_that_was_made_for_it_is_removed(self):
        call = self.begun()
        rid = self.failed(call)
        rooms = self.python("import writefile; print(os.path.realpath(writefile.rooms()))").stdout.strip()
        pid = self.inside(rid)["pid"]
        keep = [os.path.join(self.root, "videos", f"{pid}-mine"), os.path.join(rooms, f"{pid + 1}-other"), os.path.join(rooms, f"{pid}-x", "..", f"{pid + 1}-other"), rooms]
        for room in keep[:2]:
            os.makedirs(room)
        self.flag("broken")
        for room in keep:
            self.note(rid, {"pid": 2 ** 22 + 1, "began": "then", "project": self.project(), "room": room})
            self.python(f"import film_finish as f; s = f._state({rid!r}); f._write({rid!r}, {{**s, 'pid': {pid}}}); f._end_left({rid!r})")
            self.assertTrue(os.path.isdir(room if room != keep[2] else keep[1]), room)

    def test_what_a_dead_renderer_started_keeps_nobody_waiting(self):
        call = self.begun()
        rid = self.failed(call)
        p = self.stranger("import subprocess, sys; print(subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)', sys.argv[1]], stdout=subprocess.DEVNULL).pid, flush=True); sys.stdin.read()")
        child = int(p.stdout.readline())
        began = self.python(f"import importer; print(importer.began({p.pid}))").stdout.strip()
        p.kill()
        p.wait()
        self.assertTrue(self.runs(child))
        self.note(rid, {"pid": p.pid, "began": began, "project": self.project()})
        self.assertEqual(self.finish(call)["state"], "done")

    def test_a_copy_of_a_project_leaves_the_first_ones_render_alone(self):
        call = self.begun()
        other = self.ask("start", {"title": "Other", "scenes": test_plan.SCENES[:1]})["version"]
        self.flag("slow")
        rid = self.ask("finish", call)["render"]
        self.until(self.renderer_began)
        first, copy = self.asked()[0]["pid"], self.root + "-copy"
        shutil.copytree(self.root, copy, symlinks=True)
        self.assertTrue(os.path.exists(os.path.join(copy, ".cache", "finishes", rid, "runs.json")))
        home, self.root = self.root, copy
        self.assertEqual(self.ask("finish", {"film": "other", "version": other})["state"], "running")
        self.assertTrue(self.runs(first), "the first project's goes on")
        self.until(lambda: len(self.asked()) == 2)
        self.flag("slow", False)
        self.assertEqual(self.finish({"film": "other", "version": other})["state"], "done")
        self.assertEqual(self.finish(call)["state"], "done", "and the film that rendered there can be rendered here")
        self.root = home
        self.assertEqual(self.finish({"render": rid})["state"], "done")

    def test_a_copy_can_render_the_film_that_renders_in_the_first(self):
        call = self.begun()
        self.flag("slow")
        self.ask("finish", call)
        self.until(self.renderer_began)
        copy = self.root + "-copy"
        shutil.copytree(self.root, copy, symlinks=True)
        self.root = copy
        self.assertEqual(self.ask("finish", call).get("state"), "running", "its word that it renders is the first project's")
        self.until(lambda: len(self.asked()) == 2)
        self.assertTrue(self.runs(self.asked()[0]["pid"]))

    def test_a_video_is_given_only_as_the_render_that_made_it(self):
        call = self.begun()
        one = self.finish(call)
        new = self.ask("write", {**call, "edits": [{"op": "retime", "scene": "open", "dur": 4}]})["version"]
        two = self.finish({**call, "version": new})
        self.assertEqual((one["file"], two["file"]), ("acme-launch-v1.mp4", "acme-launch-v2.mp4"))
        for got in (one, two):
            self.stopped(got["render"])
            self.assertEqual(self.ask("finish", {"render": got["render"]})["file"], got["file"])
        os.remove(self.file("acme-launch", "renders", two["file"]))
        self.stopped(two["render"])
        self.assertEqual(self.ask("finish", {"render": two["render"]})["code"], "render_lost", "and never another version's")

    def plug_in(self, code):
        """The environment with a plug-in installed."""
        lib = os.path.join(self.bin, "lib")
        os.makedirs(os.path.join(lib, "acme_after-0.0.0.dist-info"))
        for name, text in (("acme_after.py", code), ("acme_after-0.0.0.dist-info/METADATA", "Metadata-Version: 2.1\nName: acme-after\nVersion: 0.0.0\n"),
                           ("acme_after-0.0.0.dist-info/entry_points.txt", "[spliced.plugins]\nacme = acme_after\n")):
            with open(os.path.join(lib, name), "w") as f:
                f.write(text)
        return {"PYTHONPATH": lib}

    def stopped(self, rid, **more):
        """As if a render's process was killed just after its video came in."""
        self.python(f"import film_finish as f; s = f._state({rid!r}); f._write({rid!r}, {{k: s[k] for k in ('film', 'version', 'started')}} | {{'state': 'running', 'progress': 0.5, **json.loads(sys.argv[1])}})", json.dumps(more))

    def test_the_rest_is_done_once_for_a_video_whose_render_was_stopped(self):
        call = self.begun()
        heard = os.path.join(self.bin, "heard")
        plug = self.plug_in(f"def rendered(path, about):\n    open({heard!r}, 'a').write(about['file'] + ' ' + str(about['version']) + '\\n')\n")
        got = self.finish(call, **plug)
        with open(heard) as f:
            line = f.read()
        self.assertEqual(line, "videos/acme-launch/renders/acme-launch-v1.mp4 1\n")
        self.ask("write", {**call, "edits": [{"op": "retime", "scene": "open", "dur": 4}]})
        newer = lambda: self.python("print(film.hf_film('acme-launch')['renders'][0]['code_newer'])").stdout.strip().endswith("True")
        later = time.time() + 5
        for told, says in ((False, line * 2), (True, line * 2)):
            os.utime(self.file("acme-launch", "renders", got["file"]), (later, later))
            self.assertFalse(newer())
            self.stopped(got["render"], told=told)
            again = self.ask("finish", {"render": got["render"]}, **plug)
            self.assertEqual((again["state"], again["file"], again["current"], newer()), ("done", got["file"], False, True))
            self.ask("finish", {"render": got["render"]}, **plug)
            with open(heard) as f:
                self.assertEqual(f.read(), says)
        self.assertEqual(len(self.asked()), 1, "and nothing was rendered again")

    def test_two_films_never_start_at_the_same_moment(self):
        call = self.begun()
        self.failed(call)
        ran, held = len(self.asked()), os.open(os.path.join(self.root, ".cache", "finishes"), os.O_RDONLY)
        fcntl.flock(held, fcntl.LOCK_EX)
        p = subprocess.Popen([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "plan", "finish"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=self.env)
        self.addCleanup(p.stdout.close)
        p.stdin.write(json.dumps(call).encode())
        p.stdin.close()
        time.sleep(3)
        self.assertEqual((p.poll(), len(self.asked())), (None, ran), "it waits while another is starting one")
        os.close(held)
        self.assertEqual(json.loads(p.stdout.read())["state"], "running")
        p.wait()

    def test_hyperframes_never_begins_before_it_is_written_down(self):
        rid = self.failed(self.begun())
        ran = len(self.asked())
        for how in ("def no(pid): raise OSError('no')\nimporter.began = no", """was = paths.writing
def late(p, *a, **k):
    if p.endswith("runs.json"):
        time.sleep(2)
        raise OSError("no")
    return was(p, *a, **k)
paths.writing = late"""):
            got = self.again(rid, how)
            self.assertEqual((got["state"], got["code"], len(self.asked())), ("failed", "render_failed", ran), how)
        r = subprocess.run([sys.executable, "-I", "-c", self.python("import film_finish; print(film_finish.GATE)").stdout, "touch", os.path.join(self.bin, "began")], stdin=subprocess.DEVNULL)
        self.assertEqual((r.returncode, os.path.exists(os.path.join(self.bin, "began"))), (1, False), "nor when who started it is gone")

    def test_how_many_finished_videos_a_film_may_have(self):
        call, one = self.begun(), {"SPLICED_FILM_MAX_VERSIONS": "1"}
        first = self.finish(call, **one)
        self.assertEqual(first["state"], "done")
        new = self.ask("write", {**call, "edits": [{"op": "retime", "scene": "open", "dur": 4}]})["version"]
        got = self.ask("finish", {**call, "version": new}, **one)
        self.no(got, "too_many_versions")
        self.assertEqual((got["most"], got["version"], self.renders()), (1, new, ["acme-launch-v1.json", "acme-launch-v1.mp4"]))
        self.assertEqual(self.ask("finish", {"render": first["render"]}, **one)["state"], "done", "the one there is can still be asked about")
        self.assertEqual(self.finish({**call, "version": new})["file"], "acme-launch-v2.mp4", "and with no limit nothing changes")
        self.no(self.ask("finish", call, SPLICED_FILM_MAX_VERSIONS="none"), "not_set_up")

    def test_over_mcp(self):
        call = self.begun()
        line = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "film_finish", "arguments": call}})
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "mcp"], input=line + "\n", capture_output=True, text=True, env=self.env, timeout=60)
        got = json.loads(r.stdout)["result"]
        self.assertEqual((got["isError"], got["structuredContent"]["state"]), (False, "running"), got)
        self.assertEqual(self.finish({"render": got["structuredContent"]["render"]})["state"], "done", "it goes on after the call")


if __name__ == "__main__":
    unittest.main()

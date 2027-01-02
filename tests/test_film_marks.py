"""Marks a plug-in shows on a film (web/filmmarks.js, SP.filmMarks) and a tab that is there for some films only (when, in
web/core.js): what is taken of a plug-in's list, how it is drawn, what a click does, and that a page with no plug-in's
marks is never touched. Run in node on a small stand-in for the page; tests/smoke.py looks at the real one."""
import json, os, re, shutil, subprocess, unittest

import support

WEB = os.path.join(support.TOOLS, "web")
NODE = shutil.which("node")
# as much of a page as filmmarks.js uses: elements with classes, children and a place among them. `writes` counts every change
PAGE = """
globalThis.window = globalThis; globalThis.SP = {};
const errors = []; console.error = (...a) => errors.push(a.map(String).join(" "));
let writes = 0;
class El {
  constructor(tag, cls = "") { Object.assign(this, { tag, kids: [], parent: null, attrs: {}, text: "", names: cls.split(" ").filter(Boolean) });
    const counted = (o) => new Proxy(o, { set(t, k, v) { writes++; t[k] = v; return true; } });
    this.dataset = counted({});
    this.style = counted({ setProperty(k, v) { writes++; this[k] = v; }, removeProperty(k) { writes++; delete this[k]; } });
    this.classList = { contains: (c) => this.names.includes(c), add: (c) => { writes++; if (!this.names.includes(c)) this.names.push(c); },
      toggle: (c, on) => { writes++; this.names = this.names.filter((x) => x !== c); if (on) this.names.push(c); } }; }
  get className() { return this.names.join(" "); } set className(v) { writes++; this.names = v.split(" ").filter(Boolean); }
  get children() { return this.kids; }
  get textContent() { return this.text + this.kids.map((k) => k.textContent).join(""); } set textContent(v) { writes++; this.kids = []; this.text = String(v); }
  set innerHTML(v) { throw new Error("written as HTML"); }
  setAttribute(k, v) { writes++; this.attrs[k] = v; }
  put(at, els) { writes++; for (const e of els) e.leave(); this.kids.splice(at(), 0, ...els); for (const e of els) e.parent = this; }
  leave() { if (this.parent) { this.parent.kids = this.parent.kids.filter((k) => k !== this); this.parent = null; } }
  append(...els) { this.put(() => this.kids.length, els); }
  after(...els) { this.parent.put(() => this.parent.kids.indexOf(this) + 1, els); }
  before(...els) { this.parent.put(() => this.parent.kids.indexOf(this), els); }
  replaceChildren(...els) { this.kids = []; this.append(...els); }
  remove() { writes++; this.leave(); }
  contains(e) { return e === this || this.kids.some((k) => k.contains(e)); }
  querySelectorAll(sel) { const c = sel.slice(1); return this.kids.flatMap((k) => [...(k.names.includes(c) ? [k] : []), ...k.querySelectorAll(sel)]); }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
  focus() { document.activeElement = this; }
}
globalThis.document = { activeElement: null, createElement: (t) => new El(t) };
const ROWS = "22px 14px 46px 38px 64px";
const under = new El("div", "fv-under"), labels = new El("div", "fv-trk-l"), trk = new El("div", "fv-trk"), pins = new El("div", "fv-pinrow"), frame = new El("div", "fv-frame"), notes = new El("div", "fv-spots");
labels.append(new El("span", "hand"), new El("span", "pins"), new El("span", "scenes")); trk.append(new El("div", "fv-ruler"), pins, new El("div", "fv-scenes")); frame.append(notes);
"""
# the film screen's side of it, as filmview.js does it: a ten second film, asked and drawn again when a source says so
SCREEN = """
let film = { slug: "acme" }, t = 0; const dur = 10, did = [];
const go = (s, m) => { did.push(`stop, go to ${m.t}`); FilmMarks.open(s, m); };
const paint = () => { FilmMarks.lanes({ trk, pins, labels, under, rows: ROWS, dur, go }); FilmMarks.spots(frame, notes, t, go); };
const draw = () => { FilmMarks.ask(film, dur); paint(); };
const at = (x) => { t = x; FilmMarks.spots(frame, notes, t, go); return frame.querySelectorAll(".fv-mkspot").map((b) => b.dataset.id); };
FilmMarks.changed = (s, again) => { if (again) FilmMarks.ask(film, dur, s); paint(); };
const order = (el) => el.kids.map((k) => k.className);
const ids = (sel) => trk.querySelectorAll(sel).map((b) => b.dataset.id);
writes = 0;
"""


@unittest.skipUnless(NODE, "needs node")
class Marks(unittest.TestCase):
    def js(self, body, returns):
        with open(os.path.join(WEB, "filmmarks.js"), encoding="utf-8") as f:
            code = f"{PAGE}\n{f.read()}\n{SCREEN}\n{body}\nconsole.log(JSON.stringify({returns}))"
        out = subprocess.run([NODE, "-"], input=code, capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def taken(self, marks):
        return self.js(f"SP.filmMarks({{ id: 'beats', label: 'Beats', marks: () => ({marks}) }});", "ids('.fv-mk')")

    def test_the_page_loads_it_before_the_film_screen(self):
        with open(os.path.join(WEB, "index.html"), encoding="utf-8") as f:
            page = f.read()
        places = [page.index(f'src="{n}"') for n in ("core.js", "filmmarks.js", "filmview.js", "app.js")]
        self.assertEqual(places, sorted(places))

    def test_with_no_source_nothing_on_the_page_is_touched(self):
        self.assertEqual(self.js("draw(); at(3); draw();", "[writes, order(trk), order(frame)]"), [0, ["fv-ruler", "fv-pinrow", "fv-scenes"], ["fv-spots"]])

    def test_a_source_with_no_marks_in_this_film_has_no_row_and_touches_nothing(self):
        self.assertEqual(self.js("SP.filmMarks({ id: 'beats', label: 'Beats', marks: () => [] }); draw(); at(3);", "[writes, errors]"), [0, []])

    def test_each_source_has_a_row_of_its_own_under_the_notes(self):
        got = self.js("""SP.filmMarks({ id: 'beats', label: 'Beats', marks: () => [{ id: 1, t: 2, text: 'A' }] }); SP.filmMarks({ id: 'empty', label: 'None', marks: () => [] });
            SP.filmMarks({ id: 'cuts', label: 'Cuts', marks: () => [{ id: 1, t: 5, end: 7 }] });""",
                      "[trk.kids.map((k) => k.dataset.src || k.className), labels.kids.map((k) => k.textContent || k.className), trk.style.gridTemplateRows, labels.style.gridTemplateRows, under.className, under.style['--fv-marks']]")
        rows = "22px 14px 14px 14px 46px 38px 64px"
        self.assertEqual(got, [["fv-ruler", "fv-pinrow", "beats", "cuts", "fv-scenes"], ["hand", "pins", "Beats", "Cuts", "scenes"], rows, rows, "fv-under marks", "2"])

    def test_removed_the_page_is_as_it_was(self):
        got = self.js("const h = SP.filmMarks({ id: 'beats', label: 'Beats', marks: () => [{ id: 1, t: 2, x: 0.5, y: 0.5 }] }); at(2); const had = frame.kids.length; h.remove();",
                      "[had, order(trk), order(labels), order(frame), trk.style.gridTemplateRows, under.className, under.style['--fv-marks'] ?? null]")
        self.assertEqual(got, [2, ["fv-ruler", "fv-pinrow", "fv-scenes"], ["hand", "pins", "scenes"], ["fv-spots"], "22px 14px 46px 38px 64px", "fv-under", None])

    def test_the_same_id_again_takes_the_earlier_ones_place(self):
        got = self.js("""const one = SP.filmMarks({ id: 'beats', label: 'Beats', marks: () => [{ id: 'old', t: 1 }] });
            SP.filmMarks({ id: 'beats', label: 'Second', marks: () => [{ id: 'new', t: 1 }] }); const both = ids('.fv-mk'); one.show('new'); one.refresh(); one.remove();""",
                      "[both, ids('.fv-mk'), labels.querySelectorAll('.fv-mk-l').map((l) => l.textContent), ids('.on')]")
        self.assertEqual(got, [["new"], ["new"], ["Second"], []], "and what the earlier one was given does nothing any more")

    def test_what_cannot_be_marks_is_refused_with_a_sentence(self):
        got = self.js("const got = [{}, { id: 'Beats', label: 'R', marks: () => [] }, { id: 'beats', marks: () => [] }, { id: 'beats', label: 'R' }].map((s) => SP.filmMarks(s));", "[got, errors.length, writes]")
        self.assertEqual(got, [[None] * 4, 4, 0])

    def test_marks_out_of_range_are_left_out(self):
        self.assertEqual(self.taken("""[{ id: 'start', t: 0 }, { id: 'end', t: 10 }, { id: 'before', t: -0.1 }, { id: 'after', t: 10.1 }, { id: 'word', t: '3' }, { id: 'nan', t: NaN }, { t: 3 }, null, 7,
            { id: 'backwards', t: 5, end: 4 }, { id: 'long', t: 5, end: 99 }, { id: 'start', t: 4 }, { id: 'off', t: 3, x: 1.2, y: 0.5 }, { id: 'half', t: 3, x: 0.5 }, { id: 'x'.repeat(201), t: 3 }, { id: 'corner', t: 3, x: 0, y: 1 }]"""),
                         ["start", "end", "long", "corner"])

    def test_a_stretch_past_the_end_is_drawn_to_the_end(self):
        self.assertEqual(self.js("SP.filmMarks({ id: 'beats', label: 'Beats', marks: () => [{ id: 1, t: 5, end: 99 }] });", "trk.querySelectorAll('.range').map((b) => [b.style.left, b.style.width])"), [["50%", "50%"]])

    def test_at_most_500_are_drawn(self):
        self.assertEqual(len(self.taken("Array.from({ length: 700 }, (_, i) => ({ id: i, t: i / 100 }))")), 500)

    def test_a_source_that_throws_is_told_once_and_draws_nothing(self):
        got = self.js("""let bad = false; const h = SP.filmMarks({ id: 'beats', label: 'Beats', marks: () => { if (bad) throw new Error('no'); return [{ id: 1, t: 2 }]; } });
            SP.filmMarks({ id: 'other', label: 'Other', marks: () => [{ id: 2, t: 2 }] }); bad = true; h.refresh(); h.refresh(); draw();
            SP.filmMarks({ id: 'late', label: 'Late', marks: async () => [] });""", "[ids('.fv-mk'), errors.map((e) => e.split(':')[1].trim().split(\"'\")[0])]")
        self.assertEqual(got, [["2"], ["beats", "late"]], "the others are drawn all the same")

    def test_what_a_mark_says_is_text_and_short(self):
        got = self.js("SP.filmMarks({ id: 'beats', label: '<b>R</b>', marks: () => [{ id: 1, t: 65e-1, text: '<img>', title: '<img src=x>' }, { id: 2, t: 1, text: '👍🏽👍' }, { id: 3, t: 1 }] });",
                      "[trk.querySelectorAll('.fv-mk').map((b) => [b.tag, b.type, b.textContent, b.title ?? null, b.attrs['aria-label']]), labels.querySelector('.fv-mk-l').textContent]")
        self.assertEqual(got[0][0], ["button", "button", "<i", "<img src=x>", "<b>R</b>: <img src=x>, at 0:06"])
        self.assertEqual(got[0][2], ["button", "button", "", None, "<b>R</b>, at 0:01"], "one with no words still has a name")
        self.assertEqual(got[1], "<b>R</b>")

    def test_a_spot_shows_near_its_moment_during_its_stretch_and_while_it_is_shown(self):
        got = self.js("""const h = SP.filmMarks({ id: 'beats', label: 'Beats', marks: () => [{ id: 'a', t: 2, x: 0.25, y: 0.5 }, { id: 'b', t: 5, end: 8, x: 0, y: 0 }, { id: 'row', t: 2 }] });
            const seen = [1.3, 1.4, 2.6, 2.7, 4.3, 7.9, 8.1].map(at); h.show('a'); seen.push(at(9), ids('.on')); h.show(null); seen.push(at(9)); at(2);""", "[seen, frame.querySelector('.fv-mkspot').style.left, order(frame)]")
        self.assertEqual(got, [[[], ["a"], ["a"], [], [], ["b"], [], ["a"], ["a"], []], "25%", ["fv-mkspots", "fv-spots"]], "under the notes' own spots")

    def test_what_is_shown_is_let_go_when_another_film_opens(self):
        self.assertEqual(self.js("const h = SP.filmMarks({ id: 'beats', label: 'Beats', marks: () => [{ id: 'a', t: 2, x: 0, y: 0 }] }); h.show('a'); const was = at(9); film = { slug: 'globex' }; draw();", "[was, at(9)]"), [["a"], []])

    def test_a_click_stops_goes_there_and_opens_and_goes_no_further(self):
        got = self.js("""SP.filmMarks({ id: 'beats', label: 'Beats', marks: () => [{ id: 7, t: 2, x: 0, y: 0 }], open: (id) => did.push(['open', id]) }); at(2); let on = 0;
            const e = (key) => ({ key, stopPropagation: () => on++ });
            for (const b of [trk.querySelector('.fv-mk'), frame.querySelector('.fv-mkspot')]) { b.onpointerdown(e()); b.onclick(e()); b.onkeydown(e(' ')); b.onkeydown(e('Enter')); b.onkeydown(e('ArrowLeft')); }""", "[did, on]")
        self.assertEqual(got, [["stop, go to 2", ["open", 7]] * 2, 8], "the arrows still move the film")

    def test_it_is_asked_when_drawn_and_told_to_never_while_the_film_plays(self):
        got = self.js("""let n = 0; const h = SP.filmMarks({ id: 'beats', label: 'Beats', marks: (f) => { n++; return [{ id: f.slug, t: 2, x: 0, y: 0 }]; } }); at(2); writes = 0;
            for (let i = 0; i < 100; i++) at(2 + i / 1000); const still = [n, writes]; h.refresh(); draw();""", "[still, n, ids('.fv-mk')]")
        self.assertEqual(got, [[1, 0], 3, ["acme"]], "and nothing is drawn again on a frame where nothing changed")

    def test_the_keyboard_stays_on_a_mark_when_the_row_is_drawn_again(self):
        self.assertEqual(self.js("const h = SP.filmMarks({ id: 'beats', label: 'Beats', marks: () => [{ id: 1, t: 2 }, { id: 2, t: 3 }] }); const was = trk.querySelectorAll('.fv-mk')[1]; was.focus(); h.refresh();",
                                 "[document.activeElement === was, document.activeElement.dataset.id, trk.contains(document.activeElement)]"), [False, "2", True])


@unittest.skipUnless(NODE, "needs node")
class Tabs(unittest.TestCase):
    def js(self, body, returns):
        with open(os.path.join(WEB, "core.js"), encoding="utf-8") as f:
            core = f.read()
        part = re.search(r"(?s)const FILM_TABS = .*?(?=SP\.filmFoldouts = )", core)[0]
        code = f"{PAGE}\nglobalThis.CustomEvent = class {{}}; document.dispatchEvent = () => {{}};\n{part}\n{body}\nconsole.log(JSON.stringify({returns}))"
        out = subprocess.run([NODE, "-"], input=code, capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_a_tab_is_there_for_the_films_it_says(self):
        got = self.js("""const tab = (id, when) => SP.filmTab({ id, label: id, render: () => {}, ...(when && { when }) });
            tab('always'); tab('some', (f) => f.slug === 'acme'); tab('odd', () => undefined); tab('broken', () => { throw new Error('no'); });
            const ids = (f) => SP.filmTabs(f).map((t) => t.id).join(' ');""", "[ids({ slug: 'acme' }), ids({ slug: 'globex' }), ids(), errors.length]")
        self.assertEqual(got, ["always some odd broken", "always odd broken", "always some odd broken", 1], "only a plain no leaves it out, and one that fails is told once")


# the right column of filmview.js, on its own: its tabs as a list of names, and what is drawn in it
COLUMN = """
const SIDE = { first: null, body: 0 }; let side = null, wish = null, sideOpen = true, up = true;
const film = { slug: "acme" }, current = () => film, filmIsUp = () => up, esc = (x) => x, remember = () => {}, setFold = () => {}, setSideOpen = () => {}, paintTop = () => {}, commands = () => {}, paintRail = () => {}, paintSideBody = () => { SIDE.body++; };
let names = []; const seg = { set innerHTML(v) { names = [...v.matchAll(/data-t="([^"]*)"/g)].map((m) => ({ dataset: { t: m[1] }, classList: { toggle() {} } })); }, querySelectorAll: () => names };
const $ = () => seg; document.querySelectorAll = () => names;
const heard = {}; document.addEventListener = (n, fn) => (heard[n] = fn); document.dispatchEvent = (e) => heard[e.type]?.();
const now = () => [names.map((b) => b.dataset.t).join(" "), side];
const open = (remembered = null) => { side = null; wish = remembered; tabsKnown = new Set(SP.filmTabs(current()).map((t) => t.id)); paintSide(); };
const tab = (id, more = {}) => SP.filmTab({ id, label: id, render: () => {}, ...more });
"""


@unittest.skipUnless(NODE, "needs node")
class Column(unittest.TestCase):
    def js(self, body, returns):
        def read(name):
            with open(os.path.join(WEB, name), encoding="utf-8") as f:
                return f.read()
        view = read("filmview.js")
        parts = [re.search(r"(?s)const FILM_TABS = .*?(?=SP\.filmFoldouts = )", read("core.js"))[0], COLUMN,
                 re.search(r"(?s)function TABS\(\) \{.*?(?=function setSideOpen)", view)[0], re.search(r"(?s)let tabsKnown = .*?\n\}\);", view)[0]]
        code = f"{PAGE}\nglobalThis.CustomEvent = class {{ constructor(t) {{ this.type = t; }} }};\n" + "\n".join(parts) + f"\n{body}\nconsole.log(JSON.stringify({returns}))"
        out = subprocess.run([NODE, "-"], input=code, capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_a_tab_that_appears_when_asked_again_never_takes_over(self):
        got = self.js("""let on = false; tab('beats', { first: true, when: () => on }); open(); const seen = [now()]; on = true; tabsAgain(); seen.push(now());
            document.dispatchEvent(new CustomEvent('sp:film-places')); seen.push(now());""", "seen")
        self.assertEqual(got, [["notes", "notes"], ["beats notes", "notes"], ["beats notes", "notes"]], "not when it comes, and not when another place is added after it")

    def test_what_is_being_read_is_not_drawn_again(self):
        self.assertEqual(self.js("let on = false; tab('beats', { first: true, when: () => on }); open(); const drawn = SIDE.body; on = true; tabsAgain(); tabsAgain();", "[SIDE.body - drawn, names.length]"), [0, 2])

    def test_a_first_tab_that_arrives_as_the_film_opens_opens_first(self):
        self.assertEqual(self.js("open('notes'); const was = now(); tab('beats', { first: true });", "[was, now()]"), [["notes", "notes"], ["beats notes", "beats"]])

    def test_a_picked_tab_that_was_left_out_waits_for_the_film_to_open_again(self):
        got = self.js("""let on = true; tab('beats', { when: () => on }); open(); setSide('beats'); const seen = [now()]; on = false; tabsAgain(); seen.push(now()); on = true; tabsAgain(); seen.push(now());
            open(wish); seen.push(now());""", "seen")
        self.assertEqual(got, [["notes beats", "beats"], ["notes", "notes"], ["notes beats", "notes"], ["notes beats", "beats"]])


if __name__ == "__main__":
    unittest.main()

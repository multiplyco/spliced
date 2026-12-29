"""The Library's views as one library (web/libviews.js): what each view's bar holds, what a filter leaves in it, its
orders, and the address that carries the search and the filters from one view to the next. Run in node, no browser."""
import json, os, re, shutil, subprocess, unittest

import support

WEB = os.path.join(support.TOOLS, "web")
NODE = shutil.which("node")
ITEMS = """const items = [
  { x: "a", slug: "a", at: 0, category: "z", added: "2026-01-02", length: 30, text: "Acme launch", scenes: [{ role: ["hook"], steal: 3 }, { role: ["proof"], steal: 1 }] },
  { x: "b", slug: "b", at: 0, category: "a", added: "2026-03-01", length: 10, text: "Globex offer", scenes: [{ role: ["hook"], steal: 1 }, { role: ["hook"], steal: 1 }] },
  { x: "c", slug: "c", at: 0, category: "a", added: "", length: 20, text: "No scenes", scenes: [] }];
const xs = (l) => l.map((i) => i.x).join("");"""


@unittest.skipUnless(NODE, "needs node")
class Views(unittest.TestCase):
    def js(self, expression):
        with open(os.path.join(WEB, "libviews.js"), encoding="utf-8") as f:
            code = f"globalThis.window = globalThis;\n{f.read()}\n{ITEMS}\nconsole.log(JSON.stringify({expression}))"
        out = subprocess.run([NODE, "-"], input=code, capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_every_view_in_the_sidebar_is_one_of_the_librarys(self):
        with open(os.path.join(WEB, "index.html"), encoding="utf-8") as f:
            page = f.read()
        sub = page[page.index('data-sub="lib"'):page.index('data-sub="colls"')]
        self.assertEqual(sorted(self.js("Object.keys(LibViews.VIEWS)")), sorted(["scenes", *re.findall(r'data-view="(\w+)"', sub)]))
        self.assertLess(page.index('src="libviews.js"'), page.index('src="app.js"'))

    def test_a_view_has_only_the_orders_that_fit(self):
        got = self.js("Object.fromEntries(Object.keys(LibViews.VIEWS).map((v) => [v, LibViews.sortsOf(v).map(([k]) => k)]))")
        self.assertEqual(got, {"scenes": ["best", "new", "old", "film", "short", "long"], "films": ["category", "new", "old", "short", "long"],
                               "moves": ["new", "old", "film"], "moments": ["new", "old", "film"], "styles": []})
        self.assertEqual(self.js("['scenes', 'moments', 'styles'].map((v) => LibViews.VIEWS[v].filter)"), [True, True, False])

    def test_a_chosen_order_goes_along_where_the_next_view_has_it(self):
        self.assertEqual(self.js("""[LibViews.sortNow("films", "new"), LibViews.sortNow("films", "film"), LibViews.sortNow("moves", ""), LibViews.sortNow("scenes", "category"),
            LibViews.sortNow("scenes", "", "Looks"), LibViews.sortNow("scenes", "long", "Looks")]"""), ["new", "category", "film", "best", "new", "long"])

    def test_a_filter_keeps_what_has_a_scene_that_passes_all_of_it(self):
        self.assertEqual(self.js("""[xs(LibViews.kept(items, (s) => s.role.includes("hook"))), xs(LibViews.kept(items, (s) => s.role.includes("proof") && s.steal >= 2)), xs(LibViews.kept(items, null))]"""),
                         ["ab", "", "abc"], "one scene has to pass the whole filter; with none, what has no scene stays too")

    def test_an_item_counts_once_for_a_tag(self):
        self.assertEqual(self.js("LibViews.tally(items, () => true, (s) => s.role)"), {"hook": 2, "proof": 1})

    def test_the_orders(self):
        self.assertEqual(self.js("""["category", "new", "old", "film", "short", "long", ""].map((o) => xs(LibViews.order(items, o)))"""), ["bca", "bac", "cab", "abc", "bca", "acb", "abc"])

    def test_the_address_carries_everything_but_the_collection(self):
        self.assertEqual(self.js("""[LibViews.link("films", "collection=Looks&role=hook&q=two+words&sort=new"), LibViews.link("moves", ""), LibViews.link("scenes", "role=hook", "Soft looks"), LibViews.link("scenes", "", "A&B")]"""),
                         ["#/films?role=hook&q=two+words&sort=new", "#/moves", "#/scenes?collection=Soft%20looks&role=hook", "#/scenes?collection=A%26B"])

    def test_what_is_said_of_something_added_from_a_collection(self):
        self.assertEqual(self.js("[LibViews.added(1, 1), LibViews.added(0, 2), LibViews.added(1, 2), LibViews.added(3, 3, 'Soft looks'), LibViews.added(0, 1, 'Soft looks')]"),
                         ["Added to this collection", "Added to the Library, but not to this collection", "Added to the Library, but not all to this collection",
                          "Added to Soft looks", "Added to the Library, but not to Soft looks"])
        self.assertEqual(self.js("[LibViews.coming(1), LibViews.coming(3), LibViews.FOLDER_COMING]"),
                         ["On its way to the Library. Add its scenes to this collection once it's in.",
                          "3 films on their way to the Library. Add their scenes to this collection once they're in.", "On its way to the Library, not to this collection."])

    def test_the_sheet_says_what_will_join_the_collection(self):
        self.assertEqual(self.js("[LibViews.joins('Soft looks'), LibViews.joins('Soft product shots on warm paper for the spring launch')]"),
                         ["Images, GIFs and clips also join Soft looks; films and folders don't.",
                          "Images, GIFs and clips also join Soft product shots on warm paper for th…; films and folders don't."])

    def test_a_refusal_stays_in_the_one_notice(self):
        self.assertEqual(self.js("""[LibViews.sentences("Couldn't upload a.png: it is empty.", "Added to this collection", "Drop music"), LibViews.sentences("", "One", ""), LibViews.sentences("")]"""),
                         ["Couldn't upload a.png: it is empty. Added to this collection. Drop music", "One", ""])
        self.assertEqual(self.js("LibViews.sentences('No.', LibViews.added(0, 1), LibViews.coming(1))"),
                         "No. Added to the Library, but not to this collection. On its way to the Library. Add its scenes to this collection once it's in.")

    def test_a_joined_notice_stays_as_long_as_it_takes_to_read(self):
        why = "Couldn't add it: that link isn't an image, GIF or clip (application/octet-stream). For a film on YouTube or Vimeo use Add reference."
        got = self.js("[LibViews.staying(['Added to this collection', ''], 5200), LibViews.staying(['x'.repeat(400)], 5200), LibViews.staying(['Added', 'Drop music'], 5200),"
                      f" LibViews.staying([{json.dumps(why)}, LibViews.added(1, 2), LibViews.coming(3)], 9000), LibViews.staying(['x'.repeat(400), 'y'], 9000)]")
        self.assertEqual(got[:3] + got[4:], [5200, 5200, 5200, 15000], "one sentence keeps its own time; there is an end to it")
        self.assertTrue(14000 <= got[3] <= 15000, got[3])

    def test_many_moments_are_sorted_and_filtered_in_no_time(self):
        ms = self.js("""(() => { const many = Array.from({ length: 20000 }, (_, n) => ({ ...items[n % 2], x: n, added: String(n).padStart(9, "0"), at: n }));
            const t = performance.now(); LibViews.order(LibViews.kept(many, (s) => s.steal > 1), "new"); return performance.now() - t; })()""")
        self.assertLess(ms, 1000)


if __name__ == "__main__":
    unittest.main()

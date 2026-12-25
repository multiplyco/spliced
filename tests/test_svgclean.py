"""An SVG that comes from outside keeps nothing that asks for anything outside it, wherever it is cleaned; and a name that was
checked is that name, to its last character."""
import glob, os, re, sys, tempfile, unittest

import support

sys.path.insert(0, support.TOOLS)
import hf
import website

FAR = "far.example"
HEAD = '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 9 9"><defs><linearGradient id="g"/></defs>'
SHAPE = 'width="9" height="9"'
REACH = {
    "a paint": f'<rect {SHAPE} fill="url(https://{FAR}/a)"/>',
    "a paint with quotes": f'<rect {SHAPE} stroke="URL( \'https://{FAR}/a\' )"/>',
    "a clip": f'<rect {SHAPE} clip-path="url(//{FAR}/a#b)"/>',
    "a second one in a style": f'<rect {SHAPE} style="fill:url(#g);mask:url(https://{FAR}/a)"/>',
    "a second one in an attribute": f'<rect {SHAPE} mask="url(#g), url(https://{FAR}/a)"/>',
    "an escaped one": f'<rect {SHAPE} style="fill:u\\72l(https://{FAR}/a)"/>',
    "a set of pictures": f'<rect {SHAPE} style="background:image-set(\'https://{FAR}/a\' 1x)"/>',
    "a link": f'<use xlink:href="https://{FAR}/a.svg#b"/>',
}
KEPT = f'<rect {SHAPE} fill="url(#g)" style="stroke:url( \'#g\' );opacity:0.5"/>'


def digest_clean(text):
    import digest
    return digest.clean_svg(text)


class Cleaned(unittest.TestCase):
    def drawn(self, text):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "a.svg"), "w") as f:
                f.write(text)
            return hf.svg_inline(hf.Film({"scenes": []}, d), "x", os.path.join(d, "a.svg"))[0]

    def test_nothing_asks_for_anything_outside(self):
        ways = {"a film's illustration": self.drawn, "a profile's sources": digest_clean, "a website's logo": lambda t: website.clean_svg(t.encode()).decode()}
        for where, clean in ways.items():
            for what, part in REACH.items():
                with self.subTest(where=where, what=what):
                    got = clean(HEAD + part + "</svg>")
                    self.assertNotIn(FAR, got)
                    self.assertIn("<svg", got)
            with self.subTest(where=where, what="its own parts"):
                got = clean(HEAD + KEPT + "</svg>")
                self.assertEqual((len(re.findall(r"url\(\s*'?#", got.replace("&#39;", "'").replace("&apos;", "'"))), "opacity:0.5" in got), (2, True), got)

    def test_a_stylesheet_in_one(self):
        for where, clean in (("sources", digest_clean), ("website", lambda t: website.clean_svg(t.encode()).decode())):
            for css in (f"@import 'https://{FAR}/a.css'; .a{{fill:red}}", f".a{{fill:url(#g);mask:url(https://{FAR}/a)}}", f".a{{fill:u\\72l(https://{FAR}/a)}}"):
                with self.subTest(where=where, css=css):
                    self.assertNotIn(FAR, clean(HEAD + f"<style>{css}</style><rect class='a' {SHAPE}/></svg>"))
            self.assertIn(".a{fill:url(#g)}", clean(HEAD + f"<style>.a{{fill:url(#g)}}</style><rect class='a' {SHAPE}/></svg>"))


class Names(unittest.TestCase):
    def test_a_name_is_checked_to_its_end(self):
        for pattern, good in ((hf.ID, "open"), (hf.VAR_ID, "merchant"), (hf.WHOLE_VAR, "{{merchant}}"), (hf.COLOR, "#FFFFFF"), (hf.HEX6, "#FFFFFF"), (hf.FONT, "Inter"), (hf.PATH, "assets/a.png")):
            self.assertTrue(pattern.match(good), good)
            self.assertIsNone(pattern.match(good + "\n"), good)

    def test_every_check_of_a_whole_value_is(self):
        """A pattern for a whole value ends in \\Z. One that reads line by line (re.M), and what handcode.py looks back at, aren't such."""
        left = []
        for path in sorted(glob.glob(os.path.join(support.TOOLS, "*.py"))):
            with open(path, encoding="utf-8") as f:
                for n, line in enumerate(f, 1):
                    if re.search(r"""(?:re\.compile|re\.match)\(rf?(["'])\^.*[^\\|]\$\1(?!.*re\.M)""", line) and "BEFORE_REGEX" not in line and "strip()" not in line:
                        left.append(f"{os.path.basename(path)}:{n}")
        self.assertEqual(left, [])


if __name__ == "__main__":
    unittest.main()

"""An SVG that comes from outside keeps nothing that asks for anything outside it, wherever it is cleaned; and a name that was
checked is that name, to its last character."""
import glob, os, re, sys, tempfile, time, unittest

import support

sys.path.insert(0, support.TOOLS)
import hf
import svgclean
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
    "one after a quoted comment mark": f"<rect {SHAPE} style=\"font-family:'/*';fill:u\\72l(https://{FAR}/a)\"/>",
    "one after a quoted comment": f"<rect {SHAPE} style=\"font-family:'/*';fill:u\\72l(https://{FAR}/a);font-family:'*/'\"/>",
    "one with a character code": f'<rect {SHAPE} style="fill:&#117;rl(https://{FAR}/a)"/>',
    "a base": f'<g xml:base="https://{FAR}/"><use xlink:href="#a"/></g>',
    "a picture": f'<image {SHAPE} href="https://{FAR}/a.png"/>',
    "a link written later": f'<use xlink:href="#g"><set attributeName="href" to="https://{FAR}/a.svg#b"/><animate attributeName="xlink:href" values="https://{FAR}/a.svg#b"/></use>',
    "a page's own tag": f'<h:img xmlns:h="http://www.w3.org/1999/xhtml" src="https://{FAR}/a"/>',
    "a link": f'<use xlink:href="https://{FAR}/a.svg#b"/>',
}
STYLES = {
    "an import": f"@import 'https://{FAR}/a.css'; .a{{fill:red}}",
    "a second url": f".a{{fill:url(#g);mask:url(https://{FAR}/a)}}",
    "an escaped one": f".a{{fill:u\\72l(https://{FAR}/a)}}",
    "one after a quoted comment mark": f".a{{font-family:'/*';fill:u\\72l(https://{FAR}/a)}}",
    "an escaped import after a quoted comment": f"@charset '/*'; @\\69mport 'https://{FAR}/a.css'; .b{{font-family:'*/'}}",
    "an import after a part": f".b{{}}<g/>@import 'https://{FAR}/a.css';",
    "an import in a part": f"<tspan>@import 'https://{FAR}/a.css';</tspan>",
    "one split by a character code": f".a{{fill:u&#114;l(https://{FAR}/a)}}",
    "one split by CDATA": f".a{{fill:u<![CDATA[rl(https://{FAR}/a)]]>}}",
}
# whole files: what a profile's cleaner reads as a browser would, or leaves out
FILES = {
    "an entity in a paint": f'<!DOCTYPE svg [<!ENTITY u "url(https://{FAR}/a)">]><svg xmlns="http://www.w3.org/2000/svg"><rect {SHAPE} fill="&u;"/></svg>',
    "an attribute declared": f'<!DOCTYPE svg [<!ATTLIST rect fill CDATA "url(https://{FAR}/a)">]><svg xmlns="http://www.w3.org/2000/svg"><rect {SHAPE}/></svg>',
    "a bracket in what is declared": f'<!DOCTYPE svg [<!ENTITY a "]"><!ATTLIST rect fill CDATA "url(https://{FAR}/a)">]><svg xmlns="http://www.w3.org/2000/svg"><rect {SHAPE}/></svg>',
    "a script by another name": f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:s="http://www.w3.org/2000/svg"><s:script>fetch("https://{FAR}/a")</s:script></svg>',
    "a script in a script": f'<svg xmlns="http://www.w3.org/2000/svg"><scr<script/>ipt>fetch("https://{FAR}/a")</script></svg>',
    "a script around one": f'<svg xmlns="http://www.w3.org/2000/svg"><script><script/>fetch("https://{FAR}/a")</script></svg>',
    "a page's picture in one that names no language": f'<svg><img src="https://{FAR}/a"/><rect {SHAPE}/></svg>',
    "a stylesheet beside it": f'<?xml-stylesheet href="https://{FAR}/a.css"?><svg xmlns="http://www.w3.org/2000/svg"><rect {SHAPE}/></svg>',
    "one that isn't whole": f'<svg><rect {SHAPE} fill=url(https://{FAR}/a)></svg>',
}
KEPT = f'<rect {SHAPE} fill="url(#g)" style="stroke:url( \'#g\' );opacity:0.5"/>'


def digest_clean(text):
    import digest
    return digest.clean_svg(text)


PROFILES = {"a profile's sources": lambda t: digest_clean(t) or "", "a website's logo": lambda t: (website.clean_svg(t.encode()) or b"").decode()}


class Cleaned(unittest.TestCase):
    def drawn(self, text):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "a.svg"), "w") as f:
                f.write(text)
            return hf.svg_inline(hf.Film({"scenes": []}, d), "x", os.path.join(d, "a.svg"))[0]

    def test_nothing_asks_for_anything_outside(self):
        ways = {"a film's illustration": self.drawn, **PROFILES}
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
        for where, clean in PROFILES.items():
            for what, css in STYLES.items():
                with self.subTest(where=where, what=what):
                    got = clean(HEAD + f"<style>{css}</style><rect class='a' {SHAPE}/></svg>")
                    self.assertNotIn(FAR, got)
                    self.assertIn("<rect", got)
            self.assertIn(".a{fill:url(#g)}", clean(HEAD + f"<style>.a{{fill:url(#g)}}</style><rect class='a' {SHAPE}/></svg>"))

    def test_a_whole_file(self):
        for where, clean in PROFILES.items():
            for what, text in FILES.items():
                with self.subTest(where=where, what=what):
                    got = clean(text)
                    self.assertNotIn(FAR, got)
                    self.assertNotIn("script", got)

    def test_only_a_picture_may_be_held_in_it(self):
        """A png, jpeg, gif or webp in a profile's logo stays; anything else held in the file, a page or another SVG, goes."""
        for where, clean in PROFILES.items():
            for kind in ("png", "jpeg", "jpg", "gif", "webp"):
                with self.subTest(where=where, kind=kind):
                    self.assertIn(f"data:image/{kind};base64,AAAA", clean(HEAD + f'<image {SHAPE} href="data:image/{kind};base64,AAAA"/></svg>'))
            for held in ("data:text/html,x", "data:text/html;base64,AAAA", "data:image/svg+xml;base64,AAAA", "data:image/svg+xml,x", "data:application/xml,x", "data:,x"):
                for part in (f'<image {SHAPE} href="{held}"/>', f'<image {SHAPE} xlink:href=" {held}"/>', f'<use href="{held}#a"/>', f'<a href="{held}"><rect {SHAPE}/></a>'):
                    with self.subTest(where=where, part=part):
                        self.assertNotIn("data:", clean(HEAD + part + "</svg>"))

    def test_what_a_logo_keeps(self):
        """Its own parts by link and by url(), a picture held in it, its filters; a page's own <svg> that doesn't say what xlink is."""
        text = (f'<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd"><svg viewBox="0 0 9 9"><filter id="f"><feGaussianBlur stdDeviation="1"/></filter>'
                f'<path id="p" d="M0 0h9v9z" fill="#FF5A1F"/><use xlink:href="#p" filter="url(\'#f\')"/><image {SHAPE} href="data:image/png;base64,iVBORw0KGgo="/></svg>')
        for where, clean in PROFILES.items():
            with self.subTest(where=where):
                got = clean(text)
                for part in ('viewBox="0 0 9 9"', "feGaussianBlur", 'href="#p"', "url('#f')", "data:image/png;base64,iVBORw0KGgo=", "#FF5A1F", 'xmlns="http://www.w3.org/2000/svg"'):
                    self.assertIn(part, got)

    def test_whatever_it_says_it_was_written_in(self):
        for named in ("UTF-8", "utf-16", "ISO-8859-1", "no-such-thing"):
            with self.subTest(named=named):
                got = svgclean.drawing(f'\ufeff<?xml version="1.0" encoding="{named}"?>\n<svg xmlns="http://www.w3.org/2000/svg"><title>Åkes</title><rect {SHAPE}/></svg>')
                self.assertIn("Åkes", got)
        for not_one in ("", "a logo", "<html><body/></html>", "<svg><rect></svg>", "<svg>\x00</svg>"):
            self.assertIsNone(svgclean.drawing(not_one))

    def test_a_films_own_parts_keep_their_names(self):
        """Each scene's ids are its own, and what points at one follows, with quotes or without."""
        got = self.drawn(HEAD + f"""<rect {SHAPE} fill="url(#g)"/><rect {SHAPE} stroke="url('#g')"/><rect {SHAPE} style='mask:url( "#g" )'/><use href="#g"/></svg>""")
        self.assertIn('id="x-g"', got)
        self.assertEqual((got.count("url(#x-g)"), got.count('href="#x-g"')), (3, 1), got)

    def test_it_is_quick(self):
        """However it is written: none of these is read again and again."""
        for what, text in {"styles left open": "<svg>" + "<style>" * 20_000, "names declared": "<!DOCTYPE " * 20_000, "links": HEAD + "<style>" + "url(x " * 40_000 + "</style></svg>",
                           "spaces": HEAD + "<style>url(" + " " * 100_000 + "x</style></svg>", "comments": HEAD + "<style>" + "/*" * 80_000 + "</style></svg>",
                           "parts in parts": '<svg xmlns="http://www.w3.org/2000/svg">' + "<g>" * 20_000 + "</g>" * 20_000 + "</svg>"}.items():
            with self.subTest(what=what):
                began = time.time()
                svgclean.drawing(text)
                self.assertLess(time.time() - began, 2)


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

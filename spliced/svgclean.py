"""An SVG that keeps to itself: whether something written in one (an attribute's value, a stylesheet) asks for anything outside the
file (reaches_out), for everything here that cleans an SVG, and the cleaner itself (drawing) for the logos a profile is made from
(digest.py, website.py). hf.py keeps fewer parts still, in an illustration drawn into a film.

Standard library only.
"""
import re
import xml.etree.ElementTree as ET

SVG_NS, XLINK_NS, XML_NS = "http://www.w3.org/2000/svg", "http://www.w3.org/1999/xlink", "http://www.w3.org/XML/1998/namespace"
# what a drawing is made of. Not here, so never kept: what runs, what holds another document or language, and what writes an
# attribute later (animate, set)
PARTS = set("""svg g defs symbol use switch view a title desc style path rect circle ellipse line polyline polygon image text tspan textpath
    marker mask clippath pattern lineargradient radialgradient stop filter feblend fecolormatrix fecomponenttransfer fecomposite
    feconvolvematrix fediffuselighting fedisplacementmap fedistantlight fedropshadow feflood fefunca fefuncb fefuncg fefuncr
    fegaussianblur feimage femerge femergenode femorphology feoffset fepointlight fespecularlighting fespotlight fetile
    feturbulence""".split())

URL = re.compile(r"url\(\s*['\"]?\s*", re.I)
ASKS = re.compile(r"@import|expression\s*\(|javascript:|(?<![\w-])(?:src|image|(?:-webkit-)?image-set)\(", re.I)
ESCAPE = re.compile(r"\\(?:([0-9a-fA-F]{1,6})(?:\r\n|[ \t\r\n\f])?|(\r\n|[\n\r\f])|(.))", re.S)
PICTURE = re.compile(r"data:image/(png|jpe?g|gif|webp);", re.I)   # a picture held in the file itself


def _char(m):
    if m.group(1):
        n = int(m.group(1), 16)
        return chr(n) if 0 < n < 0x110000 and not 0xD800 <= n < 0xE000 else "\ufffd"
    return m.group(3) or ""


def plain(css, comments=True):
    """The same CSS with its escapes read, as a browser reads it, and without its comments (or with them left in)."""
    return ESCAPE.sub(_char, re.sub(r"/\*.*?(\*/|\Z)", " ", str(css), flags=re.S) if comments else str(css))


def reaches_out(css):
    """Does this value or stylesheet ask for anything but the SVG's own parts (url(#name))? Every url() in it is looked at, with the
    comments left in too: what looks like one may be inside quotes, and then what follows it counts."""
    for text in (str(css), plain(css, comments=False), plain(css)):
        if ASKS.search(text) or any(text[m.end():m.end() + 1] != "#" for m in URL.finditer(text)):
            return True
    return False


def link(v, pictures=True):
    """May a link (href) stay: to a part of the SVG, or a picture held in it?"""
    return v.strip().startswith("#") or pictures and bool(PICTURE.match(v.strip()))


def stylesheet(css):
    """A stylesheet that asks for nothing outside: what does is taken out, and one where that isn't enough is empty."""
    if not reaches_out(css):
        return css
    t = re.sub(r"@import[^;]*;?", "", css, flags=re.I)
    t = re.sub(r"url\(([^()]*)\)", lambda m: m.group(0) if m.group(1).strip(" \t\r\n\f'\"").startswith("#") else "none", t, flags=re.I)
    t = re.sub(r"expression\s*\(|javascript:", "", t, flags=re.I)
    return "" if reaches_out(t) else t


DOCTYPE = re.compile(r"<!DOCTYPE[^>[]*(\[[^\]]*\])?\s*>", re.I)


def drawing(text):
    """An SVG as a drawing and nothing else: its parts (PARTS), with no handler, no link but to its own parts or a picture held in it, and
    no style that asks for anything outside. Read as XML, so what is looked at is what a browser would see. None when it can't be."""
    text = re.sub(r"\A\ufeff?\s*<\?xml\b[^>]*>", "", text)   # (it is text by now, whatever it says it was written in)
    at = text[:100_000].upper().find("<!DOCTYPE")   # (the names it declares aren't kept: a drawing that uses one isn't read)
    m = DOCTYPE.match(text, at) if at >= 0 else None
    if m:
        text = text[:at] + text[m.end():]
    if "xlink:" in text and "xmlns:xlink" not in text:   # (a page's own <svg> may leave it out)
        text = re.sub(r"<svg\b", f'<svg xmlns:xlink="{XLINK_NS}"', text, count=1, flags=re.I)
    try:
        root = ET.fromstring(text.strip().encode())
        home = "{" + SVG_NS + "}" if root.tag.startswith("{") else ""   # (one that names no language is all SVG)
        if root.tag != home + "svg":
            return None
        for parent in list(root.iter()):
            for child in list(parent):
                tag = child.tag if isinstance(child.tag, str) else ""
                if not tag.startswith(home) or tag[len(home):].lower() not in PARTS or parent.tag[len(home):].lower() == "style":
                    parent.remove(child)
        for el in root.iter():
            el.tag = "{" + SVG_NS + "}" + el.tag[len(home):]
            if el.tag.lower().endswith("}style"):
                el.text = stylesheet(el.text or "")
            for k in list(el.attrib):
                space, _, name = k.rpartition("}")
                name, v = name.lower(), el.attrib[k].strip()
                if space[1:] not in ("", XLINK_NS, XML_NS) or name.startswith("on") or name in ("base", "src") \
                        or (not link(v) if name == "href" else reaches_out(v)):
                    del el.attrib[k]
        ET.register_namespace("", SVG_NS)
        ET.register_namespace("xlink", XLINK_NS)
        return ET.tostring(root, encoding="unicode")
    except (ET.ParseError, ValueError, RecursionError):   # (a character XML has no place for; parts within parts without end)
        return None

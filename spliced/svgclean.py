"""Whether something written in an SVG (an attribute's value, a stylesheet) asks for anything outside the file. The one place
that says so, for everything here that cleans an SVG: hf.py (an illustration drawn into a film), digest.py and website.py
(the logos a profile is made from).

Standard library only.
"""
import re

URL = re.compile(r"url\(\s*['\"]?\s*", re.I)
ASKS = re.compile(r"@import|expression\s*\(|javascript:|(?<![\w-])(?:src|image|(?:-webkit-)?image-set)\(", re.I)
ESCAPE = re.compile(r"\\(?:([0-9a-fA-F]{1,6})(?:\r\n|[ \t\r\n\f])?|(\r\n|[\n\r\f])|(.))", re.S)
PICTURE = re.compile(r"data:image/(png|jpe?g|gif|webp);", re.I)   # a picture held in the file itself


def _char(m):
    if m.group(1):
        n = int(m.group(1), 16)
        return chr(n) if 0 < n < 0x110000 and not 0xD800 <= n < 0xE000 else "\ufffd"
    return m.group(3) or ""


def plain(css):
    """The same CSS with its escapes and comments read, as a browser reads it."""
    return ESCAPE.sub(_char, re.sub(r"/\*.*?(\*/|\Z)", " ", str(css), flags=re.S))


def reaches_out(css):
    """Does this value or stylesheet ask for anything but the SVG's own parts (url(#name))? Every url() in it is looked at."""
    for text in (str(css), plain(css)):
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
    t = re.sub(r"url\(\s*['\"]?\s*(?!['\"#\s])[^)]*\)", "none", t, flags=re.I)
    t = re.sub(r"expression\s*\(|javascript:", "", t, flags=re.I)
    return "" if reaches_out(t) else t

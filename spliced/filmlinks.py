"""What a film's links may lead to. A film's folder is given to a program that opens what its page asks for, so this is looked at first:
a link out of the folder leads to what a film is made of (pictures, video, sound, fonts and 3D models, each told by what it holds, or a
page's own code), never to something hidden and never to any other file. A folder linked in is the person's own way of keeping their files,
and is followed: what is in it is held to the same. Beside paths.keep_in, which is about links out of the project and only where those
may not be."""
import os, re

import uploads
from bounds import within
from writefile import LeadsOut

CODE = (".html", ".htm", ".css", ".js", ".mjs")   # a page's own, by the real file's name: what a scene linked in is written in
LITTER = re.compile(r"\._.*|\.DS_Store|\.localized", re.S)   # what a Mac leaves in a folder
PAPERS = re.compile(r"(readme|licen[cs]e|copying|notice|authors|ofl|fontlog)([-._ ][\w-]{0,40})?(\.(txt|md))?", re.I)   # what comes with a font or a picture set
OUTPUT = ("renders", "exports")   # a film's own: a person may keep them on another disk, each video with the file Spliced writes beside it
FONTS = (b"wOFF", b"wOF2", b"OTTO", b"ttcf", b"\0\1\0\0")


class NotFilm(LeadsOut):
    """A film holds a link to something a film isn't made of: which one, in a sentence."""

    def __init__(self, name):
        OSError.__init__(self, f"{name} leads out of the film's folder to something a film can't use, so nothing was started. A film's links may lead to "
                               "pictures, video, sound, fonts, 3D models and web pages. Put a file of that kind in its place, or take the link out, then try again.")


def media(head):
    """Do a file's first bytes say it is a picture, a video, a sound, a font or a 3D model?"""
    return bool(uploads.looks_like(head) or head.startswith((*FONTS, b"glTF", b"OggS", b"ID3", b"fLaC", b"caff"))
                or head[:4] == b"RIFF" and head[8:12] == b"WAVE" or head[:4] == b"FORM" and head[8:12] in (b"AIFF", b"AIFC")
                or len(head) > 2 and head[0] == 0xFF and head[1] in (0xFB, 0xFA, 0xF3, 0xF2, 0xE3, 0xE2, 0xF1, 0xF9))   # (MP3 and AAC with no tag before them)


def hidden(real, home):
    """Is there a dot name on the way to this file, from the folder it shares with the film?"""
    return any(x.startswith(".") for x in os.path.relpath(real, os.path.commonpath([real, home])).split(os.sep) if x not in (".", ".."))


def usable(real, home, output=False):
    """May a film in `home` be given this file, by its real path? One of its own, always. output: it is in the film's renders."""
    if within(real, home) or not os.path.isfile(real):
        return True
    if hidden(real, home):
        return False
    name = os.path.basename(real)
    if name.lower().endswith(CODE) or PAPERS.fullmatch(name):
        return True
    if output and (name == "manifest.json" or name.endswith(".json") and any(os.path.isfile(real[:-5] + x) for x in (".mp4", ".mov", ".webm", ".gif"))):
        return True
    try:
        with open(real, "rb") as f:
            head = f.read(65536)
    except OSError:   # (nor can the program it would be given to)
        return True
    return not head or media(head)


def look(folder):
    """Before a program is started in a film's folder: NotFilm for the first link in it that leads to what a film can't use."""
    home = os.path.realpath(folder)
    todo, seen = [("", home)], set()
    while todo:
        named, top = todo.pop()
        if top in seen:
            continue
        seen.add(top)
        for at, dirs, files in os.walk(top):
            own = within(at, home)
            for n in sorted(dirs + files):
                p = os.path.join(at, n)
                link = os.path.islink(p)
                if not link and (own or LITTER.fullmatch(n)):
                    continue
                real = os.path.realpath(p)
                if within(real, home):
                    continue
                name = os.path.normpath(os.path.join(named, os.path.relpath(p, top)))
                if os.path.isdir(real):
                    if hidden(real, home):
                        raise NotFilm(name)
                    if link:
                        todo.append((name, real))
                elif not usable(real, home, name.split(os.sep)[0] in OUTPUT):
                    raise NotFilm(name)

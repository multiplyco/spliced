"""What ffmpeg and ffprobe may read. Each is a whole set of readers, and picks one by a file's name as well as by what it holds, so every
place that hands them a file says which kinds it is for: `*reads.only(path, ...)`, before the file. `holds` tells a file by its first bytes,
for who wants to say no before anything is started. Standard library only."""
import os, re

FILM = "mov,matroska,avi,mpeg,mpegts,flv,asf,ogg,mxf,dv,gif"   # (ffmpeg's names for them. None of these opens another file)
SOUND = "mp3,wav,w64,aac,ogg,flac,aiff,mov,matroska,caf,ac3,eac3,amr,au,wv"
PICTURE = "png_pipe,jpeg_pipe,webp_pipe,bmp_pipe,tiff_pipe,exr_pipe,svg_pipe,apng"

PICTURES = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"II*\0", b"MM\0*", b"\x76\x2f\x31\x01")
FILMS = (b"\x1aE\xdf\xa3", b"\x30\x26\xb2\x75", b"\0\0\x01\xba", b"\x06\x0e\x2b\x34", b"FLV\x01", b"GIF87a", b"GIF89a",
         b"\x1f\x07\x00\x3f", b"\x1f\x07\x00\xbf")   # WebM, WMV, MPEG, MXF, Flash, GIF, DV
SOUNDS = (b"OggS", b"fLaC", b"caff", b"ID3", b"riff", b"\x0b\x77", b"\x77\x0b", b"#!AMR", b".snd", b"wvpk")


def holds(path):
    """What a file's first bytes say it holds: "film", "picture", "drawing" (an SVG), "sound", or None. A link is told by what it leads to."""
    try:
        with open(path, "rb") as f:
            head = f.read(400)
    except OSError:
        return None
    four, kind = head[:4], head[8:12]
    if head[4:8] == b"ftyp":
        return "picture" if kind in (b"avif", b"avis", b"mif1", b"msf1", b"heic", b"heix") else "film"
    if head.startswith(PICTURES) or four == b"RIFF" and kind == b"WEBP" or head[:2] == b"BM" and head[6:10] == b"\0\0\0\0":
        return "picture"
    if four == b"OggS" and b"theora" in head:
        return "film"
    if head.startswith(FILMS) or head[4:8] in (b"moov", b"mdat", b"wide", b"free", b"skip", b"pnot", b"uuid") or four == b"RIFF" and kind == b"AVI ":
        return "film"
    if any(len(head) > at + 2 * step and head[at] == head[at + step] == head[at + 2 * step] == 0x47 for at, step in ((0, 188), (4, 192))):
        # (a stream: .ts, and a camera's .mts, whose packets have four bytes more in front)
        return "film"
    if head.startswith(SOUNDS) or four in (b"RIFF", b"RF64") and kind == b"WAVE" or four == b"FORM" and kind in (b"AIFF", b"AIFC") \
            or len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0:
        return "sound"
    text = head.lstrip(b"\xef\xbb\xbf \t\r\n")
    return "drawing" if text.startswith(b"<") and re.search(rb"<svg[\s>]", text) else None


def renamed(path):
    """Is this a link to a file that is hidden, or of another kind by its own name? What an AI brings in goes by the file's real name."""
    def end(name):
        return os.path.splitext(name)[1].lower().replace(".jpeg", ".jpg")
    was, is_ = os.path.basename(os.path.abspath(path)), os.path.basename(os.path.realpath(path))
    return is_ != was and (is_.startswith(".") or end(is_) != end(was))


def only(path, *kinds):
    """The arguments that hold ffmpeg or ffprobe to these kinds of file (FILM, SOUND, PICTURE), to go before this one. `image2` goes by a
    name alone, so it is there only for a file that holds a picture, and never for a name it would take for a row of files."""
    named = PICTURE in kinds and holds(path) in ("picture", "drawing") and not re.search(r"%[\d*?\[\]{}d]", str(path))
    return ["-protocol_whitelist", "file", "-format_whitelist", ",".join([*kinds, *(["image2"] if named else [])])]

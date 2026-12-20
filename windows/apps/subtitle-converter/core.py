"""Convert subtitles between SRT (SubRip, used by most players and TVs) and WebVTT
(.vtt, used by web players, YouTube uploads and HTML5 video).

SRT -> VTT: adds the WEBVTT header, writes times with a dot (00:00:01.000), escapes a bare
& and < as the VTT format requires, and drops formatting VTT cannot show (<font> tags and
{\\an8}-style codes, though top and middle positions become a VTT line setting).
Bold, italic and underline are kept.
VTT -> SRT: drops the header, NOTE, STYLE and REGION blocks and cue settings
(align:, position:), removes VTT-only tags (<c.yellow>, <v Speaker>, karaoke times) but keeps
<b>, <i>, <u>, turns &amp; and friends back into characters, and numbers the subtitles.
"""
from __future__ import annotations

import html
import re

from smallapps_win.spec import fail

ENCODINGS = {
    "Windows Urdu / Arabic (1256)": "cp1256",
    "Windows Western European (1252)": "cp1252",
    "Windows Cyrillic (1251)": "cp1251",
    "Windows Turkish (1254)": "cp1254",
}
TARGETS = ["Automatic (SRT → VTT, VTT → SRT)", "VTT (WebVTT)", "SRT (SubRip, UTF-8)"]
MAX_MS = (99 * 3600 + 59 * 60 + 59) * 1000 + 999
SRT_TIME = r"(\d{1,3}):(\d{1,2}):(\d{1,2})[,.](\d{1,3})"
SRT_TIMING = re.compile(rf"^\s*{SRT_TIME}\s*-->\s*{SRT_TIME}")
VTT_TIME = r"(?:(\d{1,3}):)?(\d{2}):(\d{2})\.(\d{3})"
VTT_TIMING = re.compile(rf"^\s*{VTT_TIME}\s+-->\s+{VTT_TIME}(?:\s|$)")
KEEP_TAG = re.compile(r"<(/?)([biu])(?:\.[^\s>]*)?(?:\s[^>]*)?>", re.I)
ANY_TAG = re.compile(r"</?[^>]*>")


def decode(data: bytes, fallback: str = "cp1256") -> tuple[str, str]:
    """(text, encoding used). UTF-8 and UTF-16 are recognised; anything else uses the fallback."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16"), "UTF-16"
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    try:
        return data.decode("utf-8"), "UTF-8"
    except UnicodeDecodeError:
        return data.decode(fallback, errors="replace"), fallback.upper()


def ms(h, m, s, frac) -> int:
    return ((int(h or 0) * 60 + int(m)) * 60 + int(s)) * 1000 + int(frac.ljust(3, "0"))


def fmt(t: int, sep: str) -> str:
    h, rest = divmod(t, 3_600_000)
    m, rest = divmod(rest, 60_000)
    s, f = divmod(rest, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{f:03d}"


def _blocks(text: str) -> list[list[str]]:
    text = text.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")
    return [b.split("\n") for b in re.split(r"\n[ \t]*\n", text.strip("\n")) if b.strip()]


def parse_srt(text: str) -> list[tuple[int, int, list[str]]]:
    cues: list[tuple[int, int, list[str]]] = []
    for lines in _blocks(text):
        k = next((i for i, ln in enumerate(lines[:3]) if SRT_TIMING.match(ln)), None)
        if k is None:
            if cues:  # a blank line inside a subtitle's text
                cues[-1][2].extend([""] + lines)
            continue
        g = SRT_TIMING.match(lines[k]).groups()
        cues.append((ms(*g[0:4]), ms(*g[4:8]), lines[k + 1:]))
    if not cues:
        fail("No subtitles found. Is this an SRT file (lines like 00:00:01,000 --> 00:00:03,000)?")
    return cues


def parse_vtt(text: str) -> list[tuple[int, int, list[str]]]:
    blocks = _blocks(text)
    if not blocks or not re.match(r"WEBVTT(?:[ \t]|$)", blocks[0][0]):
        fail("Not a WebVTT file: it must start with the word WEBVTT.")
    cues = []
    for lines in blocks[1:]:  # the first block is the header (WEBVTT and optional metadata)
        if re.match(r"(NOTE|STYLE|REGION)(?:[ \t]|$)", lines[0]):
            continue
        k = next((i for i, ln in enumerate(lines[:2]) if VTT_TIMING.match(ln)), None)
        if k is None:
            continue
        g = VTT_TIMING.match(lines[k]).groups()
        cues.append((ms(*g[0:4]), ms(*g[4:8]), lines[k + 1:]))
    if not cues:
        fail("No subtitles found in this WebVTT file.")
    return cues


def text_to_vtt(line: str) -> str:
    line = re.sub(r"\{\\[^}]*\}", "", line)                   # {\an8} position codes
    line = re.sub(r"</?font[^>]*>", "", line, flags=re.I)     # <font color=...> is not VTT
    line = re.sub(r"&(?!(?:amp|lt|gt|nbsp|lrm|rlm|#\d+|#x[0-9a-fA-F]+);)", "&amp;", line)
    return re.sub(r"<(?!/?[biu]>)", "&lt;", line, flags=re.I)


def text_to_srt(line: str) -> str:
    line = KEEP_TAG.sub(lambda m: f"\x00{m.group(1)}{m.group(2).lower()}\x01", line)
    line = ANY_TAG.sub("", line)
    line = line.replace("\x00", "<").replace("\x01", ">")
    return html.unescape(line)


def check(cues) -> None:
    for start, end, _ in cues:
        if start > MAX_MS or end > MAX_MS:
            fail("A subtitle is later than 99:59:59, the longest time an SRT file can hold.")


def vtt_line_setting(lines: list[str]) -> str:
    """SRT {\\an7}-{\\an9} (top) and {\\an4}-{\\an6} (middle) position codes as a VTT line setting."""
    m = re.search(r"\{\\an([1-9])\}", " ".join(lines))
    if not m:
        return ""
    return {"7": " line:0", "8": " line:0", "9": " line:0", "4": " line:50%", "5": " line:50%",
            "6": " line:50%"}.get(m.group(1), "")


def to_vtt(cues) -> str:
    check(cues)
    out = ["WEBVTT", ""]
    for start, end, lines in cues:
        body = [text_to_vtt(ln) for ln in lines if ln.strip()]  # a blank line would end the cue in VTT
        body = [ln for ln in body if ln.strip()]
        out += [f"{fmt(start, '.')} --> {fmt(end, '.')}{vtt_line_setting(lines)}"] + body + [""]
    return "\n".join(out)


def to_srt(cues) -> str:
    check(cues)
    out = []
    for n, (start, end, lines) in enumerate(cues, 1):
        body = [text_to_srt(ln) for ln in lines]
        body = [ln for ln in body if ln.strip()]
        out += [str(n), f"{fmt(start, ',')} --> {fmt(end, ',')}"] + body + [""]
    return "\r\n".join(out)


def convert(text: str, source: str, target: str) -> tuple[str, int]:
    """source/target: 'srt' or 'vtt'. Returns (new text, number of subtitles)."""
    cues = parse_vtt(text) if source == "vtt" else parse_srt(text)
    return (to_vtt(cues) if target == "vtt" else to_srt(cues)), len(cues)

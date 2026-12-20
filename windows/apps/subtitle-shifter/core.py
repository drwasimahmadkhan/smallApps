"""Shift and stretch the timing of SRT subtitle files.

Times are handled as whole milliseconds, so nothing drifts from rounding. The text of each
subtitle is copied byte for byte: files in UTF-8 (with or without BOM), UTF-16, or an old
8-bit code page such as Windows-1256 (Urdu/Arabic) come out in the same encoding.
"""
from __future__ import annotations

import re

from smallapps_win.spec import fail

MAX_MS = (99 * 3600 + 59 * 60 + 59) * 1000 + 999  # 99:59:59,999, the largest SRT time
MAX_SHIFT_MS = 24 * 3600 * 1000
TIME = r"(\d{1,3}):(\d{1,2}):(\d{1,2})[,.](\d{1,3})"
TIMING = re.compile(rf"^\s*{TIME}\s*-->\s*{TIME}(.*)$")
FPS = {
    "No frame rate change": None,
    "23.976 → 25 fps (sync a film rip to a PAL video)": (23.976, 25),
    "25 → 23.976 fps": (25, 23.976),
    "24 → 25 fps": (24, 25),
    "25 → 24 fps": (25, 24),
    "23.976 → 24 fps": (23.976, 24),
    "24 → 23.976 fps": (24, 23.976),
    "29.97 → 25 fps": (29.97, 25),
    "25 → 29.97 fps": (25, 29.97),
}


def parse_shift(text: str) -> int:
    """'2.5', '-1.2', '+0,300', '1:02.5', '-0:01:30' -> milliseconds."""
    s = (text or "").strip().replace(" ", "")
    if not s:
        fail("Enter how much to shift, for example 2.5 (later) or -1.2 (earlier).")
    m = re.fullmatch(r"([+-]?)(?:(\d+):)?(?:(\d+):)?(\d+)(?:[.,](\d{1,3}))?", s)
    if not m:
        fail(f'"{text}" is not a time. Use seconds like 2.5 or -1.2, or minutes like 1:30.')
    sign, a, b, sec, frac = m.groups()
    if b is not None:
        h, mi = int(a), int(b)
    else:
        h, mi = 0, int(a) if a is not None else 0
    if (a is not None or b is not None) and int(sec) >= 60:
        fail(f'"{text}": seconds must be below 60 when minutes are given.')
    ms = ((h * 60 + mi) * 60 + int(sec)) * 1000 + int((frac or "0").ljust(3, "0"))
    if ms > MAX_SHIFT_MS:
        fail("The shift can be at most 24 hours.")
    return -ms if sign == "-" else ms


def to_ms(h, m, s, ms) -> int:
    return ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int(ms.ljust(3, "0"))


def fmt(ms: int) -> str:
    h, rest = divmod(ms, 3_600_000)
    m, rest = divmod(rest, 60_000)
    s, ms = divmod(rest, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def decode(data: bytes) -> tuple[str, str]:
    """(text, encoding to write back with). Unknown 8-bit text is kept byte for byte via latin-1."""
    if data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"):
        return data.decode("utf-16"), "utf-16"
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8", errors="surrogateescape"), "utf-8-sig"
    try:
        return data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return data.decode("latin-1"), "latin-1"


def encode(text: str, encoding: str) -> bytes:
    if encoding == "utf-8-sig":
        return b"\xef\xbb\xbf" + text.encode("utf-8", errors="surrogateescape")
    return text.encode(encoding)


def shift_srt(text: str, shift_ms: int, from_number: int = 1, ratio: float = 1.0) -> tuple[str, dict]:
    """New SRT text and a report. Each time t from subtitle number `from_number` on becomes
    round(t * ratio) + shift. Subtitles that end at or before 0 are removed; one that starts
    before 0 starts at 0. The rest are renumbered 1, 2, 3..."""
    if "\r" in text and "\n" not in text:  # old Mac files end lines with CR only
        text = text.replace("\r", "\n")
        nl = "\r"
    else:
        nl = "\r\n" if "\r\n" in text else "\n"
    blocks = [b for b in re.split(r"\r?\n[ \t]*\r?\n", text.strip("\r\n﻿")) if b.strip()]
    out, report = [], {"cues": 0, "shifted": 0, "removed": 0, "clipped": 0, "first": None, "last": None}
    number, attach = 0, False
    for raw in blocks:
        lines = raw.splitlines()
        k = next((i for i, ln in enumerate(lines[:3]) if TIMING.match(ln)), None)
        if k is None:
            if attach:  # a blank line inside a subtitle's text: keep the text with that subtitle
                out[-1] += nl + nl + raw
            continue
        m = TIMING.match(lines[k])
        g = m.groups()
        start, end, extra = to_ms(*g[0:4]), to_ms(*g[4:8]), g[8]
        report["cues"] += 1
        # the subtitle's own number when the file has one, else its position
        own = lines[k - 1].strip() if k > 0 else ""
        num = int(own) if own.isdigit() else report["cues"]
        if num >= from_number:
            start = int(start * ratio + 0.5) + shift_ms
            end = int(end * ratio + 0.5) + shift_ms
            report["shifted"] += 1
            if end <= 0:
                report["removed"] += 1
                attach = False
                continue
            if start < 0:
                start = 0
                report["clipped"] += 1
        if end > MAX_MS or start > MAX_MS:
            fail("The shift would push subtitles past 99:59:59, the longest time an SRT file can hold.")
        number += 1
        attach = True
        body = lines[k + 1:]
        out.append(nl.join([str(number), f"{fmt(start)} --> {fmt(end)}{extra.rstrip()}"] + body))
        report["first"] = start if report["first"] is None else report["first"]
        report["last"] = end
    if report["cues"] == 0:
        fail("No subtitles found. Is this an SRT file (lines like 00:00:01,000 --> 00:00:03,000)?")
    return (nl + nl).join(out) + nl, report

"""Screenshot to Code Notes core: turn a screenshot of an error or of code into a bug-report note in Markdown,
with numbered boxes drawn on a copy of the screenshot and the text in it read back into a code block.

  * Boxes: one per line as "x, y, width, height: what is wrong", in pixels of the screenshot (Paint shows the
    pointer position and selection size at the bottom of its window). Each box is drawn in red on a COPY of the
    screenshot with its number, and listed under the same number in the note. The screenshot itself is never
    changed.
  * Text: read with the OCR built into Windows 10 and 11 (Windows.Media.Ocr), in the language you name or your
    Windows display language. OCR keeps no spaces at the start of a line, so the app puts indentation back from
    where each line starts on the picture (in steps of 2 spaces, from the width of the letters), and keeps blank
    lines where the picture has a gap. It is an estimate: check it against the screenshot, as OCR can also
    misread 0/O, 1/l and quote marks. When the language pack is missing, the note says how to add it.
  * The note gets a title, your steps, expected and actual result, the boxes, the code block (```python,
    ```java ... guessed from the text, or the language you choose) and the screenshot's size and date. It is
    saved next to the screenshot (or where you choose) and never replaces a file.
"""
from __future__ import annotations

import base64
import json
import re
import statistics
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from smallapps_win.files import output_file, split_paths, unique_path, write_error_message
from smallapps_win.images import IMAGE_EXT, flatten, open_image, save_image
from smallapps_win.spec import InputError, Result, fail

LANGUAGES = ["Guess from the text", "text", "python", "javascript", "typescript", "java", "csharp", "cpp", "php",
             "sql", "json", "html", "css", "powershell", "bash", "kotlin", "dart"]
MAX_BOXES = 20
MAX_SIDE = 4000          # the OCR copy's longest side (Windows OCR takes up to 10,000 pixels)
RED = (220, 38, 38)


@dataclass
class Box:
    x: int
    y: int
    w: int
    h: int
    label: str


# ---------- boxes ----------

def parse_boxes(text, width: int, height: int) -> list[Box]:
    """'120, 40, 300, 60: wrong total' per line -> boxes that fit inside the picture."""
    out = []
    for n, line in enumerate(str(text or "").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        m = re.fullmatch(r"(\d+)\s*[, ]\s*(\d+)\s*[, ]\s*(\d+)\s*[, x×]\s*(\d+)\s*(?::\s*(.*))?", line)
        if not m:
            fail(f"Box line {n} (\"{line[:40]}\") should look like: 120, 40, 300, 60: what is wrong "
                 "(left, top, width, height in pixels).")
        x, y, w, h = (int(m.group(i)) for i in range(1, 5))
        label = " ".join((m.group(5) or "").split())
        if w < 4 or h < 4:
            fail(f"Box line {n}: the box must be at least 4 pixels wide and high.")
        if x + w > width or y + h > height:
            fail(f"Box line {n} goes outside the screenshot, which is {width} × {height} pixels "
                 f"(the box ends at {x + w}, {y + h}).")
        if len(label) > 120:
            fail(f"Box line {n}: keep the note under 120 characters.")
        out.append(Box(x, y, w, h, label))
    if len(out) > MAX_BOXES:
        fail(f"Mark at most {MAX_BOXES} boxes.")
    return out


def annotate(img, boxes: list[Box]):
    """A copy of the picture with each box drawn in red and numbered in its top-left corner."""
    from PIL import ImageDraw, ImageFont

    out = flatten(img).copy()
    if not boxes:
        return out
    d = ImageDraw.Draw(out)
    line = max(2, round(min(out.size) / 300))
    size = max(12, round(min(out.size) / 40))
    try:
        font = ImageFont.load_default(size=size)
    except TypeError:            # an older Pillow without sizes
        font = ImageFont.load_default()
    for i, b in enumerate(boxes, 1):
        d.rectangle([b.x, b.y, b.x + b.w - 1, b.y + b.h - 1], outline=RED, width=line)
        tag = str(i)
        l, t, r, bt = d.textbbox((0, 0), tag, font=font)
        pad = max(2, size // 5)
        tw, th = r - l + 2 * pad, bt - t + 2 * pad
        tx = min(max(0, b.x), out.width - tw)
        ty = b.y - th if b.y - th >= 0 else min(b.y + line, out.height - th)
        d.rectangle([tx, ty, tx + tw - 1, ty + th - 1], fill=RED)
        d.text((tx + pad - l, ty + pad - t), tag, fill=(255, 255, 255), font=font)
    return out


# ---------- OCR ----------

OCR_SCRIPT = r"""$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$job = ConvertFrom-Json ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('__JOB__')))
function Deepest($e) { while ($e.InnerException) { $e = $e.InnerException }; return ($e.Message -replace '\s+', ' ') }
try {
  Add-Type -AssemblyName System.Runtime.WindowsRuntime
  $null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
  $null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
  $null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime]
  $null = [Windows.Graphics.Imaging.SoftwareBitmap, Windows.Foundation, ContentType = WindowsRuntime]
  $null = [Windows.Globalization.Language, Windows.Foundation, ContentType = WindowsRuntime]
  $asOp = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
} catch { Write-Output ("NOWINRT`t" + (Deepest $_.Exception)); exit 3 }
function Await($op, [Type]$type) { $t = $asOp.MakeGenericMethod($type).Invoke($null, @($op)); $null = $t.Wait(-1); $t.Result }
$langs = (@([Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages | ForEach-Object { $_.LanguageTag }) -join ', ')
if ([string]$job.lang) {
  $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new([string]$job.lang))
} else {
  $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
}
if ($engine -eq $null) { Write-Output ("NOLANG`t" + $langs); exit 4 }
try {
  $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync([string]$job.path)) ([Windows.Storage.StorageFile])
  $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
  $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
  $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
  $result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
  $stream.Dispose()
} catch { Write-Output ("ERR`t" + (Deepest $_.Exception)); exit 5 }
$out = @{ lang = [string]$engine.RecognizerLanguage.LanguageTag; lines = @($result.Lines | ForEach-Object {
  @{ words = @($_.Words | ForEach-Object { @{ t = $_.Text; x = $_.BoundingRect.X; y = $_.BoundingRect.Y;
                                              w = $_.BoundingRect.Width; h = $_.BoundingRect.Height } }) } }) }
Write-Output ("JSON`t" + (ConvertTo-Json -Compress -Depth 8 -InputObject $out))
"""


def ocr_script(png: Path, lang: str) -> str:
    """PowerShell that reads the text in a PNG with Windows OCR. The path and language travel as base64 JSON."""
    data = base64.b64encode(json.dumps({"path": str(png), "lang": lang}, ensure_ascii=True).encode()).decode("ascii")
    return OCR_SCRIPT.replace("__JOB__", data)


def ocr_language(value) -> str:
    t = str(value or "").strip()
    if t and not re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*", t):
        fail(f"\"{t}\" is not a language tag. Use one like en-US, en-GB or ur (or leave it empty).")
    return t


def parse_ocr(text: str) -> tuple[str, list[list[dict]]]:
    """OCR script output -> (language used, lines of words {t, x, y, w, h})."""
    for line in (text or "").replace("\r", "").split("\n"):
        p = line.split("\t", 1)
        if p[0] == "NOWINRT":
            fail("This PC has no Windows OCR (Windows.Media.Ocr, part of Windows 10 and 11). Untick 'Read the "
                 "text' to make the note without it.")
        if p[0] == "NOLANG":
            have = p[1].strip() if len(p) > 1 else ""
            fail("Windows has no OCR for that language. Add it in Settings > Time & language > Language "
                 "(the language's 'Optical character recognition' part)."
                 + (f" OCR is installed for: {have}." if have else " No OCR language is installed."))
        if p[0] == "ERR":
            fail("Windows could not read the picture: " + (p[1][:200] if len(p) > 1 else "no reason given"))
        if p[0] == "JSON" and len(p) > 1:
            try:
                data = json.loads(p[1])
                lines = [[{"t": str(w["t"]), "x": float(w["x"]), "y": float(w["y"]), "w": float(w["w"]),
                           "h": float(w["h"])} for w in (ln.get("words") or [])] for ln in (data.get("lines") or [])]
            except (ValueError, KeyError, TypeError, AttributeError):
                fail("Windows OCR gave an answer the app could not read.")
            return str(data.get("lang") or ""), [ln for ln in lines if ln]
    fail("Windows OCR gave no answer.")
    return "", []


def tidy(lines: list[list[dict]]) -> list[str]:
    """Lines of text with the indentation and blank lines the picture shows, estimated from where each line
    starts: (left edge - leftmost edge) / letter width, rounded to steps of 2 spaces."""
    if not lines:
        return []
    widths = [w["w"] / len(w["t"]) for ln in lines for w in ln if len(w["t"]) >= 2]
    char = statistics.median(widths) if widths else 1.0
    heights = [max(w["h"] for w in ln) for ln in lines]
    line_h = statistics.median(heights) or 1.0
    left0 = min(min(w["x"] for w in ln) for ln in lines)
    out, prev_bottom = [], None
    for ln in lines:
        top = min(w["y"] for w in ln)
        if prev_bottom is not None and top - prev_bottom > 0.9 * line_h:
            out.append("")                            # a gap of about a whole line on the picture
        prev_bottom = max(w["y"] + w["h"] for w in ln)
        cols = (min(w["x"] for w in ln) - left0) / char if char > 0 else 0
        indent = min(40, 2 * round(cols / 2))
        out.append(" " * indent + " ".join(w["t"] for w in sorted(ln, key=lambda w: w["x"])))
    return out


_GUESSES = [
    ("python", r"Traceback \(most recent call last\)|^\s*def \w+\(.*\):|^\s*(from \w[\w.]* )?import \w|"
               r"File \".*\", line \d+|^\s*elif |self\.\w+"),
    ("java", r"Exception in thread|\bat [\w$.]+\([\w$]+\.java:\d+\)|public (static )?(class|void)|System\.out\."),
    ("csharp", r"\bat [\w.]+ in .*\.cs:line \d+|using System|Console\.Write|System\.\w*Exception|namespace \w"),
    ("powershell", r"^PS [A-Z]:\\|\$env:|\b(Get|Set|New|Remove)-[A-Z]\w+|CategoryInfo"),
    ("sql", r"\bSELECT\b.+\bFROM\b|\bINSERT INTO\b|\bCREATE TABLE\b|\bORA-\d{5}|\bSQLSTATE\b"),
    ("javascript", r"\bconst \w+ =|\bfunction \w*\(|=>|console\.log|Uncaught \w*Error|at .*\.js:\d+:\d+|require\("),
    ("php", r"<\?php|\$\w+->\w+|PHP (Fatal|Parse|Warning)"),
    ("html", r"</?(html|div|span|body|head)\b"),
    ("json", r"^\s*[\[{]\s*\"\w+\"\s*:"),
]


def guess_language(text: str) -> str:
    for lang, pattern in _GUESSES:
        if re.search(pattern, text, re.MULTILINE):
            return lang
    return "text"


def fence_for(text: str) -> str:
    """A code fence longer than any run of backticks in the text (``` normally)."""
    longest = max((len(m) for m in re.findall(r"`+", text)), default=0)
    return "`" * max(3, longest + 1)


# ---------- the note ----------

def clean_field(value, label: str, limit: int) -> str:
    t = str(value or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if len(t) > limit:
        fail(f"{label} is too long (at most {limit:,} characters).")
    return t


def note_markdown(title: str, image_name: str, shot: Path, size: tuple[int, int], taken: datetime, boxes: list[Box],
                  fields: dict[str, str], code: list[str] | None, lang: str, ocr_lang: str, now: datetime,
                  system: str) -> str:
    md = [f"# {title}", "", f"![Screenshot]({image_name.replace(' ', '%20')})", ""]
    if boxes:
        md += ["## Marked on the screenshot", ""]
        md += [f"{i}. {b.label or '(no note)'} — at {b.x}, {b.y}, {b.w} × {b.h} px" for i, b in enumerate(boxes, 1)]
        md.append("")
    for head, key in (("Steps to reproduce", "steps"), ("Expected", "expected"), ("Actual", "actual")):
        if fields.get(key):
            md += [f"## {head}", "", fields[key], ""]
    if code is not None:
        body = "\n".join(code).rstrip()
        f = fence_for(body)
        md += ["## Text in the screenshot", "", f + lang, body if body else "(no text was found)", f, "",
               f"_Read by Windows OCR ({ocr_lang or 'display language'}); indentation is estimated. Check it "
               "against the screenshot: OCR can misread 0/O, 1/l/I and quote marks._", ""]
    md += ["## Details", "", f"- Screenshot: {shot.name}, {size[0]} × {size[1]} px, taken {taken:%Y-%m-%d %H:%M}",
           f"- System: {system}" if system else "- System: (not recorded)", f"- Note written: {now:%Y-%m-%d %H:%M}", ""]
    return "\n".join(md)


def run(v: dict, now: datetime, ocr: Callable[[Path, str], str] | None, system: str = "") -> Result:
    """ocr(png path, language) -> the OCR script's output; None when OCR cannot run here."""
    shot = split_paths(v.get("image", ""), "screenshot", suffixes=IMAGE_EXT)
    if len(shot) != 1:
        fail("Choose one screenshot.")
    shot = shot[0]
    title = " ".join(str(v.get("title") or "").split())
    if not title:
        fail("Type a title for the bug, like 'Total is wrong on the invoice page'.")
    if len(title) > 150:
        fail("Keep the title under 150 characters.")
    fields = {k: clean_field(v.get(k), label, 5000) for k, label in
              (("steps", "Steps to reproduce"), ("expected", "Expected"), ("actual", "Actual"))}
    want_lang = v.get("lang") or LANGUAGES[0]
    if want_lang not in LANGUAGES:
        fail("Choose the language of the code block.")
    lang_tag = ocr_language(v.get("ocr_lang"))
    try:
        img = open_image(shot, upright=False)
    except ValueError as e:
        fail(f"{shot.name} cannot be used: {e}.")
    boxes = parse_boxes(v.get("boxes"), img.width, img.height)
    note_path = output_file(v.get("out", ""), shot.with_name(f"{shot.stem} bug note.md"), ".md")
    picture = unique_path(note_path.with_suffix(".png"))
    code, used_lang, ocr_lang = None, "text", ""
    if v.get("read_text", True):
        if ocr is None:
            fail("Reading the text uses the OCR built into Windows, so it works on Windows only. Untick 'Read the "
                 "text' to make the note without it.")
        base = flatten(img)
        scale = 2.0 if max(base.size) * 2 <= MAX_SIDE and base.width < 1600 else min(1.0, MAX_SIDE / max(base.size))
        copy = base.resize((max(1, round(base.width * scale)), max(1, round(base.height * scale)))) \
            if scale != 1.0 else base
        tmp = unique_path(note_path.with_name(f".{note_path.stem}.ocr.png"))
        try:
            save_image(copy, tmp, icc_profile=b"", dpi=())
            ocr_lang, lines = parse_ocr(ocr(tmp, lang_tag))
        finally:
            try:
                tmp.unlink()
            except OSError:
                pass
        code = tidy(lines)
        used_lang = guess_language("\n".join(code)) if want_lang == LANGUAGES[0] else want_lang
    try:
        taken = datetime.fromtimestamp(shot.stat().st_mtime)
    except (OSError, ValueError, OverflowError):
        taken = now
    save_image(annotate(img, boxes), picture, icc_profile=b"")
    text = note_markdown(title, picture.name, shot, img.size, taken, boxes, fields, code, used_lang, ocr_lang, now,
                         system)
    try:
        with open(note_path, "x", encoding="utf-8", newline="\n") as f:
            f.write(text)
    except OSError as e:
        try:
            picture.unlink()
        except OSError:
            pass
        if isinstance(e, FileExistsError):
            fail(f"{note_path.name} appeared while the note was being made; nothing was replaced. Run again.")
        fail(write_error_message(note_path, e))
    items = [("Note saved", str(note_path)), ("Marked copy", picture.name), ("Boxes", str(len(boxes))),
             ("Text lines read", "not read" if code is None else str(sum(1 for c in code if c.strip())))]
    if code is not None:
        items.append(("Code block", used_lang))
    rows = [[i, b.label or "(no note)", f"{b.x}, {b.y}", f"{b.w} × {b.h}"] for i, b in enumerate(boxes, 1)]
    return Result(items=items, text=text, columns=["#", "Note", "Left, top", "Size"] if rows else [], rows=rows,
                  note="Paste the note into GitHub, Jira or an e-mail and attach the marked copy. The screenshot "
                       "itself was not changed.")

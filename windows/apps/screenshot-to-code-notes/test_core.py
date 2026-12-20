import json
from datetime import datetime
from pathlib import Path

import pytest
from PIL import Image

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
NOW = datetime(2026, 12, 17, 18, 45)


def W(t, x, y, w, h=14):
    return {"t": t, "x": x, "y": y, "w": w, "h": h}


# three lines of code as Windows OCR reports them: words with boxes, no leading spaces; letters are 8 px wide
LINES = [[W("def", 10, 10, 24), W("total(items):", 42, 10, 104)],
         [W("return", 42, 30, 48), W("sum(items)", 98, 30, 80)],
         [W("print(total([1,", 10, 70, 120), W("2]))", 138, 70, 32)]]
OCR_OUT = "JSON\t" + json.dumps({"lang": "en-US", "lines": [{"words": ln} for ln in LINES]}) + "\r\n"


def test_boxes_are_read_and_checked_against_the_picture():
    assert core.parse_boxes("120, 40, 300, 60: total should be 4,500\n\n10 10 50x20", 800, 600) == \
        [core.Box(120, 40, 300, 60, "total should be 4,500"), core.Box(10, 10, 50, 20, "")]
    with pytest.raises(InputError, match="goes outside the screenshot, which is 800 × 600"):
        core.parse_boxes("700, 10, 200, 10: too wide", 800, 600)       # ends at 900 > 800
    with pytest.raises(InputError, match="should look like"):
        core.parse_boxes("top left corner", 800, 600)
    with pytest.raises(InputError, match="at least 4 pixels"):
        core.parse_boxes("1, 1, 2, 2", 800, 600)


def test_boxes_are_drawn_on_a_copy():
    img = Image.new("RGB", (200, 100), (255, 255, 255))
    out = core.annotate(img, [core.Box(20, 30, 100, 40, "here")])
    assert out.getpixel((20, 50)) == core.RED            # left edge of the box
    assert out.getpixel((119, 50)) == core.RED           # right edge: x + width - 1
    assert out.getpixel((70, 50)) == (255, 255, 255)     # inside stays as it was
    assert out.getpixel((21, 28)) == core.RED            # the number tag sits just above the box
    assert img.getpixel((20, 50)) == (255, 255, 255)     # the original picture is untouched


def test_ocr_text_gets_indentation_blank_lines_and_a_language():
    lang, lines = core.parse_ocr(OCR_OUT)
    assert lang == "en-US" and len(lines) == 3
    # line 2 starts 32 px right of the left edge = 4 letters of 8 px; the 26 px gap before line 3 is a blank line
    assert core.tidy(lines) == ["def total(items):", "    return sum(items)", "", "print(total([1, 2]))"]
    assert core.guess_language("def total(items):\n    return 1") == "python"
    assert core.guess_language('Exception in thread "main" java.lang.NullPointerException') == "java"
    assert core.guess_language("SELECT name FROM users") == "sql"
    assert core.guess_language("Hello world") == "text"
    assert core.fence_for("a ``` b") == "````"
    with pytest.raises(InputError, match="installed for: en-US, ar-SA"):
        core.parse_ocr("NOLANG\ten-US, ar-SA")
    with pytest.raises(InputError, match="could not read"):
        core.parse_ocr("JSON\t{not json")


def test_note_is_written_next_to_the_screenshot_without_replacing(tmp_path):
    shot = tmp_path / "shot.png"
    Image.new("RGB", (200, 100), (240, 240, 240)).save(shot)
    (tmp_path / "shot bug note.md").write_text("my older note", encoding="utf-8")
    seen = []

    def fake_ocr(png, lang):
        with Image.open(png) as im:
            seen.append((im.size, lang))
        return OCR_OUT
    res = core.run({"image": str(shot), "title": "Total is wrong", "boxes": "20, 30, 100, 40: should be 4,500",
                    "steps": "1. Open invoice 17", "expected": "", "actual": "Shows 4,050", "read_text": True,
                    "lang": "Guess from the text", "ocr_lang": "en-US", "out": ""}, NOW, fake_ocr, "Windows 11")
    assert seen == [((400, 200), "en-US")]               # small screenshots are read at twice the size
    note = tmp_path / "shot bug note (2).md"
    assert (tmp_path / "shot bug note.md").read_text(encoding="utf-8") == "my older note"
    text = note.read_text(encoding="utf-8")
    assert text.startswith("# Total is wrong\n\n![Screenshot](shot%20bug%20note%20(2).png)\n")
    assert "1. should be 4,500 — at 20, 30, 100 × 40 px" in text
    assert "## Steps to reproduce\n\n1. Open invoice 17\n" in text and "## Expected" not in text
    assert "```python\ndef total(items):\n    return sum(items)\n\nprint(total([1, 2]))\n```" in text
    assert "- Screenshot: shot.png, 200 × 100 px" in text and "- System: Windows 11" in text
    assert (tmp_path / "shot bug note (2).png").is_file()
    assert not list(tmp_path.glob(".*ocr.png"))          # the OCR copy is removed
    assert dict(res.items)["Code block"] == "python" and dict(res.items)["Text lines read"] == "3"


def test_bad_input_is_refused_plainly(tmp_path):
    shot = tmp_path / "s.png"
    Image.new("RGB", (50, 50)).save(shot)
    base = {"image": str(shot), "title": "Crash", "boxes": "", "read_text": True, "lang": "text", "ocr_lang": ""}
    with pytest.raises(InputError, match="Type a title"):
        core.run({**base, "title": "  "}, NOW, None)
    with pytest.raises(InputError, match="Windows only"):
        core.run(base, NOW, None)
    with pytest.raises(InputError, match="not a language tag"):
        core.run({**base, "ocr_lang": "english please"}, NOW, None)
    (tmp_path / "bad.png").write_bytes(b"not an image")
    with pytest.raises(InputError, match="cannot be used"):
        core.run({**base, "image": str(tmp_path / "bad.png")}, NOW, None)
    res = core.run({**base, "read_text": False}, NOW, None)   # without OCR the note is still made
    assert dict(res.items)["Text lines read"] == "not read" and "## Text in the screenshot" not in res.text

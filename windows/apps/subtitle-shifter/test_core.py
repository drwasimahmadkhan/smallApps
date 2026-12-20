from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

SRT = """1
00:00:01,000 --> 00:00:03,500
Hello

2
00:00:05,250 --> 00:00:07,000
<i>World</i>

3
00:01:00,000 --> 00:01:02,000
Line one

Line two after a blank line
"""


def times(text):
    return [ln for ln in text.splitlines() if "-->" in ln]


def test_shift_later_by_hand():
    new, rep = core.shift_srt(SRT, core.parse_shift("2.5"))
    assert times(new) == ["00:00:03,500 --> 00:00:06,000", "00:00:07,750 --> 00:00:09,500",
                          "00:01:02,500 --> 00:01:04,500"]
    assert "Line one\n\nLine two after a blank line" in new  # text with a blank line stays together
    assert rep["cues"] == 3 and rep["removed"] == 0
    old_mac, _ = core.shift_srt(SRT.replace("\n", "\r"), 1000)  # CR-only line endings are kept
    assert old_mac.startswith("1\r00:00:02,000 --> 00:00:04,500\rHello\r\r2\r")


def test_shift_earlier_clips_and_removes():
    new, rep = core.shift_srt(SRT, core.parse_shift("-1.2"))
    assert times(new)[:2] == ["00:00:00,000 --> 00:00:02,300", "00:00:04,050 --> 00:00:05,800"]
    assert rep["clipped"] == 1
    new, rep = core.shift_srt(SRT, -4000)  # first subtitle ends at -0.5 s: removed, the rest renumbered
    assert new.startswith("1\n00:00:01,250 --> 00:00:03,000\n<i>World</i>")
    assert rep["removed"] == 1 and new.count("-->") == 2


def test_frame_rate_and_from_number():
    # 23.976 -> 25 fps: 60.000 s x 23.976 / 25 = 57.5424 s -> 57,542 ; 62.000 s -> 59.46048 s -> 59,460
    new, _ = core.shift_srt(SRT, 0, 1, 23.976 / 25)
    assert times(new)[2] == "00:00:57,542 --> 00:00:59,460"
    new, rep = core.shift_srt(SRT, 1000, from_number=2)
    assert times(new)[0] == "00:00:01,000 --> 00:00:03,500"  # before subtitle 2: untouched
    assert times(new)[1] == "00:00:06,250 --> 00:00:08,000"
    assert rep["shifted"] == 2
    numbered = SRT.replace("1\n00:00:01", "101\n00:00:01").replace("2\n00:00:05", "102\n00:00:05")
    numbered = numbered.replace("3\n00:01:00", "103\n00:01:00")
    new, rep = core.shift_srt(numbered, 1000, from_number=102)  # the file's own numbers are used
    assert rep["shifted"] == 2 and times(new)[0] == "00:00:01,000 --> 00:00:03,500"
    assert core.parse_shift("1:30") == 90_000
    assert core.parse_shift("-0:01:30.5") == -90_500
    assert core.parse_shift("+0,300") == 300


def test_files_keep_encoding_and_line_endings(tmp_path):
    urdu = SRT.replace("Hello", "سلام").replace("\n", "\r\n").encode("cp1256")
    (tmp_path / "film.srt").write_bytes(urdu)
    r = app.compute({"files": str(tmp_path / "film.srt"), "shift": "-1", "from_number": "1",
                     "fps": "No frame rate change", "out": ""})
    out = tmp_path / "film (shifted).srt"
    data = out.read_bytes()
    assert "سلام".encode("cp1256") in data and b"\r\n00:00:00,000 --> 00:00:02,500\r\n" in data
    assert r.items[0] == ("Files saved", "1 of 1") and r.items[1] == ("Shift", "1 s earlier")
    assert (tmp_path / "film.srt").read_bytes() == urdu  # original untouched


def test_bad_inputs(tmp_path):
    (tmp_path / "a.srt").write_text(SRT, encoding="utf-8")
    (tmp_path / "notes.srt").write_text("just some text", encoding="utf-8")
    (tmp_path / "a.txt").write_text(SRT, encoding="utf-8")
    base = {"files": str(tmp_path / "a.srt"), "shift": "1", "from_number": "1",
            "fps": "No frame rate change", "out": str(tmp_path / "o")}
    with pytest.raises(InputError, match="not a time"):
        app.compute({**base, "shift": "two seconds"})
    with pytest.raises(InputError, match="below 60"):
        app.compute({**base, "shift": "1:75"})
    with pytest.raises(InputError, match="other than 0"):
        app.compute({**base, "shift": "0"})
    with pytest.raises(InputError, match="whole number"):
        app.compute({**base, "from_number": "1.5"})
    with pytest.raises(InputError, match="not a SRT"):
        app.compute({**base, "files": str(tmp_path / "a.txt")})
    r = app.compute({**base, "files": f"{tmp_path / 'a.srt'};{tmp_path / 'notes.srt'}"})
    assert r.items[0] == ("Files saved", "1 of 2") and "No subtitles found" in r.rows[1][1]
    with pytest.raises(InputError, match="at most 24 hours"):
        app.compute({**base, "shift": "25:00:00"})
    (tmp_path / "long.srt").write_text("1\n98:00:00,000 --> 99:00:00,000\nEnd\n", encoding="utf-8")
    r = app.compute({**base, "files": str(tmp_path / "long.srt"), "shift": "1:00:00"})
    assert r.items[0] == ("Files saved", "0 of 1") and "past 99:59:59" in r.rows[0][1]

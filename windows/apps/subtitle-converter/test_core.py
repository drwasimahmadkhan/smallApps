from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

SRT = ("1\r\n00:00:01,000 --> 00:00:03,500\r\n{\\an8}Tom & Jerry\r\n\r\n"
       "2\r\n01:02:05,250 --> 01:02:07,000\r\n<font color=\"red\"><i>Hi</i></font> 3 < 5\r\n")
VTT = """WEBVTT
Kind: captions

NOTE a comment
that spans lines

STYLE
::cue { color: yellow }

intro
00:01.000 --> 00:03.500 align:start position:10%
<v Ali>Salaam &amp; hello</v>

00:00:05.250 --> 00:00:07.000
<c.yellow>World</c> <i.loud>now</i> <00:00:06.000>later
"""


def test_srt_to_vtt_by_hand():
    out, n = core.convert(SRT, "srt", "vtt")
    assert n == 2
    assert out == ("WEBVTT\n\n00:00:01.000 --> 00:00:03.500 line:0\nTom &amp; Jerry\n\n"
                   "01:02:05.250 --> 01:02:07.000\n<i>Hi</i> 3 &lt; 5\n")


def test_vtt_to_srt_by_hand():
    out, n = core.convert(VTT, "vtt", "srt")
    assert n == 2  # NOTE and STYLE blocks are not subtitles
    assert out.split("\r\n") == ["1", "00:00:01,000 --> 00:00:03,500", "Salaam & hello", "",
                                 "2", "00:00:05,250 --> 00:00:07,000", "World <i>now</i> later", ""]


def test_files_round_trip_and_encoding(tmp_path):
    (tmp_path / "film.srt").write_bytes(SRT.replace("Tom", "سلام").encode("cp1256"))
    (tmp_path / "clip.vtt").write_text(VTT, encoding="utf-8")
    r = app.compute({"files": f"{tmp_path / 'film.srt'};{tmp_path / 'clip.vtt'}", "target": core.TARGETS[0],
                     "encoding": "Windows Urdu / Arabic (1256)", "out": str(tmp_path / "out")})
    assert r.items[0] == ("Files converted", "2 of 2")
    assert r.rows[0] == ["film.srt", "film.vtt", 2, "CP1256 → UTF-8"]
    vtt = (tmp_path / "out" / "film.vtt").read_text(encoding="utf-8")
    assert "سلام &amp; Jerry" in vtt
    srt = (tmp_path / "out" / "clip.srt").read_bytes()
    assert srt.startswith(b"\xef\xbb\xbf1\r\n00:00:01,000")
    back, _ = core.convert(vtt, "vtt", "srt")  # SRT -> VTT -> SRT keeps times and text
    assert "01:02:05,250 --> 01:02:07,000\r\n<i>Hi</i> 3 < 5" in back


def test_bad_inputs(tmp_path):
    (tmp_path / "bad.vtt").write_text("00:01.000 --> 00:02.000\nno header", encoding="utf-8")
    (tmp_path / "empty.srt").write_text("", encoding="utf-8")
    (tmp_path / "x.ass").write_text("[Script Info]", encoding="utf-8")
    base = {"files": "", "target": core.TARGETS[0], "encoding": "Windows Western European (1252)", "out": ""}
    with pytest.raises(InputError, match="Choose the subtitle files"):
        app.compute(base)
    with pytest.raises(InputError, match="not a SRT/VTT"):
        app.compute({**base, "files": str(tmp_path / "x.ass")})
    with pytest.raises(InputError, match="convert to"):
        app.compute({**base, "files": str(tmp_path / "bad.vtt"), "target": "ASS"})
    r = app.compute({**base, "files": f"{tmp_path / 'bad.vtt'};{tmp_path / 'empty.srt'}"})
    assert r.items[0] == ("Files converted", "0 of 2")
    assert "start with the word WEBVTT" in r.rows[0][1] and "No subtitles found" in r.rows[1][1]

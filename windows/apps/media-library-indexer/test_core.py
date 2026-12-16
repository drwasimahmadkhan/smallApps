import csv
import struct
import wave
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


# ---------- hand-built media files (layouts from the ID3v2.3, MPEG audio, ISO MP4, FLAC, RIFF specs) ----------
def id3_frame(fid: str, enc: int, text: str) -> bytes:
    body = bytes([enc]) + (text.encode("utf-16") if enc == 1 else text.encode("utf-8" if enc == 3 else "latin-1"))
    return fid.encode() + struct.pack(">I", len(body)) + b"\0\0" + body


def id3v2(*frames: bytes) -> bytes:
    data = b"".join(frames)
    n = len(data)
    return b"ID3\x03\x00\x00" + bytes([(n >> 21) & 127, (n >> 14) & 127, (n >> 7) & 127, n & 127]) + data


FRAME_HEAD = b"\xff\xfb\x90\x00"  # MPEG-1 layer III, 128 kbit/s, 44,100 Hz, stereo: 417-byte frames


def mp3_xing(frames: int) -> bytes:
    first = FRAME_HEAD + b"\0" * 32 + b"Xing" + struct.pack(">II", 1, frames)
    return first + b"\0" * (417 - len(first))


def atom(kind: bytes, *children: bytes) -> bytes:
    body = b"".join(children)
    return struct.pack(">I", 8 + len(body)) + kind + body


def m4a(seconds: int, title: str, artist: str) -> bytes:
    mvhd = atom(b"mvhd", struct.pack(">IIIII", 0, 0, 0, 44100, 44100 * seconds), b"\0" * 80)
    item = lambda k, v: atom(k, atom(b"data", struct.pack(">II", 1, 0), v.encode()))  # noqa: E731
    ilst = atom(b"ilst", item(b"\xa9nam", title), item(b"\xa9ART", artist), item(b"\xa9day", "2011-05-01"))
    meta = atom(b"meta", b"\0\0\0\0", atom(b"hdlr", b"\0" * 25), ilst)
    return atom(b"ftyp", b"M4A \0\0\0\0M4A ") + atom(b"mdat", b"\0" * 100) + atom(b"moov", mvhd, atom(b"udta", meta))


def flac(total: int, rate: int, comments: list[str]) -> bytes:
    info = b"\0\x10\0\x10" + b"\0" * 6 + ((rate << 44) | (1 << 41) | (15 << 36) | total).to_bytes(8, "big") + b"\0" * 16
    vc = struct.pack("<I", 3) + b"ref" + struct.pack("<I", len(comments))
    for c in comments:
        vc += struct.pack("<I", len(c.encode())) + c.encode()
    return (b"fLaC" + bytes([0]) + len(info).to_bytes(3, "big") + info
            + bytes([0x84]) + len(vc).to_bytes(3, "big") + vc + b"\xff\xf8" + b"\0" * 50)


def avi(us_per_frame: int, frames: int) -> bytes:
    avih = b"avih" + struct.pack("<I", 56) + struct.pack("<14I", us_per_frame, 0, 0, 0, frames, *([0] * 9))
    hdrl = b"LIST" + struct.pack("<I", 4 + len(avih)) + b"hdrl" + avih
    return b"RIFF" + struct.pack("<I", 4 + len(hdrl)) + b"AVI " + hdrl


def library(tmp_path):
    root = tmp_path / "Media"
    (root / "music" / "pop").mkdir(parents=True)
    (root / "video").mkdir()
    (root / "music" / "pop" / "track1.mp3").write_bytes(
        id3v2(id3_frame("TIT2", 0, "Dil Dil Pakistan"), id3_frame("TPE1", 1, "وائٹل سائنز"),
              id3_frame("TALB", 3, "Vital Signs 1"), id3_frame("TYER", 0, "1987")) + mp3_xing(3000))
    v1 = b"TAG" + b"Old Song".ljust(30, b"\0") + b"Noor Jehan".ljust(30, b"\0") + b"".ljust(30, b"\0") + b"1965" + b"\0" * 31
    (root / "music" / "cbr.mp3").write_bytes((FRAME_HEAD + b"\0" * 413) * 300 + v1)
    (root / "music" / "song.m4a").write_bytes(m4a(215, "Tere Bin", "Atif Aslam"))
    (root / "music" / "judai.flac").write_bytes(
        flac(44100 * 185, 44100, ["TITLE=Lambi Judai", "ARTIST=Reshma", "DATE=1983"]))
    with wave.open(str(root / "music" / "beep.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"\0\0" * 16000)
    (root / "video" / "clip.avi").write_bytes(avi(40000, 3000))
    (root / "video" / "movie.mkv").write_bytes(b"\x1a\x45\xdf\xa3" + b"\0" * 500)
    (root / "notes.txt").write_text("not media")
    return root


def base(folder, **kw):
    return {"folder": str(folder), "kinds": "Music and video", "recursive": True, "read_tags": True,
            "sort": "Folder and name", "csv": "", **kw}


def test_lengths_and_tags_by_hand(tmp_path):
    root = library(tmp_path)
    r = app.compute(base(root))
    by_file = {row[9].replace("\\", "/"): row for row in r.rows}
    assert by_file["music/pop/track1.mp3"][:5] == ["Dil Dil Pakistan", "وائٹل سائنز", "Vital Signs 1", "1987", "1:18"]
    assert by_file["music/cbr.mp3"][:5] == ["Old Song", "Noor Jehan", "", "1965", "0:08"]   # 125,100 B x 8 / 128 kbit/s = 7.8 s
    assert by_file["music/song.m4a"][:5] == ["Tere Bin", "Atif Aslam", "", "2011", "3:35"]
    assert by_file["music/judai.flac"][:5] == ["Lambi Judai", "Reshma", "", "1983", "3:05"]
    assert by_file["music/beep.wav"][4] == "0:02"                                              # 16,000 / 8,000 Hz
    assert by_file["video/clip.avi"][4] == "2:00"                                              # 3,000 x 40 ms
    assert by_file["video/movie.mkv"][4] == "" and by_file["video/movie.mkv"][0] == "movie"
    items = dict(r.items)
    # 78.37 (3000 x 1152 / 44100) + 7.82 + 215 + 185 + 2 = 488.2 s = 8:08
    assert items["Music"] == "5 file(s), 8:08 playing time"
    assert items["Video"] == "2 file(s), 2:00 playing time (1 of unknown length)"
    assert items["Artists"] == "4"
    assert "notes.txt" not in by_file


def test_sorting_and_kinds(tmp_path):
    root = library(tmp_path)
    r = app.compute(base(root, sort="Longest first"))
    assert [row[4] for row in r.rows] == ["3:35", "3:05", "2:00", "1:18", "0:08", "0:02", ""]
    r = app.compute(base(root, sort="Artist, album, title", kinds="Music only"))
    assert [row[1] for row in r.rows] == ["Atif Aslam", "Noor Jehan", "Reshma", "وائٹل سائنز", ""]
    r = app.compute(base(root, kinds="Video only"))
    assert [row[9].replace("\\", "/") for row in r.rows] == ["video/clip.avi", "video/movie.mkv"]
    with pytest.raises(InputError, match="No music or video"):
        app.compute(base(root, kinds="Video only", recursive=False))


def test_csv_saved_without_replacing(tmp_path):
    root = library(tmp_path)
    existing = tmp_path / "list.csv"
    existing.write_text("keep me")
    r = app.compute(base(root, csv=str(existing)))
    saved = Path(dict(r.items)["Saved list"])
    assert saved.name == "list (2).csv" and existing.read_text() == "keep me"
    with open(saved, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == app.COLUMNS and len(rows) == 8
    assert ["Tere Bin", "Atif Aslam"] in [x[:2] for x in rows]


def test_damaged_files_never_stop_the_scan(tmp_path):
    d = tmp_path / "bad"
    d.mkdir()
    (d / "empty.mp3").write_bytes(b"")
    (d / "noise.mp3").write_bytes(b"\x00\x11" * 500)
    (d / "cut.m4a").write_bytes(m4a(60, "x", "y")[:60])           # moov missing
    (d / "lying.m4a").write_bytes(atom(b"ftyp", b"M4A ") + struct.pack(">I4s", 999999, b"moov") + b"\0" * 20)
    (d / "fake.flac").write_bytes(b"fLaC\x80\x00\x00\x02")
    (d / "half.wav").write_bytes(b"RIFF\x00\x00\x00\x00WAVEfmt ")
    r = app.compute(base(d))
    assert [row[4] for row in r.rows] == [""] * 6
    assert core.fmt_duration(3725) == "1:02:05" and core.fmt_duration(59.5) == "1:00"


def test_bad_inputs_are_refused(tmp_path):
    root = library(tmp_path)
    with pytest.raises(InputError, match="Choose a music or video folder"):
        app.compute(base(""))
    with pytest.raises(InputError, match="not found"):
        app.compute(base(tmp_path / "missing"))
    with pytest.raises(InputError, match="sort"):
        app.compute(base(root, sort="Random"))
    with pytest.raises(InputError, match="music, video or both"):
        app.compute(base(root, kinds="Photos"))
    with pytest.raises(InputError, match="Folder not found"):
        app.compute(base(root, csv=str(tmp_path / "no" / "list.csv")))

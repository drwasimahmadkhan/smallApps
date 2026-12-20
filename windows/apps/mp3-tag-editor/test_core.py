from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

AUDIO = b"\xff\xfb\x90\x00" + bytes(range(256)) * 8       # stands in for MP3 audio frames


def ss(n):  # syncsafe size, worked out by hand: 7 bits per byte
    return bytes([(n >> 21) & 127, (n >> 14) & 127, (n >> 7) & 127, n & 127])


def f23(fid, data):
    return fid + len(data).to_bytes(4, "big") + b"\x00\x00" + data


def f24(fid, data):
    return fid + ss(len(data)) + b"\x00\x00" + data


def v1(title, artist, album, year, track):
    return (b"TAG" + title.ljust(30, b"\0") + artist.ljust(30, b"\0") + album.ljust(30, b"\0") + year
            + b"old comment".ljust(28, b"\0") + b"\0" + bytes([track]) + b"\x0c")


COMM = f23(b"COMM", b"\x00eng\x00nice song")
APIC = f23(b"APIC", b"\x00image/jpeg\x00\x03\x00" + b"\xff\xd8JPEGDATA\xff\xd9")


def mp3_v23(path, title=b"Old Title"):
    body = f23(b"TIT2", b"\x00" + title) + COMM + APIC + b"\x00" * 30
    path.write_bytes(b"ID3\x03\x00\x00" + ss(len(body)) + body + AUDIO
                     + v1(b"Old Title", b"Old Artist", b"Old Album", b"1999", 5))
    return path


def form(**kw):
    v = {"files": "", "folder": "", "subfolders": False, "order": "As listed", "title": "", "artist": "",
         "album": "", "year": "", "track": core.KEEP, "action": core.WRITE, "out": ""}
    v.update(kw)
    return v


def test_v23_tag_changed_and_everything_else_kept(tmp_path):
    p = mp3_v23(tmp_path / "song.mp3")
    rows, c = core.run(form(files=str(p), title="Tere Bina", artist="Atif Aslam", year="2009"))
    assert c["changed"] == 1 and rows[0][6] == "Changed"
    raw = p.read_bytes()
    assert raw[:6] == b"ID3\x03\x00\x00"
    assert f23(b"TIT2", b"\x00Tere Bina") in raw            # Latin-1 text: encoding byte 0, no terminator
    assert f23(b"TPE1", b"\x00Atif Aslam") in raw and f23(b"TYER", b"\x002009") in raw
    assert COMM in raw and APIC in raw                      # comment and cover picture kept byte for byte
    assert b"Old Title" not in raw[:200]
    assert raw[-128:] == v1(b"Tere Bina", b"Atif Aslam", b"Old Album", b"2009", 5)   # ID3v1 updated, track kept
    assert raw[-128 - len(AUDIO):-128] == AUDIO             # the sound is untouched
    t = core.parse(raw)
    assert t.values() == {"title": "Tere Bina", "artist": "Atif Aslam", "album": "Old Album", "track": "5",
                          "year": "2009"}


def test_unicode_titles_v24_and_no_tag(tmp_path):
    body = f24(b"TIT2", b"\x03old") + f24(b"TDRC", b"\x032001") + b"\x00" * 10
    p4 = tmp_path / "01 - \u062a\u06cc\u0631\u06d2 \u0628\u0646\u0627.mp3"
    p4.write_bytes(b"ID3\x04\x00\x00" + ss(len(body)) + body + AUDIO)
    bare = tmp_path / "02_Dil_Dil_Pakistan.mp3"
    bare.write_bytes(AUDIO)
    core.run(form(files=f"{p4};{bare}", title="{name}", album="\u0645\u06cc\u0631\u0627 \u0627\u0644\u0628\u0645",
                  track=core.LIST_TOTAL, year="1987"))
    raw = p4.read_bytes()
    urdu = "\u062a\u06cc\u0631\u06d2 \u0628\u0646\u0627".encode("utf-8")
    assert raw[:4] == b"ID3\x04" and f24(b"TIT2", b"\x03" + urdu) in raw          # v2.4 keeps UTF-8
    assert f24(b"TDRC", b"\x031987") in raw and f24(b"TRCK", b"\x031/2") in raw
    raw = bare.read_bytes()
    assert raw[:4] == b"ID3\x03" and raw.endswith(AUDIO)                          # a new v2.3 tag is added
    assert f23(b"TIT2", b"\x00Dil Dil Pakistan") in raw and f23(b"TRCK", b"\x002/2") in raw
    album = "\u0645\u06cc\u0631\u0627 \u0627\u0644\u0628\u0645"
    assert f23(b"TALB", b"\x01\xff\xfe" + album.encode("utf-16-le")) in raw        # not Latin-1: UTF-16 with BOM
    assert core.parse(raw).values()["album"] == album


def test_preview_copies_and_track_from_name(tmp_path):
    a = mp3_v23(tmp_path / "07 Intro.mp3")
    b = mp3_v23(tmp_path / "Outro.mp3")
    before = a.read_bytes()
    rows, c = core.run(form(files=f"{a};{b}", action=core.PREVIEW, track=core.FROM_NAME, artist="Old Artist"))
    assert a.read_bytes() == before and c["write"] is False                 # preview writes nothing
    assert rows[0][5] == "7" and rows[0][6] == "Will change"
    assert rows[1][6] == "Already like this" and "no number at the start" in c["notes"][0]
    out = tmp_path / "tagged"
    out.mkdir()
    rows, c = core.run(form(files=f"{a};{b}", album="Live", out=str(out)))
    assert a.read_bytes() == before                                          # originals untouched
    assert core.parse((out / "07 Intro.mp3").read_bytes()).values()["album"] == "Live"
    r = app.compute(form(files=str(a), album="Live", out=str(out)))
    assert r.rows[0][6] == "Saved as 07 Intro (2).mp3"                       # never overwrites
    assert "folder for copies" not in (app.confirm(form(out=str(out))) or "")
    assert core.name_title("03 - Tere Bina") == "Tere Bina" and core.name_number("12. Song") == 12


def test_bad_input_and_damaged_tags(tmp_path):
    p = mp3_v23(tmp_path / "a.mp3")
    q = mp3_v23(tmp_path / "b.mp3")
    with pytest.raises(InputError, match="four digits"):
        core.run(form(files=str(p), year="20x4"))
    with pytest.raises(InputError, match="same title"):
        core.run(form(files=f"{p};{q}", title="Song"))
    with pytest.raises(InputError, match="at least one thing"):
        core.run(form(files=str(p)))
    (tmp_path / "x.wav").write_bytes(b"RIFF")
    with pytest.raises(InputError, match="not a MP3"):
        core.run(form(files=str(tmp_path / "x.wav"), title="x"))
    with pytest.raises(InputError, match="Choose some MP3"):
        core.run(form(title="x"))
    old = tmp_path / "old.mp3"
    old.write_bytes(b"ID3\x02\x00\x00" + ss(20) + b"TT2\x00\x00\x05\x00Abcd" + b"\x00" * 10 + AUDIO)
    cut = tmp_path / "cut.mp3"
    cut.write_bytes(b"ID3\x03\x00\x00" + ss(5000) + b"TIT2")
    empty = tmp_path / "empty.mp3"
    empty.write_bytes(b"")
    before = old.read_bytes()
    rows, c = core.run(form(files=f"{old};{cut};{empty}", artist="X"))
    assert c["failed"] == 3 and old.read_bytes() == before and empty.read_bytes() == b""
    assert "ID3v2.2" in rows[0][6] and "longer than the file" in rows[1][6] and "no sound" in rows[2][6]

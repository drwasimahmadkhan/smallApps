from pathlib import Path

import pytest
from PIL import Image, ImageFont

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))


def fonts(tmp_path) -> Path:
    """A folder with Pillow's own Aileron font (Latin only), a broken .ttf, a .fon and a text file."""
    d = tmp_path / "Fonts"
    d.mkdir(exist_ok=True)
    data = ImageFont.load_default(12).font_bytes
    (d / "Aileron.ttf").write_bytes(data)
    (d / "broken.ttf").write_bytes(b"this is not a font")
    (d / "old.fon").write_bytes(b"MZ\x00\x00")
    (d / "readme.txt").write_text("not a font")
    return d


def V(**kw):
    v = {"sample": "", "size": "32", "filter": "", "only_complete": False}
    v.update(kw)
    return v


def test_reads_names_and_character_map(tmp_path):
    face = core.read_faces(fonts(tmp_path) / "Aileron.ttf")[0]
    assert (face.family, face.style) == ("Aileron", "Regular")
    # the cut-down Aileron has the English alphabet and digits but no Urdu letters
    assert all(ord(c) in face.chars for c in "AZaz09")
    assert core.missing(face, "Pakistan 2026") == []
    assert core.missing(face, "Hello اردو") == ["ا", "ر", "د", "و"]
    assert ord("\u0627") not in face.chars


def test_list_reports_every_file_without_crashing(tmp_path):
    res = core.run(V(sample="Hello"), [fonts(tmp_path)], None)
    by_file = {r[2]: r for r in res.rows}
    assert set(by_file) == {"Aileron.ttf", "broken.ttf", "old.fon"}        # the .txt is not a font
    assert by_file["Aileron.ttf"][3] == "yes"
    assert by_file["broken.ttf"][3].startswith("cannot be read")
    assert by_file["old.fon"][3] == "old bitmap font: listed only"
    assert dict(res.items)["Have every letter of the sample"] == "1"


def test_urdu_sample_and_only_complete_filter(tmp_path):
    res = core.run(V(sample="سلام", only_complete=True), [fonts(tmp_path)], None)
    assert res.rows == []
    # س ل ا م are 4 different letters; the second "سلام" adds none, spaces never count
    res = core.run(V(sample="ABC سلام سلام"), [fonts(tmp_path)], None)
    assert [r[3] for r in res.rows if r[2] == "Aileron.ttf"] == ["missing 4: سلام"]


def test_preview_sheet_is_drawn_and_nothing_replaced(tmp_path):
    out = tmp_path / "Font preview.png"
    out.write_bytes(b"old")
    from smallapps_win.files import output_file
    target = output_file(str(out), out, ".png")
    res = core.run(V(sample="Hello world", size="40"), [fonts(tmp_path)], target)
    assert out.read_bytes() == b"old"
    assert res.saved.name == "Font preview (2).png"
    img = Image.open(res.saved)
    # one usable font: 20 px margin + one row of 1.5 x 40 + 30 = 90 px
    assert img.size == (1400, 110)
    assert img.convert("L").getextrema()[0] < 60       # dark sample text was drawn


def test_bad_input_is_refused_with_a_message(tmp_path):
    with pytest.raises(InputError, match="Folder not found"):
        core.run(V(), [tmp_path / "nope"], None)
    with pytest.raises(InputError, match="Choose the fonts folder"):
        core.run(V(), [], None)
    with pytest.raises(InputError, match="at most 200"):
        core.run(V(size="500"), [fonts(tmp_path)], None)
    with pytest.raises(InputError, match="valid number"):
        core.run(V(size="big"), [fonts(tmp_path)], None)
    with pytest.raises(InputError, match="No fonts found with \"Verdana\""):
        core.run(V(filter="Verdana"), [fonts(tmp_path)], None)
    with pytest.raises(InputError, match="too long"):
        core.run(V(sample="x" * 300), [fonts(tmp_path)], None)

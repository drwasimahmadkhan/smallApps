import base64
import json
import re
from pathlib import Path

import pytest
from PIL import Image

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import make_pdf

core = loader.load(Path(__file__).with_name("core.py"))


def V(files, **kw):
    v = {"files": str(files), "pages": "all", "dpi": "150", "format": "PNG (sharp text, bigger files)",
         "quality": "90", "out": "", "password": ""}
    v.update(kw)
    return v


def fake_render(calls, wrong=None):
    """Draws a plain picture of the size asked for, like Windows.Data.Pdf would."""
    def render(pdf, password, jobs):
        calls.append((pdf.name, [(i, w, h) for i, w, h, _ in jobs]))
        out = {}
        for i, w, h, png in jobs:
            size = (w + 1, h) if wrong == i else (w, h)
            Image.new("RGB", size, (250, 250, 250)).save(png)
            out[i] = ""
        return out
    return render


def test_page_pixels_by_hand():
    assert core.page_pixels(595.28, 841.89, 0, 150) == (1240, 1754)   # A4: 595.28/72*150 = 1240.2, 1753.9
    assert core.page_pixels(612, 792, 0, 300) == (2550, 3300)         # Letter: 8.5 x 11 inches at 300 DPI
    assert core.page_pixels(612, 792, 90, 300) == (3300, 2550)        # turned page: sides swap
    assert core.page_pixels(612, 792, 0, 72, user_unit=2) == (1224, 1584)
    w, h = core.page_pixels(2383.94, 3370.39, 0, 600)                 # A0 at 600 DPI: 19866 x 28087
    assert (w, h) == (19866, 28087) and "too large" in core.size_problem(w, h)
    assert core.size_problem(2550, 3300) == ""


def test_export_names_sizes_and_never_replaces(tmp_path):
    pdf = make_pdf(tmp_path / "Notes.pdf", ["one", "two", "three"])
    out = tmp_path / "pics"
    out.mkdir()
    (out / "Notes-page02.png").write_bytes(b"keep me")
    calls = []
    res = core.run(V(pdf, pages="2-3", dpi="100", out=str(out)), fake_render(calls))
    assert calls == [("Notes.pdf", [(1, 850, 1100), (2, 850, 1100)])]  # 612/72*100 = 850, 792/72*100 = 1100
    assert (out / "Notes-page02.png").read_bytes() == b"keep me"
    assert [r[3] for r in res.rows] == ["Notes-page02 (2).png", "Notes-page03.png"]
    with Image.open(out / "Notes-page03.png") as im:
        assert im.size == (850, 1100)
        assert round(im.info["dpi"][0]) == 100
    assert dict(res.items)["Pictures saved"] == "2 of 2"
    assert not list(out.glob(".pdf-to-images-*"))


def test_jpg_default_folder_rotation_and_bad_render(tmp_path):
    from pypdf import PdfReader, PdfWriter
    src = make_pdf(tmp_path / "src.pdf", ["a", "b"])
    w = PdfWriter()
    for p in PdfReader(str(src)).pages:
        w.add_page(p)
    w.pages[1].rotate(90)
    with open(tmp_path / "Scan.pdf", "wb") as f:
        w.write(f)
    calls = []
    res = core.run(V(tmp_path / "Scan.pdf", format="JPG (smaller files)", dpi="72"), fake_render(calls, wrong=0))
    assert calls[0][1] == [(0, 612, 792), (1, 792, 612)]             # the turned page is drawn landscape
    folder = tmp_path / "Scan pages"
    assert sorted(p.name for p in folder.iterdir()) == ["Scan-page02.jpg"]
    assert res.rows[0][4].startswith("the renderer made 613 × 792 pixels")
    assert dict(res.items)["Pictures saved"] == "1 of 2"


def test_renderer_output_and_script(tmp_path):
    got = core.parse_render_output("OK\t0\r\nERR\t2\tThe parameter is incorrect.\n", [0, 1, 2])
    assert got == {0: "", 1: "the renderer stopped before this page",
                   2: "Windows could not draw this page: The parameter is incorrect."}
    with pytest.raises(InputError, match="no Windows PDF renderer"):
        core.parse_render_output("NOWINRT\tClass not registered", [0])
    with pytest.raises(InputError, match="password"):
        core.parse_render_output("NOPDF\tThe password is incorrect.", [0])
    script = core.render_script(tmp_path / "a.pdf", "s3cr'et", [(0, 10, 20, tmp_path / "p0.png")])
    assert "s3cr" not in script
    job = json.loads(base64.b64decode(re.search(r"FromBase64String\('([^']+)'\)", script).group(1)))
    assert job["password"] == "s3cr'et" and job["pages"] == [{"i": 0, "w": 10, "h": 20, "out": str(tmp_path / "p0.png")}]


def test_bad_input_is_refused_plainly(tmp_path):
    pdf = make_pdf(tmp_path / "a.pdf", ["x", "y", "z"])
    with pytest.raises(InputError, match="Resolution"):
        core.run(V(pdf, dpi="1000"), fake_render([]))
    with pytest.raises(InputError, match="outside 1 to 3"):
        core.run(V(pdf, pages="5"), fake_render([]))
    with pytest.raises(InputError, match="Windows only"):
        core.run(V(pdf), None)
    (tmp_path / "b.txt").write_text("x")
    with pytest.raises(InputError, match="not a PDF"):
        core.run(V(tmp_path / "b.txt"), fake_render([]))
    (tmp_path / "bad.pdf").write_bytes(b"not a pdf at all")
    with pytest.raises(InputError, match="could not be read"):
        core.run(V(tmp_path / "bad.pdf"), fake_render([]))

from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def page(tilt=0.0, shadow=False, speck=False):
    """A 1000x1300 'typed page': 18 lines of word-like dark bars on white, optionally turned anticlockwise."""
    img = Image.new("L", (1000, 1300), 255)
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(3)
    for k in range(18):
        y, x = 120 + 60 * k, 100
        while x < 880:
            w = int(rng.integers(30, 110))
            d.rectangle([x, y, min(x + w, 900), y + 16], fill=20)
            x += w + 18
    if speck:
        d.rectangle([500, 1250, 501, 1251], fill=0)          # a 2x2 dust speck below the text
    if tilt:
        img = img.rotate(tilt, resample=Image.BICUBIC, fillcolor=255)
    if shadow:   # a phone-camera shadow: the left edge of the paper is 45 % darker
        a = np.array(img, np.float32) * np.linspace(0.55, 1.0, 1000)[None, :]
        img = Image.fromarray(a.astype(np.uint8))
    return img


def form(**kw):
    v = {"files": "", "folder": "", "subfolders": False, "mode": core.BW, "straighten": True, "max_angle": 10,
         "speck": 8, "output": core.PNG_OUT, "out": ""}
    v.update(kw)
    return v


def test_tilt_is_found_both_ways():
    # the page was turned 3 degrees anticlockwise, so 3 degrees clockwise (-3) puts it right
    assert abs(core.find_tilt(np.array(page(3))) - (-3.0)) <= 0.1
    assert abs(core.find_tilt(np.array(page(-1.5))) - 1.5) <= 0.1
    assert core.find_tilt(np.array(page())) == 0.0
    assert core.find_tilt(np.full((400, 300), 255, np.uint8)) == 0.0   # blank page: nothing to straighten
    assert abs(core.find_tilt(np.array(page(7)), max_angle=3)) <= 3     # never turned more than allowed


def test_clean_whitens_shadow_removes_specks_and_straightens():
    out, angle, ink = core.clean(page(2, shadow=True, speck=True), core.BW, speck=8)
    a = np.array(out.convert("L"))
    assert out.mode == "1" and abs(angle + 2) <= 0.1
    assert a[60, 30] == 255 and a[1280, 50] == 255          # shadowed paper is white now
    assert a[1250, 500] == 255                               # the 4-pixel speck is gone
    assert a[128, 150] == 0                                  # text bar on the first line (level again) is black
    rows = (a == 0).sum(axis=1)
    assert rows[120:137].min() > 500 and rows[140:170].max() == 0   # a straight line of text, then a clean gap
    assert 0.1 < ink < 0.3
    keep, _, _ = core.clean(page(speck=True), core.BW, speck=0)
    assert np.array(keep.convert("L"))[1250, 500] == 0       # speck size 0 keeps every dot


def test_grey_colour_pdf_in_and_out(tmp_path):
    g, _, _ = core.clean(page(shadow=True), core.GRAY)
    a = np.array(g)
    assert g.mode == "L" and a[60, 30] == 255 and a[128, 150] < 40
    c, _, _ = core.clean(page(shadow=True).convert("RGB"), core.COLOUR)
    assert c.mode == "RGB" and tuple(np.array(c)[60, 30]) == (255, 255, 255)
    scan = tmp_path / "scan.png"
    page(1.0, shadow=True).save(scan, dpi=(300, 300))
    r = app.compute(form(files=str(scan)))
    saved = tmp_path / "Cleaned" / "scan.png"
    assert r.rows[0][1] == "scan.png" and saved.exists()
    assert r.rows[0][2] == "-1.00°" and Image.open(saved).info["dpi"][0] == pytest.approx(300, abs=0.01)
    pdf_in = tmp_path / "scanned.pdf"
    page(2).convert("RGB").save(pdf_in, "PDF", save_all=True, append_images=[page(-2).convert("RGB")],
                                resolution=150.0)
    r = app.compute(form(files=str(pdf_in), output=core.PDF_OUT))
    from pypdf import PdfReader
    made = Path(dict(r.items)["Saved as"])
    assert made.name == "scanned cleaned.pdf" and len(PdfReader(str(made)).pages) == 2
    assert [row[0] for row in r.rows] == ["scanned.pdf page 1", "scanned.pdf page 2"]
    assert r.rows[0][2] == "-2.00°" and r.rows[1][2] == "+2.00°"


def test_bad_input_is_refused(tmp_path):
    scan = tmp_path / "a.png"
    page().save(scan)
    with pytest.raises(InputError, match="at most 20"):
        app.compute(form(files=str(scan), max_angle=45))
    with pytest.raises(InputError, match="valid number"):
        app.compute(form(files=str(scan), speck="few"))
    with pytest.raises(InputError, match="Choose scanned pages"):
        app.compute(form())
    (tmp_path / "notes.docx").write_bytes(b"PK")
    with pytest.raises(InputError, match="is not a"):
        app.compute(form(files=str(tmp_path / "notes.docx")))
    from smallapps_win.testing import make_pdf
    typed = make_pdf(tmp_path / "typed.pdf", ["Just text"])
    tiny = tmp_path / "tiny.png"
    Image.new("L", (10, 10), 255).save(tiny)
    r = app.compute(form(files=f"{typed};{tiny}"))
    assert "no scanned picture" in r.rows[0][4] and "too small" in r.rows[1][4]
    assert dict(r.items)["Pages cleaned"] == "0"


def test_a_failed_save_or_locked_pdf_skips_one_page_not_the_batch(tmp_path, monkeypatch):
    # save_image and open_pdf report problems with InputError (not ValueError): the other pages still get done
    from smallapps_win.spec import fail

    for name in ("a.png", "b.png"):
        page().save(tmp_path / name)
    locked = tmp_path / "locked.pdf"
    locked.write_bytes(b"%PDF-1.4 broken")
    real = app.save_image

    def flaky(img, path, *a, **k):
        if path.stem == "a":
            fail(f"Cannot write {path}: the disk is full. Free some space or choose another drive.")
        return real(img, path, *a, **k)

    monkeypatch.setattr(app, "save_image", flaky)
    out = tmp_path / "out"
    out.mkdir()
    r = app.compute(form(files=f"{tmp_path / 'a.png'};{locked};{tmp_path / 'b.png'}", out=str(out)))
    assert dict(r.items)["Pages cleaned"] == "1" and dict(r.items)["Pages skipped"] == "2"
    assert "disk is full" in r.rows[0][4] and "could not be read as a PDF" in r.rows[1][4]
    assert r.rows[2][1] == "b.png" and (out / "b.png").is_file()

import zlib
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject, StreamObject

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import make_pdf

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def photo(w, h, seed=1):
    """A photo-like picture: smooth blocks scaled up, so JPEG has real detail to keep."""
    a = np.random.default_rng(seed).integers(0, 255, (h // 10, w // 10, 3), dtype=np.uint8)
    return Image.fromarray(a).resize((w, h), Image.BILINEAR)


def form(files, **kw):
    v = {"files": ";".join(map(str, files)), "preset": core.SMALL, "dpi": "120", "quality": "70", "gray": False,
         "strip": False, "out": ""}
    v.update(kw)
    return v


def image_objects(path):
    r = PdfReader(str(path))
    return [x.get_object() for p in r.pages for x in p["/Resources"]["/XObject"].values()]


def test_scan_is_scaled_to_the_chosen_dpi(tmp_path):
    src = tmp_path / "scan.pdf"
    photo(2400, 3000).save(src, resolution=300)          # 2400 x 3000 px at 300 dpi = an 8 x 10 inch page
    before = src.read_bytes()
    r = app.compute(form([src]))
    out = tmp_path / "scan (compressed).pdf"
    # 100 dpi across the longer side (10 in) = 1000 px, so the picture becomes 2400/3 x 3000/3 = 800 x 1000
    img = image_objects(out)[0]
    assert (img["/Width"], img["/Height"]) == (800, 1000) and img["/Filter"] == "/DCTDecode"
    assert len(PdfReader(str(out)).pages) == 1 and src.read_bytes() == before
    assert out.stat().st_size < len(before) / 3
    row = r.rows[0]
    assert row[1] == 1 and row[5] == "1 made smaller" and row[6] == "Saved as scan (compressed).pdf"
    g = app.compute(form([src], gray=True, preset=core.CUSTOM, dpi="50", quality="40"))
    img = image_objects(tmp_path / "scan (compressed) (2).pdf")[0]
    assert (img["/Width"], img["/Height"], img["/ColorSpace"]) == (400, 500, "/DeviceGray")   # 50 dpi x 10 in = 500
    assert g.rows[0][6].startswith("Saved as")


def test_transparency_kept_and_masked_pictures_left_alone(tmp_path):
    base = make_pdf(tmp_path / "base.pdf", ["Invoice"])
    w = PdfWriter(clone_from=str(base))
    rgb = photo(1600, 1600).tobytes()

    def stream(data, **keys):
        s = StreamObject()
        s._data = zlib.compress(data)
        s.update({NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Image"),
                  NameObject("/Filter"): NameObject("/FlateDecode"), NameObject("/BitsPerComponent"): NumberObject(8)})
        s.update({NameObject("/" + k): v for k, v in keys.items()})
        return w._add_object(s)

    smask = stream(bytes(range(256)) * 10000, Width=NumberObject(1600), Height=NumberObject(1600),
                   ColorSpace=NameObject("/DeviceGray"))
    with_alpha = stream(rgb, Width=NumberObject(1600), Height=NumberObject(1600), ColorSpace=NameObject("/DeviceRGB"),
                        SMask=smask)
    keyed = stream(rgb, Width=NumberObject(1600), Height=NumberObject(1600), ColorSpace=NameObject("/DeviceRGB"),
                   Mask=ArrayObject([NumberObject(0)] * 6))
    w.pages[0][NameObject("/Resources")][NameObject("/XObject")] = DictionaryObject(
        {NameObject("/A"): with_alpha, NameObject("/K"): keyed})
    src = tmp_path / "logo.pdf"
    with open(src, "wb") as f:
        w.write(f)
    r = app.compute(form([src], preset=core.BALANCED))
    xo = PdfReader(str(tmp_path / "logo (compressed).pdf")).pages[0]["/Resources"]["/XObject"]
    a, k = xo["/A"].get_object(), xo["/K"].get_object()
    # Letter page 792 pt = 11 in; 150 dpi x 11 = 1650 px > 1600, so the size stays and only the encoding changes
    assert (a["/Width"], a["/Filter"]) == (1600, "/DCTDecode") and "/SMask" in a
    assert k["/Filter"] == "/FlateDecode" and "/Mask" in k                 # colour-key picture untouched
    assert r.rows[0][5] == "1 made smaller, 1 left as they are"


def test_lossless_merges_repeats_and_never_saves_a_bigger_copy(tmp_path):
    src = tmp_path / "twice.pdf"
    pic = photo(1000, 800, seed=3)
    pic.save(src, save_all=True, append_images=[pic.copy()])   # the same picture stored twice
    r = app.compute(form([src], preset=core.LOSSLESS, strip=True))
    out = tmp_path / "twice (compressed).pdf"
    assert len(PdfReader(str(out)).pages) == 2
    assert out.stat().st_size < src.stat().st_size * 0.6        # one copy of the picture instead of two
    assert int(r.rows[0][4].rstrip("%")) >= 40
    again = app.compute(form([out], preset=core.LOSSLESS))
    assert "no copy was saved" in again.rows[0][6]
    assert not (tmp_path / "twice (compressed) (compressed).pdf").exists()
    assert dict(again.items)["Files made smaller"] == "0 of 1"


def test_protected_signed_damaged_and_bad_settings(tmp_path):
    with pytest.raises(InputError):
        app.compute(form([]))
    txt = tmp_path / "a.txt"
    txt.write_text("x")
    with pytest.raises(InputError, match="not a PDF"):
        app.compute(form([txt]))
    plain = make_pdf(tmp_path / "plain.pdf", ["Hello"])
    with pytest.raises(InputError, match="resolution"):
        app.compute(form([plain], preset=core.CUSTOM, dpi="5000"))
    with pytest.raises(InputError, match="JPEG quality"):
        app.compute(form([plain], preset=core.CUSTOM, quality="abc"))
    locked = tmp_path / "locked.pdf"
    w = PdfWriter(clone_from=str(plain))
    w.encrypt(user_password="", owner_password="owner")
    with open(locked, "wb") as f:
        w.write(f)
    signed = tmp_path / "signed.pdf"
    w = PdfWriter(clone_from=str(plain))
    w.root_object[NameObject("/AcroForm")] = DictionaryObject({NameObject("/SigFlags"): NumberObject(3),
                                                               NameObject("/Fields"): ArrayObject()})
    with open(signed, "wb") as f:
        w.write(f)
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"%PDF-1.4 nothing here")
    r = app.compute(form([locked, signed, broken]))
    notes = [row[6] for row in r.rows]
    assert "permission limits" in notes[0] and "digitally signed" in notes[1]
    assert "could not be read" in notes[2] or "Could not be compressed" in notes[2]
    assert dict(r.items)["Files made smaller"] == "0 of 3" and len(list(tmp_path.glob("*(compressed)*"))) == 0


def test_settings_and_sizes_by_hand():
    assert core.settings(core.BALANCED, "", "") == (150, 75) and core.settings(core.LOSSLESS, "", "") is None
    assert core.settings(core.CUSTOM, "96", "55") == (96, 55)
    assert core.saved_percent(1000, 250) == "75%" and core.saved_percent(0, 0) == "0%"
    assert core.size_text(1536) == "1.5 KB" and core.size_text(512) == "512 bytes"

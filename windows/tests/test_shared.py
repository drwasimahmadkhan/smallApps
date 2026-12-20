import pytest

from smallapps_win.spec import InputError, Input, human_size, number


def test_number_parsing():
    assert number("1,234.5", "x") == 1234.5
    assert number("3", "x", integer=True) == 3
    with pytest.raises(InputError):
        number("abc", "x")
    with pytest.raises(InputError):
        number("-1", "x", minimum=0)
    with pytest.raises(InputError):
        number("1.5", "x", integer=True)


def test_human_size():
    assert human_size(0) == "0 B"
    assert human_size(1536) == "1.5 KB"
    assert human_size(5 * 1024 ** 3) == "5.0 GB"


def test_input_validation():
    with pytest.raises(ValueError):
        Input("a", "A", type="nope")
    with pytest.raises(ValueError):
        Input("a", "A", type="select")


def test_files_helpers(tmp_path):
    from smallapps_win.files import output_file, page_ranges, split_paths, unique_path

    a = tmp_path / "a.pdf"
    a.write_text("x")
    assert split_paths(f'"{a}";\n{a}') == [a, a]
    with pytest.raises(InputError):
        split_paths("", "PDFs")
    with pytest.raises(InputError):
        split_paths(str(tmp_path / "missing.pdf"))
    with pytest.raises(InputError):
        split_paths(str(a), suffixes=(".png",))
    assert unique_path(a).name == "a (2).pdf"
    assert output_file("", a, ".pdf").name == "a (2).pdf"
    assert output_file(str(tmp_path / "out"), a, ".pdf").name == "out.pdf"
    assert page_ranges("1-3, 5, 8-", 9) == [0, 1, 2, 4, 7, 8]
    assert page_ranges("all", 2) == [0, 1]
    for bad in ("0", "3-1", "10", "x", "-"):
        with pytest.raises(InputError):
            page_ranges(bad, 9)


def test_password_input_type_and_stamp_text():
    from smallapps_win.pdf import check_stamp_text, text_width
    from smallapps_win.spec import Input, InputError

    assert Input("pw", "Password", "password").type == "password"
    assert check_stamp_text("  Draft  ") == "Draft"
    assert abs(text_width("Hello", 10) - 22.78) < 1e-9
    import pytest

    with pytest.raises(InputError):
        check_stamp_text("")


def test_images_collect_and_save(tmp_path):
    import pytest
    from PIL import Image

    from smallapps_win.images import collect, make_test_image, save_image, size_text
    from smallapps_win.spec import InputError

    a = make_test_image(tmp_path / "B.jpg")
    make_test_image(tmp_path / "a.png", mode="RGBA")
    (tmp_path / "x.txt").write_text("x")
    got = collect(str(a), str(tmp_path))
    assert [p.name for p in got] == ["B.jpg", "a.png"]  # picked file first, no repeats
    with pytest.raises(InputError):
        collect("", "")
    with pytest.raises(InputError):
        collect("", str(tmp_path / "missing"))
    out = save_image(Image.open(tmp_path / "a.png"), tmp_path / "flat.jpg")
    assert Image.open(out).mode == "RGB" and not (tmp_path / "flat.jpg.part").exists()
    assert size_text(512) == "512 bytes" and size_text(2048) == "2.0 KB"


def test_pdf_limits(tmp_path, monkeypatch):
    from smallapps_win import pdf
    from smallapps_win.testing import make_pdf

    doc = make_pdf(tmp_path / "doc.pdf", ["a", "b", "c"])
    assert len(pdf.open_pdf(doc).pages) == 3
    assert pdf.is_encrypted(doc) is False
    monkeypatch.setattr(pdf, "MAX_PDF_PAGES", 2)
    with pytest.raises(InputError, match="3 pages"):
        pdf.open_pdf(doc)
    monkeypatch.setattr(pdf, "MAX_PDF_BYTES", 10)
    with pytest.raises(InputError, match="larger than"):
        pdf.open_pdf(doc)
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"not a pdf")
    monkeypatch.setattr(pdf, "MAX_PDF_BYTES", 10**9)
    with pytest.raises(InputError, match="could not be read"):
        pdf.is_encrypted(bad)


def test_image_bomb_is_refused(tmp_path, monkeypatch):
    from PIL import Image

    from smallapps_win.images import make_test_image, open_image

    p = make_test_image(tmp_path / "big.png", size=(100, 100))
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 1000)
    with pytest.raises(ValueError, match="too large"):
        open_image(p)


def test_pdf_save_cleans_part_file_on_write_error(tmp_path):
    from smallapps_win import pdf

    out = tmp_path / "out.pdf"

    class BadWriter:
        def write(self, f):
            f.write(b"%PDF")
            raise OSError("disk full")

    with pytest.raises(OSError, match="disk full"):
        pdf.save(BadWriter(), out)
    assert not out.exists()
    assert not (tmp_path / "out.pdf.part").exists()


def test_pdf_save_success_leaves_no_part_file(tmp_path):
    from smallapps_win import pdf

    out = tmp_path / "out.pdf"

    class GoodWriter:
        def write(self, f):
            f.write(b"%PDF-1.4")

    assert pdf.save(GoodWriter(), out) == out
    assert out.read_bytes() == b"%PDF-1.4"
    assert not (tmp_path / "out.pdf.part").exists()


def test_gui_csv_cells_are_formula_safe():
    pytest.importorskip("tkinter")
    from smallapps_win import gui

    for raw in ("=1+1", "+SUM(A1)", "-2", "@cmd"):
        assert gui.csv_safe_cell(raw) == "'" + raw
    assert gui.csv_safe_cell("plain") == "plain"
    assert gui.csv_safe_cell("a=1") == "a=1"
    assert gui.csv_safe_cell(None) == ""

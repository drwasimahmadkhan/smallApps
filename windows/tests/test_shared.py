import pytest
from pathlib import Path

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


# ---------- junction-safe folder walking ----------

def _symlink(target, link, is_dir=False):
    import os

    try:
        os.symlink(target, link, target_is_directory=is_dir)
    except (OSError, NotImplementedError):
        pytest.skip("this system cannot make symlinks (Windows needs Developer Mode or admin)")


def test_is_link_stat_reparse_tags():
    import stat
    from types import SimpleNamespace

    from smallapps_win.files import is_link_stat

    reg_dir = stat.S_IFDIR | 0o755
    assert is_link_stat(SimpleNamespace(st_mode=stat.S_IFLNK | 0o777)) is True
    assert is_link_stat(SimpleNamespace(st_mode=reg_dir, st_reparse_tag=0xA0000003)) is True   # junction
    assert is_link_stat(SimpleNamespace(st_mode=reg_dir, st_reparse_tag=0xA000000C)) is True   # symlink
    assert is_link_stat(SimpleNamespace(st_mode=reg_dir, st_reparse_tag=0x9000001A)) is False  # OneDrive file
    assert is_link_stat(SimpleNamespace(st_mode=reg_dir)) is False                             # no tag (Linux)


def test_walk_skips_links_loops_and_output_folders(tmp_path):
    import os

    from smallapps_win.files import WalkStats, walk_files

    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.jpg").write_text("x")
    root = tmp_path / "root"
    (root / "sub").mkdir(parents=True)
    (root / "a.jpg").write_text("x")
    (root / "sub" / "b.jpg").write_text("x")
    for name in ("Resized", "resized (2)", "Out"):
        (root / name).mkdir()
        (root / name / "old.jpg").write_text("x")
    (root / "Resized copy").mkdir()                      # only the exact name and "name (n)" are skipped
    (root / "Resized copy" / "c.jpg").write_text("x")
    _symlink(outside, root / "to outside", is_dir=True)  # would leave the folder
    _symlink(root, root / "sub" / "loop", is_dir=True)   # would loop for ever
    _symlink(outside / "secret.jpg", root / "linked.jpg")

    st = WalkStats()
    got = list(walk_files(root, skip=[str(root / "Out")], skip_names=["Resized"], stats=st))
    rel = sorted(p.relative_to(root).as_posix() for p in got)
    assert rel == ["Resized copy/c.jpg", "a.jpg", "sub/b.jpg"]
    assert (st.links, st.skipped, st.unreadable) == (3, 3, 0)

    st = WalkStats()                                    # one level: folders (and folder links) are not entered
    assert sorted(p.name for p in walk_files(root, recursive=False, stats=st)) == ["a.jpg"]
    assert (st.links, st.skipped, st.unreadable) == (1, 0, 0)  # only the linked file counts
    assert os.path.isdir(root / "to outside")            # nothing was touched


def test_walk_counts_unreadable_folders(tmp_path, monkeypatch):
    import os

    from smallapps_win import files

    (tmp_path / "ok").mkdir()
    (tmp_path / "ok" / "x.png").write_text("x")
    (tmp_path / "locked").mkdir()
    (tmp_path / "locked" / "y.png").write_text("x")
    real = os.scandir

    def scandir(path):
        if os.path.basename(path) == "locked":
            raise PermissionError(13, "Access is denied", path)
        return real(path)

    monkeypatch.setattr(files.os, "scandir", scandir)
    st = files.WalkStats()
    assert [p.name for p in files.walk_files(tmp_path, stats=st)] == ["x.png"]
    assert (st.links, st.skipped, st.unreadable) == (0, 0, 1)


def test_walk_entry_without_cached_reparse_tag_is_checked_again(monkeypatch):
    from types import SimpleNamespace
    import stat

    from smallapps_win import files

    entry = SimpleNamespace(path="C:/x/junction", is_symlink=lambda: False,
                            stat=lambda follow_symlinks=True: SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x410,
                                                                              st_reparse_tag=0))
    monkeypatch.setattr(files, "is_link", lambda p: p == "C:/x/junction")
    assert files._entry_is_link(entry) is True
    plain = SimpleNamespace(path="C:/x/plain", is_symlink=lambda: False,
                            stat=lambda follow_symlinks=True: SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x10))
    assert files._entry_is_link(plain) is False


@pytest.mark.skipif(__import__("sys").platform != "win32", reason="junctions exist only on Windows")
def test_walk_skips_real_windows_junction(tmp_path):
    import _winapi

    from smallapps_win.files import WalkStats, is_link, walk_files

    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "o.jpg").write_text("x")
    root = tmp_path / "root"
    root.mkdir()
    (root / "r.jpg").write_text("x")
    _winapi.CreateJunction(str(outside), str(root / "jn"))
    _winapi.CreateJunction(str(root), str(root / "loop"))
    assert is_link(root / "jn")
    st = WalkStats()
    assert [p.name for p in walk_files(root, stats=st)] == ["r.jpg"]
    assert st.links == 2


def test_collect_recursive_is_junction_safe_and_skips_old_output(tmp_path):
    from smallapps_win.files import WalkStats
    from smallapps_win.images import collect, make_test_image

    outside = tmp_path / "outside"
    outside.mkdir()
    make_test_image(outside / "far.png")
    root = tmp_path / "photos"
    (root / "trip").mkdir(parents=True)
    (root / "Thumbnails (2)").mkdir()
    make_test_image(root / "A.jpg")
    make_test_image(root / "trip" / "b.png")
    make_test_image(root / "Thumbnails (2)" / "A.jpg")
    _symlink(outside, root / "jump", is_dir=True)
    st = WalkStats()
    got = collect("", str(root), True, skip_names=["Thumbnails"], stats=st)
    assert [p.relative_to(root).as_posix() for p in got] == ["A.jpg", "trip/b.png"]
    assert (st.links, st.skipped) == (1, 1)
    # without skip_names earlier results are still found (old behaviour), but the link is never followed
    assert len(collect("", str(root), True)) == 3


def test_collect_accepts_none_and_keeps_case_distinct_names(tmp_path):
    import sys

    from smallapps_win.images import collect, make_test_image

    make_test_image(tmp_path / "a.png")
    assert [p.name for p in collect(None, str(tmp_path))] == ["a.png"]  # used to crash: None.strip()
    with pytest.raises(InputError):
        collect(None, None)
    if sys.platform != "win32":  # Linux: a.png and A.png are two files and both are kept
        make_test_image(tmp_path / "A.png")
        assert sorted(p.name for p in collect("", str(tmp_path))) == ["A.png", "a.png"]


# ---------- 16-bit and 32-bit pictures ----------

def _px(img):
    return [img.getpixel((x, 0)) for x in range(img.width)]


def _gray(mode, values):
    import struct

    from PIL import Image

    fmt = {"I;16": "<%dH", "I;16B": ">%dH", "I": "<%di", "F": "<%df"}[mode]
    return Image.frombytes(mode, (len(values), 1), struct.pack(fmt % len(values), *values))


def test_to_8bit_scales_instead_of_clipping():
    from smallapps_win.images import flatten, to_8bit

    # 16-bit: v * 255 / 65535, rounded: 257 -> 1, 32768 -> 127.50 -> 128
    assert _px(to_8bit(_gray("I;16", [0, 257, 32768, 65535]))) == [0, 1, 128, 255]
    assert _px(to_8bit(_gray("I;16B", [0, 257, 32768, 65535]))) == [0, 1, 128, 255]  # not clipped at 255
    assert to_8bit(_gray("I;16B", [1])).mode == "L"
    # "I" holding 8-bit values stays as it is; 16-bit values scale by 255/65535 (1000 -> 3.89 -> 4)
    assert _px(to_8bit(_gray("I", [0, 100, 200, 255]))) == [0, 100, 200, 255]
    assert _px(to_8bit(_gray("I", [0, 1000, 65535]))) == [0, 4, 255]
    # bigger than 16-bit: by its own maximum (100000 / 200000 * 255 = 127.5 -> 128)
    assert _px(to_8bit(_gray("I", [0, 100000, 200000]))) == [0, 128, 255]
    # negative values: stretched from min to max ((0 + 100) / 200 * 255 = 127.5 -> 128)
    assert _px(to_8bit(_gray("I", [-100, 0, 100]))) == [0, 128, 255]
    # floats 0..1: * 255 (0.25 -> 63.75 -> 64)
    assert _px(to_8bit(_gray("F", [0.0, 0.25, 0.5, 1.0]))) == [0, 64, 128, 255]
    rgb = flatten(_gray("I;16B", [32768]))
    assert rgb.mode == "RGB" and rgb.getpixel((0, 0)) == (128, 128, 128)  # was white


def test_to_16bit():
    from smallapps_win.images import to_16bit

    out = to_16bit(_gray("I;16B", [0, 257, 32768, 65535]))
    assert out.mode == "I;16" and _px(out) == [0, 257, 32768, 65535]
    assert _px(to_16bit(_gray("I", [0, 1000, 65535]))) == [0, 1000, 65535]
    assert _px(to_16bit(_gray("I", [0, 100, 255]))) == [0, 25700, 65535]  # 8-bit data * 257
    assert _px(to_16bit(_gray("F", [0.0, 0.5, 1.0]))) == [0, 32768, 65535]  # 32767.5 -> 32768


def test_save_image_deep_pictures(tmp_path):
    from PIL import Image

    from smallapps_win.images import save_image

    mid16 = _gray("I;16B", [32768] * 16)
    jpg = Image.open(save_image(mid16, tmp_path / "a.jpg"))
    assert jpg.mode == "L" and abs(jpg.getpixel((0, 0)) - 128) <= 1
    webp = Image.open(save_image(mid16, tmp_path / "a.webp", quality=100))
    assert abs(webp.convert("L").getpixel((0, 0)) - 128) <= 2
    png = Image.open(save_image(mid16, tmp_path / "a.png"))           # 16-bit stays 16-bit by default
    assert png.mode == "I;16" and png.getpixel((0, 0)) == 32768
    tif = Image.open(save_image(mid16, tmp_path / "a.tif"))
    assert tif.mode == "I;16" and tif.getpixel((0, 0)) == 32768
    png8 = Image.open(save_image(mid16, tmp_path / "b.png", keep_depth=False))
    assert png8.mode == "L" and png8.getpixel((0, 0)) == 128
    deep32 = _gray("I", [40000] * 4)
    assert Image.open(save_image(deep32, tmp_path / "c.png")).getpixel((0, 0)) == 156  # 155.65 -> 156, 8-bit
    kept = Image.open(save_image(deep32, tmp_path / "d.png", keep_depth=True))
    assert kept.mode == "I;16" and kept.getpixel((0, 0)) == 40000
    flt = Image.open(save_image(_gray("F", [0.5] * 4), tmp_path / "e.tif", keep_depth=True))
    assert flt.mode == "I;16" and flt.getpixel((0, 0)) == 32768
    bmp = Image.open(save_image(_gray("F", [0.5] * 4), tmp_path / "e.bmp"))
    assert bmp.getpixel((0, 0)) == 128


# ---------- colour profiles ----------

def _icc(space: bytes) -> bytes:
    return b"\0" * 16 + space + b"XYZ " + b"\0" * 104


def test_save_image_keeps_matching_icc_profile(tmp_path):
    from PIL import Image

    from smallapps_win.images import save_image

    rgb_icc, gray_icc, cmyk_icc = _icc(b"RGB "), _icc(b"GRAY"), _icc(b"CMYK")
    img = Image.new("RGB", (8, 8), (10, 200, 30))
    img.info["icc_profile"] = rgb_icc
    for ext in (".jpg", ".webp", ".png", ".tif"):
        assert Image.open(save_image(img, tmp_path / f"rgb{ext}")).info.get("icc_profile") == rgb_icc, ext
    assert "icc_profile" not in Image.open(save_image(img, tmp_path / "drop.jpg", icc_profile=b"")).info
    rgba = Image.new("RGBA", (8, 8), (1, 2, 3, 100))
    assert Image.open(save_image(rgba, tmp_path / "given.jpg", icc_profile=rgb_icc)).info.get("icc_profile") == rgb_icc
    gray = Image.new("L", (8, 8), 90)
    gray.info["icc_profile"] = gray_icc
    assert Image.open(save_image(gray, tmp_path / "g.jpg")).info.get("icc_profile") == gray_icc
    assert "icc_profile" not in Image.open(save_image(gray, tmp_path / "g.webp")).info  # WebP is RGB inside
    cmyk = Image.new("CMYK", (8, 8), (0, 50, 100, 0))
    cmyk.info["icc_profile"] = cmyk_icc
    for ext in (".jpg", ".png"):  # turned into RGB, so a CMYK profile would be wrong
        assert "icc_profile" not in Image.open(save_image(cmyk, tmp_path / f"c{ext}")).info, ext


# ---------- save failures ----------

def test_save_image_disk_full_and_long_path_are_friendly(tmp_path, monkeypatch):
    import errno

    from PIL import Image

    from smallapps_win.images import save_image

    img = Image.new("RGB", (4, 4))
    real_save = Image.Image.save

    def failing(err):
        def save(self, fp, *a, **k):
            real_save(self, fp, *a, **k)  # half-written file left behind
            raise err
        return save

    monkeypatch.setattr(Image.Image, "save", failing(OSError(errno.ENOSPC, "No space left on device")))
    with pytest.raises(InputError, match="disk is full"):
        save_image(img, tmp_path / "a.jpg")
    monkeypatch.setattr(Image.Image, "save", failing(OSError(errno.ENAMETOOLONG, "File name too long")))
    with pytest.raises(InputError, match="path is too long"):
        save_image(img, tmp_path / "b.jpg")
    monkeypatch.setattr(Image.Image, "save", failing(OSError("encoder error -2")))  # not a file-system error
    with pytest.raises(OSError, match="encoder error"):
        save_image(img, tmp_path / "c.jpg")
    assert list(tmp_path.iterdir()) == []  # no .part files and no results


def test_write_error_message_windows_codes(tmp_path):
    from smallapps_win.files import is_write_error, write_error_message

    class WinError(OSError):
        def __init__(self, code):
            super().__init__(None, "x")
            self.winerror = code

    p = tmp_path / "a.pdf"
    assert "disk is full" in write_error_message(p, WinError(112))
    assert "path is too long" in write_error_message(p, WinError(206))
    assert "folder was not found" in write_error_message(p, WinError(3))
    assert is_write_error(WinError(112)) and not is_write_error(OSError("cannot write mode X"))
    assert not is_write_error(ValueError("x"))


def test_pdf_save_failures_remove_partial_file(tmp_path):
    import errno

    from smallapps_win.pdf import save

    class Writer:
        def __init__(self, err):
            self.err = err

        def write(self, f):
            f.write(b"%PDF-1.4 partial")
            raise self.err

    with pytest.raises(InputError, match="disk is full"):
        save(Writer(OSError(errno.ENOSPC, "No space left on device")), tmp_path / "a.pdf")
    with pytest.raises(InputError, match="Close it if it is open"):
        save(Writer(PermissionError(errno.EACCES, "denied")), tmp_path / "b.pdf")
    with pytest.raises(ValueError):
        save(Writer(ValueError("broken object")), tmp_path / "c.pdf")
    assert list(tmp_path.iterdir()) == []


def test_pdf_save_never_replaces_a_users_part_file(tmp_path):
    from smallapps_win.pdf import save

    keep = tmp_path / "report.pdf.part"
    keep.write_bytes(b"the user's own file")

    class Writer:
        def write(self, f):
            f.write(b"%PDF-1.4 done")

    out = save(Writer(), tmp_path / "report.pdf")
    assert out.read_bytes() == b"%PDF-1.4 done"
    assert keep.read_bytes() == b"the user's own file"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["report.pdf", "report.pdf.part"]


# ---------- output names ----------

def test_output_file_keeps_allowed_extensions(tmp_path):
    from smallapps_win.files import output_file

    d = tmp_path / "in.jpg"
    assert output_file(str(tmp_path / "photo.jpeg"), d, ".jpg").name == "photo.jpeg"   # was photo.jpeg.jpg
    assert output_file(str(tmp_path / "PHOTO.JPG"), d, ".jpg").name == "PHOTO.JPG"
    assert output_file(str(tmp_path / "scan.tiff"), d, ".tif").name == "scan.tiff"
    assert output_file(str(tmp_path / "r.htm"), d, ".html").name == "r.htm"
    assert output_file(str(tmp_path / "x.png"), d, ".jpg").name == "x.png.jpg"          # not allowed: added
    assert output_file(str(tmp_path / "x.png"), d, ".jpg", allowed=(".png",)).name == "x.png"
    assert output_file(str(tmp_path / "v1.2"), d, ".pdf").name == "v1.2.pdf"
    (tmp_path / "photo.jpeg").write_text("x")
    assert output_file(str(tmp_path / "photo.jpeg"), d, ".jpg").name == "photo (2).jpeg"


# ---------- test images ----------

def test_make_test_image_taken_alone(tmp_path):
    from PIL import Image

    from smallapps_win.images import make_test_image

    def taken(p):
        return Image.open(p).getexif().get_ifd(0x8769).get(0x9003)

    assert taken(make_test_image(tmp_path / "a.jpg", taken="2020:01:02 03:04:05")) == "2020:01:02 03:04:05"
    assert taken(make_test_image(tmp_path / "b.jpg", exif_orientation=6)) == "2024:05:06 07:08:09"
    assert len(Image.open(make_test_image(tmp_path / "c.jpg")).getexif()) == 0  # no EXIF unless asked


# ---------- result window ----------

def test_table_rows_note_and_clipboard_text():
    from smallapps_win.spec import MAX_TABLE_ROWS, Result, clipboard_text, table_rows_note, with_rows_note

    assert MAX_TABLE_ROWS == 5000
    assert table_rows_note(5000) == "" and with_rows_note("Done.", 10) == "Done."
    assert table_rows_note(5001) == ("Showing the first 5,000 of 5,001 rows; 1 more row is not shown here. "
                                     "Copy and Export CSV include every row.")
    assert with_rows_note("Done.", 12345) == ("Done. Showing the first 5,000 of 12,345 rows; 7,345 more rows are "
                                               "not shown here. Copy and Export CSV include every row.")
    assert with_rows_note("", 3, shown=2).startswith("Showing the first 2 of 3 rows")
    r = Result(items=[("Files", "2")], text="hello", columns=["a", "b"], rows=[[1, 2], ["x", None]])
    assert clipboard_text(r) == "Files: 2\nhello\na\tb\n1\t2\nx\tNone"
    assert clipboard_text(Result(items=[("Total", "5")])) == "Total: 5"


# ---------- spec.number: plain decimals only ----------

def test_number_reads_plain_decimals_and_grouping():
    assert number("42", "x") == 42
    assert number(" -3.5 ", "x") == -3.5           # surrounding spaces are ignored, as on the web
    assert number("+.5", "x") == 0.5
    assert number("7.", "x") == 7
    assert number("1,234,567", "x") == 1234567     # thousands
    assert number("1,23,45,678", "x") == 12345678  # lakh
    assert number("12,34,567.25", "x") == 1234567.25
    assert number("-1,234.5", "x") == -1234.5
    assert number("1,00,000", "Rent", integer=True) == 100000 and isinstance(number("5", "x", integer=True), int)
    assert number(12, "x") == 12 and number(2.5, "x") == 2.5


@pytest.mark.parametrize("text", ["1_000", "1e3", "3.6E-2", "nan", "NaN", "inf", "-Infinity", "0x10", "1 000",
                                  "12abc", "--1", ".", "-", "", "   ", "\u0665", "\uff15", "1.2.3", "e5",
                                  "1e400"])
def test_number_refuses_other_forms_naming_the_field(text):
    with pytest.raises(InputError, match=r"^Enter a valid number for Monthly rent\.$"):
        number(text, "Monthly rent")


@pytest.mark.parametrize("text", ["1,5", "120,50", ",5", "1,2345", "123,45,678", "1,,234", "1,234,5"])
def test_number_explains_misplaced_commas(text):
    with pytest.raises(InputError, match=r"^Commas in Amount may only group thousands, like 1,234,567 or "
                                         r"1,23,45,678\. Use a point for decimals, like 1\.5\.$"):
        number(text, "Amount")


def test_number_exponent_only_when_asked_and_odd_values():
    from smallapps_win.spec import read_number

    assert number("1e3", "x", exponent=True) == 1000
    assert number("-3.6E-2", "x", exponent=True) == -0.036
    assert number("1,234e2", "x", exponent=True) == 123400
    for bad in ("1e400", "nan", "1_0e2", "e3", "1e"):
        with pytest.raises(InputError, match="valid number for x"):
            number(bad, "x", exponent=True)
    for bad in (True, float("nan"), float("inf"), 10 ** 400, None):
        with pytest.raises(InputError, match="valid number for x"):
            number(bad, "x")
    assert read_number("1,23,456") == 123456 and read_number("1_000") is None
    with pytest.raises(InputError, match="at most 36500"):
        number("1,000,000,000", "Days", maximum=36500)


# ---------- Browse… dialog for file inputs ----------

def test_browse_dialog_choice():
    from smallapps_win.spec import browse_dialog

    csv_types = [("CSV book", "*.csv"), ("All files", "*.*")]
    assert browse_dialog(Input("f", "F", "folder")) == ("askdirectory", {})
    assert browse_dialog(Input("f", "F", "file", filetypes=csv_types)) == ("askopenfilename", {"filetypes": csv_types})
    assert browse_dialog(Input("f", "F", "files")) == ("askopenfilenames", {"filetypes": [("All files", "*.*")]})
    # a book: Save-as style, takes a new name, and an existing book is opened (no "replace?" question)
    assert browse_dialog(Input("b", "Book", "file", filetypes=csv_types, new_ok=True)) == (
        "asksaveasfilename", {"filetypes": csv_types, "defaultextension": ".csv", "confirmoverwrite": False})
    # savefile keeps the overwrite question; only the first pattern becomes the default extension
    assert browse_dialog(Input("o", "Out", "savefile", filetypes=[("CSV files", "*.csv *.txt")])) == (
        "asksaveasfilename", {"filetypes": [("CSV files", "*.csv *.txt")], "defaultextension": ".csv"})
    assert browse_dialog(Input("o", "Out", "savefile")) == (
        "asksaveasfilename", {"filetypes": [("All files", "*.*")], "defaultextension": ""})
    assert Input("b", "Book", "file").new_ok is False
    for typ in ("text", "folder", "files", "savefile"):
        with pytest.raises(ValueError, match="new_ok"):
            Input("b", "Book", typ, new_ok=True)


# ---------- images keep their resolution ----------

def test_save_image_keeps_source_dpi(tmp_path):
    from PIL import Image

    from smallapps_win.images import open_image, save_image

    src = tmp_path / "scan.jpg"
    Image.new("RGB", (40, 30), (120, 60, 30)).save(src, "JPEG", dpi=(300, 300))  # JFIF header only, no EXIF
    img = open_image(src)
    assert img.info.get("dpi") == (300, 300) and "exif" not in img.info

    def dpi_of(p):
        d = Image.open(p).info.get("dpi")
        return None if d is None else tuple(round(float(x)) for x in d)  # PNG stores dots per metre: 299.9994

    for ext in (".jpg", ".png", ".tif", ".bmp"):
        assert dpi_of(save_image(img, tmp_path / f"out{ext}")) == (300, 300), ext
    save_image(img, tmp_path / "out.webp")  # WebP has no resolution: saved without one
    rgba = img.convert("RGBA")              # flatten() makes a new picture; the dpi is still kept
    assert dpi_of(save_image(rgba, tmp_path / "flat.jpg")) == (300, 300)
    assert dpi_of(save_image(img, tmp_path / "set.jpg", dpi=(72, 96))) == (72, 96)
    assert dpi_of(save_image(img, tmp_path / "drop.jpg", dpi=())) is None
    assert dpi_of(save_image(Image.new("RGB", (4, 4)), tmp_path / "none.jpg")) is None  # none to keep
    odd = Image.new("RGB", (4, 4))
    odd.info["dpi"] = (0, 0)  # broken header values are not written
    assert dpi_of(save_image(odd, tmp_path / "zero.png")) is None


# ---------- PDF save never replaces a file that appeared meanwhile ----------

def test_pdf_save_refuses_a_file_that_appeared_meanwhile(tmp_path):
    from smallapps_win.pdf import save

    out = tmp_path / "merged.pdf"

    class Racing:
        def write(self, f):
            f.write(b"%PDF-1.4 ours")
            out.write_bytes(b"someone else's file")  # appears after the name was chosen

    with pytest.raises(InputError, match="appeared in .* nothing was saved"):
        save(Racing(), out)
    assert out.read_bytes() == b"someone else's file"
    assert [p.name for p in tmp_path.iterdir()] == ["merged.pdf"]  # no .part left behind

    class Done:
        def write(self, f):
            f.write(b"%PDF-1.4 done")

    assert save(Done(), tmp_path / "new.pdf").read_bytes() == b"%PDF-1.4 done"
    assert save(Done(), out, overwrite=True).read_bytes() == b"%PDF-1.4 done"  # replacing on purpose still works
    assert sorted(p.name for p in tmp_path.iterdir()) == ["merged.pdf", "new.pdf"]


def test_move_no_replace_without_hard_links(tmp_path, monkeypatch):
    import errno
    import os

    from smallapps_win import files

    def no_links(a, b):
        raise PermissionError(errno.EPERM, "Operation not permitted")  # what a FAT32 USB drive answers

    monkeypatch.setattr(files.os, "link", no_links)
    tmp, out = tmp_path / "a.part", tmp_path / "a.pdf"
    tmp.write_bytes(b"new")
    files.move_no_replace(tmp, out)
    assert out.read_bytes() == b"new" and not tmp.exists()
    tmp.write_bytes(b"newer")
    with pytest.raises(FileExistsError):
        files.move_no_replace(tmp, out)
    assert out.read_bytes() == b"new" and tmp.read_bytes() == b"newer"
    monkeypatch.undo()
    with pytest.raises(FileExistsError):  # with hard links: refused too, nothing changed
        files.move_no_replace(tmp, out)
    assert out.read_bytes() == b"new" and tmp.read_bytes() == b"newer"
    os.remove(out)
    files.move_no_replace(tmp, out)
    assert out.read_bytes() == b"newer" and not tmp.exists()


def test_csv_safe_cell_guards_formulas_but_keeps_numbers():
    from smallapps_win.files import csv_safe_cell
    assert csv_safe_cell("=SUM(A1:A3)") == "'=SUM(A1:A3)"
    assert csv_safe_cell("- 10%") == "'- 10%"
    assert csv_safe_cell("-- comment") == "'-- comment"
    assert csv_safe_cell("@cmd") == "'@cmd"
    assert csv_safe_cell("+92 300 1234567") == "'+92 300 1234567"
    assert csv_safe_cell("-1,250.50") == "-1,250.50"
    assert csv_safe_cell("-12,50,000") == "-12,50,000"
    assert csv_safe_cell("+5%") == "+5%"
    assert csv_safe_cell("Rent") == "Rent"
    assert csv_safe_cell(None) == ""
    assert csv_safe_cell(-3) == "-3"


def test_save_image_never_replaces_a_file_that_appears_meanwhile(tmp_path, monkeypatch):
    from PIL import Image
    from smallapps_win import images
    from smallapps_win.spec import InputError

    own_part = tmp_path / "out.png.part"
    own_part.write_bytes(b"user's own file")
    out = tmp_path / "out.png"
    real_save = Image.Image.save

    def save_then_race(self, fp, *a, **kw):
        real_save(self, fp, *a, **kw)
        out.write_bytes(b"other program")  # a file appears at `out` after the name was chosen

    monkeypatch.setattr(Image.Image, "save", save_then_race)
    with pytest.raises(InputError, match="appeared"):
        images.save_image(Image.new("RGB", (2, 2)), out)
    assert out.read_bytes() == b"other program"
    assert own_part.read_bytes() == b"user's own file"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["out.png", "out.png.part"]


def test_save_image_replaces_a_file_the_caller_chose(tmp_path):
    from PIL import Image
    from smallapps_win import images

    out = tmp_path / "photo.png"
    images.save_image(Image.new("RGB", (2, 2), (255, 0, 0)), out)
    images.save_image(Image.new("RGB", (3, 3), (0, 0, 255)), out)  # in-place edit of an existing file
    with Image.open(out) as im:
        assert im.size == (3, 3) and im.getpixel((0, 0)) == (0, 0, 255)
    assert [p.name for p in tmp_path.iterdir()] == ["photo.png"]


def test_remove_partial_clears_read_only_bit_and_retries(tmp_path, monkeypatch):
    import os
    import stat
    from pathlib import Path

    from smallapps_win import files

    part = tmp_path / "a.pdf.part"
    part.write_bytes(b"half")
    os.chmod(part, stat.S_IREAD)  # what shutil.copy2 does with a read-only source
    real_unlink, calls = Path.unlink, []

    def windows_unlink(self, missing_ok=False):
        calls.append(self.name)
        if self.exists() and not os.stat(self).st_mode & stat.S_IWRITE:
            raise PermissionError(13, "Access is denied")  # Windows refuses to delete a read-only file
        return real_unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", windows_unlink)
    files.remove_partial(part)
    assert not part.exists()
    assert calls == ["a.pdf.part", "a.pdf.part"]  # refused once, then deleted after the chmod
    files.remove_partial(part)  # already gone: no error
    assert not part.exists()


def test_move_no_replace_removes_read_only_temp_file(tmp_path, monkeypatch):
    import os
    import stat
    from pathlib import Path

    from smallapps_win import files

    real_unlink = Path.unlink

    def windows_unlink(self, missing_ok=False):
        if self.exists() and not os.stat(self).st_mode & stat.S_IWRITE:
            raise PermissionError(13, "Access is denied")
        return real_unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", windows_unlink)
    tmp, out = tmp_path / "b.copying", tmp_path / "b.txt"
    tmp.write_bytes(b"data")
    os.chmod(tmp, stat.S_IREAD)
    files.move_no_replace(tmp, out)
    assert out.read_bytes() == b"data"
    assert not tmp.exists()  # no hard-linked leftover next to the result


def test_run_batch_skips_one_failed_save_and_keeps_the_table(tmp_path, monkeypatch):
    from PIL import Image
    from smallapps_win import images
    from smallapps_win.spec import InputError, fail

    assert not issubclass(InputError, ValueError)  # why run_batch must name it
    a, b = tmp_path / "a.png", tmp_path / "b.png"
    for p in (a, b):
        Image.new("RGB", (4, 3)).save(p)
    out = tmp_path / "out"
    out.mkdir()
    real_save = images.save_image

    def save(img, path, *args, **kw):
        if path.stem == "a":
            fail(f"Cannot write {path}: the disk is full. Free some space or choose another drive.")
        return real_save(img, path, *args, **kw)

    monkeypatch.setattr(images, "save_image", save)
    rows, ok = images.run_batch([a, b], out, lambda p: (images.open_image(p), ".png"))
    assert ok == 1
    assert rows[0][0] == "a.png" and rows[0][1].startswith("Skipped: Cannot write") and "disk is full" in rows[0][1]
    assert rows[1][:3] == ["b.png", "b.png", "4×3"]
    assert [p.name for p in out.iterdir()] == ["b.png"]


# ---------- CSV books: every app that keeps its records in a CSV guards formula-like cells ----------

_APPS_DIR = Path(__file__).resolve().parents[1] / "apps"
_BOOK_APPS = sorted(p.parent.name for p in _APPS_DIR.glob("*/core.py")
                    if "def cell_out(value)" in p.read_text(encoding="utf-8")
                    and ("def append_row(" in p.read_text(encoding="utf-8")
                         or "def append_rows(" in p.read_text(encoding="utf-8")))


def test_book_apps_are_found():
    assert len(_BOOK_APPS) >= 40 and "customer-ledger-khata" in _BOOK_APPS and "to-do-desktop" in _BOOK_APPS


@pytest.mark.parametrize("slug", _BOOK_APPS)
def test_book_csv_cells_are_formula_safe_and_read_back(slug, tmp_path):
    import csv

    from smallapps_win import loader
    from smallapps_win.spec import InputError

    core = loader.load(_APPS_DIR / slug / "core.py")
    cols = ["Date", "Item", "Note"]
    typed = [{"Date": "16-Dec-2026", "Item": "-5 kg flour", "Note": "=HYPERLINK(\"x\")"},
             {"Date": "17-Dec-2026", "Item": "@home", "Note": "'quoted"},
             {"Date": "18-Dec-2026", "Item": "-1,250", "Note": "+5%"}]
    book = tmp_path / "book.csv"
    if hasattr(core, "append_row"):
        for row in typed:
            core.append_row(book, cols, row)
    else:
        core.append_rows(book, cols, typed)
    cells = list(csv.reader(book.read_text(encoding="utf-8-sig").splitlines()))
    assert cells[0] == cols
    assert cells[1][1:] == ["'-5 kg flour", "'=HYPERLINK(\"x\")"]   # Excel shows these as text
    assert cells[2][1:] == ["'@home", "''quoted"]
    assert cells[3][1:] == ["-1,250", "+5%"]                          # plain numbers stay numbers
    back = [e for _, e in core.read_book(book, cols)]
    assert back == typed                                              # and everything reads back as typed
    other = tmp_path / "statement.csv"
    other.write_text("Txn ID,Amount\n1,500\n", encoding="utf-8")
    with pytest.raises(InputError, match="does not look like a book made by this app"):
        core.read_book(other, cols)

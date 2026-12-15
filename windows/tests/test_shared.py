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

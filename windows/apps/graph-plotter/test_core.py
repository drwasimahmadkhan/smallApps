import math

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(__import__("pathlib").Path(__file__).with_name("core.py"))


def V(**kw):
    v = {"functions": "x^2 - 4", "x_from": "-5", "x_to": "5", "y_from": "", "y_to": "", "angles": "Radians",
         "step": ""}
    v.update(kw)
    return v


def test_reads_functions_as_written_in_books():
    # worked by hand: 2(2)^2 + 3 = 11;  -x^2 at 3 = -9 (not +9);  2^3^2 = 2^9 = 512;  3(x+1)^2 at 1 = 12
    assert core.compile_function("2x^2 + 3")(2) == 11
    assert core.compile_function("-x^2")(3) == -9
    assert core.compile_function("2^3^2")(0) == 512
    assert core.compile_function("3(x+1)^2")(1) == 12
    assert core.compile_function("y = (x+1)(x-1)")(3) == 8
    assert core.compile_function("log(1000) + ln(e)")(0) == pytest.approx(4)
    assert core.compile_function("(-8)^(1/3)")(0) == pytest.approx(-2)      # real cube root
    assert core.compile_function("sin 2x")(math.pi / 4) == pytest.approx(1)  # sin(2x), as in books
    # where there is no real value the answer is None (a gap), never an error or a complex number
    assert core.compile_function("1/x")(0) is None
    assert core.compile_function("sqrt(x)")(-1) is None
    assert core.compile_function("(-2)^0.5")(0) is None


def test_degrees_are_exact_at_quarter_turns():
    sin = core.compile_function("sin(x)", degrees=True)
    tan = core.compile_function("tan(x)", degrees=True)
    assert sin(30) == pytest.approx(0.5)
    assert sin(180) == 0 and sin(-90) == -1
    assert tan(45) == pytest.approx(1)
    assert tan(90) is None and tan(270) is None


def test_zeros_lowest_and_highest_point_of_a_parabola():
    # x^2 - 4 = 0 at x = -2 and 2; lowest point -4 at x = 0; on [-5, 5] highest 21 at the ends; f(0) = -4
    res = core.analyse(V())
    items = dict(res.items)
    assert items["y = x^2 - 4"] == "crosses zero at x = -2, 2"
    assert items["  lowest point"] == "-4 at x = 0"
    assert items["  highest point"] == "21 at x = -5"
    assert items["  meets the y axis at"] == "y = -4"
    # table: about 10 rows, step 1 from -5 to 5 -> 11 rows; f(-5) = 21, f(1) = -3
    assert len(res.rows) == 11
    assert res.rows[0] == ["-5", "21"] and res.rows[6] == ["1", "-3"]


def test_sine_zeros_and_no_false_zero_at_an_asymptote():
    res = core.analyse(V(functions="sin(x)\n1/x\ntan(x)", x_from="-4", x_to="4", step="0.5"))
    items = res.items
    assert items[0] == ("y = sin(x) (blue)", "crosses zero at x = -3.14159, 0, 3.14159")
    one_over_x = [b for a, b in items if a == "y = 1/x (red)"][0]
    assert one_over_x == "never zero in this range"            # it changes sign at 0 but never equals 0
    tan_line = [b for a, b in items if a == "y = tan(x) (green)"][0]
    assert tan_line == "crosses zero at x = -3.14159, 0, 3.14159"   # not at +-pi/2, where it jumps
    assert res.columns == ["x", "y1 = sin(x)", "y2 = 1/x", "y3 = tan(x)"]
    # tan x has no highest point on [-4, 4]: it runs off to infinity just left of pi/2 = 1.5708
    tan_high = [b for a, b in items if a == "  highest point"][2]
    assert tan_high.startswith("none (runs off without limit near x = 1.57")
    assert [b for a, b in items if a == "  lowest point"][1].startswith("none (runs off")   # 1/x near 0
    assert [b for a, b in items if a == "  gaps"][0] == "no value at x = 0"
    # a quarter circle: zero at both ends -3 and 3 even though there is no value beyond them
    circle = core.analyse(V(functions="sqrt(9 - x^2)"))
    assert dict(circle.items)["y = sqrt(9 - x^2)"] == "crosses zero at x = -3, 3"
    assert dict(circle.items)["  highest point"] == "3 at x = 0"
    assert res.rows[8][2] == "undefined"                         # x = 0 for 1/x
    assert len(res.rows) == 17


def test_table_steps_are_clean_decimals():
    res = core.analyse(V(functions="x^2", x_from="0", x_to="1", step="0.1"))
    xs = [r[0] for r in res.rows]
    assert xs == ["0", "0.1", "0.2", "0.3", "0.4", "0.5", "0.6", "0.7", "0.8", "0.9", "1"]
    assert res.rows[3][1] == "0.09"     # 0.3^2


def test_picture_is_drawn_and_never_replaces_a_file(tmp_path):
    from PIL import Image

    (tmp_path / "Graph.png").write_bytes(b"keep me")
    out = core.Path(tmp_path / "Graph.png")
    from smallapps_win.files import output_file
    target = output_file(str(out), out, ".png")
    res = core.analyse(V(functions="x", x_from="-5", x_to="5", y_from="-5", y_to="5"), target)
    assert (tmp_path / "Graph.png").read_bytes() == b"keep me"
    assert res.saved.name == "Graph (2).png"
    img = Image.open(res.saved).convert("RGB")
    assert img.size == (1000, 700)
    blue = sum(n for n, c in img.getcolors(1 << 20) if c == core.COLOURS[0])
    assert blue > 1000                     # the line y = x is drawn in blue across the plot


def test_bad_input_is_refused_with_a_message():
    with pytest.raises(InputError, match="not allowed"):
        core.compile_function("__import__('os')")
    with pytest.raises(InputError, match="not a known name"):
        core.compile_function("foo(x)")
    with pytest.raises(InputError, match="x\\^2"):
        core.compile_function("x2 + 1")
    with pytest.raises(InputError, match="right-hand side"):
        core.compile_function("2x = 4")
    with pytest.raises(InputError, match="not complete"):
        core.compile_function("(x + 1")
    with pytest.raises(InputError, match="bigger than x from"):
        core.analyse(V(x_from="5", x_to="1"))
    with pytest.raises(InputError, match="both y"):
        core.analyse(V(y_from="1"))
    with pytest.raises(InputError, match="valid number"):
        core.analyse(V(x_to="ten"))
    with pytest.raises(InputError, match="rows"):
        core.analyse(V(step="0.001"))
    with pytest.raises(InputError, match="no real value|None of the functions"):
        core.analyse(V(functions="sqrt(-1 - x^2)"))
    with pytest.raises(InputError, match="at most 4"):
        core.analyse(V(functions="x\nx\nx\nx\nx"))

from fractions import Fraction as F
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

A3 = "2 1 -1\n-3 -1 2\n-2 1 2"   # the textbook Gaussian elimination example


def run(op, a, b="", k="", show="Fractions (exact)"):
    return core.run({"op": op, "a": a, "b": b, "k": k, "show": show})


def test_solve_and_determinant_by_hand():
    # 2x + y - z = 8, -3x - y + 2z = -11, -2x + y + 2z = -3  ->  x = 2, y = 3, z = -1
    r = run("Solve A x = B (B = right-hand side)", A3, "8\n-11\n-3")
    items = dict(r.items)
    assert (items["x1"], items["x2"], items["x3"]) == ("2", "3", "-1")
    assert items["Solutions"] == "Exactly one" and items["Check"] == "A x = B holds exactly"
    # det = 2(-2-2) - 1(-6+4) + (-1)(-3-2) = -8 + 2 + 5 = -1
    assert dict(run("Determinant of A", A3).items)["Determinant"] == "-1"
    assert core.determinant(core.parse("1 2\n2 4", "A")) == 0


def test_products_inverse_powers_and_rank():
    assert core.mul(core.parse("1 2\n3 4", "A"), core.parse("5 6\n7 8", "B")) == [[19, 22], [43, 50]]
    # inverse of [[4,7],[2,6]] = (1/10) [[6,-7],[-2,4]]
    inv = core.inverse(core.parse("4 7\n2 6", "A"))
    assert inv == [[F(3, 5), F(-7, 10)], [F(-1, 5), F(2, 5)]]
    assert run("Inverse of A", "4,7;2,6").text == "[  3/5  -7/10 ]\n[ -1/5    2/5 ]"
    # Fibonacci matrix: [[1,1],[1,0]]^10 = [[F11, F10], [F10, F9]] = [[89, 55], [55, 34]]
    assert core.power(core.parse("1 1\n1 0", "A"), 10) == [[89, 55], [55, 34]]
    assert core.power(core.parse("4 7\n2 6", "A"), -1) == inv
    r = run("Rank and reduced row echelon form of A", "1 2 3\n2 4 6\n1 0 1")
    assert dict(r.items)["Rank"] == "2" and r.text.splitlines() == ["[ 1  0  1 ]", "[ 0  1  1 ]", "[ 0  0  0 ]"]
    assert run("k x A", "1/3 0.5", k="3").text == "[ 1  3/2 ]"
    assert run("k x A", "1/3 2", k="1", show="Decimals").text == "[ 0.333333  2 ]"


def test_none_and_infinitely_many_solutions():
    r = run("Solve A x = B (B = right-hand side)", "1 1\n1 1", "2\n3")
    assert dict(r.items)["Solutions"].startswith("None")
    r = run("Solve A x = B (B = right-hand side)", "1 1\n2 2", "2\n4")
    assert dict(r.items)["Solutions"] == "Infinitely many (1 free variable: x2)"
    assert r.text == "x1 = 2 - 1*x2\nx2 = any value (free)"


def test_huge_powers_stay_exact_and_readable():
    r = run("A to the power n", "1000000000000 0\n0 1", k="50", show="Decimals")
    assert r.text.splitlines()[0].startswith("[ 1.000000e600")
    assert core.dec(F(10) ** 400) == "1.000000e400"


def test_bad_input_is_refused():
    for kw, msg in ((dict(op="Determinant of A", a=""), "Type matrix A"),
                    (dict(op="Determinant of A", a="1 2\n3"), "different lengths"),
                    (dict(op="Determinant of A", a="1 two\n3 4"), "not a number"),
                    (dict(op="Determinant of A", a="1 2 3\n4 5 6"), "square"),
                    (dict(op="Inverse of A", a="1 2\n2 4"), "no inverse"),
                    (dict(op="A + B", a="1 2", b="1\n2"), "same size"),
                    (dict(op="A x B", a="1 2", b="1 2"), "as many columns"),
                    (dict(op="Determinant of A", a="1/0"), "divides by zero"),
                    (dict(op="Determinant of A", a="1e99"), "not a number"),
                    (dict(op="Determinant of A", a="99999999999999"), "too large"),
                    (dict(op="A to the power n", a="1 0\n0 1", k="2.5"), "whole number"),
                    (dict(op="A to the power n", a="1 0\n0 1", k="500"), "at most 50"),
                    (dict(op="k x A", a="1", k=""), "Type the number k")):
        with pytest.raises(InputError, match=msg):
            run(**kw)
    with pytest.raises(InputError, match="up to 12 rows"):
        run("Determinant of A", "\n".join(["1"] * 13))


def test_spec():
    assert app.SPEC["name"] == "Matrix Solver" and app.SPEC["tagline"] == "Matrix operations and equations"
    r = app.compute({"op": "Determinant of A", "a": A3, "b": "", "k": "", "show": "Decimals"})
    assert dict(r.items)["Invertible"] == "Yes"

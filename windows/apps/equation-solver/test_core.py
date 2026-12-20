from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def solve(text, mode="Linear system", places="6"):
    return core.run({"mode": mode, "equations": text, "places": places})


def test_linear_systems_worked_by_hand():
    # 2x + 3y = 13 and x - y = -1: x = y - 1, so 2y - 2 + 3y = 13, y = 3, x = 2
    r = solve("2x + 3y = 13\nx - y = -1")
    assert dict(r.items)["x"] == "2" and dict(r.items)["y"] == "3"
    assert dict(r.items)["Check"] == "Every equation holds exactly"
    # x + y + z = 6, 2y + 5z = -4, 2x + 5y - z = 27  ->  (5, 3, -2)
    r = solve("x + y + z = 6\n2y + 5z = -4\n2x + 5y - z = 27")
    assert r.rows == [["x", "5", "5"], ["y", "3", "3"], ["z", "-2", "-2"]]
    # x/2 + y/3 = 2 and 3x - y = 1: y = 3x - 1, x/2 + x - 1/3 = 2, (3/2)x = 7/3, x = 14/9, y = 11/3
    r = solve("x/2 + 1/3 y = 2; 3*x - y = 1", places="3")
    assert r.rows == [["x", "14/9", "1.556"], ["y", "11/3", "3.667"]]
    r = solve("(1/2)x + y = 3\ny = x")   # terms on both sides
    assert dict(r.items)["x"] == "2"


def test_no_solution_and_infinitely_many():
    assert dict(solve("x + y = 2\nx + y = 3").items)["Solutions"].startswith("None")
    r = solve("a + b - c = 0\na - b = 2")
    # adding: 2a - c = 2 -> a = 1 + c/2; b = a - 2 = -1 + c/2
    assert dict(r.items)["Solutions"] == "Infinitely many (c can be anything)"
    assert r.rows[:2] == [["a", "1 + (1/2)c", "1 when the free ones are 0"],
                          ["b", "-1 + (1/2)c", "-1 when the free ones are 0"]]


def test_quadratics_real_repeated_and_complex():
    r = solve("x^2 - 5x + 6 = 0", "Quadratic equation")
    items = dict(r.items)
    assert items["Roots"] == "x = 2 and x = 3" and items["Factored"] == "(x - 2)(x - 3) = 0"
    assert items["Discriminant D = b\u00b2 - 4ac"] == "1" and items["Vertex of the parabola"] == "(2.5, -0.25)"
    # 3x^2 - 5x + 1: D = 25 - 12 = 13, x = (5 +- sqrt 13)/6 = 0.232408, 1.434259
    r = solve("3x\u00b2 - 5x + 1 = 0", "Quadratic equation")
    assert r.rows == [["x1", "(5 - \u221a13) / 6", "0.232408"], ["x2", "(5 + \u221a13) / 6", "1.434259"]]
    assert dict(solve("4x^2 + 12x + 9 = 0", "Quadratic equation").items)["Roots"] == "One repeated root: x = -1.5"
    # 2x^2 + 4x + 10: D = 16 - 80 = -64, x = (-4 +- 8i)/4 = -1 +- 2i
    r = solve("2x^2 + 4x + 10 = 0", "Quadratic equation")
    assert dict(r.items)["Roots"] == "Two complex roots: x = -1 \u00b1 2i"
    assert r.rows[0][1] == "-1 + 2i"
    assert dict(solve("x^2 + x + 1 = 0", "Quadratic equation").items)["Roots"] == \
        "Two complex roots: x = -0.5 \u00b1 0.866025i"   # sqrt(3)/2 = 0.8660254


def test_edge_cases_tiny_roots_linear_and_identity():
    # x^2 - 1e8 x + 1: roots 1e8 and 1/1e8; the naive formula loses the small one completely
    r = solve("x^2 - 100000000x + 1 = 0", "Quadratic equation")
    assert dict(r.items)["Roots"] == "x = 1.000000e-8 and x = 100000000"
    assert dict(solve("0x^2 + 2x = 4", "Quadratic equation").items)["Root"] == "x = 2"
    assert dict(solve("x^2 = x^2", "Quadratic equation").items)["Roots"].startswith("Every x works")
    assert dict(solve("x^2 + 3x = 0", "Quadratic equation").items)["Factored"] == "x(x + 3) = 0"


def test_bad_input_is_refused():
    for text, mode, msg in (("", "Linear system", "Type the equations"),
                            ("2x + 3y", "Linear system", "exactly one = sign"),
                            ("2(x + 1) = 4", "Linear system", "brackets"),
                            ("2xy = 4", "Linear system", "not a term"),
                            ("x^2 + y = 3", "Linear system", "not linear"),
                            ("3 = 3", "Linear system", "no letter"),
                            ("x/0 = 1", "Linear system", "divides by zero"),
                            ("x^3 = 8", "Quadratic equation", "up to x\\^2"),
                            ("x^2 + y = 1", "Quadratic equation", "one unknown"),
                            ("x^2 = 1\nx = 2", "Quadratic equation", "one equation"),
                            ("99999999999999x = 1", "Linear system", "too large")):
        with pytest.raises(InputError, match=msg):
            solve(text, mode)
    with pytest.raises(InputError, match="at most 12"):
        solve("x = 1", places="40")


def test_spec():
    assert app.SPEC["name"] == "Equation Solver" and app.SPEC["tagline"] == "Linear systems and quadratics"
    assert dict(app.compute({"mode": "Linear system", "equations": "x = 4", "places": "2"}).items)["x"] == "4"

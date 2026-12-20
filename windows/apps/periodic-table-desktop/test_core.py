from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))


def test_table_is_complete_and_in_order():
    assert [e["z"] for e in core.ELEMENTS] == list(range(1, 119))
    assert len({e["symbol"] for e in core.ELEMENTS}) == 118
    # spot checks against the IUPAC table: Cl 35.45, Fe 55.845, Au 196.97, Tc has no stable isotope [97]
    assert str(core.find("cl")["weight"]) == "35.45"
    assert str(core.find("Iron")["weight"]) == "55.845"
    assert str(core.find(79)["weight"]) == "196.97"
    assert core.weight_text(core.find("Tc")) == "[97]"


def test_iron_and_copper_details():
    fe = dict(core.details(core.find("26")).items)
    assert fe["Group"] == "8" and fe["Period"] == "4" and fe["Block"] == "d"
    assert fe["Electron configuration"] == "[Ar] 3d6 4s2"
    assert fe["Type"] == "Transition metal"
    # copper is the textbook exception: one 4s electron moves to complete 3d
    assert core.configuration(29) == "[Ar] 3d10 4s1"
    assert core.configuration(24) == "[Ar] 3d5 4s1"
    assert core.configuration(17) == "[Ne] 3s2 3p5"
    assert core.group_of(17) == 17 and core.group_of(56) == 2 and core.group_of(58) is None
    assert core.state(35) == "Liquid" and core.state(7) == "Gas" and core.state(11) == "Solid"
    assert core.find("sulphur")["symbol"] == "S"     # British spelling in Pakistani books


def test_molar_masses_worked_by_hand():
    # H2SO4 = 2(1.008) + 32.06 + 4(15.999) = 98.072
    assert dict(core.molar_mass("H2SO4").items)["More exactly"] == "98.072 g/mol"
    # Ca(OH)2 = 40.078 + 2(15.999 + 1.008) = 74.092
    assert dict(core.molar_mass("Ca(OH)2").items)["More exactly"] == "74.092 g/mol"
    # CuSO4.5H2O = 63.546 + 32.06 + 4(15.999) + 5(18.015) = 249.677
    res = core.molar_mass("CuSO4·5H2O", "36")
    assert dict(res.items)["Molar mass"] == "249.68 g/mol"
    assert {r[0]: r[2] for r in res.rows} == {"Cu": 1, "H": 10, "O": 9, "S": 1}
    # 36 g of water = 36 / 18.015 = 1.9983 mol
    water = dict(core.molar_mass("H2O", "36").items)
    assert water["36 g is"] == "1.9983 mol"
    # glucose in Hill order C, H, O; carbon is 6 x 12.011 = 72.066 = 40.00% of 180.156
    glucose = core.molar_mass("C6H12O6")
    assert [r[0] for r in glucose.rows] == ["C", "H", "O"]
    assert glucose.rows[0][4:] == ["72.066", "40.00%"]
    assert dict(core.molar_mass("K4[Fe(CN)6]").items)["Molar mass"] == "368.35 g/mol"


def test_lists():
    halogens = core.element_list("Halogens", "")
    assert [r[1] for r in halogens.rows] == ["F", "Cl", "Br", "I", "At", "Ts"]
    g1 = core.element_list("A group (1-18)", "1")
    assert [r[1] for r in g1.rows] == ["H", "Li", "Na", "K", "Rb", "Cs", "Fr"]
    p2 = core.element_list("A period (1-7)", "2")
    assert len(p2.rows) == 8
    assert len(core.element_list("Lanthanides", "").rows) == 15
    assert len(core.element_list("Metalloids", "").rows) == 6


def test_bad_input_is_refused_with_a_message():
    with pytest.raises(InputError, match="Did you mean Iron"):
        core.find("irn")
    with pytest.raises(InputError, match="at most 118"):
        core.find("119")
    with pytest.raises(InputError, match="not an element symbol"):
        core.molar_mass("H2Xy")
    with pytest.raises(InputError, match="never closed"):
        core.molar_mass("Ca(OH2")
    with pytest.raises(InputError, match="capital letter"):
        core.molar_mass("h2o")
    with pytest.raises(InputError, match="starts with a number"):
        core.molar_mass("2H2O")
    with pytest.raises(InputError, match="charges"):
        core.molar_mass("SO4^2-")
    with pytest.raises(InputError, match="greater than 0"):
        core.molar_mass("H2O", "-5")
    with pytest.raises(InputError, match="valid number"):
        core.molar_mass("H2O", "ten")
    with pytest.raises(InputError, match="at most 18"):
        core.element_list("A group (1-18)", "19")

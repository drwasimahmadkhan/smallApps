from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))


def test_every_notation_reads_the_same_colour():
    # hsl(210, 50%, 40%): C = (1 - |0.8 - 1|) * 0.5 = 0.4, X = 0.2, m = 0.2 -> (0.2, 0.4, 0.6) * 255 = 51, 102, 153
    assert core.parse("hsl(210, 50%, 40%)") == ((51, 102, 153), 1.0)
    assert core.parse("hsl(210deg 50% 40%)")[0] == (51, 102, 153)
    assert core.parse("#369") == ((51, 102, 153), 1.0)
    assert core.parse("336699")[0] == (51, 102, 153)
    assert core.parse("rgb(100%, 50%, 0%)")[0] == (255, 128, 0)      # 127.5 rounds up to 128
    assert core.parse(" Tomato ") == ((255, 99, 71), 1.0)            # CSS: tomato = #FF6347
    rgb, a = core.parse("0x80FF0000")                                  # Android ARGB: alpha 0x80 = 128/255
    assert rgb == (255, 0, 0) and abs(a - 128 / 255) < 1e-9
    assert core.parse("rgba(255 128 0 / 50%)") == ((255, 128, 0), 0.5)


def test_codes_for_developers_and_copy_styles():
    res, copied = core.report("#336699", "white", "#RRGGBB")
    d = dict(res.items)
    assert copied == "#336699"
    assert d["hsl()"] == "hsl(210, 50%, 40%)"
    assert d["Android / C# ARGB"] == "0xFF336699"
    assert d["CSS name"].startswith("none")
    assert core.copy_text((255, 128, 0), core.COPY_STYLES[5]) == "0xFFFF8000"
    assert core.copy_text((255, 128, 0), core.COPY_STYLES[2]) == "#ff8000"
    assert dict(core.report("aqua")[0].items)["CSS name"] == "aqua, cyan"


def test_wcag_contrast_known_answers():
    # black on white is the maximum, 21 : 1
    assert dict(core.report("black", "white")[0].items)["Contrast on white"] == "21.00 : 1, AAA for all text"
    # #777777 on white: L = ((119/255 + 0.055)/1.055)^2.4 = 0.1845; 1.05 / 0.2345 = 4.477 -> shows 4.47, fails AA
    d = dict(core.report("#777", "#fff")[0].items)
    assert d["Contrast on #fff"].startswith("4.47 : 1, AA for large text only")
    assert core.wcag(4.5) == "AA for all text, AAA for large text"
    # half-transparent red over white looks like (255, 127, 127): 0 * 0.502 + 255 * 0.498 = 127
    assert core.over((255, 0, 0), 128 / 255, (255, 255, 255)) == (255, 127, 127)


def test_tint_and_shade_scale():
    res, _ = core.report("#336699")
    rows = {r[0]: r[1] for r in res.rows}
    # 50% tint: 51 + 204/2 = 153, 102 + 153/2 = 178.5 -> 179, 153 + 102/2 = 204 -> #99B3CC
    assert rows["50% tint"] == "#99B3CC"
    # 50% shade: 25.5 -> 26, 51, 76.5 -> 77 -> #1A334D
    assert rows["50% shade"] == "#1A334D"
    assert rows["the colour"] == "#336699" and len(res.rows) == 11


def test_bad_colours_are_refused_with_a_message():
    with pytest.raises(InputError, match="not a hex colour"):
        core.parse("#12345")
    with pytest.raises(InputError, match="at most 255"):
        core.parse("rgb(300, 0, 0)")
    with pytest.raises(InputError, match="Saturation must be at most 100"):
        core.parse("hsl(10, 120%, 50%)")
    with pytest.raises(InputError, match="three values"):
        core.parse("rgb(1, 2)")
    with pytest.raises(InputError, match="not a colour this app knows"):
        core.parse("bluish")
    with pytest.raises(InputError, match="Type a colour"):
        core.parse("   ")
    with pytest.raises(InputError, match="must be solid"):
        core.report("red", "rgba(0, 0, 0, 0.5)")

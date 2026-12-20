from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def run(**kw):
    v = {"mode": core.MODES[0], "query": "", "block": "Arabic", "text": "", "limit": 500}
    v.update(kw)
    return app.compute(v)


def test_code_point_details_worked_out_by_hand():
    # U+0628 = 0000 0110 0010 1000 -> 110 11000, 10 101000 -> D8 A8
    assert core.describe(0x0628) == ["ب", "U+0628", "ARABIC LETTER BEH", "Letter", "D8 A8", "&#x628;", "\\u0628"]
    # U+20A8 -> 1110 0010, 10 000010, 10 101000 -> E2 82 A8
    assert core.describe(0x20A8)[2:5] == ["RUPEE SIGN", "Currency symbol", "E2 82 A8"]
    # U+1F600 -> F0 9F 98 80, needs the long escape
    assert core.describe(0x1F600)[1:] == ["U+1F600", "GRINNING FACE", "Symbol", "F0 9F 98 80", "&#x1F600;", "\\U0001f600"]
    assert core.describe(0x0651)[0] == "\u25cc\u0651"  # shadda shown on a dotted circle
    assert core.describe(0x09)[2] == "<control> CHARACTER TABULATION (TAB)"


def test_search_by_words_code_range_and_character():
    res = run(query="rupee")
    names = [r[2] for r in res.rows]
    assert "RUPEE SIGN" in names and "INDIAN RUPEE SIGN" in names and all("RUPEE" in n for n in names)
    assert "₨" in res.text and "₹" in res.text
    assert [r[2] for r in run(query="U+06D2").rows] == ["ARABIC LETTER YEH BARREE"]
    digits = run(query="U+0660-U+0669")
    assert [r[0] for r in digits.rows] == list("٠١٢٣٤٥٦٧٨٩") and dict(digits.items)["Found"].startswith("10 ")
    assert run(query="ٹ").rows[0][2] == "ARABIC LETTER TTEH"
    assert run(query="0628").rows[0][2] == "ARABIC LETTER BEH"  # code typed without U+
    assert "GRINNING FACE" in [r[2] for r in run(query="face grinning").rows]  # hex-looking word stays a word
    assert run(query="arabic letter yeh barree").rows[0][1] == "U+06D2"  # whole words come first


def test_browse_blocks_and_limit():
    res = run(mode=core.MODES[1], block="Basic Latin")
    assert dict(res.items)["Found"] == "128 characters in Basic Latin"  # 00-7F are all assigned
    assert res.rows[65][0:3] == ["A", "U+0041", "LATIN CAPITAL LETTER A"]
    box = run(mode=core.MODES[1], block="Box Drawing", limit=10)
    assert dict(box.items)["Shown"] == "10" and dict(box.items)["Found"].startswith("128 ")
    assert box.rows[0][2] == "BOX DRAWINGS LIGHT HORIZONTAL"


def test_inspect_finds_hidden_characters():
    text = "pass\u200bword\u00a0کتاب\u200c\r\n"
    res = run(mode=core.MODES[2], text=text)
    items = dict(res.items)
    # p a s s ZWSP w o r d NBSP ک ت ا ب ZWNJ CR LF = 17 characters, 16 different (s twice)
    assert items["Characters"] == "17" and items["Different characters"] == "16"
    assert items["Invisible or look-alike"] == "4"  # ZWSP, NBSP, ZWNJ, CR
    assert items["Outside plain ASCII"] == "7"  # ZWSP, NBSP, four Urdu letters, ZWNJ
    zw = next(r for r in res.rows if r[1] == "U+200B")
    assert zw[0] == "(invisible)" and zw[4:6] == [1, 5] and "zero-width" in zw[6]
    assert next(r for r in res.rows if r[1] == "U+0073")[4] == 2


def test_bad_input_is_refused():
    with pytest.raises(InputError, match="Type a name"):
        run(query="  ")
    with pytest.raises(InputError, match="U\\+10FFFF"):
        run(query="U+110000")
    with pytest.raises(InputError, match="surrogate"):
        run(query="U+D800")
    with pytest.raises(InputError, match="lower code"):
        run(query="U+0669-U+0660")
    with pytest.raises(InputError, match="No characters"):
        run(query="zzzqqq nonsense")
    with pytest.raises(InputError, match="Most results"):
        run(query="a", limit="lots")
    with pytest.raises(InputError, match="at most 5000"):
        run(query="a", limit=99999)
    with pytest.raises(InputError, match="Paste the text"):
        run(mode=core.MODES[2], text="")
    with pytest.raises(InputError, match="Choose a block"):
        run(mode=core.MODES[1], block="Klingon")

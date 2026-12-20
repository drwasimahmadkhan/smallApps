import base64
import random
import re
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

# RFC 9562 Appendix A: v1, v6 and v7 examples, all made at 2022-02-22 19:22:22 UTC (1645557742000 ms)
RFC_V1 = "C232AB00-9414-11EC-B3C8-9F6BDECED846"
RFC_V6 = "1EC9414C-232A-6B00-B3C8-9F6BDECED846"
RFC_V7 = "017F22E2-79B0-7CC3-98C4-DC0C0C07398F"
NOW = 1_645_557_742_000


def run(**kw):
    v = {"kind": core.KINDS[0], "count": "5", "style": "lower-case", "length": "32", "names": "",
         "namespace": "DNS", "time": ""}
    v.update(kw)
    return app.compute(v, now_ms=NOW)


def test_rfc_9562_examples_rebuilt_and_read_back():
    # v7: 48-bit time 0x017F22E279B0, rand_a 0xCC3, rand_b 0x18C4DC0C0C07398F (the variant bits 10 come first)
    assert 0x017F22E279B0 == NOW
    assert core.style(core.uuid7(NOW, 0xCC3, 0x18C4DC0C0C07398F), "UPPER-CASE") == RFC_V7
    when = "2022-02-22 19:22:22.000 UTC"
    assert core.describe(RFC_V7.lower()) == [RFC_V7.lower(), "UUID v7 (time-ordered)", when]
    assert core.describe(RFC_V6)[1:] == ["UUID v6 (time-ordered v1)", when]
    assert core.describe("{" + RFC_V1 + "}")[1:] == ["UUID v1 (time and computer address)", when]
    assert core.describe("urn:uuid:" + RFC_V1.replace("-", ""))[0] == RFC_V1.lower()
    assert core.describe("00000000-0000-0000-0000-000000000000")[1] == "Nil UUID (all zeros)"


def test_name_based_uuids_match_python_docs_and_styles():
    # the Python uuid documentation's examples for the name "python.org" in the DNS namespace
    r = run(kind=core.KINDS[2], names="python.org\n\n  ")
    assert [row[1] for row in r.rows] == ["886313e1-3b8a-5372-9b90-0c9aee199e5d"]
    r = run(kind=core.KINDS[3], names="python.org", namespace="6ba7b810-9dad-11d1-80b4-00c04fd430c8", style="no hyphens")
    assert r.rows[0][1] == "6fa459eaee8a3ca4894edb77e160355e"  # the DNS namespace typed as its UUID
    assert dict(r.items)["Random bits in each"] == "none (same name, same UUID)"
    r = run(kind=core.KINDS[2], names="python.org", style="{braces} (Windows GUID)")
    assert r.rows[0][1] == "{886313E1-3B8A-5372-9B90-0C9AEE199E5D}"


def test_ulid_and_random_kinds_hand_counted():
    # ULID: 48 time bits + 80 random bits = 128 bits in 26 characters of 5 bits (the first holds 3)
    assert core.ulid(0, 0) == "0" * 26
    assert core.ulid(1, 0) == "0" * 9 + "1" + "0" * 16       # 1 ms is the 10th character
    assert core.ulid(core.MAX_MS, (1 << 80) - 1) == "7" + "Z" * 25
    # '1' in the 2nd character is bit 120 of the 128, so the time is 2^40 ms = 1,099,511,627.776 s
    assert core.describe("01" + "0" * 24)[1:] == ["ULID", "2004-11-03 19:53:47.776 UTC"]
    r = run(kind=core.KINDS[4], count="3", time="2022-02-22T19:22:22Z")
    assert all(row[1].startswith(core.ulid(NOW, 0)[:10]) for row in r.rows)
    assert [row[1] for row in r.rows] == sorted(row[1] for row in r.rows)
    r = run(kind=core.KINDS[0], count="50", style="UPPER-CASE")
    vals = [row[1] for row in r.rows]
    assert len(set(vals)) == 50 and all(re.fullmatch(r"[0-9A-F]{8}-[0-9A-F]{4}-4[0-9A-F]{3}-[89AB][0-9A-F]{3}-[0-9A-F]{12}", x)
                                        for x in vals)
    r = run(kind=core.KINDS[7], length="32", count="2")
    # 32 bytes in Base64 without padding: 256 / 6 = 42.7 -> 43 characters
    assert r.rows[0][2] == "256 random bits, 43 characters" and len(base64.urlsafe_b64decode(r.rows[0][1] + "=")) == 32
    r = run(kind=core.KINDS[6], length="16", count="1")
    assert len(r.rows[0][1]) == 32 and dict(r.items)["Random bits in each"] == "128"
    rng = random.Random(3)
    rows = core.generate(core.KINDS[5], 2, 21, [], "", "lower-case", NOW, choice=rng.choice)
    assert all(len(row[1]) == 21 and set(row[1]) <= set(core.NANO_ALPHABET) for row in rows)
    assert rows[0][2] == "126 random bits"  # 21 characters of 64 = 21 x 6


def test_read_mode_through_the_app():
    r = run(kind=core.KINDS[8], names=f"{RFC_V7}\n01ARZ3NDEKTSV4RRFFQ69G5FAV\n")
    assert dict(r.items)["IDs read"] == "2" and dict(r.items)["First"] == "UUID v7 (time-ordered)"
    assert dict(r.items)["Time inside the first"] == "2022-02-22 19:22:22.000 UTC"
    assert r.rows[1][2] == "ULID"
    assert core.describe("7" + "Z" * 25)[2] == "after the year 9999 (not a real creation time)"


def test_bad_input_refused_with_friendly_message():
    with pytest.raises(InputError, match="at most 1000"):
        run(count="5000")
    with pytest.raises(InputError, match="valid number"):
        run(count="many")
    with pytest.raises(InputError, match="Type the names"):
        run(kind=core.KINDS[2])
    with pytest.raises(InputError, match="namespace must be"):
        run(kind=core.KINDS[2], names="x", namespace="example")
    with pytest.raises(InputError, match="not a UUID or a ULID"):
        run(kind=core.KINDS[8], names="hello-world")
    with pytest.raises(InputError, match="8 to 1024"):
        run(kind=core.KINDS[6], length="4")
    with pytest.raises(InputError, match="8 to 256"):
        run(kind=core.KINDS[5], length="300")
    with pytest.raises(InputError, match="Unix milliseconds"):
        run(kind=core.KINDS[1], time="last tuesday")
    with pytest.raises(InputError, match="after 1 January 1970"):
        run(kind=core.KINDS[1], time="1969-12-31 23:59:59Z")
    with pytest.raises(InputError, match="Choose what"):
        run(kind="UUID v9")

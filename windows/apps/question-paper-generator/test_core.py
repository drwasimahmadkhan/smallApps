import zipfile
from pathlib import Path
from xml.dom import minidom

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

PLAN = "Q1. Choose the correct answer | MCQ | 1 | 8\nQ2. Write short answers | Short | 2 | 6 of 9\nQ3. Answer in detail | Long | 5 | 2 of 3"


def make_bank(tmp_path, extra=""):
    lines = ["Chapter | Type | Marks | Question"]
    for ch in range(1, 5):
        for i in range(1, 6):
            lines.append(f"Ch{ch} | MCQ | 1 | Chapter {ch} MCQ {i}? | wrong A | *right {ch}-{i} | wrong C | wrong D")
        for i in range(1, 6):
            lines.append(f"Ch{ch} | Short | 2 | Chapter {ch} short {i}: explain.")
        for i in range(1, 3):
            lines.append(f"Ch{ch} | Long | 5 | Chapter {ch} long {i}: describe in detail.")
    p = tmp_path / "bank.txt"
    p.write_text("\n".join(lines) + "\n" + extra, encoding="utf-8")
    return p


def make(tmp_path, bank_file=None, **kw):
    v = {"bank": str(bank_file or make_bank(tmp_path)), "plan": PLAN, "title": "Class 9 Physics", "school": "City School",
         "time": "2 hours", "sets": "1", "seed": "1", "shuffle": True, "format": "PDF", "folder": ""}
    v.update(kw)
    return core.run(v)


def test_marks_sections_and_key_by_hand(tmp_path):
    r = make(tmp_path)
    items = dict(r.items)
    # 8 x 1 + 6 x 2 (6 of 9 attempted) + 2 x 5 (2 of 3 attempted) = 8 + 12 + 10 = 30 marks; 8 + 9 + 3 = 20 printed
    assert items["Total marks"] == "30" and items["Questions per paper"] == "20 in 3 sections"
    text = "\n".join(pdf_texts(tmp_path / "Class 9 Physics.pdf"))
    assert "Total marks: 30" in text and "(8 x 1 = 8)" in text and "Attempt any 6 (6 x 2 = 12)" in text
    assert "Attempt any 2 (2 x 5 = 10)" in text and "Set A" in text
    for row in r.rows:
        if row[1].startswith("Q1"):
            ch, i = row[5].split()[1], row[5].split()[3].rstrip("?")
            assert row[6].endswith(f"right {ch}-{i}")     # the key letter points at the starred option
    assert r.text.startswith("MCQ answer key\nSet A, Q1. Choose the correct answer: (i) ")


def test_chapters_take_turns_and_nothing_repeats(tmp_path):
    bank = make_bank(tmp_path)
    r = make(tmp_path, bank, plan="Q1 | MCQ | 1 | 4\nQ2 | Short | 2 | 8")
    q1 = [row[3] for row in r.rows if row[1] == "Q1"]
    q2 = [row[3] for row in r.rows if row[1] == "Q2"]
    assert sorted(q1) == ["Ch1", "Ch2", "Ch3", "Ch4"]            # 4 questions over 4 chapters: one each
    assert sorted(q2) == ["Ch1", "Ch1", "Ch2", "Ch2", "Ch3", "Ch3", "Ch4", "Ch4"]
    assert len({row[5] for row in r.rows}) == len(r.rows)
    r = make(tmp_path, bank, plan="Q1 | Short | 2 | 5 | Ch2", folder=str(tmp_path))
    assert {row[3] for row in r.rows} == {"Ch2"}


def test_same_number_same_paper_and_sets_differ(tmp_path):
    bank = make_bank(tmp_path)
    a = make(tmp_path, bank, sets="2")
    b = make(tmp_path, bank, sets="2")
    assert [r[5] for r in a.rows] == [r[5] for r in b.rows]
    set_a = [r[5] for r in a.rows if r[0] == "A"]
    set_b = [r[5] for r in a.rows if r[0] == "B"]
    assert set_a != set_b
    assert (tmp_path / "Class 9 Physics - Set A.pdf").is_file() and (tmp_path / "Class 9 Physics - Set A (2).pdf").is_file()


def test_word_file_takes_urdu(tmp_path):
    bank = make_bank(tmp_path, "Urdu | Short | 2 | \u067e\u0627\u06a9\u0633\u062a\u0627\u0646 \u06a9\u0627 \u062f\u0627\u0631\u0627\u0644\u062d\u06a9\u0648\u0645\u062a\u061f\n")
    with pytest.raises(InputError, match="Word"):
        make(tmp_path, bank, plan="Q1 | Short | 2 | 1 | Urdu")
    r = make(tmp_path, bank, plan="Q1 | Short | 2 | 1 | Urdu", format="Word (.docx)")
    out = Path(dict(r.items)["Saved as"])
    with zipfile.ZipFile(out) as z:
        xml = z.read("word/document.xml").decode("utf-8")
        assert set(z.namelist()) >= {"[Content_Types].xml", "_rels/.rels", "word/document.xml"}
    minidom.parseString(xml)                                       # well-formed
    assert "\u067e\u0627\u06a9\u0633\u062a\u0627\u0646" in xml and "<w:bidi/>" in xml and "Total marks: 2" in xml


def test_bad_input_is_refused(tmp_path):
    bank = make_bank(tmp_path)
    for kw, msg in ((dict(plan=""), "Type the paper plan"),
                    (dict(plan="Q1 | MCQ | 1"), "Heading \\| Type"),
                    (dict(plan="Q1 | Essay | 5 | 1"), "no questions of type"),
                    (dict(plan="Q1 | Shrot | 2 | 1"), "Did you mean Short"),
                    (dict(plan="Q1 | Long | 5 | 9"), "only 8 left"),
                    (dict(plan="Q1 | Long | 5 | 9 of 3"), "like 5 of 8"),
                    (dict(plan="Q1 | Long | 5 | 1 | Ch9"), "no chapter"),
                    (dict(plan="Q1 | Long | 5 | 0"), "at least 1"),
                    (dict(title=""), "paper title"), (dict(sets="7"), "at most 6"),
                    (dict(bank=""), "Choose the question bank"), (dict(bank=str(tmp_path / "none.txt")), "File not found"),
                    (dict(folder=str(tmp_path / "missing")), "Folder not found")):
        with pytest.raises(InputError, match=msg):
            make(tmp_path, bank, **kw)
    for line, msg in (("Ch1 | MCQ | 1 | Only one option? | *yes", "2 to 6 options"),
                      ("Ch1 | MCQ | 1 | Two right? | *a | *b", "Mark only one"),
                      ("Ch1 | MCQ | 1 | No options?", "without options"),
                      ("Ch1 | Short | two | Bad marks", "valid number"),
                      ("Ch1 | Short | 2 | Chapter 1 short 1: explain.", "same as line"),
                      ("Ch1 | Short", "Chapter \\| Type \\| Marks \\| Question")):
        with pytest.raises(InputError, match=msg):
            make(tmp_path, make_bank(tmp_path, line + "\n"))
    (tmp_path / "bank.xlsx").write_bytes(b"PK\x03\x04junk")
    with pytest.raises(InputError, match="Excel or Word"):
        make(tmp_path, tmp_path / "bank.xlsx")
    assert not list(tmp_path.glob("*.pdf"))


def test_spec():
    assert app.SPEC["name"] == "Question Paper Generator" and app.SPEC["tagline"] == "Random papers from a question bank"

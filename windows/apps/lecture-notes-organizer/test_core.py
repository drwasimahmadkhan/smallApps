import os
import zipfile
from datetime import date, datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 17)


def form(folder, **kw):
    v = {i.id: i.value for i in app.SPEC["inputs"]}
    v.update(folder=str(folder), **kw)
    return v


def run(folder, **kw):
    return core.run(form(folder, **kw), TODAY)


def make_docx(path: Path, paragraphs: list[str]):
    body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
    xml = ('<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/'
           f'wordprocessingml/2006/main"><w:body>{body}</w:body></w:document>')
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", xml)


@pytest.fixture
def notes(tmp_path):
    run(tmp_path, action=core.ADD, subject="Physics", topic="Newton's laws: part 1", date="02-12-2026",
        teacher="Dr. Ahmed", text="F = ma\nInertia means objects keep moving\n")
    run(tmp_path, action=core.ADD, subject="Physics", topic="Work and energy", date="09-12-2026", text="W = F d")
    run(tmp_path, action=core.ADD, subject="Chemistry", topic="Moles", date="5/12/2026", text="One mole of carbon-12 is 12 g")
    make_docx(tmp_path / "Physics" / "16-12-2026 Waves.docx", ["Wave speed v = f &amp; lambda", "Sound needs a medium"])
    (tmp_path / "Physics" / "2026-12-10 board.jpg").write_bytes(b"\xff\xd8\xff photo")
    (tmp_path / "Pakistan Studies").mkdir()
    (tmp_path / "Pakistan Studies" / "notes.txt").write_bytes(
        b"Date: 01-12-2026\r\nThe Lahore Resolution was passed in March 1940.\r\n")
    (tmp_path / "English").mkdir()
    essay = tmp_path / "English" / "essay.txt"
    essay.write_text("My favourite season", encoding="utf-8")
    stamp = datetime(2026, 11, 20, 12, 0).timestamp()
    os.utime(essay, (stamp, stamp))
    (tmp_path / "Physics" / "~$Waves.docx").write_bytes(b"lock")           # Word's lock file: ignored
    return tmp_path


def test_the_first_note_makes_the_notes_folder(tmp_path):
    folder = tmp_path / "Lecture notes"
    res = run(folder, action=core.ADD, subject="Maths", topic="Limits", date="01-12-2026", text="lim x->0 sin x / x = 1")
    assert (folder / "Maths" / "2026-12-01 Limits.md").is_file() and dict(res.items)["Words"] == "7"
    with pytest.raises(InputError, match="Folder not found"):
        run(tmp_path / "missing")                                            # only adding makes it


def test_added_note_is_a_plain_file_named_by_date(notes):
    f = notes / "Physics" / "2026-12-02 Newton's laws- part 1.md"            # ':' is not allowed in file names
    assert f.read_text(encoding="utf-8") == ("# Newton's laws: part 1\n\nSubject: Physics\nDate: 02-Dec-2026\n"
                                             "Teacher: Dr. Ahmed\n\nF = ma\nInertia means objects keep moving\n")
    res = run(notes, action=core.ADD, subject="physics", topic="Work and energy", date="09-12-2026", text="again")
    assert dict(res.items)["Saved"] == "2026-12-09 Work and energy (2).md"    # never overwritten
    assert (notes / "Physics" / "2026-12-09 Work and energy.md").read_text(encoding="utf-8").endswith("W = F d\n")


def test_list_by_subject_date_and_words(notes):
    res = run(notes, subject="physics")
    assert [r[1:5] for r in res.rows] == [["02-Dec-2026", "Newton's laws: part 1", "note", 7],
                                          ["09-Dec-2026", "Work and energy", "note", 3],
                                          ["10-Dec-2026", "board", "photo", "-"],
                                          ["16-Dec-2026", "Waves", "Word", 9]]
    assert res.rows[0][5] == "F = ma" and dict(res.items)["Files not read (PDF, slides, photos)"] == "1"
    allr = run(notes)
    assert [(r[0], r[1]) for r in allr.rows] == [
        ("Chemistry", "05-Dec-2026"), ("English", "20-Nov-2026 (file date)"), ("Pakistan Studies", "01-Dec-2026"),
        ("Physics", "02-Dec-2026"), ("Physics", "09-Dec-2026"), ("Physics", "10-Dec-2026"), ("Physics", "16-Dec-2026")]
    assert [r[2] for r in run(notes, find="WAVE medium").rows] == ["Waves"]   # inside the Word file
    assert [r[2] for r in run(notes, start="03-12-2026", end="10-12-2026").rows] == ["Moles", "Work and energy", "board"]


def test_summary_by_subject(notes):
    res = run(notes, action=core.SUBJECTS)
    # Chemistry: "One mole of carbon-12 is 12 g" = 8 words (carbon-12 is two). Physics: 4 notes from 2 Dec to 16 Dec = 3 weeks -> 1.3 a week; last note 1 day before 17 Dec
    assert res.rows == [["Chemistry", 1, "05-Dec-2026", "05-Dec-2026", 12, 8, 1.0],
                        ["English", 1, "20-Nov-2026", "20-Nov-2026", 27, 3, 1.0],
                        ["Pakistan Studies", 1, "01-Dec-2026", "01-Dec-2026", 16, 8, 1.0],
                        ["Physics", 4, "02-Dec-2026", "16-Dec-2026", 1, 19, 1.3]]
    assert dict(res.items)["Most behind"] == "English (last note 27 days ago)"


def test_revision_sheet_in_date_order_and_saved_without_replacing(notes):
    res = run(notes, action=core.REVISION, subject="Physics", start="01-12-2026", end="12-12-2026", save=True)
    assert res.text == ("Physics: revision sheet\n\n=== 02-Dec-2026 \u2014 Newton's laws: part 1 ===\nF = ma\n"
                        "Inertia means objects keep moving\n\n=== 09-Dec-2026 \u2014 Work and energy ===\nW = F d\n\n"
                        "Also for this subject (open these files yourself):\n- 10-Dec-2026 board (photo): "
                        "2026-12-10 board.jpg\n")
    first = Path(dict(res.items)["Saved"])
    assert first == notes / "Revision sheets" / "Physics revision sheet.txt"
    again = run(notes, action=core.REVISION, subject="Physics", save=True)
    assert Path(dict(again.items)["Saved"]).name == "Physics revision sheet (2).txt"
    assert first.read_text(encoding="utf-8-sig").startswith("Physics: revision sheet")
    assert dict(run(notes).items)["Notes"] == "7 of 7"                       # sheets are not listed as notes


def test_bad_input_is_refused_with_a_reason(notes, tmp_path):
    with pytest.raises(InputError, match="cannot contain"):
        run(notes, action=core.ADD, subject="Physics/Chem", topic="x", text="y")
    with pytest.raises(InputError, match="does not allow"):
        run(notes, action=core.ADD, subject="aux", topic="x", text="y")
    with pytest.raises(InputError, match="in the future"):
        run(notes, action=core.ADD, subject="Physics", topic="x", date="18-12-2026", text="y")
    with pytest.raises(InputError, match="not a date"):
        run(notes, action=core.ADD, subject="Physics", topic="x", date="31-02-2026", text="y")
    with pytest.raises(InputError, match="Type the note"):
        run(notes, action=core.ADD, subject="Physics", topic="x", text="  \n ")
    with pytest.raises(InputError, match="Did you mean Physics"):
        run(notes, action=core.REVISION, subject="Phisics")
    with pytest.raises(InputError, match="From date is after"):
        run(notes, start="10-12-2026", end="01-12-2026")
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(InputError, match="no notes"):
        run(empty)

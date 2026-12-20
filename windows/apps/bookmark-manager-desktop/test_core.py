from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)

CHROME = """<!DOCTYPE NETSCAPE-Bookmark-file-1>
<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">
<TITLE>Bookmarks</TITLE>
<H1>Bookmarks</H1>
<DL><p>
    <DT><H3 ADD_DATE="1700000000">Bookmarks bar</H3>
    <DL><p>
        <DT><A HREF="https://www.fbr.gov.pk/" ADD_DATE="1704067200">FBR &amp; Tax</A>
        <DT><H3>Recipes</H3>
        <DL><p>
            <DT><A HREF="https://example.com/biryani" ADD_DATE="1735689600" TAGS="food,eid">Biryani</A>
        </DL><p>
        <DT><A HREF="javascript:alert(1)">Bookmarklet</A>
    </DL><p>
    <DT><A HREF="http://dawn.com/">Dawn</A>
    <DT><A HREF="https://DAWN.com">Dawn again</A>
</DL><p>
"""


def form(path, **kw):
    v = {"book": str(path), "action": core.SEARCH, "url": "", "title": "", "folder": "", "tags": "", "note": "",
         "words": "", "import_file": "", "export_file": ""}
    v.update(kw)
    return v


def imported(tmp_path):
    src = tmp_path / "bookmarks_12_16_26.html"
    src.write_text(CHROME, encoding="utf-8")
    p = tmp_path / "links.csv"
    r = core.run(form(p, action=core.IMPORT, import_file=str(src)), TODAY)
    return p, r


def test_import_browser_file(tmp_path):
    p, r = imported(tmp_path)
    # 5 links: the bookmarklet is skipped and "https://DAWN.com" is the same page as "http://dawn.com/".
    assert r.note.startswith("Imported 3 of 5 links; 1 were already in the book and 1 were not web links")
    rows = {row[0]: row for row in r.rows}
    assert rows["FBR & Tax"][1:] == ["https://www.fbr.gov.pk/", "Bookmarks bar", "", "01-Jan-2024", ""]
    assert rows["Biryani"][2:4] == ["Bookmarks bar/Recipes", "#food #eid"]
    assert rows["Biryani"][4] == "01-Jan-2025"        # ADD_DATE 1735689600 = 1 Jan 2025 00:00 UTC
    assert rows["Dawn"][2] == ""
    # importing the same file again adds nothing
    src = tmp_path / "bookmarks_12_16_26.html"
    r = core.run(form(p, action=core.IMPORT, import_file=str(src)), TODAY)
    assert r.note.startswith("Imported 0 of 5 links; 4 were already in the book")


def test_add_search_change_remove(tmp_path):
    p, _ = imported(tmp_path)
    r = core.run(form(p, action=core.ADD, url="www.pakwheels.com/used-cars", folder="Cars / Buying", tags="car, olx"),
                 TODAY)
    assert r.note.startswith('Added "pakwheels.com - used-cars".')
    with pytest.raises(InputError, match="already in the book"):
        core.run(form(p, action=core.ADD, url="http://PakWheels.com/used-cars/#top"), TODAY)
    r = core.run(form(p, words="#food"), TODAY)
    assert [row[0] for row in r.rows] == ["Biryani"]
    r = core.run(form(p, folder="bookmarks bar"), TODAY)       # the folder and the folders inside it
    assert [row[0] for row in r.rows] == ["FBR & Tax", "Biryani"]
    r = core.run(form(p, words="tax fbr"), TODAY)
    assert [row[0] for row in r.rows] == ["FBR & Tax"]
    assert dict(r.items)["Links found"] == "1 of 4" and dict(r.items)["Folders"] == "4"
    core.run(form(p, action=core.CHANGE, url="https://www.pakwheels.com/used-cars", title="PakWheels used cars",
                  note="compare prices"), TODAY)
    r = core.run(form(p, words="compare"), TODAY)
    assert r.rows == [["PakWheels used cars", "https://www.pakwheels.com/used-cars", "Cars/Buying", "#car #olx",
                       "16-Dec-2026", "compare prices"]]
    r = core.run(form(p, action=core.REMOVE, title="dawn"), TODAY)
    assert "Dawn" not in [row[0] for row in r.rows] and dict(r.items)["Links found"] == "3 of 3"
    assert p.read_text(encoding="utf-8-sig").splitlines()[-1] == "16-Dec-2026,Dawn,http://dawn.com/,,,,Removed"


def test_export_round_trip(tmp_path):
    p, _ = imported(tmp_path)
    out = tmp_path / "out.html"
    out.write_text("keep me", encoding="utf-8")
    r = core.run(form(p, action=core.EXPORT, export_file=str(out)), TODAY)
    assert out.read_text(encoding="utf-8") == "keep me"            # never replaced
    made = tmp_path / "out (2).html"
    assert f"Wrote 3 links to {made}" in r.note
    page = made.read_text(encoding="utf-8")
    assert "<DT><H3>Recipes</H3>" in page and 'TAGS="food,eid"' in page and "FBR &amp; Tax" in page
    # dates go out as midnight UTC, so they come back as the same day in any time zone (1 Jan 2025)
    assert 'HREF="https://example.com/biryani" ADD_DATE="1735689600"' in page
    q = tmp_path / "again.csv"
    r = core.run(form(q, action=core.IMPORT, import_file=str(made)), TODAY)
    assert r.note.startswith("Imported 3 of 3 links")
    assert sorted(row[2] for row in r.rows) == ["", "Bookmarks bar", "Bookmarks bar/Recipes"]
    assert {row[0]: row[4] for row in r.rows}["Biryani"] == "01-Jan-2025"


def test_bad_input_is_refused(tmp_path):
    p = tmp_path / "links.csv"
    with pytest.raises(InputError, match="Type or paste the link"):
        core.run(form(p, action=core.ADD), TODAY)
    with pytest.raises(InputError, match="cannot contain spaces"):
        core.run(form(p, action=core.ADD, url="my bank site"), TODAY)
    with pytest.raises(InputError, match="not \"javascript:\""):
        core.run(form(p, action=core.ADD, url="javascript:alert(1)"), TODAY)
    with pytest.raises(InputError, match="needs a site name"):
        core.run(form(p, action=core.ADD, url="https://nodot"), TODAY)
    with pytest.raises(InputError, match="one word"):
        core.run(form(p, action=core.ADD, url="example.com", tags="good stuff!"), TODAY)
    with pytest.raises(InputError, match="no bookmark book"):
        core.run(form(p), TODAY)
    core.run(form(p, action=core.ADD, url="example.com"), TODAY)
    with pytest.raises(InputError, match="not in the book"):
        core.run(form(p, action=core.REMOVE, url="example.org"), TODAY)
    with pytest.raises(InputError, match="empty boxes keep"):
        core.run(form(p, action=core.CHANGE, url="example.com"), TODAY)
    junk = tmp_path / "notes.html"
    junk.write_text("<p>hello</p>", encoding="utf-8")
    with pytest.raises(InputError, match="no links in it"):
        core.run(form(p, action=core.IMPORT, import_file=str(junk)), TODAY)


def test_spec_matches_catalog():
    assert app.SPEC["name"] == "Bookmark Manager (desktop)" and app.SPEC["tagline"] == "Organise links offline"


def test_titles_starting_with_formula_signs_are_kept_safely(tmp_path):
    # "@ali on X" or "=cmd..." titles are accepted (no longer cut or refused) and stored with a leading ' so
    # Excel shows them as text; reading the book gives back exactly what was typed.
    p = tmp_path / "links.csv"
    core.run(form(p, action=core.ADD, url="example.com", title="=cmd|' /C calc'!A0", note="+92 300 1234567"), TODAY)
    src = tmp_path / "export.html"
    src.write_text('<DL><p><DT><H3>@Work</H3><DL><p><DT><A HREF="https://x.com/ali">@ali on X</A></DL><p></DL><p>',
                   encoding="utf-8")
    r = core.run(form(p, action=core.IMPORT, import_file=str(src)), TODAY)
    rows = {row[0]: row for row in r.rows}
    assert rows["=cmd|' /C calc'!A0"][5] == "+92 300 1234567"
    assert rows["@ali on X"][2] == "@Work"
    lines = p.read_text(encoding="utf-8-sig").splitlines()
    assert lines[1] == "16-Dec-2026,'=cmd|' /C calc'!A0,https://example.com,,,'+92 300 1234567,Added"
    assert lines[2] == "16-Dec-2026,'@ali on X,https://x.com/ali,'@Work,,,Added"
    r = core.run(form(p, action=core.ADD, url="localhost:3000/admin"), TODAY)   # a local test site with a port
    assert {row[0]: row[1] for row in r.rows}["localhost - admin"] == "https://localhost:3000/admin"


def test_a_hand_typed_row_with_an_extra_comma_is_named_not_misread(tmp_path):
    # "Tax, FBR" typed in Notepad without quotes would shift the address into the Folder column
    p = tmp_path / "links.csv"
    p.write_text("Added,Title,URL,Folder,Tags,Note,Entry\n16-12-2026,Tax, FBR,https://fbr.gov.pk,,,,Added\n",
                 encoding="utf-8")
    with pytest.raises(InputError, match=r"Row 2 of the book has 8 values but the first row names only 7"):
        core.run(form(p), TODAY)

import re
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
NOW = datetime(2026, 12, 16, 10, 30)


def put(p: Path, size: int):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"x" * size)


def tree(tmp_path):
    root = tmp_path / "root"
    put(root / "Movies" / "a.mp4", 3000)
    put(root / "Movies" / "b.mkv", 1000)
    put(root / "R&D" / "x.pdf", 500)
    put(root / "R&D" / "sub" / "y.docx", 250)
    (root / "Empty").mkdir()
    put(root / "loose.zip", 200)
    put(root / "readme", 50)
    return root


def base(folder, out, **kw):
    return {"folder": str(folder), "top": "3", "out": str(out), "open": False, **kw}


def test_folder_shares_by_hand(tmp_path):
    root = tree(tmp_path)
    r = app.compute(base(root, tmp_path / "report.html"), now=NOW)
    # 3000 + 1000 + 500 + 250 + 200 + 50 = 5000 bytes
    assert r.rows == [["Movies", "3.9 KB", "2", "80.0%"], ["R&D", "750 B", "2", "15.0%"],
                      [core.LOOSE, "250 B", "2", "5.0%"], ["Empty", "0 B", "0", "0.0%"]]
    items = dict(r.items)
    assert items["Scanned"] == "4.9 KB" and items["Files / folders"] == "6 / 4"
    assert items["Report"] == str(tmp_path / "report.html")
    m = core.measure(root, 3)
    assert m["categories"] == [("Videos", 4000, 2), ("Documents", 750, 2), ("Archives and disk images", 200, 1),
                               ("Other", 50, 1)]
    assert [size for size, _ in m["biggest"]] == [3000, 1000, 500]
    assert m["extensions"][-1] == ("(none)", 50, 1)


def test_html_report_contents(tmp_path):
    root = tree(tmp_path)
    app.compute(base(root, tmp_path / "report.html"), now=NOW)
    page = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert page.startswith("<!DOCTYPE html>") and "Made 16 Dec 2026 10:30" in page
    assert "<td>R&amp;D</td>" in page and "<td>R&D</td>" not in page
    assert "width:80.0%" in page                                 # the Movies bar
    biggest = re.findall(r"<tr><td>([^<]+)</td><td class=n>[^<]+</td><td class=n>[^<]+</td></tr>", page)
    assert [b.replace("\\", "/") for b in biggest] == ["Movies/a.mp4", "Movies/b.mkv", "R&amp;D/x.pdf"]
    assert "http" not in page.split("</style>")[1]               # no outside links


def test_never_replaces_and_default_name(tmp_path):
    root = tree(tmp_path)
    out = tmp_path / "report.html"
    out.write_text("mine")
    r = app.compute(base(root, tmp_path / "report"), now=NOW)       # .html is added
    assert dict(r.items)["Report"] == str(tmp_path / "report (2).html") and out.read_text() == "mine"
    assert app.default_report(root, NOW).name == "Disk usage root 2026-12-16.html"


def test_links_not_followed_and_empty_folder(tmp_path):
    root = tree(tmp_path)
    try:
        (root / "loop").symlink_to(root, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("this system does not allow symbolic links")
    r = app.compute(base(root, tmp_path / "r.html"), now=NOW)
    assert dict(r.items)["Scanned"] == "4.9 KB" and "1 link(s)" in r.note
    assert "loop" not in [row[0] for row in r.rows]
    empty = tmp_path / "nothing"
    empty.mkdir()
    r = app.compute(base(empty, tmp_path / "e.html"), now=NOW)
    assert r.rows == [] and dict(r.items)["Scanned"] == "0 B"


def test_bad_inputs_are_refused(tmp_path):
    root = tree(tmp_path)
    with pytest.raises(InputError, match="Choose a folder or drive"):
        app.compute(base("", tmp_path / "r.html"))
    with pytest.raises(InputError, match="at most 500"):
        app.compute(base(root, tmp_path / "r.html", top="1000"))
    with pytest.raises(InputError, match="whole number"):
        app.compute(base(root, tmp_path / "r.html", top="2.5"))
    with pytest.raises(InputError, match="Folder not found"):
        app.compute(base(root, tmp_path / "missing" / "r.html"))
    with pytest.raises(InputError, match="not found"):
        app.compute(base(tmp_path / "gone", tmp_path / "r.html"))

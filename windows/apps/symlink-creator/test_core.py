import os
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def setup(tmp_path):
    (tmp_path / "Data" / "Photos").mkdir(parents=True)
    (tmp_path / "Data" / "notes.txt").write_text("hello")
    place = tmp_path / "Links"
    place.mkdir()
    (place / "Taken").mkdir()
    return tmp_path / "Data", place


def test_preview_checks_every_line(tmp_path):
    data, place = setup(tmp_path)
    text = "\n".join([
        str(data / "Photos"),                  # 1 fine, named Photos
        f"Pics | {data / 'Photos'}",           # 2 fine, own name
        str(tmp_path / "missing"),             # 3 target missing
        f"Photos | {data}",                    # 4 same name as line 1
        f"Taken | {data}",                     # 5 already in the folder
        "relative\\folder",                    # 6 not a full path
        f"CON | {data}",                       # 7 device name
        "",
        "# a comment line is skipped",
    ])
    plans = core.plan(text, place, core.SYMLINK)
    st = [p.status for p in plans]
    assert [p.line for p in plans] == [1, 2, 3, 4, 5, 6, 7]
    assert st[:2] == ["ready", "ready"]
    assert st[2] == "the target was not found"
    assert st[3] == "another line already makes a link with this name"
    assert st[4].startswith("something with this name is already there")
    assert st[5].startswith("give the full path")
    assert st[6] == '"CON" is a name Windows keeps for devices'
    assert plans[1].link == place / "Pics"
    assert list(place.iterdir()) == [place / "Taken"]      # a preview makes nothing


def test_symbolic_links_are_made_and_point_to_the_target(tmp_path):
    data, place = setup(tmp_path)
    r = app.compute({"targets": f"{data / 'Photos'}\nMy notes.txt | {data / 'notes.txt'}", "place": str(place),
                     "kind": core.SYMLINK, "create": True})
    if r.items[0] != ("Links made", "2"):
        pytest.skip("this system does not allow symbolic links: " + str(r.rows))
    assert os.path.islink(place / "Photos") and (place / "Photos").resolve() == (data / "Photos").resolve()
    assert (place / "My notes.txt").read_text() == "hello"
    assert r.text.splitlines()[1] == f'mklink /D "{place / "Photos"}" "{data / "Photos"}"'
    assert r.text.splitlines()[2] == f'mklink "{place / "My notes.txt"}" "{data / "notes.txt"}"'
    again = app.compute({"targets": str(data / "Photos"), "place": str(place), "kind": core.SYMLINK, "create": True})
    assert again.items[0] == ("Links made", "0")              # never replaced
    assert again.rows[0][4].startswith("something with this name is already there")


def test_hard_link_is_a_second_name_for_the_same_file(tmp_path):
    data, place = setup(tmp_path)
    plans = core.plan(f"copy.txt | {data / 'notes.txt'}\n{data / 'Photos'}", place, core.HARDLINK)
    assert plans[1].status.startswith("a hard link can only be made for a file")
    assert core.make(plans, None) == 1
    assert os.stat(data / "notes.txt").st_nlink == 2          # one file, two names
    (place / "copy.txt").write_text("changed")
    assert (data / "notes.txt").read_text() == "changed"


def test_junction_uses_the_windows_maker_and_refuses_files_and_loops(tmp_path):
    data, place = setup(tmp_path)
    calls = []
    plans = core.plan(f"{data / 'Photos'}\n{data / 'notes.txt'}", place, core.JUNCTION)
    assert plans[1].status.startswith("a junction can only point to a folder")
    assert core.command(plans[0]) == f'mklink /J "{place / "Photos"}" "{data / "Photos"}"'
    core.make(plans, lambda target, link: (calls.append((target, link)), os.mkdir(link)))
    assert calls == [(str(data / "Photos"), str(place / "Photos"))]
    assert plans[0].status == "created"
    no_windows = core.plan(f"P2 | {data / 'Photos'}", place, core.JUNCTION)
    core.make(no_windows, None)
    assert no_windows[0].status == "junctions can only be made on Windows"
    inner = data / "Photos" / "links"
    inner.mkdir()
    loop = core.plan(str(data), inner, core.JUNCTION)       # a link to Data inside Data
    assert loop[0].status.startswith("the link would be inside the folder it points to")


def test_names_windows_refuses():
    assert core.name_problem("Photos 2024") is None
    assert core.name_problem("a:b") is not None
    assert core.name_problem("report.") == "the link name cannot end with a dot or a space"
    assert core.name_problem("lpt1.txt") == '"lpt1.txt" is a name Windows keeps for devices'
    assert core.name_problem("") == "no link name: write it as  Name | target"


def test_bad_input_is_refused(tmp_path):
    data, place = setup(tmp_path)
    with pytest.raises(InputError, match="at least one folder or file"):
        app.compute({"targets": "  \n ", "place": str(place), "kind": core.JUNCTION, "create": False})
    with pytest.raises(InputError, match="Folder not found"):
        app.compute({"targets": str(data), "place": str(tmp_path / "nope"), "kind": core.JUNCTION, "create": False})
    with pytest.raises(InputError, match="kind of link"):
        app.compute({"targets": str(data), "place": str(place), "kind": "Shortcut", "create": False})
    with pytest.raises(InputError, match="one \"|\" only"):
        core.parse_lines("a | b | c")
    with pytest.raises(InputError, match="at most 200"):
        core.parse_lines("\n".join(f"C:\\x{i}" for i in range(201)))

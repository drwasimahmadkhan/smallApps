import os
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

ADMIN = ["BUILTIN\\Administrators:(I)(F)", "NT AUTHORITY\\SYSTEM:(I)(F)"]


def icacls_text(entries: dict) -> str:
    """Output laid out the way icacls prints it: the path, then each entry under the first one."""
    out = []
    for path, aces in entries.items():
        if isinstance(aces, str):                 # an error line
            out.append(f"{path}: {aces}")
            continue
        out.append(f"{path} {aces[0]}")
        out += [" " * (len(path) + 1) + a for a in aces[1:]]
    out += ["", f"Successfully processed {len(entries)} files; Failed processing 0 files"]
    return "\r\n".join(out)


def shop(tmp_path):
    root = tmp_path / "Shop Data"
    (root / "Shared Docs").mkdir(parents=True)
    for p in ("Shared Docs/price list.xlsx", "private.txt", "readme.txt", "locked.txt"):
        (root / p).write_text("x")
    perms = {
        str(root): ["BUILTIN\\Administrators:(OI)(CI)(F)", "NT AUTHORITY\\SYSTEM:(OI)(CI)(F)"],
        str(root / "Shared Docs"): ["Everyone:(OI)(CI)(M)"] + ADMIN,
        str(root / "Shared Docs" / "price list.xlsx"): ["Everyone:(I)(M)"] + ADMIN,
        str(root / "private.txt"): ADMIN,
        str(root / "readme.txt"): ["NT AUTHORITY\\Authenticated Users:(R)"] + ADMIN,
        str(root / "locked.txt"): "Access is denied.",
    }

    def fake_icacls(target):
        if target.endswith("*"):
            folder = target[:-2]
            return icacls_text({p: a for p, a in perms.items() if os.path.dirname(p) == folder})
        return icacls_text({target: perms[target]})
    return root, fake_icacls


def v(root, **kw):
    d = {"folder": str(root), "groups": core.DEFAULT_BROAD, "only_change": False, "every": False}
    d.update(kw)
    return d


def test_permission_entries_are_read():
    a = core.parse_ace("BUILTIN\\Users:(I)(OI)(CI)(RX)")
    assert (a.account, a.level, a.inherited, a.deny) == ("BUILTIN\\Users", "Read", True, False)
    assert core.parse_ace("Everyone:(DENY)(W)").deny
    assert core.parse_ace("NT AUTHORITY\\Authenticated Users:(OI)(CI)(IO)(M)").inherit_only
    assert core.parse_ace("Everyone:(RD,WD,AD)").level == "Write"           # detailed rights: highest counts
    assert core.parse_ace("Everyone:(Rc,S,RD)").level == "Read"
    assert core.parse_ace("*S-1-1-0:(F)").level == "Full control" and core.who("*S-1-1-0") == "Everyone"
    assert core.parse_ace("not a permission") is None


def test_icacls_output_with_spaces_and_errors():
    known = {r"C:\My Shop\new prices.xlsx": "A", r"C:\My Shop\x.txt": "B", r"C:\My Shop": "C"}
    text = icacls_text({r"C:\My Shop\new prices.xlsx": ["NT AUTHORITY\\Authenticated Users:(I)(M)", "Everyone:(R)"],
                        r"C:\My Shop\other.txt": ["Everyone:(F)"],                    # not ours: skipped
                        r"C:\My Shop\x.txt": "Access is denied."})
    got = core.parse_icacls(text, known)
    assert [(x.account, x.level) for x in got["A"].aces] == [("NT AUTHORITY\\Authenticated Users", "Change and delete"),
                                                             ("Everyone", "Read")]
    assert got["B"].error == "Access is denied." and "C" not in got


def test_audit_counts_and_lists_where_access_is_set(tmp_path):
    root, fake = shop(tmp_path)
    r = app.compute(v(root), run=fake, printed=lambda s: s)
    assert r.items == [("Shared with a broad group", "3"), ("Of those, the group can change", "2"),
                       ("Files and folders checked", "5"), ("Could not be read", "1")]
    assert r.rows == [["readme.txt", "NT AUTHORITY\\Authenticated Users", "Read", "set on this item"],
                      ["Shared Docs", "Everyone", "Change and delete", "set on this item"]]
    every = app.compute(v(root, every=True), run=fake, printed=lambda s: s)
    assert [row[0] for row in every.rows] == ["readme.txt", "Shared Docs",
                                              str(Path("Shared Docs") / "price list.xlsx")]
    change = app.compute(v(root, only_change=True), run=fake, printed=lambda s: s)
    assert change.items[0] == ("Shared with a broad group", "2")
    assert [row[0] for row in change.rows] == ["Shared Docs"]


def test_items_left_out_of_a_folder_listing_are_asked_about_alone(tmp_path):
    root = tmp_path / "Data"
    root.mkdir()
    (root / "desktop.ini").write_text("x")
    calls = []

    def fake(target):
        calls.append(target)
        if target.endswith("*"):
            return icacls_text({})                                   # the listing leaves the hidden file out
        if target == str(root):
            return icacls_text({target: ADMIN})
        return icacls_text({target: ["Everyone:(F)"] + ADMIN})
    r = app.compute(v(root), run=fake, printed=lambda s: s)
    assert calls == [str(root), str(root / "*"), str(root / "desktop.ini")]
    assert r.items[:3] == [("Shared with a broad group", "1"), ("Of those, the group can change", "1"),
                           ("Files and folders checked", "2")]
    assert r.rows == [["desktop.ini", "Everyone", "Full control", "set on this item"]]


def test_refusals_and_pass_on_only_entries_are_not_exposure():
    e = core.Entry("x", [core.parse_ace("Everyone:(R)"), core.parse_ace("Everyone:(DENY)(F)"),
                         core.parse_ace("BUILTIN\\Users:(OI)(CI)(IO)(M)"), core.parse_ace("Jeder:(M)")])
    names = core.broad_names(core.DEFAULT_BROAD)
    assert [(a.account, a.level) for a in core.exposure(e, names)] == [("Jeder", "Change and delete")]
    assert core.is_broad("PC\\Users", names) and not core.is_broad("PC\\Ali", names)


def test_bad_input_is_refused(tmp_path):
    root, fake = shop(tmp_path)
    with pytest.raises(InputError, match="Folder not found"):
        app.compute(v(tmp_path / "missing"), run=fake)
    with pytest.raises(InputError, match="at least one group"):
        app.compute(v(root, groups=" ; "), run=fake)
    with pytest.raises(InputError, match="at most 50"):
        core.broad_names(";".join(f"g{i}" for i in range(51)))
    if os.name != "nt":
        with pytest.raises(InputError, match="Windows only"):
            app.compute(v(root))

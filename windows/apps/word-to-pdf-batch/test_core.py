import base64
import json
import re
import zipfile
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import make_pdf

core = loader.load(Path(__file__).with_name("core.py"))


def docx(path: Path, pages: int | None = 3) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", "<w:document><w:body><w:p/></w:body></w:document>")
        if pages is not None:
            z.writestr("docProps/app.xml", f"<Properties><Pages>{pages}</Pages></Properties>")
    return path


def V(**kw):
    v = {"files": "", "folder": "", "recursive": False, "out": "", "engine": core.AUTO, "action": core.CONVERT,
         "timeout": "120"}
    v.update(kw)
    return v


def fake_word(log):
    def run_word(pairs):
        log.extend(pairs)
        for _, dst in pairs:
            make_pdf(dst, ["page one", "page two"])
        return {i: "" for i in range(len(pairs))}
    return run_word


def test_plan_gives_free_names_that_never_clash(tmp_path):
    a = docx(tmp_path / "in" / "report.docx")
    b = docx(tmp_path / "in" / "sub" / "report.docx")
    out = tmp_path / "out"
    out.mkdir()
    (out / "report.pdf").write_bytes(b"mine")            # the user's own file: must not be replaced
    jobs = core.plan([a, b], out)
    # report.pdf is taken on disk, so report (2).pdf; the second report.docx then gets report (3).pdf
    assert [j.target.name for j in jobs] == ["report (2).pdf", "report (3).pdf"]
    assert jobs[0].pages_hint == "3"
    next_to = core.plan([a], None)
    assert next_to[0].target == tmp_path / "in" / "report.pdf"


def test_check_spots_empty_encrypted_and_damaged_documents(tmp_path):
    (tmp_path / "empty.docx").write_bytes(b"")
    (tmp_path / "locked.docx").write_bytes(core.OLE_MAGIC + b"\0" * 600)   # how Word stores a password .docx
    (tmp_path / "broken.docx").write_bytes(b"PK\x03\x04 not really a zip")
    (tmp_path / "notes.rtf").write_bytes(b"hello")
    (tmp_path / "~$report.docx").write_bytes(b"lock")                     # Word's lock file: left out
    docx(tmp_path / "good.docx", pages=None)
    res = core.run(V(folder=str(tmp_path), action=core.CHECK))
    checks = {r[0]: r[3] for r in res.rows}
    assert checks["good.docx"] == "ready"
    assert checks["empty.docx"].startswith("the file is empty")
    assert checks["locked.docx"].startswith("password protected")
    assert checks["broken.docx"].startswith("damaged")
    assert checks["notes.rtf"].startswith("not an RTF")
    assert "~$report.docx" not in checks
    assert dict(res.items)["Ready to convert"] == "1"


def test_convert_with_word_checks_moves_and_keeps_originals(tmp_path):
    a = docx(tmp_path / "Letter.docx")
    b = docx(tmp_path / "Invoice O'Brien.docx")
    (tmp_path / "Letter.pdf").write_bytes(b"older pdf")
    before = a.read_bytes()
    log = []
    res = core.run(V(files=f"{a};{b}"), has_word=True, run_word=fake_word(log))
    items = dict(res.items)
    assert items["Converted"] == "2 of 2" and items["Converted with"] == core.WORD
    assert items["Pages made"] == "4"                    # 2 pages in each of the 2 PDFs
    assert (tmp_path / "Letter.pdf").read_bytes() == b"older pdf"
    assert (tmp_path / "Letter (2).pdf").is_file() and (tmp_path / "Invoice O'Brien.pdf").is_file()
    assert a.read_bytes() == before
    assert not list(tmp_path.glob(".word-to-pdf-*"))     # temporary folders are gone
    assert all(dst.parent.parent == tmp_path for _, dst in log)   # made next to the target, then moved


def test_libreoffice_failures_and_unreadable_output_are_reported(tmp_path):
    a = docx(tmp_path / "a.docx")
    b = docx(tmp_path / "b.docx")
    c = docx(tmp_path / "c.docx")

    def run_soffice(src, outdir):
        if src.stem == "a":
            make_pdf(outdir / "a.pdf", ["one"])
            return ""
        if src.stem == "b":
            (outdir / "b.pdf").write_bytes(b"%PDF-1.4 broken")
            return ""
        return "LibreOffice could not convert it"
    res = core.run(V(files=f"{a};{b};{c}", engine=core.LIBRE), soffice="soffice", run_soffice=run_soffice)
    results = {r[0]: r[3] for r in res.rows}
    assert results == {"a.docx": "converted", "b.docx": "LibreOffice wrote a PDF that cannot be opened",
                       "c.docx": "LibreOffice could not convert it"}
    assert dict(res.items)["Converted"] == "1 of 3"
    assert not (tmp_path / "b.pdf").exists() and (tmp_path / "a.pdf").is_file()


def test_commands_carry_paths_safely(tmp_path):
    src, out, prof = tmp_path / "My ‘odd’ file.docx", tmp_path / "o", tmp_path / "profile"
    cmd = core.soffice_command("C:/LO/soffice.exe", src, out, prof)
    assert cmd[0] == "C:/LO/soffice.exe" and cmd[-1] == str(src)
    assert cmd[1].startswith("-env:UserInstallation=file://")
    assert cmd[cmd.index("--convert-to") + 1] == "pdf" and cmd[cmd.index("--outdir") + 1] == str(out)
    script = core.word_script([(src, out / "x.pdf")])
    assert "odd" not in script                            # the name only travels inside base64
    b64 = re.search(r"FromBase64String\('([A-Za-z0-9+/=]+)'\)", script).group(1)
    assert json.loads(base64.b64decode(b64)) == {"files": [{"i": 0, "src": str(src), "dst": str(out / "x.pdf")}]}
    got = core.parse_word_output("OK\t0\r\nERR\t1\tThe password is incorrect.\n", 3)
    assert got == {0: "", 1: "password protected; remove the password in Word first",
                   2: "Word stopped before this document (it may have hung or been closed)"}


def test_engines_and_bad_input_are_refused_plainly(tmp_path):
    env = {"ProgramFiles": "C:\\Program Files"}
    found = core.find_soffice(lambda n: None, lambda p: p.replace("\\", "/").endswith("LibreOffice/program/soffice.exe"), env)
    assert found is not None and found.endswith("soffice.exe")
    assert core.find_soffice(lambda n: "/usr/bin/soffice" if n == "soffice" else None, lambda p: False, {}) == \
        "/usr/bin/soffice"
    assert core.choose_engine(core.AUTO, False, "soffice") == core.LIBRE
    with pytest.raises(InputError, match="neither was found"):
        core.choose_engine(core.AUTO, False, None)
    with pytest.raises(InputError, match="Choose the Word documents"):
        core.run(V())
    a = docx(tmp_path / "a.docx")
    with pytest.raises(InputError, match="Time limit"):
        core.run(V(files=str(a), timeout="5"))
    (tmp_path / "a.txt").write_text("x")
    with pytest.raises(InputError, match="is not a DOCX"):
        core.run(V(files=str(tmp_path / "a.txt")))

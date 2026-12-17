import os
import sys
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
NOW = datetime(2026, 12, 17, 2, 0, 9)
MY, PG = core.ENGINES

FAKE = r'''
import os, sys
args = sys.argv[1:]
out = next((a.split("=", 1)[1] for a in args if a.startswith("--result-file=")), None)
if out is None and "--file" in args:
    out = args[args.index("--file") + 1]
cnf = next((a.split("=", 1)[1] for a in args if a.startswith("--defaults-extra-file=")), "")
secret = open(cnf, encoding="utf-8").read() if cnf else os.environ.get("PGPASSWORD", "")
if "fail" in args:
    sys.stderr.write("mysqldump: Got error: 1045: Access denied for user 'root'@'localhost'\n")
    open(out, "w").write("-- partial")
    sys.exit(2)
if "half" in args:
    open(out, "w").write("CREATE TABLE t (id int);\n")  # tool said OK but the file is cut short
    sys.exit(0)
done = "-- Dump completed on 2026-12-17" if any(a.startswith("--result-file") for a in args) else "-- PostgreSQL database dump complete"
with open(out, "w", encoding="utf-8") as f:
    f.write("-- secret seen: " + secret.replace("\n", "|") + "\nINSERT INTO kitab VALUES ('Urdu');\n" + done + "\n")
'''


@pytest.fixture
def fake(tmp_path):
    p = tmp_path / "fake_dump.py"
    p.write_text(FAKE, encoding="utf-8")
    return [sys.executable, str(p)]


def test_command_lines_match_the_tools_options():
    assert core.dump_args(MY, ["mysqldump"], "localhost", 3306, "root", "shop", "D:/b/shop.sql.part", "C:/t/c.cnf") == [
        "mysqldump", "--defaults-extra-file=C:/t/c.cnf", "--host=localhost", "--port=3306", "--user=root",
        "--single-transaction", "--routines", "--triggers", "--no-tablespaces", "--default-character-set=utf8mb4",
        "--result-file=D:/b/shop.sql.part", "shop"]
    assert core.dump_args(PG, ["pg_dump"], "db.local", 5433, "postgres", "school", "out.sql") == [
        "pg_dump", "--host", "db.local", "--port", "5433", "--username", "postgres", "--no-password",
        "--format=plain", "--encoding=UTF8", "--file", "out.sql", "school"]
    assert core.mysql_option_text('a\\b "c" #d') == '[client]\npassword="a\\\\b "c" #d"\n'
    assert core.pgpass_line("localhost", 5432, "school", "postgres", "p:w\\x") == "localhost:5432:school:postgres:p\\:w\\\\x\n"


def test_backup_now_keeps_only_complete_dumps(tmp_path, fake):
    out = core.backup_now(MY, fake, "localhost", 3306, "root", "s3cr3t pw", "shop", tmp_path, NOW)
    assert out == tmp_path / "shop-20261217-020009.sql"
    text = out.read_text(encoding="utf-8")
    assert 'password="s3cr3t pw"' in text and text.rstrip().endswith("-- Dump completed on 2026-12-17")
    assert not [p for p in tmp_path.iterdir() if p.suffix == ".part"]
    out2 = core.backup_now(PG, fake, "localhost", 5432, "postgres", "pgpw", "shop", tmp_path, NOW)
    assert out2.name == "shop-20261217-020009 (2).sql" and "secret seen: pgpw" in out2.read_text()
    with pytest.raises(InputError, match="Access denied.*Check the user name and password"):
        core.backup_now(MY, fake + ["fail"], "localhost", 3306, "root", "x", "shop", tmp_path, NOW)
    with pytest.raises(InputError, match="exit code 0"):
        core.backup_now(MY, fake + ["half"], "localhost", 3306, "root", "x", "shop", tmp_path, NOW)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["fake_dump.py", "shop-20261217-020009 (2).sql",
                                                          "shop-20261217-020009.sql"]


def test_rotation_deletes_only_the_oldest_backups_of_that_database(tmp_path):
    names = ["shop-20261201-020000.sql", "shop-20261210-020000.sql", "shop-20261215-020000.sql",
             "shop-20261216-020000.sql", "shop-20261217-020000.sql", "shop-notes.sql", "shop2-20250101-000000.sql",
             "shop-20250101-000000.sql.part"]
    for n in names:
        (tmp_path / n).write_text("x")
    gone = core.rotate(tmp_path, "shop", 3)
    assert [p.name for p in gone] == ["shop-20261201-020000.sql", "shop-20261210-020000.sql"]
    left = sorted(p.name for p in tmp_path.iterdir())
    assert left == ["shop-20250101-000000.sql.part", "shop-20261215-020000.sql", "shop-20261216-020000.sql",
                    "shop-20261217-020000.sql", "shop-notes.sql", "shop2-20250101-000000.sql"]
    assert core.rotate(tmp_path, "shop", 0) == []


def test_script_for_task_scheduler(tmp_path):
    folder = Path("D:/Backups 100%/it's")
    text = core.script_text(PG, Path("C:/Program Files/PostgreSQL/16/bin/pg_dump.exe"), "localhost", 5432,
                            "postgres", "school", folder, 7, "D:/Backups 100%/school.pgpass.conf", NOW)
    lines = text.split("\r\n")
    assert lines[0] == "@echo off" and lines[1] == "chcp 65001 >nul"
    assert 'set "PGPASSFILE=D:/Backups 100%%/school.pgpass.conf"' in lines
    dump = next(l for l in lines if l.startswith('"' + str(Path("C:/Program Files"))))  # backslashes on Windows
    base = os.path.join(str(folder), "school").replace("%", "%%")  # % doubled for cmd
    assert '--file "' + base + '-%TS%.sql.part"' in dump and dump.endswith(" school 2>>\"" + os.path.join(str(folder), "backup-log.txt").replace("%", "%%") + '"')
    assert "Select-Object -Skip 7" in text and "it''s" in text and "-match '^school-\\d{8}-\\d{6}\\.sql$'" in text
    assert 'findstr /c:"PostgreSQL database dump complete"' in text
    assert core.schtasks_args("smallApps backup school", Path("D:/b/backup-school.bat"), "2:05") == [
        "schtasks", "/Create", "/SC", "DAILY", "/TN", "smallApps backup school", "/TR", '"' + str(Path("D:/b/backup-school.bat")) + '"',
        "/ST", "02:05"]
    no_keep = core.script_text(MY, Path("mysqldump.exe"), "localhost", 3306, "root", "shop", tmp_path, 0, "", NOW)
    assert "Remove-Item" not in no_keep and "--defaults-extra-file" not in no_keep


def test_app_writes_script_and_private_password_file(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "datetime", type("Clock", (), {"now": staticmethod(lambda: NOW)}))
    tool = tmp_path / "mysqldump.exe"
    tool.write_text("")
    v = {"action": core.ACTIONS[1], "engine": MY, "host": "", "port": "", "user": "backup", "password": "pa ss",
         "db": "shop", "folder": str(tmp_path), "keep": 14, "tool": str(tool), "at": "02:00", "save_pw": True,
         "task": False}
    res = app.compute(v)
    items = dict(res.items)
    assert items["Database"] == "shop on localhost:3306" and items["Keeps"] == "newest 14"
    cnf = tmp_path / "shop.my.cnf"
    assert cnf.read_text() == '[client]\npassword="pa ss"\n' and items["Password file"] == str(cnf)
    if os.name != "nt":
        assert (cnf.stat().st_mode & 0o777) == 0o600
    assert (tmp_path / "backup-shop.bat").read_bytes().decode("utf-8") == res.text
    assert "schtasks /Create /SC DAILY" in res.note
    assert app.compute({**v, "action": core.ACTIONS[2], "tool": ""}).items[0][0] == "Dump tool"


def test_bad_input_is_refused(tmp_path):
    v = {"action": core.ACTIONS[0], "engine": PG, "host": "localhost", "port": "", "user": "postgres", "password": "",
         "db": "school", "folder": str(tmp_path), "keep": 3, "tool": "", "at": "02:00", "save_pw": False, "task": False}
    for key, value, msg in [("db", "my db; drop", "database name"), ("db", "", "Type the database name"),
                            ("user", "", "user name"), ("host", "evil host", "server name"),
                            ("port", "99999", "at most 65535"), ("keep", "-1", "at least 0"),
                            ("keep", "two", "Backups to keep"), ("folder", str(tmp_path / "nope"), "Folder not found"),
                            ("password", "a\nb", "line breaks"), ("engine", "Oracle", "Choose MySQL"),
                            ("tool", str(tmp_path / "missing.exe"), "Dump tool not found")]:
        with pytest.raises(InputError, match=msg):
            app.compute({**v, key: value})
    with pytest.raises(InputError, match="HH:MM"):
        core.check_time("25:00")
    if not core.shutil.which("pg_dump"):
        with pytest.raises(InputError, match="Could not find pg_dump"):
            core.find_tool(PG, "", extra_dirs=[str(tmp_path / "none*")])
    bindir = tmp_path / "PostgreSQL" / "16" / "bin"
    bindir.mkdir(parents=True)
    (bindir / "pg_dump.exe").write_text("")
    if not core.shutil.which("pg_dump"):
        assert core.find_tool(PG, "", extra_dirs=[str(tmp_path / "PostgreSQL" / "*" / "bin")]) == bindir / "pg_dump.exe"
    for n in ["school-20261201-020000.sql", "school-20261202-020000.sql", "school-20261203-020000.sql"]:
        (tmp_path / n).write_text("x")
    assert "the 1 oldest backup" in app.confirm(v)
    assert app.confirm({**v, "keep": 0}) is None

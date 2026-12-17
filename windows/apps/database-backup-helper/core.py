"""Database Backup Helper core: run mysqldump / pg_dump into dated .sql files, keep the last N, and write a
batch script that Windows Task Scheduler can run on a schedule.

The password is never put on the command line (other programs can read command lines): for a backup now it
goes into a temporary MySQL option file (deleted afterwards) or the PGPASSWORD variable; for scheduled runs it
is saved only if asked, in a MySQL option file or a PostgreSQL password file next to the script.
A dump is written to name.sql.part and renamed to name.sql only when the tool succeeded and the file ends with
the tool's own "dump completed" line, so a half-finished dump never counts as a backup.
"""
from __future__ import annotations

import glob
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

from smallapps_win.files import move_no_replace, remove_partial, unique_path, write_error_message
from smallapps_win.spec import InputError, fail, number  # noqa: F401

ENGINES = ["MySQL / MariaDB", "PostgreSQL"]
ACTIONS = ["Back up now", "Make a backup script for Task Scheduler", "Show the commands only"]
DEFAULT_PORT = {ENGINES[0]: 3306, ENGINES[1]: 5432}
TOOLS = {ENGINES[0]: ["mysqldump", "mariadb-dump"], ENGINES[1]: ["pg_dump"]}
DONE_MARK = {ENGINES[0]: b"-- Dump completed", ENGINES[1]: b"PostgreSQL database dump complete"}
WINDOWS_DIRS = {ENGINES[0]: [r"C:\Program Files\MySQL\MySQL Server *\bin", r"C:\Program Files\MariaDB *\bin",
                             r"C:\xampp\mysql\bin", r"C:\wamp64\bin\mysql\mysql*\bin", r"C:\laragon\bin\mysql\*\bin"],
                ENGINES[1]: [r"C:\Program Files\PostgreSQL\*\bin"]}
MAX_KEEP, MAX_HOURS = 1000, 12
_DB = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}")
_USER = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.@-]{0,63}")
_HOST = re.compile(r"[A-Za-z0-9.:\[\]-]{1,253}")


def check_engine(engine: str) -> str:
    if engine not in ENGINES:
        fail("Choose MySQL / MariaDB or PostgreSQL.")
    return engine


def check_host(host: str) -> str:
    h = (host or "").strip() or "localhost"
    if not _HOST.fullmatch(h) or h.startswith("-"):
        fail("The server name may use letters, digits, dots, - and : only, like localhost or 192.168.1.20.")
    return h


def check_port(value, engine: str) -> int:
    if str(value).strip() == "":
        return DEFAULT_PORT[engine]
    return int(number(value, "Port", minimum=1, maximum=65535, integer=True))


def check_db(name: str) -> str:
    n = (name or "").strip()
    if not n:
        fail("Type the database name.")
    if not _DB.fullmatch(n):
        fail("The database name may use letters, digits, _ . and - (up to 64), because it becomes part of file "
             "names. Back up other names with the tool directly.")
    return n


def check_user(user: str) -> str:
    u = (user or "").strip()
    if not u:
        fail("Type the database user name (for example root or postgres).")
    if not _USER.fullmatch(u):
        fail("The user name may use letters, digits, _ . @ and - only.")
    return u


def check_password(pw: str) -> str:
    p = pw or ""
    if any(c in p for c in "\r\n\x00"):
        fail("The password cannot contain line breaks.")
    if len(p) > 256:
        fail("The password is too long (at most 256 characters).")
    return p


def check_keep(value) -> int:
    return int(number(value, "Backups to keep", minimum=0, maximum=MAX_KEEP, integer=True))


def check_time(value: str) -> str:
    m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", value or "")
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        fail("Type the time as HH:MM in 24-hour form, for example 02:30 or 23:00.")
    return f"{int(m.group(1)):02d}:{m.group(2)}"


def backup_name(db: str, now: datetime) -> str:
    return f"{db}-{now:%Y%m%d-%H%M%S}.sql"


def backup_pattern(db: str) -> re.Pattern:
    return re.compile(re.escape(db) + r"-\d{8}-\d{6}\.sql")


def find_tool(engine: str, given: str = "", extra_dirs: list[str] | None = None) -> Path:
    g = (given or "").strip().strip('"')
    if g:
        p = Path(g)
        if not p.is_file():
            fail(f"Dump tool not found: {p}")
        return p
    for name in TOOLS[engine]:
        w = shutil.which(name)
        if w:
            return Path(w)
    dirs = extra_dirs if extra_dirs is not None else (WINDOWS_DIRS[engine] if os.name == "nt" else [])
    for pattern in dirs:
        for d in sorted(glob.glob(pattern), reverse=True):  # newest version first
            for name in TOOLS[engine]:
                for cand in (Path(d) / (name + ".exe"), Path(d) / name):
                    if cand.is_file():
                        return cand
    fail(f"Could not find {' or '.join(TOOLS[engine])}. Install the {engine} client tools, or choose the "
         f"{TOOLS[engine][0]}.exe file (usually in the server's bin folder).")


def dump_args(engine: str, tool: list[str], host: str, port: int, user: str, db: str, out: str,
              option_file: str = "") -> list[str]:
    if engine == ENGINES[0]:
        first = [f"--defaults-extra-file={option_file}"] if option_file else []  # must come first
        return tool + first + [f"--host={host}", f"--port={port}", f"--user={user}", "--single-transaction",
                               "--routines", "--triggers", "--no-tablespaces", "--default-character-set=utf8mb4",
                               f"--result-file={out}", db]
    return tool + ["--host", host, "--port", str(port), "--username", user, "--no-password",
                   "--format=plain", "--encoding=UTF8", "--file", out, db]


def mysql_option_text(password: str) -> str:
    # option files take \\ for a backslash; the value is quoted so spaces, # and quotes inside are kept
    return "[client]\npassword=\"" + password.replace("\\", "\\\\") + "\"\n"


def pgpass_line(host: str, port: int, db: str, user: str, password: str) -> str:
    esc = lambda s: s.replace("\\", "\\\\").replace(":", "\\:")  # noqa: E731
    return ":".join(esc(x) for x in (host, str(port), db, user, password)) + "\n"


def _write_private(path: Path, text: str) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def ends_complete(path: Path, engine: str) -> bool:
    try:
        size = path.stat().st_size
        with open(path, "rb") as f:
            f.seek(max(0, size - 400))
            return DONE_MARK[engine] in f.read()
    except OSError:
        return False


def backup_now(engine: str, tool: list[str], host: str, port: int, user: str, password: str, db: str,
               folder: Path, now: datetime, timeout: float = MAX_HOURS * 3600) -> Path:
    final = unique_path(folder / backup_name(db, now))
    part = unique_path(final.with_name(final.name + ".part"))
    env = dict(os.environ)
    env.pop("MYSQL_PWD", None)
    option_file = ""
    tmpdir = None
    try:
        if engine == ENGINES[0] and password:
            tmpdir = tempfile.mkdtemp(prefix="dbbackup-")
            option_file = os.path.join(tmpdir, "client.cnf")
            _write_private(Path(option_file), mysql_option_text(password))
        if engine == ENGINES[1] and password:
            env["PGPASSWORD"] = password
        args = dump_args(engine, tool, host, port, user, db, str(part), option_file)
        try:
            r = subprocess.run(args, env=env, capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired:
            remove_partial(part)
            fail(f"The dump did not finish within {timeout / 3600:g} hours and was stopped.")
        except OSError as e:
            remove_partial(part)
            fail(f"Could not start {tool[-1]} ({e.strerror or e}).")
    finally:
        if tmpdir:
            shutil.rmtree(tmpdir, ignore_errors=True)
    err = r.stderr.decode("utf-8", "replace").strip()
    err = "\n".join(l for l in err.splitlines() if "password on the command line" not in l)
    if r.returncode != 0 or not part.is_file() or not ends_complete(part, engine):
        remove_partial(part)
        why = err.splitlines()[-1][:300] if err else f"exit code {r.returncode}"
        hint = ""
        low = err.lower()
        if "access denied" in low or "password authentication failed" in low:
            hint = " Check the user name and password."
        elif "can't connect" in low or "could not connect" in low or "connection refused" in low:
            hint = " Is the database server running, and are the server name and port right?"
        elif "unknown database" in low or "does not exist" in low:
            hint = " Check the database name."
        fail(f"The backup failed: {why}.{hint} No backup file was kept.")
    try:
        move_no_replace(part, final)
    except FileExistsError:
        fail(f"{final.name} appeared while the dump ran; the new dump was kept as {part}.")
    except OSError as e:
        fail(write_error_message(final, e))
    return final


def rotate(folder: Path, db: str, keep: int) -> list[Path]:
    """Delete the oldest backups of `db` beyond the newest `keep` (0 keeps all). Only files named exactly
    db-YYYYMMDD-HHMMSS.sql are touched."""
    if keep <= 0:
        return []
    pat = backup_pattern(db)
    mine = sorted((p for p in folder.iterdir() if p.is_file() and pat.fullmatch(p.name)), key=lambda p: p.name)
    old = mine[:-keep] if len(mine) > keep else []
    gone = []
    for p in old:
        try:
            p.unlink()
            gone.append(p)
        except OSError:
            pass
    return gone


def _bat(s: str) -> str:
    """A value for a batch file: % must be doubled; Windows paths cannot contain double quotes."""
    if '"' in s:
        fail("Paths and names cannot contain double quotes.")
    return s.replace("%", "%%")


def _ps(s: str) -> str:
    return _bat(s).replace("'", "''")


def script_text(engine: str, tool: Path, host: str, port: int, user: str, db: str, folder: Path, keep: int,
                cred_file: str, today: datetime) -> str:
    """A .bat that makes one dated dump, checks it finished, keeps the newest `keep` and logs the result."""
    f = str(folder)
    log = _bat(os.path.join(f, "backup-log.txt"))
    out = _bat(os.path.join(f, db)) + "-%TS%.sql"
    if engine == ENGINES[0]:
        args = dump_args(engine, [f'"{_bat(str(tool))}"'], host, port, user, db, f'"{out}.part"',
                         f'"{_bat(cred_file)}"' if cred_file else "")
        env_line = ""
    else:
        args = dump_args(engine, [f'"{_bat(str(tool))}"'], host, port, user, db, f'"{out}.part"')
        env_line = f'set "PGPASSFILE={_bat(cred_file)}"\n' if cred_file else ""
    mark = DONE_MARK[engine].decode()
    lines = [
        "@echo off",
        "chcp 65001 >nul",
        f"rem Made by Database Backup Helper (smallApps) on {today:%Y-%m-%d}: backs up {db} on {host}:{port}",
        "setlocal",
        "for /f %%i in ('powershell -NoProfile -Command \"Get-Date -Format yyyyMMdd-HHmmss\"') do set TS=%%i",
        env_line.rstrip("\n"),
        " ".join(args) + f' 2>>"{log}"',
        "if errorlevel 1 goto failed",
        f'findstr /c:"{mark}" "{out}.part" >nul || goto failed',
        f'ren "{out}.part" "{_bat(db)}-%TS%.sql"',
    ]
    if keep > 0:
        lines.append(f"powershell -NoProfile -Command \"Get-ChildItem -LiteralPath '{_ps(f)}' -Filter '{_ps(db)}-*.sql'"
                     f" | Where-Object {{ $_.Name -match '^{_ps(backup_pattern(db).pattern)}$' }}"
                     f" | Sort-Object Name -Descending | Select-Object -Skip {keep} | Remove-Item\"")
    lines += [f'echo %date% %time% OK {_bat(db)}-%TS%.sql>>"{log}"', "exit /b 0", ":failed",
              f'del "{out}.part" 2>nul', f'echo %date% %time% FAILED, see the lines above>>"{log}"', "exit /b 1"]
    return "\r\n".join(l for l in lines if l) + "\r\n"


def write_script(folder: Path, db: str, text: str) -> Path:
    p = unique_path(folder / f"backup-{db}.bat")
    try:
        with open(p, "x", encoding="utf-8", newline="") as f:
            f.write(text)
    except OSError as e:
        fail(write_error_message(p, e))
    return p


def write_credentials(engine: str, folder: Path, host: str, port: int, user: str, db: str, password: str) -> Path:
    p = unique_path(folder / (f"{db}.my.cnf" if engine == ENGINES[0] else f"{db}.pgpass.conf"))
    text = mysql_option_text(password) if engine == ENGINES[0] else pgpass_line(host, port, db, user, password)
    try:
        _write_private(p, text)
    except OSError as e:
        fail(write_error_message(p, e))
    return p


def schtasks_args(task: str, script: Path, at: str) -> list[str]:
    if not re.fullmatch(r"[A-Za-z0-9 _.-]{1,100}", task):
        fail("The task name may use letters, digits, spaces, _ . and - only.")
    return ["schtasks", "/Create", "/SC", "DAILY", "/TN", task, "/TR", f'"{script}"', "/ST", check_time(at)]


def lock_down_command(path: Path, user: str) -> list[str]:
    if not user or any(c in user for c in '"\r\n'):
        fail("Could not tell the Windows user name.")
    return ["icacls", str(path), "/inheritance:r", "/grant:r", f"{user}:F"]

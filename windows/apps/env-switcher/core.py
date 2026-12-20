"""Env Switcher core: keep .env.<profile> files next to .env and copy one over .env safely.

A profile is a file named .env.<name> in the project folder (.env.development, .env.production, .env.local...).
Switching copies the profile's bytes exactly into .env, after saving the old .env as .env.backup-<date-time>
(unless the same content is already kept in a profile), through a temporary file so a failure never leaves a
half-written .env. Nothing is deleted. Values are hidden in the tables unless asked, since .env files hold secrets.
"""
from __future__ import annotations

import fnmatch
import os
import re
from datetime import datetime
from pathlib import Path

from smallapps_win.files import is_link, need_folder, remove_partial, unique_path, write_error_message
from smallapps_win.spec import fail

ACTIONS = ["List profiles", "Compare a profile with the current .env", "Switch .env to a profile",
           "Save the current .env as a new profile"]
ENV = ".env"
BACKUP = "backup-"
MAX_SIZE = 1024 * 1024
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,59}")
_KEY = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]*")


def profile_name(value: str) -> str:
    n = (value or "").strip()
    if n.lower().startswith(".env."):
        n = n[5:]
    if not n:
        fail("Type the profile name, for example production (for the file .env.production).")
    if not _NAME.fullmatch(n) or n.endswith("."):
        fail(f'"{n}" is not a usable profile name: use letters, digits, - _ and . (up to 60), like staging or prod-2.')
    if n.lower().startswith(BACKUP):
        fail("Names starting with backup- are kept for this app's backups. Choose another name.")
    return n


def profiles(folder: Path) -> list[tuple[str, Path]]:
    out = []
    try:
        entries = list(os.scandir(folder))
    except OSError as e:
        fail(f"Cannot read {folder} ({e.strerror or e}).")
    for e in entries:
        if e.name.lower().startswith(".env.") and not e.name[5:].lower().startswith(BACKUP) and e.is_file():
            out.append((e.name[5:], Path(e.path)))
    return sorted(out, key=lambda x: x[0].lower())


def backups(folder: Path) -> list[Path]:
    return sorted(p for p in folder.glob(".env." + BACKUP + "*") if p.is_file())


def read_bytes(path: Path) -> bytes:
    try:
        if path.stat().st_size > MAX_SIZE:
            fail(f"{path.name} is larger than 1 MB; that is not an .env file.")
        return path.read_bytes()
    except OSError as e:
        fail(f"Cannot read {path} ({e.strerror or e}).")


def decode(data: bytes, name: str) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        fail(f"{name} is not UTF-8 text. Save it as UTF-8 first.")


def parse(text: str) -> tuple[dict[str, str], list[str]]:
    """Variables in file order and a list of problems ('line 4: ...'). Follows the usual dotenv rules:
    # comments, optional 'export ', 'single quotes' kept as typed, "double quotes" with \\n escapes and
    several lines, and ' #' starting a comment after an unquoted value. A later duplicate wins."""
    values: dict[str, str] = {}
    problems: list[str] = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        n, line = i + 1, lines[i].strip()
        i += 1
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        key, sep, rest = line.partition("=")
        key = key.strip()
        if not sep:
            problems.append(f"line {n}: no = sign")
            continue
        if not _KEY.fullmatch(key):
            problems.append(f"line {n}: {key[:30]!r} is not a valid name")
            continue
        rest = rest.strip()
        if rest[:1] in ("'", '"'):
            q = rest[0]
            body = rest[1:]
            while True:
                end = _closing(body, q)
                if end >= 0 or i >= len(lines):
                    break
                body += "\n" + lines[i]
                i += 1
            if end < 0:
                problems.append(f"line {n}: the {q} quote is never closed")
                continue
            value = body[:end]
            if q == '"':
                value = re.sub(r'\\([nrt"\\])', lambda m: {"n": "\n", "r": "\r", "t": "\t"}.get(m.group(1), m.group(1)), value)
        else:
            value = re.split(r"\s+#", rest, maxsplit=1)[0].strip()
        if key in values:
            problems.append(f"line {n}: {key} is set again (the later value is used)")
        values[key] = value
    return values, problems


def _closing(body: str, q: str) -> int:
    k = 0
    while k < len(body):
        if q == '"' and body[k] == "\\":
            k += 2
            continue
        if body[k] == q:
            return k
        k += 1
    return -1


def mask(value: str, hide: bool) -> str:
    if not hide:
        return value.replace("\n", "\\n")
    if value == "":
        return "(empty)"
    return "•" * min(len(value), 8) + f" ({len(value)} characters)"


def compare(current: dict[str, str], other: dict[str, str], hide: bool) -> list[list[str]]:
    rows = []
    for k in list(current) + [k for k in other if k not in current]:
        a, b = current.get(k), other.get(k)
        state = ("only in .env" if b is None else "only in profile" if a is None else
                 "same" if a == b else "different")
        rows.append([k, state, "" if a is None else mask(a, hide), "" if b is None else mask(b, hide)])
    order = {"different": 0, "only in .env": 1, "only in profile": 2, "same": 3}
    return sorted(rows, key=lambda r: order[r[1]])


def git_ignored(folder: Path, name: str = ENV) -> str:
    """'yes', 'no' or 'no .gitignore' for whether a top-level .gitignore covers `name` (simple patterns)."""
    gi = folder / ".gitignore"
    if not gi.is_file():
        return "no .gitignore"
    try:
        lines = gi.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError:
        return "no .gitignore"
    ignored = False
    for raw in lines:
        pat = raw.strip()
        if not pat or pat.startswith("#"):
            continue
        neg = pat.startswith("!")
        pat = pat.lstrip("!").lstrip("/").rstrip("/")
        if pat.startswith("**/"):
            pat = pat[3:]
        if fnmatch.fnmatchcase(name, pat):
            ignored = not neg
    return "yes" if ignored else "no"


def _write_new_env(folder: Path, data: bytes) -> None:
    target = folder / ENV
    tmp = unique_path(folder / "~env-switcher.part")
    try:
        with open(tmp, "xb") as f:
            f.write(data)
        os.replace(tmp, target)
    except OSError as e:
        remove_partial(tmp)
        fail(write_error_message(target, e))


def switch(folder: Path, name: str, now: datetime) -> dict:
    """Copy .env.<name> over .env. Returns what happened, including the backup path ('' if none was needed)."""
    name = profile_name(name)
    src = folder / f".env.{name}"
    if not src.is_file():
        have = ", ".join(n for n, _ in profiles(folder)) or "none"
        fail(f"There is no .env.{name} in this folder. Profiles found: {have}.")
    data = read_bytes(src)
    decode(data, src.name)  # refuse binary files
    env = folder / ENV
    backup = ""
    if os.path.lexists(env):
        if is_link(env) or not env.is_file():
            fail(".env here is a link or a folder, not a plain file, so it was left alone.")
        old = read_bytes(env)
        if old == data:
            return {"profile": name, "backup": "", "changed": False}
        if not any(read_bytes(p) == old for _, p in profiles(folder)):
            b = unique_path(folder / f".env.{BACKUP}{now:%Y%m%d-%H%M%S}")
            try:
                with open(b, "xb") as f:
                    f.write(old)
            except OSError as e:
                remove_partial(b)
                fail("The current .env could not be backed up, so it was not replaced: " + write_error_message(b, e))
            backup = str(b)
    _write_new_env(folder, data)
    return {"profile": name, "backup": backup, "changed": True}


def save_profile(folder: Path, name: str) -> Path:
    name = profile_name(name)
    env = folder / ENV
    if not env.is_file():
        fail("There is no .env in this folder to save.")
    target = folder / f".env.{name}"
    if os.path.lexists(target):
        fail(f".env.{name} already exists; it was not replaced. Choose another name.")
    data = read_bytes(env)
    try:
        with open(target, "xb") as f:
            f.write(data)
    except OSError as e:
        remove_partial(target)
        fail(write_error_message(target, e))
    return target


def active(folder: Path) -> str:
    env = folder / ENV
    if not env.is_file():
        return ""
    cur = read_bytes(env)
    return next((n for n, p in profiles(folder) if read_bytes(p) == cur), "")


def open_folder(value: str) -> Path:
    return need_folder(value, "project folder")

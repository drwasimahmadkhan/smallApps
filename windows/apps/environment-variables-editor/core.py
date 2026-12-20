"""Environment Variables Editor core: view, check and change Windows environment variables and PATH safely.

Windows keeps the variables in the registry: your own (User) under HKEY_CURRENT_USER\\Environment and the
machine's (System) under HKEY_LOCAL_MACHINE\\...\\Session Manager\\Environment. This app reads and writes
them there directly (not with setx, which cuts PATH to 1,024 characters). Changing System variables needs
'Run as administrator'.

Safety:
- before every change the old value is added to a backup text file (never overwritten), so it can be put back;
- PATH is edited one folder at a time, keeping every other folder exactly as it was, in the same order;
- a value that uses %OTHER% variables is saved as an expandable string, as Windows itself does;
- programs already open keep the old values: open a new Command Prompt (or sign out and in) to see changes.

PATH check: each folder is looked at after expanding %VARIABLES%; it is reported if it does not exist, is
listed twice (Windows compares without case and without a trailing backslash) or is empty.
"""
from __future__ import annotations

import ntpath
import os
import re
from datetime import datetime
from pathlib import Path

from smallapps_win.spec import Result, fail

USER, SYSTEM = "User", "System"
SCOPES = [USER, SYSTEM]
SHOW, PATHS, SET, DELETE, ADD, REMOVE, CLEAN = (
    "Show variables", "Check PATH", "Set a variable", "Delete a variable", "Add a folder to PATH",
    "Remove a folder from PATH", "Clean up PATH")
ACTIONS = [SHOW, PATHS, SET, DELETE, ADD, REMOVE, CLEAN]
CHANGES = [SET, DELETE, ADD, REMOVE, CLEAN]
WHERE = ["At the end", "At the start"]
MAX_VALUE = 32767
MAX_NAME = 255
EXPAND, PLAIN = "REG_EXPAND_SZ", "REG_SZ"


class DictStore:
    """Variables kept in memory: {scope: {name: (value, kind)}}. The app uses the registry instead."""

    def __init__(self, data: dict | None = None):
        self.data = {s: dict((data or {}).get(s, {})) for s in SCOPES}

    def read(self, scope: str) -> dict[str, tuple[str, str]]:
        return dict(self.data[scope])

    def write(self, scope: str, name: str, value: str, kind: str) -> None:
        self.data[scope][name] = (value, kind)

    def delete(self, scope: str, name: str) -> None:
        del self.data[scope][name]


# ---------- checks ----------

def var_name(value) -> str:
    t = str(value or "").strip()
    if not t:
        fail("Type the variable's name, like JAVA_HOME.")
    if len(t) > MAX_NAME:
        fail(f"A variable name can have at most {MAX_NAME} characters.")
    if "=" in t or "\x00" in t or any(ord(c) < 32 for c in t):
        fail(f"\"{t}\" cannot be a variable name: it may not contain '=' or control characters.")
    return t


def var_value(value) -> str:
    t = str(value if value is not None else "")
    if "\n" in t.strip("\r\n") or "\r" in t.strip("\r\n"):
        fail("A variable's value must be one line. For several folders, separate them with ';'.")
    t = t.strip("\r\n")
    if "\x00" in t:
        fail("The value contains a hidden NUL character; type it again.")
    if not t.strip():
        fail("Type the value. To remove a variable, choose 'Delete a variable'.")
    if len(t) > MAX_VALUE:
        fail(f"A value can have at most {MAX_VALUE:,} characters.")
    return t


def find(vars_: dict, name: str) -> str | None:
    """The stored spelling of a name (Windows names ignore case: Path and PATH are one variable)."""
    return next((k for k in vars_ if k.lower() == name.lower()), None)


def expand(text: str, env: dict[str, str]) -> str:
    """%SystemRoot%\\System32 -> C:\\Windows\\System32 using env (names without case); unknown ones stay."""
    low = {k.lower(): v for k, v in env.items()}
    return re.sub(r"%([^%;]+)%", lambda m: low.get(m[1].lower(), m[0]), text)


def key(folder: str, env: dict[str, str]) -> str:
    """How Windows compares two PATH folders: expanded, no quotes, no case, no trailing backslash."""
    f = expand(folder.strip().strip('"'), env).replace("/", "\\")
    if len(f) > 3 and f.endswith("\\"):
        f = f.rstrip("\\")
    return ntpath.normcase(f)


def split_path(value: str) -> list[str]:
    """PATH as written, split at ';' (a quoted folder may contain ';'). Empty entries are kept."""
    out, cur, quoted = [], "", False
    for ch in value:
        if ch == '"':
            quoted = not quoted
        if ch == ";" and not quoted:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    if out and out[-1] == "" and value.endswith(";"):
        out.pop()   # a trailing ';' is common and harmless
    return out


def check_entries(entries: list[str], env: dict[str, str], exists, earlier: set | None = None) -> list[list]:
    seen: dict[str, int] = {}
    rows = []
    for i, e in enumerate(entries, 1):
        k = key(e, env)
        problem = ""
        if not e.strip():
            problem = "empty entry"
        elif earlier is not None and k in earlier:
            problem = "also in the System PATH (listed twice)"
        elif k in seen:
            problem = f"same folder as entry {seen[k]}"
        elif "%" in expand(e, env):
            problem = "uses a variable that is not set"
        elif not exists(expand(e.strip().strip('"'), env)):
            problem = "folder does not exist"
        seen.setdefault(k, i)
        rows.append([i, e, "OK" if not problem else problem])
    return rows


def folder_text(value) -> str:
    t = str(value or "").strip().strip('"').strip()
    if not t:
        fail("Type or choose the folder.")
    if ";" in t:
        fail("Add one folder at a time (a folder name cannot contain ';' here).")
    if len(t) > 32767:
        fail("That folder path is too long.")
    if not (re.match(r"^[A-Za-z]:[\\/]", t) or t.startswith("\\\\") or t.startswith("%") or t.startswith("/")):
        fail(f"\"{t}\" is not a full folder path. Use a path like C:\\Tools\\bin or %USERPROFILE%\\bin.")
    return t


# ---------- backup ----------

def backup(path_text, now: datetime, scope: str, name: str, old: tuple[str, str] | None) -> Path:
    """Add the old value to the backup file (created if new, never overwritten). Returns its path."""
    t = str(path_text or "").strip().strip('"')
    if not t:
        fail("Choose a backup file: the old value is saved there before every change.")
    p = Path(t)
    if p.suffix.lower() not in (".txt", ".log"):
        p = p.with_name(p.name + ".txt")
    if not p.parent.is_dir():
        fail(f"Folder not found for the backup file: {p.parent}")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a backup file.")
    line = (f"{now:%Y-%m-%d %H:%M:%S}\t{scope}\t{name}\t" +
            ("(did not exist)" if old is None else f"{old[1]}\t{old[0]}") + "\r\n")
    try:
        new = not p.exists()
        with open(p, "a", encoding="utf-8", newline="") as f:
            if new:
                f.write("\ufeffWhen\tScope\tName\tType\tOld value\r\n")
            f.write(line)
    except OSError as e:
        fail(f"The backup file {p} could not be written ({e.strerror or e}), so nothing was changed.")
    return p


# ---------- the app ----------

def run(v: dict, store, now: datetime, env: dict[str, str] | None = None, exists=os.path.isdir) -> Result:
    action = v.get("action")
    if action not in ACTIONS:
        fail("Choose what to do.")
    scope = v.get("scope", USER)
    if scope not in SCOPES:
        fail("Choose User or System variables.")
    env = dict(os.environ if env is None else env)
    try:
        vars_ = store.read(scope)
    except PermissionError:
        fail(f"Windows did not allow reading the {scope} variables.")

    if action == SHOW:
        rows = [[n, val, "expandable (%...%)" if kind == EXPAND else "text"]
                for n, (val, kind) in sorted(vars_.items(), key=lambda kv: kv[0].lower())]
        return Result(items=[("Scope", scope), ("Variables", str(len(rows)))], columns=["Name", "Value", "Type"],
                      rows=rows, note="Programs already open keep the values they started with.")

    pname = find(vars_, "Path") or "Path"
    path_value, path_kind = vars_.get(pname, ("", EXPAND))
    entries = split_path(path_value)

    if action == PATHS:
        earlier = None
        if scope == USER:   # Windows puts the System PATH first, then the User PATH
            sysv = store.read(SYSTEM)
            sp = find(sysv, "Path")
            earlier = {key(e, env) for e in split_path(sysv[sp][0])} if sp else set()
        rows = check_entries(entries, env, exists, earlier)
        bad = sum(1 for r in rows if r[2] != "OK")
        items = [("Scope", scope), ("Folders in PATH", str(len(rows))), ("With a problem", str(bad)),
                 ("Length", f"{len(path_value):,} of {MAX_VALUE:,} characters")]
        note = "Windows searches these folders in this order (System PATH first, then User PATH)."
        if bad:
            note += " 'Clean up PATH' removes empty and repeated entries (and, if you tick it, missing folders)."
        return Result(items=items, columns=["No.", "Folder", "Check"], rows=rows, note=note)

    # ----- changes -----
    if action == SET:
        name = var_name(v.get("name"))
        value = var_value(v.get("value"))
        stored = find(vars_, name) or name
        old = vars_.get(stored)
        kind = EXPAND if re.search(r"%[^%]+%", value) or (old and old[1] == EXPAND) else PLAIN
        if old == (value, kind):
            return _done(scope, stored, "is already set to that value; nothing changed", None)
        bak = backup(v.get("backup"), now, scope, stored, old)
        _write(store, scope, stored, value, kind)
        return _done(scope, stored, "changed" if old else "created", bak,
                     [["Old value", old[0] if old else "(did not exist)"], ["New value", value]])
    if action == DELETE:
        name = var_name(v.get("name"))
        stored = find(vars_, name)
        if stored is None:
            fail(f"There is no {scope} variable called {name}.")
        if stored.lower() == "path":
            fail("Deleting the whole PATH would stop many programs from starting. Remove single folders instead.")
        bak = backup(v.get("backup"), now, scope, stored, vars_[stored])
        try:
            store.delete(scope, stored)
        except PermissionError:
            _denied(scope)
        return _done(scope, stored, "deleted", bak, [["Old value", vars_[stored][0]]])

    if action == ADD:
        folder = folder_text(v.get("folder"))
        k = key(folder, env)
        hit = next((i for i, e in enumerate(entries, 1) if key(e, env) == k), None)
        if hit:
            return _done(scope, pname, f"already has this folder (entry {hit}); nothing changed", None)
        new = [folder] + entries if v.get("where") == WHERE[1] else entries + [folder]
        warn = "" if exists(expand(folder, env)) else " (note: this folder does not exist yet)"
        log = [["Added", folder + warn]]
    elif action == REMOVE:
        folder = folder_text(v.get("folder"))
        k = key(folder, env)
        new = [e for e in entries if key(e, env) != k]
        if len(new) == len(entries):
            fail(f"{folder} is not in the {scope} PATH. 'Check PATH' lists the folders that are.")
        log = [["Removed", e] for e in entries if key(e, env) == k]
    else:  # CLEAN
        new, log, seen = [], [], set()
        for e in entries:
            k = key(e, env)
            if not e.strip():
                log.append(["Removed empty entry", ""])
            elif k in seen:
                log.append(["Removed repeat", e])
            elif v.get("drop_missing") and "%" not in expand(e, env) and not exists(expand(e.strip().strip('"'), env)):
                log.append(["Removed missing folder", e])
            else:
                new.append(e)
            seen.add(k)
        if not log:
            return _done(scope, pname, "has no empty, repeated" + (" or missing" if v.get("drop_missing") else "")
                         + " folders; nothing changed", None)
    value = ";".join(new)
    if len(value) > MAX_VALUE:
        fail(f"PATH would be {len(value):,} characters, more than Windows allows ({MAX_VALUE:,}).")
    kind = EXPAND if "%" in value or path_kind == EXPAND else PLAIN
    bak = backup(v.get("backup"), now, scope, pname, vars_.get(pname))
    _write(store, scope, pname, value, kind)
    return _done(scope, pname, f"saved with {len(new)} folders (was {len(entries)})", bak, log)


def _write(store, scope, name, value, kind) -> None:
    try:
        store.write(scope, name, value, kind)
    except PermissionError:
        _denied(scope)


def _denied(scope: str) -> None:
    if scope == SYSTEM:
        fail("Changing System variables needs administrator rights: right-click the app, choose "
             "'Run as administrator' and try again. The backup line was written; nothing else changed.")
    fail("Windows did not allow the change. Nothing was changed.")


def _done(scope: str, name: str, what: str, bak: Path | None, rows: list | None = None) -> Result:
    items = [(f"{scope} {name}", what)]
    if bak:
        items.append(("Old value saved in", str(bak)))
        items.append(("Next step", "open a new Command Prompt or program to use the new value"))
    return Result(items=items, columns=["Change", "Value"] if rows else [], rows=rows or [],
                  note="To undo, copy the old value from the backup file back with 'Set a variable'." if bak else "")

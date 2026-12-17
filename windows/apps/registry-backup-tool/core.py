"""Registry Backup Tool core: back up registry keys to .reg files with Windows' own reg.exe, check each file by
reading it back, and (optionally) join them into one file.

  reg.exe export <key> <file> /reg:64     writes the key and everything under it as a .reg file
                                          (UTF-16 text that starts "Windows Registry Editor Version 5.00")
/reg:64 makes a 32-bit copy of the app see the same 64-bit registry that Regedit shows. The app never passes
/y (overwrite): every backup goes into a new dated folder, so no earlier backup is replaced.
Keys can be typed as HKCU\\..., HKEY_CURRENT_USER\\... or pasted from Regedit's address bar
("Computer\\HKEY_CURRENT_USER\\..."). A key that is inside another chosen key is already in that key's file, so
it is not exported twice.
To restore, double-click a .reg file (Windows asks first). Restoring puts back the saved keys and values; it does
not delete keys or values that were added after the backup.
"""
from __future__ import annotations

import hashlib
import re
from datetime import datetime
from pathlib import Path

from smallapps_win.spec import InputError, Result, fail

ROOTS = {"HKLM": "HKEY_LOCAL_MACHINE", "HKCU": "HKEY_CURRENT_USER", "HKCR": "HKEY_CLASSES_ROOT",
         "HKU": "HKEY_USERS", "HKCC": "HKEY_CURRENT_CONFIG"}
SHORT = {v: k for k, v in ROOTS.items()}
TYPED = "Only the keys typed below"
PRESETS = {
    TYPED: [],
    "Startup programs (Run and RunOnce)": [
        r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run", r"HKCU\Software\Microsoft\Windows\CurrentVersion\RunOnce",
        r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Run", r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce"],
    "Environment variables (PATH and others)": [
        r"HKCU\Environment", r"HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment"],
    "This user's file associations (Open with)": [
        r"HKCU\Software\Classes", r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts"],
    "All of this user's program settings (HKCU\\Software)": [r"HKCU\Software"],
}
HEADER = "Windows Registry Editor Version 5.00"
MAX_KEYS = 50
MAX_SEGMENT = 255           # Windows' limit for one key name
MAX_PATH = 2000
TOO_BIG = {"HKEY_LOCAL_MACHINE", "HKEY_USERS", "HKEY_CLASSES_ROOT", r"HKEY_LOCAL_MACHINE\SECURITY",
           r"HKEY_LOCAL_MACHINE\SAM"}


def normalize_key(text: str) -> str:
    """'computer\\hkcu\\Software\\X\\' -> 'HKEY_CURRENT_USER\\Software\\X'. Refuses anything that is not a key."""
    t = str(text or "").strip().strip('"').strip()
    if any(ord(c) < 32 for c in t):
        fail("A registry key cannot contain tabs or other control characters.")
    # "/" is allowed inside key names (HKCR\MIME\Database\Content Type\text/html), so it is kept as typed
    t = re.sub(r"^(computer|ordinateur|equipo|computador)\\", "", t, flags=re.IGNORECASE)   # Regedit address bar
    t = t.rstrip("\\")
    if not t:
        fail("Type a registry key, e.g. HKCU\\Software\\7-Zip.")
    if len(t) > MAX_PATH:
        fail(f"That key path is longer than {MAX_PATH} characters.")
    parts = t.split("\\")
    root = parts[0].upper()
    root = ROOTS.get(root, root)
    if root not in SHORT:
        fail(f"\"{parts[0]}\" is not a registry root. Start the key with HKLM, HKCU, HKCR, HKU or HKCC "
             "(or their long names, like HKEY_CURRENT_USER).")
    for p in parts[1:]:
        if not p:
            fail(f"\"{t}\" has an empty part (two backslashes together).")
        if len(p) > MAX_SEGMENT:
            fail(f"A registry key name has at most {MAX_SEGMENT} characters; \"{p[:30]}...\" is longer.")
    key = "\\".join([root] + parts[1:])
    if key.upper() in TOO_BIG:
        fail(f"{key} is too large or protected to back up as one file. Choose a key inside it, "
             r"e.g. HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Run.")
    return key


def short_name(key: str) -> str:
    root, _, rest = key.partition("\\")
    return SHORT.get(root, root) + ("\\" + rest if rest else "")


def plan(preset: str, typed: str) -> tuple[list[str], list[str]]:
    """(keys to export, notes about keys left out) from the preset and the typed lines, in the order given."""
    if preset not in PRESETS:
        fail("Choose what to back up.")
    lines = [ln for ln in re.split(r"[\r\n]+", str(typed or "")) if ln.strip() and not ln.strip().startswith("#")]
    raw = PRESETS[preset] + lines
    if not raw:
        fail("Type at least one registry key (one per line), or choose a ready-made set.")
    if len(raw) > MAX_KEYS:
        fail(f"Back up at most {MAX_KEYS} keys at a time.")
    keys, notes, seen = [], [], set()
    for line in raw:
        k = normalize_key(line)
        if k.lower() in seen:
            notes.append(f"{short_name(k)} was listed twice; it is backed up once.")
            continue
        seen.add(k.lower())
        keys.append(k)
    kept = []
    for k in keys:
        parent = next((p for p in keys if p != k and k.lower().startswith(p.lower() + "\\")), None)
        if parent:
            notes.append(f"{short_name(k)} is inside {short_name(parent)}, so it is already in that file.")
        else:
            kept.append(k)
    return kept, notes


def file_name(key: str) -> str:
    """A safe, readable .reg file name for a key; long paths are shortened with a short hash to stay unique."""
    base = re.sub(r'\s*[<>:"/\\|?*\x00-\x1f]+\s*', "-", short_name(key)).strip(" .-") or "key"
    if len(base) > 120:
        digest = hashlib.sha1(key.lower().encode("utf-8")).hexdigest()[:8]
        base = base[:110].rstrip(" .-") + "-" + digest
    return base + ".reg"


def command(key: str, path: Path, view64: bool) -> list[str]:
    args = ["reg.exe", "export", key, str(path)]
    return args + ["/reg:64"] if view64 else args


def decode_reg(raw: bytes) -> str:
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16", errors="replace")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", errors="replace")
    return raw.decode("utf-8", errors="replace")


def check_reg(text: str) -> tuple[int, int]:
    """(keys, values) in a .reg file's text. Refuses a file that is not a registry export."""
    lines = text.lstrip("\ufeff").splitlines()
    first = next((ln.strip() for ln in lines if ln.strip()), "")
    if first not in (HEADER, "REGEDIT4"):
        fail("The backup file does not start like a registry export.")
    keys = sum(1 for ln in lines if ln.startswith("[") and ln.rstrip().endswith("]"))
    values = sum(1 for ln in lines if ln.startswith('"') or ln.startswith("@="))
    if keys == 0:
        fail("The backup file has no keys in it.")
    return keys, values


def combine(texts: list[str]) -> str:
    """One .reg text holding every export: the header once, then each file's keys."""
    bodies = []
    for t in texts:
        lines = t.lstrip("\ufeff").splitlines()
        i = next((n for n, ln in enumerate(lines) if ln.strip()), len(lines))
        bodies.append("\r\n".join(lines[i + 1:]).strip("\r\n"))
    return HEADER + "\r\n\r\n" + "\r\n\r\n".join(b for b in bodies if b) + "\r\n"


def size_text(n: int) -> str:
    return f"{n} B" if n < 1024 else f"{n / 1024:.1f} KB" if n < 1024 ** 2 else f"{n / 1024 ** 2:.1f} MB"


def new_folder(parent: Path, now: datetime) -> Path:
    base = parent / f"Registry backup {now:%Y-%m-%d %H%M}"
    p, n = base, 2
    while p.exists():
        p = base.with_name(f"{base.name} ({n})")
        n += 1
    return p


def run(v: dict, tools, now: datetime) -> Result:
    """tools.export(args) -> (exit code, message text); tools.view64 -> bool."""
    keys, notes = plan(v.get("preset") or TYPED, v.get("keys"))
    folder_text = str(v.get("folder") or "").strip().strip('"')
    if not folder_text:
        fail("Choose the folder to keep the backups in.")
    parent = Path(folder_text)
    if not parent.is_dir():
        fail(f"Folder not found: {parent}")
    if v.get("dry_run"):
        return Result(items=[("Keys to back up", str(len(keys))), ("Would make", str(new_folder(parent, now))),
                             ("Changed", "nothing (dry run)")],
                      columns=["Key", "File"], rows=[[short_name(k), file_name(k)] for k in keys],
                      note=" ".join(notes))
    out = new_folder(parent, now)
    try:
        out.mkdir()
    except OSError as e:
        fail(f"Could not make the backup folder {out} ({e.strerror or e}).")
    rows, texts, ok = [], [], 0
    for k in keys:
        path = out / file_name(k)
        code, msg = tools.export(command(k, path, tools.view64))
        if code != 0 or not path.is_file():
            words = " ".join(str(msg or "").split())[:200] or f"reg.exe ended with code {code}"
            if re.search(r"unable to find|not find|0x80070002", words, re.IGNORECASE):
                words = "this key does not exist on this PC"
            elif re.search(r"access|denied", words, re.IGNORECASE):
                words = "access denied (run the app as administrator for HKLM keys)"
            rows.append([short_name(k), "", "", "", f"NOT backed up: {words}"])
            continue
        try:
            raw = path.read_bytes()
            text = decode_reg(raw)
            nkeys, nvalues = check_reg(text)
        except OSError as e:
            rows.append([short_name(k), path.name, "", "", f"written but could not be read back ({e.strerror or e})"])
            continue
        except InputError as e:
            rows.append([short_name(k), path.name, "", "", f"written but looks wrong: {e}"])
            continue
        texts.append(text)
        ok += 1
        rows.append([short_name(k), path.name, nkeys, nvalues, f"backed up, {size_text(len(raw))}"])
    joined = ""
    if v.get("combine") and len(texts) > 1:
        jp = out / "All keys together.reg"
        try:
            with open(jp, "xb") as f:      # UTF-16 little-endian with its BOM, as reg.exe writes
                f.write(b"\xff\xfe" + combine(texts).encode("utf-16-le"))
            joined = jp.name
        except OSError as e:
            notes.append(f"The joined file could not be written ({e.strerror or e}); the separate files are fine.")
    if ok == 0:
        try:
            out.rmdir()         # nothing was saved: do not leave an empty dated folder behind
        except OSError:
            pass
    items = [("Keys backed up", f"{ok} of {len(keys)}"), ("Saved in", str(out) if ok else "nothing saved")]
    if joined:
        items.append(("Joined file", joined))
    items.append(("Keys and values saved", f"{sum(r[2] for r in rows if isinstance(r[2], int))} keys, "
                                           f"{sum(r[3] for r in rows if isinstance(r[3], int))} values"))
    notes.append("To restore a key, double-click its .reg file; Windows asks first. Restoring puts back what was "
                 "saved but does not remove keys or values added since.")
    if ok < len(keys):
        notes.insert(0, "Some keys were not backed up (see the table).")
    return Result(items=items, columns=["Key", "File", "Keys", "Values", "Result"], rows=rows, note=" ".join(notes))

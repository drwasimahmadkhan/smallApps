"""Downloads Folder Cleaner core: pick files in a Downloads folder by type and age (and repeat downloads
such as 'bill (1).pdf' that are byte-for-byte copies of 'bill.pdf'), and move them into a review folder.

Nothing is ever deleted. A log in the review folder records where each file came from, so a clean-up
can be put back."""
from __future__ import annotations

import csv
import hashlib
import re
import shutil
import time
from pathlib import Path

from smallapps_win.spec import fail

RULES = {
    "Everything": None,
    "Installers (.exe .msi .apk)": {".exe", ".msi", ".msix", ".appx", ".apk", ".dmg"},
    "Archives (.zip .rar .7z)": {".zip", ".rar", ".7z", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".iso"},
    "Images": {".jpg", ".jpeg", ".jfif", ".png", ".gif", ".bmp", ".webp", ".heic", ".avif", ".svg", ".ico"},
    "Videos and audio": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm", ".3gp", ".mp3", ".m4a", ".wav", ".aac", ".ogg"},
    "Documents (PDF, Office, text)": {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".csv", ".ppt", ".pptx", ".txt", ".rtf",
                                      ".odt", ".ods", ".epub"},
    "Unfinished downloads (.crdownload .part)": {".crdownload", ".part", ".partial", ".download", ".opdownload", ".tmp"},
}
PARTIAL = RULES["Unfinished downloads (.crdownload .part)"]
SKIP_NAMES = {"desktop.ini", "thumbs.db", ".ds_store"}
LOG = "cleanup-log.csv"
DAY = 86400
REPEAT = re.compile(r"^(?P<stem>.+?) ?\((?P<n>\d{1,3})\)(?P<ext>\.[^.\s]+)?$")


def same_content(a: Path, b: Path) -> bool:
    if a.stat().st_size != b.stat().st_size:
        return False
    digests = []
    for p in (a, b):
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
        digests.append(h.digest())
    return digests[0] == digests[1]


def repeat_of(p: Path) -> Path | None:
    """For 'bill (1).pdf' return 'bill.pdf' when that file exists next to it with the same bytes."""
    m = REPEAT.match(p.name)
    if not m:
        return None
    original = p.with_name(m["stem"] + (m["ext"] or ""))
    try:
        if original.is_file() and original != p and same_content(original, p):
            return original
    except OSError:
        return None
    return None


def plan(folder: Path, rule: str, days: float, repeats: bool, now: float | None = None) -> list[dict]:
    """Files directly in the folder that match the rule. Each: path, size, age_days, reason."""
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    if rule not in RULES:
        fail("Choose which files to clean up.")
    now = time.time() if now is None else now
    exts = RULES[rule]
    out = []
    try:
        entries = sorted(folder.iterdir(), key=lambda p: p.name.lower())
    except OSError as e:
        fail(f"Cannot read {folder} ({e.strerror or e}).")
    candidates = []
    for p in entries:
        try:
            if p.is_symlink() or not p.is_file() or p.name.lower() in SKIP_NAMES or p.name == LOG:
                continue
            st = p.stat()
        except OSError:
            continue
        age = max(0.0, (now - st.st_mtime) / DAY)
        ext = p.suffix.lower()
        if ext in PARTIAL and age < 1:
            continue  # may still be downloading
        reason = ""
        if (exts is None or ext in exts) and age >= days:
            reason = f"{_kind(ext, exts)} older than {days:g} day(s)" if days else _kind(ext, exts)
        candidates.append({"path": p, "size": st.st_size, "age": age, "reason": reason, "status": ""})
    picked = {c["path"] for c in candidates if c["reason"]}
    for c in candidates:
        if not c["reason"] and repeats:
            orig = repeat_of(c["path"])
            # A repeat only counts when its original stays behind in the folder.
            if orig is not None and orig not in picked:
                c["reason"] = f"repeat download of {orig.name}"
    return [c for c in candidates if c["reason"]]


def _kind(ext: str, exts) -> str:
    if exts is None:
        return "file"
    return "unfinished download" if exts is PARTIAL else (ext.lstrip(".").upper() or "file")


def move(rows: list[dict], review: Path) -> tuple[int, int]:
    """Move the files into the review folder (never overwrites) and append to its log."""
    try:
        review.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        fail(f"Cannot create the review folder {review} ({e.strerror or e}).")
    moved = failed = 0
    log_rows = []
    for row in rows:
        p = row["path"]
        dest = _unique(review / p.name)
        try:
            shutil.move(str(p), str(dest))
        except OSError as e:
            row["status"] = f"not moved: {e.strerror or e} (open in another program?)"
            failed += 1
            continue
        row["status"] = "moved"
        log_rows.append([dest.name, str(p), time.strftime("%Y-%m-%d %H:%M")])
        moved += 1
    if log_rows:
        log = review / LOG
        new = not log.exists()
        with open(log, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["file in review folder", "original location", "moved on"])
            w.writerows(log_rows)
    return moved, failed


def undo(review: Path) -> tuple[int, list[str]]:
    """Move every logged file back where it came from (if that name is free). Returns (restored, problems)."""
    log = review / LOG
    if not log.is_file():
        fail(f"There is no clean-up log in {review}, so there is nothing to put back.")
    try:
        with open(log, newline="", encoding="utf-8") as f:
            rows = list(csv.reader(f))[1:]
    except (OSError, csv.Error, UnicodeDecodeError):
        fail(f"{LOG} could not be read.")
    restored, problems, keep = 0, [], []
    for r in rows:
        if len(r) < 2:
            continue
        here, back = review / r[0], Path(r[1])
        if not here.is_file():
            continue  # already put back or deleted by the user
        if back.exists():
            problems.append(f"{back.name}: a file with that name is back in the folder")
            keep.append(r)
            continue
        try:
            back.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(here), str(back))
            restored += 1
        except OSError as e:
            problems.append(f"{here.name}: {e.strerror or e}")
            keep.append(r)
    with open(log, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["file in review folder", "original location", "moved on"])
        w.writerows(keep)
    return restored, problems


def _unique(p: Path) -> Path:
    cand, i = p, 2
    while cand.exists():
        cand = p.with_name(f"{p.stem} ({i}){p.suffix}")
        i += 1
    return cand

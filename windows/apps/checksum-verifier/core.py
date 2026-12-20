"""Checksum Verifier core: compute file hashes and check them against an expected value or a checksum list."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from smallapps_win.spec import fail

ALGOS = {"SHA-256": "sha256", "SHA-1": "sha1", "MD5": "md5", "SHA-512": "sha512"}
BY_LENGTH = {32: "MD5", 40: "SHA-1", 64: "SHA-256", 128: "SHA-512"}
CHUNK = 1 << 20
LIST_SUFFIX = {"SHA-256": ".sha256", "SHA-1": ".sha1", "MD5": ".md5", "SHA-512": ".sha512"}


def file_hash(path: Path, algo: str) -> str:
    if algo not in ALGOS:
        fail("Choose a hash type: SHA-256, SHA-1, MD5 or SHA-512.")
    h = hashlib.new(ALGOS[algo])
    try:
        with open(path, "rb") as f:
            while True:
                block = f.read(CHUNK)
                if not block:
                    break
                h.update(block)
    except OSError as e:
        fail(f"Could not read {path.name}: {e.strerror or e}")
    return h.hexdigest()


def clean_hash(text: str) -> str:
    """Pasted hashes often have spaces, dashes or capitals ('AB12 CD34'); keep just the hex digits."""
    t = re.sub(r"[\s:\-]", "", (text or "")).lower()
    if not t:
        return ""
    if not re.fullmatch(r"[0-9a-f]+", t):
        fail("The expected hash may only contain 0-9 and a-f.")
    if len(t) not in BY_LENGTH:
        fail(f"The expected hash has {len(t)} characters; MD5 has 32, SHA-1 40, SHA-256 64 and SHA-512 128.")
    return t


def pick_algo(choice: str, expected: str = "") -> str:
    """'Auto' picks by the length of the expected hash (SHA-256 if there is none)."""
    if choice == "Auto":
        return BY_LENGTH[len(expected)] if expected else "SHA-256"
    if choice not in ALGOS:
        fail("Choose a hash type: Auto, SHA-256, SHA-1, MD5 or SHA-512.")
    if expected and BY_LENGTH[len(expected)] != choice:
        fail(f"A {len(expected)}-character hash is {BY_LENGTH[len(expected)]}, not {choice}. "
             "Choose Auto or the matching type.")
    return choice


LINE_GNU = re.compile(r"^\\?([0-9a-fA-F]{32,128})\s+[ *]?(.+?)\s*$")         # hash  name  /  hash *name
LINE_BSD = re.compile(r"^(MD5|SHA1|SHA256|SHA512|SHA-?\d+)\s*\((.+)\)\s*=\s*([0-9a-fA-F]{32,128})\s*$", re.I)


def parse_list(text: str) -> list[tuple[str, str]]:
    """Lines of a checksum list as (expected hash, file name). Understands 'hash  name', 'hash *name' (sha256sum,
    7-Zip) and 'SHA256 (name) = hash' (BSD, macOS). Blank lines and # comments are skipped."""
    out = []
    for no, raw in enumerate(text.splitlines(), 1):
        line = raw.strip().lstrip("\ufeff")
        if not line or line.startswith(("#", ";")):
            continue
        m = LINE_BSD.match(line)
        if m:
            out.append((m.group(3).lower(), m.group(2)))
            continue
        m = LINE_GNU.match(line)
        if m and len(m.group(1)) in BY_LENGTH:
            out.append((m.group(1).lower(), m.group(2)))
            continue
        fail(f"Line {no} of the checksum list is not 'hash  file name': {line[:60]}")
    if not out:
        fail("The checksum list has no hashes in it.")
    return out


def verify_list(list_path: Path) -> list[tuple[str, str, str, str]]:
    """(file, expected, actual, status) for each entry; files are looked up next to the list."""
    try:
        text = list_path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError as e:
        fail(f"Could not read {list_path.name}: {e.strerror or e}")
    rows = []
    for expected, name in parse_list(text):
        rel = name.replace("\\", "/")
        if rel.startswith("/") or re.match(r"^[a-zA-Z]:", rel) or ".." in rel.split("/"):
            rows.append((name, expected, "", "SKIPPED: path outside the list's folder"))
            continue
        target = list_path.parent / rel
        algo = BY_LENGTH[len(expected)]
        if not target.is_file():
            rows.append((name, expected, "", "MISSING"))
            continue
        actual = file_hash(target, algo)
        rows.append((name, expected, actual, "OK" if actual == expected else "MISMATCH"))
    return rows


def list_text(paths: list[Path], hashes: list[str]) -> str:
    """sha256sum format ('hash *name'), which 7-Zip, sha256sum and this app all read."""
    return "".join(f"{h} *{p.name}\n" for p, h in zip(paths, hashes))

"""Hash Verifier for Downloads core: find the hashes in whatever text was copied from a download page (or a
SHA256SUMS file) and check downloaded files against them, working out the hash type from its length."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from smallapps_win.spec import fail

BY_LENGTH = {32: "MD5", 40: "SHA-1", 64: "SHA-256", 96: "SHA-384", 128: "SHA-512"}
LIB = {"MD5": "md5", "SHA-1": "sha1", "SHA-256": "sha256", "SHA-384": "sha384", "SHA-512": "sha512"}
WEAK = {"MD5", "SHA-1"}
CHUNK = 1 << 20
MAX_FILES = 100
MAX_TEXT = 2_000_000
PARTIAL = (".crdownload", ".part", ".partial", ".download", ".tmp", ".opdownload")

LINE_BSD = re.compile(r"^\s*(?:MD5|SHA-?1|SHA-?256|SHA-?384|SHA-?512)\s*\((.+)\)\s*=\s*([0-9a-fA-F]+)\s*$", re.I)
LINE_GNU = re.compile(r"^\s*\\?([0-9a-fA-F]+)\s+[ *]?(\S.*?)\s*$")
HEX_RUN = re.compile(r"(?<![0-9A-Za-z])[0-9a-fA-F]{2,}(?:[ :][0-9a-fA-F]{2,})*(?![0-9A-Za-z])")


@dataclass
class Expected:
    value: str      # lower-case hex
    algo: str
    name: str       # the file name the line gives, or ""
    line: str       # the line it came from


def parse(text: str) -> list[Expected]:
    """Every MD5 / SHA-1 / SHA-256 / SHA-384 / SHA-512 hash in pasted text, with the file name when the line
    is in sha256sum ('hash  name', 'hash *name') or BSD ('SHA256 (name) = hash') form. Hashes written in groups
    ('BA7816BF 8F01CFEA ...' or with colons) are joined up."""
    if len(text or "") > MAX_TEXT:
        fail("The pasted text is too long. Paste just the part with the hashes.")
    out: list[Expected] = []
    in_signature = False
    for raw in (text or "").splitlines():
        line = raw.strip().lstrip("\ufeff")
        if line.startswith("-----BEGIN PGP SIGNATURE"):
            in_signature = True
        if line.startswith("-----END PGP SIGNATURE"):
            in_signature = False
            continue
        if in_signature or not line or line.startswith("-----") or re.match(r"^(Hash|Version|Comment):", line):
            continue  # PGP signature armour
        m = LINE_BSD.match(line)
        if m and len(m.group(2)) in BY_LENGTH:
            out.append(Expected(m.group(2).lower(), BY_LENGTH[len(m.group(2))], m.group(1).strip(), line))
            continue
        m = LINE_GNU.match(line)
        if m and len(m.group(1)) in BY_LENGTH:
            out.append(Expected(m.group(1).lower(), BY_LENGTH[len(m.group(1))], m.group(2).lstrip("*"), line))
            continue
        for run in HEX_RUN.findall(line):
            joined = re.sub(r"[ :]", "", run)
            parts = [joined] if len(joined) in BY_LENGTH else re.split(r"[ :]", run)  # 'abc…64 add' -> the hash alone
            for h in parts:
                if len(h) in BY_LENGTH:
                    out.append(Expected(h.lower(), BY_LENGTH[len(h)], "", line))
    return out


def digests(path: Path, algos: set[str]) -> dict[str, str]:
    """The chosen hashes of a file in one read, 1 MB at a time."""
    hs = {a: hashlib.new(LIB[a]) for a in algos}
    with open(path, "rb") as f:
        while True:
            block = f.read(CHUNK)
            if not block:
                break
            for h in hs.values():
                h.update(block)
    return {a: h.hexdigest() for a, h in hs.items()}


def _named(e: Expected, filename: str) -> bool:
    fn = filename.lower()
    if e.name:
        return Path(e.name.replace("\\", "/")).name.lower() == fn
    return fn in e.line.lower()


def check(path: Path, actual: dict[str, str], expected: list[Expected], only_file: bool) -> tuple[str, str, str, str]:
    """(status, algorithm, expected hash, detail) for one file."""
    for e in expected:
        if actual.get(e.algo) == e.value:
            other = e.name and Path(e.name.replace("\\", "/")).name.lower() != path.name.lower()
            detail = f"listed as {e.name}" if other else ("matches the line for this file" if e.name else "matches")
            return "VERIFIED", e.algo, e.value, detail
    named = [e for e in expected if _named(e, path.name)]
    if named:
        return "MISMATCH", named[0].algo, named[0].value, "the hash given for this file name is different"
    if only_file and not any(e.name for e in expected):
        # one file and bare hashes (say the SHA-256 and the MD5 from one page): none of them is this file's
        n = len({e.value for e in expected})
        return "MISMATCH", expected[0].algo, expected[0].value, \
            "the pasted hash is different" if n == 1 else f"none of the {n} pasted hashes match"
    return "NOT LISTED", "", "", "no hash in the text is for this file"


def downloads_folder() -> Path:
    return Path.home() / "Downloads"


def newest_download(folder: Path | None = None) -> Path:
    """The most recently changed finished file in the Downloads folder (half-downloaded files are skipped)."""
    folder = folder or downloads_folder()
    if not folder.is_dir():
        fail(f"No Downloads folder at {folder}. Choose the file instead.")
    best = None
    try:
        for p in folder.iterdir():
            try:
                if p.is_symlink() or not p.is_file() or p.suffix.lower() in PARTIAL or p.name.startswith("~$"):
                    continue
                m = p.stat().st_mtime
            except OSError:
                continue
            if best is None or m > best[0]:
                best = (m, p)
    except OSError as e:
        fail(f"Could not read {folder} ({e.strerror or e}). Choose the file instead.")
    if best is None:
        fail(f"There are no finished downloads in {folder}. Choose the file instead.")
    return best[1]

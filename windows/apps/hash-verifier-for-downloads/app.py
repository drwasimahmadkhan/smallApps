"""Hash Verifier for Downloads — paste what the download page says, and see if the file you got is the same."""
from pathlib import Path

import core
from smallapps_win.files import split_paths
from smallapps_win.spec import Input, Result, fail, human_size


def compute(v: dict) -> Result:
    text = v["hashes"] or ""
    sums = (v["sums"] or "").strip().strip('"')
    if sums:
        p = Path(sums)
        if not p.is_file():
            fail(f"File not found: {p}")
        if p.stat().st_size > core.MAX_TEXT:
            fail(f"{p.name} is too big to be a checksum list.")
        try:
            text += "\n" + p.read_text(encoding="utf-8-sig", errors="replace")
        except OSError as e:
            fail(f"Could not read {p.name} ({e.strerror or e}).")
    expected = core.parse(text)
    if not expected:
        fail("No hash found. Paste the SHA-256 (or MD5, SHA-1, SHA-512) from the download page, "
             "or choose its SHA256SUMS file.")
    if (v["files"] or "").strip():
        paths = split_paths(v["files"], "downloaded files")
    elif v["newest"]:
        paths = [core.newest_download()]
    else:
        fail("Choose the downloaded file.")
    if len(paths) > core.MAX_FILES:
        fail(f"Choose at most {core.MAX_FILES} files at a time.")
    algos = {e.algo for e in expected}
    rows, counts = [], {"VERIFIED": 0, "MISMATCH": 0, "NOT LISTED": 0, "UNREADABLE": 0}
    weak = False
    for p in paths:
        try:
            size = p.stat().st_size
            actual = core.digests(p, algos)
        except OSError as e:
            counts["UNREADABLE"] += 1
            rows.append([p.name, "UNREADABLE", "", "", "", f"could not be read ({e.strerror or e})"])
            continue
        status, algo, exp, detail = core.check(p, actual, expected, len(paths) == 1)
        counts[status] += 1
        weak |= status == "VERIFIED" and algo in core.WEAK
        rows.append([p.name, status, algo, exp, actual.get(algo, ""), f"{detail}; {human_size(size)}"])
    if counts["MISMATCH"]:
        verdict = f"{counts['MISMATCH']} file(s) do NOT match: do not open them"
    elif counts["VERIFIED"] == len(paths):
        verdict = "Verified: the file is exactly the one published" if len(paths) == 1 else "All files verified"
    else:
        verdict = "Some files could not be checked"
    notes = []
    if counts["MISMATCH"]:
        notes.append("A mismatch means the download is damaged, incomplete, a different version, or was changed. "
                     "Delete it and download it again from the official site.")
    if counts["NOT LISTED"]:
        notes.append("NOT LISTED: none of the pasted hashes belongs to that file; copy the hash for that exact file.")
    if weak:
        notes.append("MD5 and SHA-1 catch damaged downloads but can be faked on purpose; trust SHA-256 when offered.")
    notes.append("A hash proves the file matches what the page says. It cannot prove the page itself is honest, "
                 "so copy hashes only from the official site.")
    return Result(items=[("Result", verdict), ("Verified", str(counts["VERIFIED"])),
                         ("Do not match", str(counts["MISMATCH"])),
                         ("Hashes found in the text", f"{len(expected)} ({', '.join(sorted(algos))})")],
                  columns=["File", "Status", "Type", "Expected", "Actual", "Detail"], rows=rows,
                  note=" ".join(notes))


SPEC = {
    "slug": "hash-verifier-for-downloads",
    "name": "Hash Verifier for Downloads",
    "tagline": "Check downloaded files against hashes",
    "button": "Check",
    "inputs": [
        Input("hashes", "Paste the hash, or the text around it, from the download page", "multiline",
              help="One hash or a whole list (sha256sum or 'SHA256 (file) = ...' lines); the type is worked out "
                   "from its length"),
        Input("files", "Downloaded file(s)", "files"),
        Input("newest", "If no file is chosen, check the newest file in my Downloads folder", "check", True),
        Input("sums", "Or a checksum file from the site (SHA256SUMS, .sha256, .md5)", "file",
              filetypes=[("Checksum files", "*.sha256 *.sha512 *.sha1 *.md5 *.txt *SUMS*"), ("All files", "*.*")]),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

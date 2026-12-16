"""Checksum Verifier — compute and verify file hashes."""
from pathlib import Path

import core
from smallapps_win.files import split_paths, unique_path
from smallapps_win.spec import Input, Result, fail, human_size

ALGO_CHOICES = ["Auto", "SHA-256", "SHA-1", "MD5", "SHA-512"]
LISTS = [("Checksum lists", "*.sha256 *.sha1 *.md5 *.sha512 *.txt *SUMS*"), ("All files", "*.*")]


def compute(v: dict) -> Result:
    list_file = (v.get("list") or "").strip().strip('"')
    if list_file:
        p = Path(list_file)
        if not p.is_file():
            fail(f"File not found: {p}")
        rows = core.verify_list(p)
        bad = sum(r[3] != "OK" for r in rows)
        return Result(items=[("Result", "All files OK" if not bad else f"{bad} problem(s)"),
                             ("Files OK", str(sum(r[3] == "OK" for r in rows))),
                             ("Mismatched", str(sum(r[3] == "MISMATCH" for r in rows))),
                             ("Missing", str(sum(r[3] == "MISSING" for r in rows)))],
                      columns=["File", "Expected", "Actual", "Status"], rows=[list(r) for r in rows],
                      note="MISMATCH means the file is damaged, incomplete or a different version. "
                           "Download it again before using it.")
    paths = split_paths(v["files"], "files")
    if len(paths) > 1000:
        fail("Choose at most 1,000 files at a time.")
    expected = core.clean_hash(v["expected"])
    algo = core.pick_algo(v["algo"], expected)
    hashes = [core.file_hash(p, algo) for p in paths]
    rows = []
    for p, h in zip(paths, hashes):
        status = ("MATCH" if h == expected else "does not match") if expected else ""
        rows.append([p.name, algo, h, human_size(p.stat().st_size), status])
    items = [("Hash type", algo), ("Files", str(len(paths)))]
    if expected:
        hits = [r[0] for r in rows if r[4] == "MATCH"]
        items.insert(0, ("Result", f"MATCH: {', '.join(hits)}" if hits else "NO MATCH"))
    else:
        items.insert(0, (f"{algo} of {paths[0].name}", hashes[0]))
    note = ""
    if v.get("save"):
        if any(p.parent != paths[0].parent for p in paths):
            fail("To save a checksum list, choose files from one folder.")
        out = unique_path(paths[0].parent / ((paths[0].name if len(paths) == 1 else "checksums")
                                              + core.LIST_SUFFIX[algo]))
        out.write_text(core.list_text(paths, hashes), encoding="utf-8", newline="\n")
        items.append(("List saved as", str(out)))
        note = "Keep the list with the files; choose it under 'Checksum list' later to verify them all."
    elif expected and not any(r[4] == "MATCH" for r in rows):
        note = "The file is damaged, incomplete or not the one the hash was published for."
    return Result(items=items, columns=["File", "Type", "Hash", "Size", "Check"], rows=rows, note=note)


SPEC = {
    "slug": "checksum-verifier",
    "name": "Checksum Verifier",
    "tagline": "Compute and verify file hashes",
    "button": "Check",
    "inputs": [
        Input("files", "Files", "files"),
        Input("algo", "Hash type", "select", value="Auto", options=ALGO_CHOICES,
              help="Auto uses the length of the expected hash, or SHA-256"),
        Input("expected", "Expected hash (optional)", help="Paste the hash from the download page"),
        Input("save", "Save a checksum list next to the files", "check", value=False),
        Input("list", "Or verify a checksum list (optional)", "file", filetypes=LISTS,
              help="A .sha256 / .md5 / SHA256SUMS file. The files it names must be in its folder; Files above are then ignored"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

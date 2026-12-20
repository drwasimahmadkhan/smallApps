"""Hash Calculator — MD5, SHA-1, SHA-256 of files."""
import os
from pathlib import Path

import core
from smallapps_win.files import split_paths, unique_path
from smallapps_win.spec import Input, Result, fail, human_size


def compute(v: dict) -> Result:
    algos = [a for a in core.ALGOS if v[a]]
    expected = core.clean_expected(v["compare"])
    if expected and expected[0] not in algos:
        algos = [a for a in core.ALGOS if a in algos or a == expected[0]]  # the pasted hash decides one more
    if not algos:
        fail("Tick at least one of MD5, SHA-1 or SHA-256.")
    paths: list[Path] = []
    skipped = 0
    if (v["files"] or "").strip():
        paths += split_paths(v["files"], "files")
    folder = (v["folder"] or "").strip().strip('"')
    if folder:
        found, skipped = core.folder_files(Path(folder), bool(v["recursive"]))
        paths += found
    seen, unique = set(), []
    for p in paths:  # a file picked and also inside the folder is hashed once
        key = os.path.normcase(os.path.abspath(p))
        if key not in seen:
            seen.add(key)
            unique.append(p)
    paths = unique
    if not paths:
        fail("Choose files, or a folder that has files in it." if folder else "Choose files or a folder.")
    if len(paths) > core.MAX_FILES:
        fail(f"Choose at most {core.MAX_FILES:,} files at a time.")
    results, rows, failed, total = [], [], [], 0
    for p in paths:
        try:
            size = p.stat().st_size
            hs = core.hashes(p, algos)
        except OSError as e:
            failed.append(f"{p.name} ({e.strerror or e})")
            continue
        if v["upper"]:
            hs = {a: h.upper() for a, h in hs.items()}
        results.append((p, hs))
        total += size
        row = [str(p.relative_to(folder)) if folder and p.is_relative_to(folder) else p.name, human_size(size)]
        row += [hs[a] for a in algos]
        if expected:
            row.append("MATCH" if hs[expected[0]].lower() == expected[1] else "")
        rows.append(row)
    items = [("Files hashed", f"{len(results):,}"), ("Total size", human_size(total))]
    if expected:
        hits = [r[0] for r in rows if r[-1] == "MATCH"]
        items.insert(0, (f"{expected[0]} compare", f"MATCHES {', '.join(hits[:3])}" if hits else "NO file matches"))
    items.append(("Could not read", str(len(failed))))
    notes = []
    if failed:
        notes.append("Could not read: " + "; ".join(failed[:10]) + (" …" if len(failed) > 10 else ""))
    if skipped:
        notes.append(f"{skipped} link(s), junction(s) or unreadable item(s) in the folder were skipped.")
    if v["save"] and results:
        base = Path(folder) if folder else results[0][0].parent
        saved = []
        for a in algos:
            out = unique_path(base / f"checksums{core.EXT[a]}")
            try:
                out.write_text(core.checksum_list(results, a, base), encoding="utf-8", newline="\n")
            except OSError as e:
                fail(f"Could not save {out}: {e.strerror or e}")
            saved.append(out.name)
        notes.append(f"Saved {', '.join(saved)} in {base} (the format sha256sum and 7-Zip read).")
    if "MD5" in algos or "SHA-1" in algos:
        notes.append("MD5 and SHA-1 are fine for spotting corrupted downloads but not for security; prefer SHA-256.")
    return Result(items=items, columns=["File", "Size"] + algos + (["Compare"] if expected else []),
                  rows=rows, note=" ".join(notes))


SPEC = {
    "slug": "hash-calculator",
    "name": "Hash Calculator",
    "tagline": "MD5, SHA-1, SHA-256 of files",
    "button": "Calculate",
    "inputs": [
        Input("files", "Files", "files", help="Separate several files with ;"),
        Input("folder", "Or a whole folder (optional)", "folder"),
        Input("recursive", "Include subfolders", "check", True),
        Input("MD5", "MD5", "check", True),
        Input("SHA-1", "SHA-1", "check", True),
        Input("SHA-256", "SHA-256", "check", True),
        Input("upper", "Show in CAPITALS", "check", False),
        Input("compare", "Compare with this hash (optional)", value="",
              help="Paste the hash from the download page; its length tells which kind it is"),
        Input("save", "Save checksum lists (checksums.sha256 …)", "check", False),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

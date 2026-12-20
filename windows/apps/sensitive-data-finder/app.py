"""Sensitive Data Finder — find card numbers, CNICs, IBANs, mobile numbers and e-mails left in files."""
import os
from pathlib import Path

import core
from smallapps_win.files import WalkStats, split_paths, walk_files
from smallapps_win.spec import Input, Result, fail

CHECKS = {"cards": "Card number", "cnic": "CNIC", "iban": "IBAN", "phones": "Mobile number", "emails": "E-mail address"}


def compute(v: dict) -> Result:
    kinds = {name for key, name in CHECKS.items() if v[key]}
    if not kinds:
        fail("Tick at least one kind of data to look for.")
    paths: list[Path] = []
    stats = WalkStats()
    if (v["files"] or "").strip():
        paths += split_paths(v["files"], "files")
    folder = (v["folder"] or "").strip().strip('"')
    if folder:
        if not Path(folder).is_dir():
            fail(f"Folder not found: {folder}")
        for p in walk_files(folder, bool(v["recursive"]), skip_names=core.SKIP_FOLDERS, stats=stats):
            if core.readable(p, bool(v["all_files"])):
                paths.append(p)
            if len(paths) > core.MAX_FILES:
                fail(f"There are more than {core.MAX_FILES:,} files to read. Choose a smaller folder.")
    if not paths:
        fail("Choose files or a folder that has documents in it." if folder else "Choose files or a folder.")
    seen, rows, skipped, counts, hit_files = set(), [], [], {k: 0 for k in core.TYPES}, 0
    for p in paths:
        key = os.path.normcase(os.path.abspath(p))
        if key in seen:
            continue
        seen.add(key)
        try:
            hits = core.scan_file(p, kinds)
        except (OSError, ValueError) as e:
            skipped.append(f"{p.name} ({getattr(e, 'strerror', None) or e})")
            continue
        hit_files += bool(hits)
        shown = str(p.relative_to(folder)) if folder and p.is_relative_to(folder) else p.name
        for where, f in hits:
            counts[f.kind] += 1
            if len(rows) < core.MAX_FINDINGS:
                rows.append([shown, where, f.kind, f.masked])
    total = sum(counts.values())
    notes = ["Numbers are masked here. Files were only read, never changed. Card numbers pass the Luhn check "
             "and match a card network, and IBANs pass the bank check digits, so most findings are real; "
             "anything marked 'possible' needs a look."]
    if skipped:
        notes.append(f"{len(skipped)} file(s) could not be read: " + "; ".join(skipped[:10]) + (" …" if len(skipped) > 10 else ""))
    if stats.links or stats.unreadable:
        notes.append(f"Skipped {stats.links} link(s)/junction(s) and {stats.unreadable} unreadable folder item(s).")
    if total > core.MAX_FINDINGS:
        notes.append(f"Only the first {core.MAX_FINDINGS:,} findings are listed.")
    by_kind = ", ".join(f"{n} {k.lower()}{'s' if n != 1 else ''}" for k, n in counts.items() if n) or "none"
    return Result(items=[("Findings", f"{total:,}"), ("Files with findings", f"{hit_files:,} of {len(seen):,}"),
                         ("By kind", by_kind), ("Files that could not be read", str(len(skipped)))],
                  columns=["File", "Where", "Kind", "Found (masked)"], rows=rows, note=" ".join(notes))


SPEC = {
    "slug": "sensitive-data-finder",
    "name": "Sensitive Data Finder",
    "tagline": "Find card numbers and IDs in files",
    "button": "Scan",
    "inputs": [
        Input("folder", "Folder to scan", "folder"),
        Input("recursive", "Include subfolders", "check", True),
        Input("files", "Or choose files", "files"),
        Input("cards", "Payment card numbers", "check", True),
        Input("cnic", "CNIC numbers (12345-1234567-1)", "check", True),
        Input("iban", "IBAN bank account numbers", "check", True),
        Input("phones", "Pakistani mobile numbers", "check", False),
        Input("emails", "E-mail addresses", "check", False),
        Input("all_files", "Also read files of other types that hold plain text", "check", False,
              help="Text, CSV, PDF and Word/Excel/PowerPoint files (.docx, .xlsx, .pptx, not the old .doc/.xls) are always read"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

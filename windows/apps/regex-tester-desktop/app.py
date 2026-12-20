"""Regex Tester (desktop) — test regex against files."""
from pathlib import Path

import core
from smallapps_win.files import split_paths
from smallapps_win.spec import Input, Result, fail, number

PREVIEW_CHARS = 20000


def compute(v: dict) -> Result:
    pat = core.compile_pattern(v["pattern"], bool(v["ignore_case"]), bool(v["multiline"]), bool(v["dotall"]))
    limit = number(v["max"], "Most matches to list", integer=True, minimum=1, maximum=5000)
    repl = v["replace"] if v["use_replace"] else None
    if repl is not None:
        core.check_replacement(pat, repl)
    sources: list[tuple[str, str]] = []
    skipped = []
    if (v["files"] or "").strip():
        paths = split_paths(v["files"], "files to test")
        if len(paths) > core.MAX_FILES:
            fail(f"Choose at most {core.MAX_FILES} files at a time.")
        for p in paths:
            text = core.read_file(p)
            if text is None:
                skipped.append(p.name)
            else:
                sources.append((p.name, text))
    if (v["sample"] or "").strip():
        sources.append(("(sample text)", core.decode(v["sample"].encode("utf-8"))))
    if not sources and not skipped:
        fail("Choose one or more files, or paste some sample text.")
    rows, total, lines, hit_files, preview = [], 0, 0, 0, None
    for name, text in sources:
        found, n, nlines = core.matches(pat, text, limit - len(rows), repl)
        rows += [[name] + r for r in found]
        total += n
        lines += nlines
        hit_files += n > 0
        if repl is not None and n and preview is None:
            out = pat.sub(repl, text)
            preview = f"--- {name} after replacing ---\n" + (out if len(out) <= PREVIEW_CHARS else
                                                             out[:PREVIEW_CHARS] + "\n… (cut here; nothing is saved)")
    notes = []
    if total > len(rows):
        notes.append(f"Only the first {len(rows):,} of {total:,} matches are listed.")
    if not total:
        notes.append("No matches.")
    if pat.search(""):
        notes.append("This pattern can match empty text, so it also matches between characters.")
    if skipped:
        notes.append(f"Skipped {len(skipped)} binary file(s): {', '.join(skipped[:5])}.")
    notes.append("Python regex syntax. Line breaks count as \\n; files are only read, never changed.")
    cols = ["Source", "Line", "Column", "Match", "Groups"] + (["Replaced with"] if repl is not None else [])
    return Result(items=[("Matches", f"{total:,}"), ("Lines with a match", f"{lines:,}"),
                         ("Sources with a match", f"{hit_files} of {len(sources)}"),
                         ("Groups in pattern", str(pat.groups))],
                  columns=cols, rows=rows, text=preview, note=" ".join(notes))


SPEC = {
    "slug": "regex-tester-desktop",
    "name": "Regex Tester (desktop)",
    "tagline": "Test regex against files",
    "button": "Test",
    "inputs": [
        Input("pattern", "Regular expression", value=r"\b03\d{2}-?\d{7}\b",
              help="Python syntax. Example finds mobile numbers like 0300-1234567"),
        Input("files", "Files to test", "files", help=f"Text files up to {core.MAX_FILE_MB} MB each; separate with ;"),
        Input("sample", "Or sample text", "multiline", value=""),
        Input("ignore_case", "Ignore case (i)", "check", False),
        Input("multiline", "^ and $ match at every line (m)", "check", True),
        Input("dotall", ". also matches line breaks (s)", "check", False),
        Input("use_replace", "Preview a replacement", "check", False),
        Input("replace", "Replace with", value="", help=r"Use \1 or \g<name> for groups"),
        Input("max", "Most matches to list", value="1000"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

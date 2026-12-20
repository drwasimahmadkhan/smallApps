"""Diff Tool — compare two files side by side: which lines were changed, removed or added, and the words that
changed inside a line."""
from pathlib import Path

import core
from smallapps_win.files import is_write_error, output_file, write_error_message
from smallapps_win.spec import Input, Result, fail, human_size, with_rows_note

SAVE = ["Nothing", "Unified diff (.diff)", "Side-by-side web page (.html)"]
SHOW = ["Changes with 3 lines around them", "Changes only", "Every line"]


def need_file(value: str, label: str) -> Path:
    v = (value or "").strip().strip('"')
    if not v:
        fail(f"Choose the {label}.")
    p = Path(v)
    if not p.is_file():
        fail(f"File not found: {p}")
    return p


def compute(v: dict) -> Result:
    pa, pb = need_file(v["first"], "first file (the older one)"), need_file(v["second"], "second file (the newer one)")
    if v["show"] not in SHOW:
        fail("Choose which lines to show.")
    if v["save"] not in SAVE:
        fail("Choose what to save.")
    context = {SHOW[0]: 3, SHOW[1]: 0, SHOW[2]: -1}[v["show"]]
    a, b = core.read(pa), core.read(pb)
    if a.encoding == "binary" or b.encoding == "binary":
        ra, rb = core.raw_bytes(pa), core.raw_bytes(pb)
        at = core.first_byte_difference(ra, rb)
        verdict = "Identical (byte for byte)" if at is None else f"Different from byte {at + 1:,}"
        return Result(items=[("Result", verdict), ("First file", f"{a.encoding}, {human_size(len(ra))}"),
                             ("Second file", f"{b.encoding}, {human_size(len(rb))}")],
                      note="At least one file is not text (a picture, program or archive), so it was compared byte "
                           "by byte. Line-by-line comparison works on text, code, CSV and .docx files.")
    rep = core.compare(a.lines, b.lines, context, bool(v["ignore_case"]), bool(v["ignore_space"]))
    diffs = rep.changed + rep.removed + rep.added
    ignored = rep.ignored
    if diffs:
        verdict = f"{diffs:,} line{'s differ' if diffs != 1 else ' differs'}"
    elif a.raw == b.raw:
        verdict = "Identical (byte for byte)"
    else:
        verdict = "Same text" + (" (ignoring case/spaces)" if a.lines != b.lines else "")
    items = [("Result", verdict),
             ("Changed / removed / added", f"{rep.changed:,} / {rep.removed:,} / {rep.added:,}"),
             ("Lines", f"{len(a.lines):,} in the first, {len(b.lines):,} in the second"),
             ("Alike", f"{core.similarity(rep, len(a.lines), len(b.lines)):.1f}% of lines")]
    notes = []
    if not diffs and a.raw != b.raw and a.lines == b.lines:
        why = []
        if a.encoding != b.encoding:
            why.append(f"encoding ({a.encoding} vs {b.encoding})")
        if a.eol != b.eol:
            why.append(f"line endings ({a.eol} vs {b.eol})")
        notes.append("The text is the same but the files are not byte for byte: they differ in "
                     + (" and ".join(why) if why else "the line break at the very end") + ".")
    elif a.eol != b.eol and "none" not in (a.eol, b.eol):
        notes.append(f"Line endings differ ({a.eol} vs {b.eol}); that is not counted as a change.")
    if ignored:
        notes.append(f"{ignored:,} line(s) differ only in case or spaces, which you chose to ignore (marked ≈).")
    notes.append("Marks: ~ changed, - only in the first file, + only in the second, = same.")
    save = v["save"]
    if save != SAVE[0]:
        suffix = ".diff" if save == SAVE[1] else ".html"
        default = pb.with_name(f"{pa.stem} vs {pb.stem}{suffix}")
        out = output_file(v["out"], default, suffix, (".patch",) if suffix == ".diff" else ())
        text = core.unified(a, b, context if context >= 0 else -1) if suffix == ".diff" else core.html_page(a, b, rep)
        try:
            out.write_text(text, encoding="utf-8", newline="\n")
        except OSError as e:
            fail(write_error_message(out, e) if is_write_error(e) else f"Could not save {out.name} ({e}).")
        items.append(("Saved as", str(out)))
        if suffix == ".diff" and (v["ignore_case"] or v["ignore_space"]):
            notes.append("The .diff file lists every difference, including case and spaces, so patch tools can use it.")
    if rep.rough:
        notes.append("Part of the files is long and made of the same few lines repeated, so that part is shown as "
                     "changed as a whole rather than matched line by line.")
    if rep.hidden_rows:
        notes.append(f"Only the first {core.MAX_ROWS:,} rows are listed; {rep.hidden_rows:,} more are left out.")
    return Result(items=items, columns=["#", "First file", "", "#", "Second file", "What changed"],
                  rows=rep.rows, note=with_rows_note(" ".join(notes), len(rep.rows)))


SPEC = {
    "slug": "diff-tool",
    "name": "Diff Tool",
    "tagline": "Compare two files side by side",
    "button": "Compare",
    "inputs": [
        Input("first", "First file (older)", "file",
              filetypes=[("Text, code and Word files", "*.txt *.csv *.md *.json *.xml *.html *.py *.js *.ini *.log *.docx"),
                         ("All files", "*.*")]),
        Input("second", "Second file (newer)", "file",
              filetypes=[("Text, code and Word files", "*.txt *.csv *.md *.json *.xml *.html *.py *.js *.ini *.log *.docx"),
                         ("All files", "*.*")]),
        Input("show", "Show", "select", value=SHOW[0], options=SHOW),
        Input("ignore_case", "Ignore upper/lower case", "check", False),
        Input("ignore_space", "Ignore spaces and tabs", "check", False, help="Like diff -w: 'a,  b' counts the same as 'a,b'"),
        Input("save", "Also save", "select", value=SAVE[0], options=SAVE),
        Input("out", "Save as (empty = next to the second file)", "savefile",
              filetypes=[("Diff or web page", "*.diff *.patch *.html"), ("All files", "*.*")]),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

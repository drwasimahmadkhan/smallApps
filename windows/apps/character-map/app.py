"""Character Map — find Unicode characters by name, code or block and copy them; inspect text for hidden ones."""
import core
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    mode = v["mode"]
    if mode == core.MODES[2]:
        rows, st = core.inspect(v["text"])
        return Result(items=[("Characters", f"{st['characters']:,}"), ("Different characters", f"{st['different']:,}"),
                             ("Invisible or look-alike", f"{st['special']:,}"), ("Outside plain ASCII", f"{st['non_ascii']:,}")],
                      columns=["Char", "Code point", "Name", "Kind", "Count", "First at", "Note"], rows=rows,
                      note="First at counts characters from 1. Rows with a note are the ones that often cause "
                           "trouble in code, passwords, CSV files and URLs.")
    limit = core.check_limit(v["limit"])
    if mode == core.MODES[0]:
        cps, total = core.search(v["query"], limit)
        what = f'matching "{v["query"].strip()}"'
    elif mode == core.MODES[1]:
        cps, total = core.browse(v["block"], limit)
        what = f"in {v['block']}"
    else:
        fail("Choose what to do.")
    if not cps:
        fail(f"No characters {what}. Try fewer or shorter words, such as arabic beh or check mark.")
    rows = [core.describe(c) for c in cps]
    copyable = " ".join(chr(c) for c in cps if core.shown(c) != "(invisible)")
    return Result(items=[("Found", f"{total:,} characters {what}"), ("Shown", f"{len(cps):,}"),
                         ("First", f"{rows[0][1]} {rows[0][2]}")],
                  text=copyable, columns=core.COLUMNS, rows=rows,
                  note="Select characters in the dark box and press Ctrl+C to copy them. "
                       + (f"Only the first {len(cps):,} are shown; raise Most results to see more. " if total > len(cps) else "")
                       + "HTML is the code to type in a web page; Escape is for Python, Java, C# and JavaScript strings.")


SPEC = {
    "slug": "character-map",
    "name": "Character Map",
    "tagline": "Browse and copy Unicode characters",
    "button": "Show",
    "inputs": [
        Input("mode", "What to do", "select", value=core.MODES[0], options=core.MODES),
        Input("query", "Search (name, U+code, range or one character)", "text", value="rupee",
              help="e.g. arabic letter yeh, check mark, U+06D2, U+0660-U+0669, ₨"),
        Input("block", "Block to browse", "select", value="Arabic", options=core.BLOCK_NAMES),
        Input("text", "Text to inspect", "multiline",
              help="Paste text to list every character in it and find hidden ones (zero-width spaces, RTL marks...)"),
        Input("limit", "Most results", "number", value=500, help=f"1 to {core.MAX_RESULTS:,}"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

"""Downloads Folder Cleaner — tidy the Downloads folder on a rule."""
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail, human_size, number

ACTIONS = ["Preview", "Move them to the review folder", "Put back the last clean-up"]
_DEFAULT = Path.home() / "Downloads"


def review_folder(folder: Path, value: str) -> Path:
    v = (value or "").strip().strip('"') or "_Cleaned up"
    p = Path(v)
    return p if p.is_absolute() else folder / p


def compute(v: dict, now: float | None = None) -> Result:
    raw = (v.get("folder") or "").strip().strip('"')
    if not raw:
        fail("Choose the Downloads folder.")
    folder = Path(raw)
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    review = review_folder(folder, v.get("review", ""))
    action = v.get("action", ACTIONS[0])
    if action == ACTIONS[2]:
        restored, problems = core.undo(review)
        return Result(items=[("Files put back", str(restored)), ("Not put back", str(len(problems))),
                             ("From", str(review))],
                      columns=["Problem"], rows=[[p] for p in problems],
                      note="Files whose name is taken again stay in the review folder." if problems else "")
    if review.resolve() == folder.resolve():
        fail("The review folder must be different from the Downloads folder.")
    days = number(v.get("days", "30"), "Older than (days)", minimum=0, maximum=36500)
    rows = core.plan(folder, v.get("rule", "Everything"), days, bool(v.get("repeats", True)), now)
    total = sum(r["size"] for r in rows)
    repeats = sum(r["reason"].startswith("repeat") for r in rows)
    note = "Nothing matches this rule." if not rows else \
        f"Preview only. Nothing is deleted: files are moved into {review.name} so you can check them first."
    first = ("Files to tidy", str(len(rows)))
    if action == ACTIONS[1] and rows:
        moved, failed = core.move(rows, review)
        first = ("Files moved", f"{moved} of {len(rows)}")
        note = (f"Moved into {review}. Check them, then delete that folder yourself, or choose "
                f"'{ACTIONS[2]}'." + (f" {failed} file(s) could not be moved." if failed else ""))
    table = [[r["path"].name, human_size(r["size"]), f"{r['age']:.0f}", r["reason"], r["status"] or "to move"]
             for r in rows]
    return Result(items=[first, ("Space they take", human_size(total)), ("Repeat downloads", str(repeats)),
                         ("Review folder", str(review))],
                  columns=["File", "Size", "Age (days)", "Why", "Status"], rows=table, note=note)


def confirm(v: dict):
    if v.get("action") == ACTIONS[1]:
        return "Move the matching files into the review folder? Nothing is deleted."
    if v.get("action") == ACTIONS[2]:
        return "Move the files from the review folder back to where they were?"
    return None


SPEC = {
    "slug": "downloads-folder-cleaner",
    "name": "Downloads Folder Cleaner",
    "tagline": "Tidy the Downloads folder on a rule",
    "button": "Run",
    "inputs": [
        Input("folder", "Downloads folder", "folder", value=str(_DEFAULT) if _DEFAULT.is_dir() else "",
              help="Only files directly in this folder are checked; sub-folders are left alone."),
        Input("rule", "Which files", "select", "Everything", list(core.RULES)),
        Input("days", "Older than (days)", value="30", help="0 = any age. Unfinished downloads from the last day are never moved."),
        Input("repeats", "Also catch repeat downloads, like 'bill (1).pdf' identical to 'bill.pdf'", "check", True),
        Input("review", "Review folder", value="_Cleaned up",
              help="A folder name inside Downloads, or a full path. Files are moved here, never deleted."),
        Input("action", "Action", "select", ACTIONS[0], ACTIONS),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

"""README Generator — make a README from a form."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail


def compute(v: dict, today: date | None = None) -> Result:
    today = today or date.today()
    action = v.get("action") or core.PREVIEW
    if action not in core.ACTIONS:
        fail("Choose Preview or Save.")
    t = str(v.get("folder") or "").strip().strip('"')
    folder = Path(t) if t else None
    if folder is not None and not folder.is_dir():
        fail(f"Folder not found: {folder}")
    if folder is None and action != core.PREVIEW:
        fail("Choose the project folder to save README.md in (or use Preview only).")
    text, sections, guessed = core.build(v, folder, today)
    items = []
    if action == core.PREVIEW:
        items.append(("README", "preview only, not saved"))
    else:
        out, backup = core.save(folder, text, action == core.REPLACE)
        items.append(("Saved", str(out)))
        if backup:
            items.append(("Old README kept as", backup.name))
    items += [("Sections", ", ".join(sections) or "title and description only"),
              ("Length", f"{len(text.split()):,} words, {text.count(chr(10)):,} lines")]
    notes = []
    if "install" in guessed:
        notes.append(f"Install steps were guessed from {guessed['install']}.")
    if "usage" in guessed:
        notes.append("The run command was guessed from the project files.")
    if "license" in guessed:
        notes.append(f"License {guessed['license_id']} was read from the LICENSE file.")
    if guessed.get("license_id") not in (core.NONE, "LICENSE") and not (folder and any(
            (folder / n).exists() for n in ("LICENSE", "LICENSE.txt", "LICENSE.md"))):
        notes.append("The README links to a LICENSE file: add one with the full license text (GitHub can add it for you).")
    notes.append("Check it, then edit freely: it is plain Markdown.")
    return Result(items=items, text=text, note=" ".join(notes))


SPEC = {
    "slug": "readme-generator",
    "name": "README Generator",
    "tagline": "Make a README from a form",
    "button": "Make README",
    "inputs": [
        Input("folder", "Project folder", "folder",
              help="README.md is saved here. Install and run commands and the license are guessed from its files"),
        Input("name", "Project name"),
        Input("description", "Short description", help="One sentence: what it does and for whom"),
        Input("features", "Features (one per line)", "multiline"),
        Input("install", "Install steps (commands, one per line)", "multiline", help="Empty = guessed from the project files"),
        Input("usage", "Usage example (commands or code)", "multiline", help="Empty = guessed from the project files"),
        Input("license", "License", "select", value=core.DETECT, options=core.LICENSE_CHOICES),
        Input("author", "Author"),
        Input("email", "Author e-mail (optional)"),
        Input("repo", "Repository web address (optional)", help="e.g. https://github.com/you/project"),
        Input("action", "Then", "select", value=core.PREVIEW, options=core.ACTIONS),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

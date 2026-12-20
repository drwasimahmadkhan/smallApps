"""Markdown Editor — write Markdown, save it, and see a safe HTML preview that refreshes itself in the browser."""
import re
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail

MD = [("Markdown", "*.md *.markdown *.txt"), ("All files", "*.*")]
HTML = [("Web page", "*.html")]
PREVIEW, SAVE, SHOW = ("Preview", "Save the box to the Markdown file, then preview",
                       "Show the file's text (to copy into the box)")
ACTIONS = [PREVIEW, SAVE, SHOW]


def compute(v: dict, now: datetime | None = None, open_browser=None) -> Result:
    now = now or datetime.now()
    action = v.get("action") or PREVIEW
    if action not in ACTIONS:
        fail("Choose what to do.")
    md = core.md_path(v.get("file"))
    box = str(v.get("text") or "")
    if len(box) > core.MAX_TEXT:
        fail("The text is longer than 2 MB, which is more than a Markdown document should be.")
    if action == SHOW:
        if not md:
            fail("Choose the Markdown file to show.")
        text = core.read_markdown(md)
        return Result(items=[("File", md.name), ("Words", f"{core.words(text):,}"), ("Lines", str(text.count(chr(10)) + 1))],
                      text=text, note="Copy this text into the box to edit it, then choose Save.")
    saved = ""
    if action == SAVE:
        if not md:
            fail("Type or choose the Markdown file to save to (a name ending in .md).")
        if not box.strip():
            fail("The box is empty, so there is nothing to save.")
        saved = core.save_markdown(md, box, bool(v.get("replace")))
        text = box
    elif box.strip():
        text = box
    elif md:
        text = core.read_markdown(md)
    else:
        fail("Type some Markdown in the box, or choose a Markdown file.")
    refresh = core.refresh_seconds(v.get("refresh"))
    body, rep = core.to_html(text)
    title = rep.outline[0][1] if rep.outline else (md.stem if md else "Markdown preview")
    o = str(v.get("preview") or "").strip().strip('"')
    if o:
        out = Path(o)
        if out.suffix.lower() not in (".html", ".htm"):
            out = out.with_name(out.name + ".html")
    elif md:
        out = md.with_name(md.stem + " preview.html")
    else:
        docs = Path.home() / "Documents"
        out = (docs if docs.is_dir() else Path.home()) / "Markdown preview.html"
    base = md.parent if md else None
    for line, src in rep.images:
        if base and not re.match(r"^[A-Za-z][A-Za-z0-9+.\-]*:", src) and not (base / src).exists():
            rep.problems.append((line, f"Picture not found: {src}"))
    page = core.page(body, title, refresh, now.strftime("%Y-%m-%d %H:%M:%S"))
    known = {p.resolve() for p in out.parent.glob("*.html")} if out.parent.is_dir() else set()
    dest = core.write_preview(out, page, refresh_same=bool(v.get("same", True)))
    if v.get("open") and open_browser and dest.resolve() not in known:   # an open tab reloads by itself
        open_browser(dest.resolve().as_uri())
    rows = [[line, f"Heading {level}", "  " * (level - 1) + text] for level, text, line in rep.outline]
    rows += [[line, "Check", what] for line, what in sorted(rep.problems)]
    items = [("Preview", str(dest)), ("Words", f"{core.words(text):,}"), ("Headings", str(len(rep.outline))),
             ("Links", str(rep.links)), ("Things to check", str(len(rep.problems)))]
    if saved:
        items.insert(0, ("Saved", saved))
    return Result(items=items, columns=["Line", "Kind", "Text"], rows=rows,
                  note="Keep the preview open in your browser: it reloads by itself, so after each Preview it "
                       "shows the new version. Raw HTML in the Markdown is shown as text, never run.")


def compute_gui(v: dict) -> Result:
    import webbrowser

    return compute(v, open_browser=webbrowser.open)


def confirm(v: dict):
    if v.get("action") == SAVE and v.get("replace"):
        f = core.md_path(v.get("file"))
        if f and f.exists():
            return f"Save the box over {f.name}? Its old text is kept as {f.name}.bak."
    return None


SPEC = {
    "slug": "markdown-editor",
    "name": "Markdown Editor",
    "tagline": "Edit Markdown with live preview",
    "button": "Go",
    "inputs": [
        Input("text", "Markdown", "multiline", help="Write here, or leave empty to preview the chosen file as it is"),
        Input("file", "Markdown file (.md)", "file", filetypes=MD, new_ok=True,
              help="To open, save to, or preview. Type a new name to start a new file"),
        Input("action", "What to do", "select", value=PREVIEW, options=ACTIONS),
        Input("replace", "Replace the Markdown file when saving", "check", value=False),
        Input("preview", "Preview page (empty = next to the .md file)", "savefile", filetypes=HTML),
        Input("refresh", "Preview reloads itself every (seconds, 0 = never)", "number", value=3),
        Input("same", "Refresh the same preview page each time", "check", value=True),
        Input("open", "Open a new preview in the web browser", "check", value=True,
              help="Only when the page is first made; after that the open tab reloads itself"),
    ],
    "compute": compute_gui,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

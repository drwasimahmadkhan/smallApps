"""E-book Converter (TXT to EPUB) — make simple EPUBs from text."""
import re
from pathlib import Path

import core
from smallapps_win.files import output_file, split_paths
from smallapps_win.images import FILETYPES
from smallapps_win.spec import Input, Result, fail

TEXT = [("Text files", "*.txt *.md"), ("All files", "*.*")]
EPUB = [("EPUB e-book", "*.epub")]
LANG_NAMES = list(core.LANGUAGES)


def compute(v: dict, now=None) -> Result:
    paths = split_paths(v["files"], "text files", suffixes=(".txt", ".md", ".text"))
    if len(paths) > 500:
        fail("Choose at most 500 text files.")
    if v["language"] not in core.LANGUAGES or v["chapters"] not in core.CHAPTERS or v["paragraphs"] not in core.PARAGRAPHS:
        fail("Choose the language, chapter and paragraph options.")
    rtl = core.LANGUAGES[v["language"]][1]
    files, encodings = [], set()
    for p in paths:
        text, enc = core.read_text(p, rtl)
        files.append((re.sub(r"[_]+", " ", p.stem).strip(), text))
        encodings.add(enc)
    if sum(len(t) for _, t in files) > core.MAX_BYTES:
        fail("The text is larger than 50 MB together. Make several books.")
    title = " ".join((v["title"] or "").split()) or files[0][0]
    author = " ".join((v["author"] or "").split())
    if len(title) > 200 or len(author) > 200:
        fail("Keep the title and author under 200 characters.")
    chapters = core.build_chapters(files, v["chapters"], title)
    cover = None
    if (v["cover"] or "").strip():
        cover = Path(v["cover"].strip().strip('"'))
        if not cover.is_file():
            fail(f"Cover picture not found: {cover}")
    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", title).strip(" .")[:100] or "book"
    out = output_file(v["out"], paths[0].with_name(safe + ".epub"), ".epub")
    rows = core.write_epub(out, title, author, v["language"], chapters, v["paragraphs"], cover, now)
    notes = []
    if any(e.startswith("Windows") for e in encodings):
        notes.append(f"Some text was not Unicode and was read as {', '.join(sorted(e for e in encodings if e.startswith('Windows')))}; "
                     "if letters look wrong, save the file as UTF-8 in Notepad and convert again.")
    if len(rows) == 1 and v["chapters"] == core.CHAPTERS[0]:
        notes.append("No chapter headings were found, so the book is one section.")
    return Result(items=[("Chapters", str(len(rows))), ("Words", f"{sum(r[3] for r in rows):,}"),
                         ("Paragraphs", f"{sum(r[2] for r in rows):,}"), ("Saved as", str(out))],
                  columns=["#", "Chapter", "Paragraphs", "Words"], rows=rows,
                  note=" ".join(notes) or "Open it in any e-book reader (Google Play Books, Apple Books, Calibre, a Kindle via Send to Kindle).")


SPEC = {
    "slug": "e-book-converter-txt-to-epub",
    "name": "E-book Converter (TXT to EPUB)",
    "tagline": "Make simple EPUBs from text",
    "button": "Make EPUB",
    "inputs": [
        Input("files", "Text files (.txt, .md)", "files", filetypes=TEXT, help="Several files are joined in the order picked"),
        Input("title", "Book title (empty = file name)"),
        Input("author", "Author"),
        Input("language", "Language", "select", value=LANG_NAMES[0], options=LANG_NAMES),
        Input("chapters", "Chapters", "select", value=core.CHAPTERS[0], options=core.CHAPTERS),
        Input("paragraphs", "Paragraphs", "select", value=core.PARAGRAPHS[0], options=core.PARAGRAPHS,
              help="Auto joins lines broken at a fixed width back into paragraphs"),
        Input("cover", "Cover picture (optional)", "file", filetypes=FILETYPES),
        Input("out", "Save as (empty = title.epub next to the text)", "savefile", filetypes=EPUB),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

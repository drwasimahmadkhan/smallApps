"""Extract text from one or more PDFs into .txt files."""
from __future__ import annotations

import re
from pathlib import Path

from smallapps_win.files import unique_path
from smallapps_win.pdf import open_pdf
from smallapps_win.spec import InputError, fail


def page_texts(src: Path, password: str | None = None, layout: bool = False) -> list[str]:
    r = open_pdf(src, password)
    out = []
    for p in r.pages:
        try:
            if layout:
                txt = p.extract_text(extraction_mode="layout") or ""
                txt = "\n".join(line.rstrip() for line in txt.splitlines()).strip("\n")
            else:
                txt = (p.extract_text() or "").strip()
        except Exception:  # noqa: BLE001 - one broken page must not stop the rest
            txt = ""
        out.append(txt)
    return out


def to_text(pages: list[str], markers: bool) -> str:
    if not markers:
        return "\n\n".join(pages).strip() + "\n"
    return "\n\n".join(f"--- Page {i} ---\n{t}" for i, t in enumerate(pages, 1)).strip() + "\n"


def words(text: str) -> int:
    return len(re.findall(r"\w+", text))


def extract(paths: list[Path], out_dir: Path | None, markers: bool, password: str | None = None,
            layout: bool = False) -> list[tuple]:
    """Returns (pdf, txt or None, pages, pages_without_text, words, problem) per file.

    A file that cannot be read is reported and skipped; the others are still extracted."""
    if out_dir is not None:
        if out_dir.exists() and not out_dir.is_dir():
            fail(f"The save folder is a file, not a folder: {out_dir}")
    rows = []
    for src in paths:
        try:
            pages = page_texts(src, password, layout)
        except InputError as e:
            rows.append((src, None, 0, 0, 0, str(e)))
            continue
        folder = out_dir or src.parent
        folder.mkdir(parents=True, exist_ok=True)
        txt = unique_path(folder / f"{src.stem}.txt")
        body = to_text(pages, markers)
        txt.write_text(body, encoding="utf-8")
        rows.append((src, txt, len(pages), sum(1 for t in pages if not t.strip()), words("\n".join(pages)), ""))
    if rows and all(r[1] is None for r in rows):
        fail(rows[0][5] if len(rows) == 1 else "None of the PDFs could be read: " + "; ".join(r[5] for r in rows))
    return rows

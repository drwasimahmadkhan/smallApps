"""Extract text from one or more PDFs into .txt files."""
from __future__ import annotations

import re
from pathlib import Path

from smallapps_win.files import is_write_error, remove_partial, unique_path, write_error_message
from smallapps_win.pdf import open_pdf
from smallapps_win.spec import InputError, fail


def page_texts(src: Path, password: str | None = None, layout: bool = False, failed: list | None = None) -> list[str]:
    """Text of each page. Pages whose text pypdf cannot read come back empty and their numbers are added to
    `failed`, so they are reported as unreadable rather than as scans."""
    r = open_pdf(src, password)
    out = []
    for n, p in enumerate(r.pages, 1):
        try:
            if layout:
                txt = p.extract_text(extraction_mode="layout") or ""
                txt = "\n".join(line.rstrip() for line in txt.splitlines()).strip("\n")
            else:
                txt = (p.extract_text() or "").strip()
        except Exception:  # noqa: BLE001 - one broken page must not stop the rest
            txt = ""
            if failed is not None:
                failed.append(n)
        out.append(txt)
    return out


def to_text(pages: list[str], markers: bool) -> str:
    if not markers:
        return "\n\n".join(pages).strip() + "\n"
    return "\n\n".join(f"--- Page {i} ---\n{t}" for i, t in enumerate(pages, 1)).strip() + "\n"


def words(text: str) -> int:
    return len(re.findall(r"\w+", text))


def write_text(folder: Path, stem: str, body: str) -> Path:
    """Save body as '<stem>.txt' (or '<stem> (2).txt'...) through a temporary file, so a failure leaves no half
    file and nothing is overwritten. Characters a broken PDF font map gives that UTF-8 cannot hold (lone
    surrogates) are saved as '?' instead of stopping the save. Lines end in CRLF so Notepad shows them."""
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        fail(write_error_message(folder, e) if is_write_error(e) else f"Cannot make the folder {folder} ({e}).")
    txt = folder / f"{stem}.txt"
    tmp = unique_path(folder / f"{stem}.txt.part")
    try:
        with open(tmp, "w", encoding="utf-8", errors="replace", newline="\r\n") as f:
            f.write(body)
        txt = unique_path(txt)  # chosen just before the move, so a file made meanwhile is not overwritten
        tmp.replace(txt)
    except OSError as e:
        remove_partial(tmp)
        fail(write_error_message(txt, e) if is_write_error(e) else f"Cannot write {txt} ({e}).")
    return txt


def extract(paths: list[Path], out_dir: Path | None, markers: bool, password: str | None = None,
            layout: bool = False) -> list[tuple]:
    """Returns (pdf, txt or None, pages, pages_without_text, words, problem, unreadable_pages) per file.

    A file that cannot be read or saved is reported and skipped; the others are still extracted."""
    if out_dir is not None:
        if out_dir.exists() and not out_dir.is_dir():
            fail(f"The save folder is a file, not a folder: {out_dir}")
        if not out_dir.is_absolute():
            fail("Choose the save folder with Browse (a full path such as D:\\Text).")
    rows = []
    for src in paths:
        failed: list[int] = []
        try:
            pages = page_texts(src, password, layout, failed)
            txt = write_text(out_dir or src.parent, src.stem, to_text(pages, markers))
        except InputError as e:
            rows.append((src, None, 0, 0, 0, str(e), []))
            continue
        empty = sum(1 for i, t in enumerate(pages, 1) if not t.strip() and i not in failed)
        rows.append((src, txt, len(pages), empty, words("\n".join(pages)), "", failed))
    if rows and all(r[1] is None for r in rows):
        fail(rows[0][5] if len(rows) == 1 else "None of the PDFs could be read: " + "; ".join(r[5] for r in rows))
    return rows

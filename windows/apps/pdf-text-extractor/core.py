"""Extract text from one or more PDFs into .txt files."""
from __future__ import annotations

from pathlib import Path

from smallapps_win.files import unique_path
from smallapps_win.pdf import open_pdf


def page_texts(src: Path, password: str | None = None) -> list[str]:
    r = open_pdf(src, password)
    out = []
    for p in r.pages:
        try:
            out.append((p.extract_text() or "").strip())
        except Exception:  # noqa: BLE001 - one broken page must not stop the rest
            out.append("")
    return out


def to_text(pages: list[str], markers: bool) -> str:
    if not markers:
        return "\n\n".join(pages).strip() + "\n"
    return "\n\n".join(f"--- Page {i} ---\n{t}" for i, t in enumerate(pages, 1)).strip() + "\n"


def extract(paths: list[Path], out_dir: Path | None, markers: bool) -> list[tuple[Path, Path, int, int]]:
    """Returns (pdf, txt, pages, pages_without_text)."""
    rows = []
    for src in paths:
        pages = page_texts(src)
        folder = out_dir or src.parent
        folder.mkdir(parents=True, exist_ok=True)
        txt = unique_path(folder / f"{src.stem}.txt")
        txt.write_text(to_text(pages, markers), encoding="utf-8")
        rows.append((src, txt, len(pages), sum(1 for t in pages if not t)))
    return rows

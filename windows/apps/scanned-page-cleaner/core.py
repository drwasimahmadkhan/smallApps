"""Scanned Page Cleaner core: straighten crooked scans and clean them up for reading and printing.

For each page:
1. Find the tilt: the tilt of the text lines is found by turning a small black-and-white copy of the page in
   small steps and keeping the angle at which the dark rows and the white gaps between lines are sharpest
   (the projection-profile method). Coarse steps of 0.5 degrees, then 0.05 degrees around the best one.
2. Even out the paper: the paper colour is estimated with a wide blur that ignores the text, and each pixel
   is divided by it, so shadows, yellowed paper and phone-camera fall-off become plain white. The page is
   then turned by the tilt found, with white filling the corners.
3. Black and white uses Otsu's threshold on the evened-out page; grayscale and colour stretch the contrast.
4. Specks: dark spots smaller than the chosen size (dust, punch holes' grain, toner dots) are painted white.

Pictures come from image files or from scanned PDFs (the largest picture on each PDF page is taken).
Pages that are upside down or sideways are not detected; turn them first.
"""
from __future__ import annotations

import io
from pathlib import Path

import numpy as np

from smallapps_win.spec import fail, number

BW, GRAY, COLOUR = "Black and white (sharpest text)", "Grayscale", "Colour (keep stamps and ink colours)"
MODES = [BW, GRAY, COLOUR]
PNG_OUT, PDF_OUT = "PNG pictures", "One PDF with all pages"
OUTPUTS = [PNG_OUT, PDF_OUT]
OUT_NAME = "Cleaned"
MAX_PIXELS = 80_000_000
MAX_PAGES = 1000


def options(v: dict) -> dict:
    mode = v.get("mode") or BW
    if mode not in MODES:
        fail("Choose black and white, grayscale or colour.")
    output = v.get("output") or PNG_OUT
    if output not in OUTPUTS:
        fail("Choose PNG pictures or one PDF.")
    return {"mode": mode, "output": output, "straighten": bool(v.get("straighten", True)),
            "max_angle": number(v.get("max_angle"), "Largest tilt to fix", minimum=0.5, maximum=20),
            "speck": number(v.get("speck"), "Speck size", minimum=0, maximum=500, integer=True)}


# ---------- straightening ----------

def _score(ink: np.ndarray, angle: float) -> float:
    import cv2

    h, w = ink.shape
    m = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), angle, 1.0)
    rot = cv2.warpAffine(ink, m, (w, h), flags=cv2.INTER_NEAREST, borderValue=0)
    rows = rot.sum(axis=1, dtype=np.float64)
    return float(np.sum(np.diff(rows) ** 2))


def find_tilt(gray: np.ndarray, max_angle: float = 10.0) -> float:
    """Degrees to turn the page anticlockwise (negative: clockwise) so its text lines are level."""
    import cv2

    h, w = gray.shape
    scale = min(1.0, 1000.0 / max(h, w))
    small = cv2.resize(gray, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
    _, ink = cv2.threshold(small, 0, 1, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    if ink.mean() < 0.002 or ink.mean() > 0.6:      # blank page, or nearly all dark: nothing to measure
        return 0.0
    ink = ink.astype(np.float32)
    coarse = np.arange(-max_angle, max_angle + 1e-9, 0.5)
    best = max(coarse, key=lambda a: _score(ink, float(a)))
    fine = np.arange(best - 0.5, best + 0.5 + 1e-9, 0.05)
    best = max(fine, key=lambda a: _score(ink, float(a)))
    best = float(np.clip(best, -max_angle, max_angle))
    return 0.0 if abs(best) <= 0.1 + 1e-9 else round(best, 2)   # within one fine step of level: leave it


def turn(arr: np.ndarray, angle: float) -> np.ndarray:
    import cv2

    if not angle:
        return arr
    h, w = arr.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), angle, 1.0)
    white = (255, 255, 255) if arr.ndim == 3 else 255
    return cv2.warpAffine(arr, m, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=white)


# ---------- cleaning ----------

def paper(gray: np.ndarray) -> np.ndarray:
    """The paper's own brightness at every point (text removed by a max filter, then a wide median)."""
    import cv2

    h, w = gray.shape
    k = max(15, (min(h, w) // 30) | 1)
    small_k = max(3, (k // 3) | 1)
    bg = cv2.dilate(gray, cv2.getStructuringElement(cv2.MORPH_RECT, (small_k, small_k)))
    bg = cv2.medianBlur(bg, min(k, 255) if min(k, 255) % 2 else min(k, 255) - 1)
    return np.maximum(bg, 1)


def even_out(channel: np.ndarray, bg: np.ndarray) -> np.ndarray:
    return np.clip(channel.astype(np.float32) / bg.astype(np.float32) * 255.0, 0, 255).astype(np.uint8)


def stretch(x: np.ndarray, white: int = 225) -> np.ndarray:
    """Levels: the darkest ink (0.5th percentile) to black, anything from `white` up to pure white."""
    lo = float(np.percentile(x, 0.5))
    lo = min(lo, white - 60)
    out = (x.astype(np.float32) - lo) / (white - lo) * 255.0
    return np.clip(out, 0, 255).astype(np.uint8)


def speck_mask(dark: np.ndarray, max_area: int) -> np.ndarray:
    """True where a dark spot of at most max_area pixels is (8-connected)."""
    import cv2

    if max_area <= 0:
        return np.zeros(dark.shape, bool)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(dark.astype(np.uint8), connectivity=8)
    small = np.zeros(n, bool)
    small[1:] = stats[1:, cv2.CC_STAT_AREA] <= max_area
    return small[labels]


def clean(img, mode: str = BW, straighten: bool = True, max_angle: float = 10.0, speck: int = 8):
    """(cleaned PIL image, tilt fixed in degrees, share of page that is ink 0..1)."""
    import cv2
    from PIL import Image

    from smallapps_win.images import flatten

    if img.width * img.height > MAX_PIXELS:
        raise ValueError("picture is too large (over 80 megapixels)")
    if min(img.width, img.height) < 32:
        raise ValueError("picture is too small to be a page")
    rgb = np.array(flatten(img))                      # 16-bit scans are scaled, transparency goes white
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    angle = find_tilt(gray, max_angle) if straighten else 0.0
    bg = paper(gray)
    # even out the paper first and turn afterwards, so the white corners the turn adds match the paper
    flat = turn(even_out(gray, bg), angle)
    if mode == BW:
        _, bw = cv2.threshold(flat, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        if flat.min() > 200:                          # a blank page: Otsu would split the paper's grain
            bw[:] = 255
        dark_specks = speck_mask(bw == 0, speck)
        bw[dark_specks] = 255
        out = Image.fromarray(bw, "L").convert("1", dither=Image.Dither.NONE)
        ink = float((bw == 0).mean())
    else:
        g = stretch(flat)
        dark_specks = speck_mask(g < 128, speck)
        if mode == GRAY:
            g[dark_specks] = 255
            out = Image.fromarray(g, "L")
        else:
            col = np.dstack([stretch(turn(even_out(rgb[:, :, c], bg), angle)) for c in range(3)])
            col[dark_specks] = 255
            out = Image.fromarray(col, "RGB")
        ink = float((g < 128).mean()) - float(dark_specks.mean())
    dpi = img.info.get("dpi")
    if dpi:
        out.info["dpi"] = dpi
    return out, angle, max(0.0, ink)


# ---------- reading pages ----------

def pdf_pages(path: Path) -> list[tuple[str, object]]:
    """(label, PIL image or error text) for each page of a scanned PDF: the largest picture on the page."""
    from smallapps_win.pdf import open_pdf

    r = open_pdf(path)
    if len(r.pages) > MAX_PAGES:
        fail(f"{path.name} has {len(r.pages)} pages; this app takes up to {MAX_PAGES} at a time.")
    out = []
    for i, page in enumerate(r.pages, 1):
        label = f"{path.name} page {i}"
        try:
            pics = list(page.images)
            if not pics:
                out.append((label, "no scanned picture on this page (it may be typed text)"))
                continue
            best = max(pics, key=lambda im: len(im.data))
            img = best.image
            img.load()
            out.append((label, img))
        except Exception as e:  # noqa: BLE001 - pypdf raises many kinds for unusual picture formats
            out.append((label, f"the picture on this page could not be read ({e.__class__.__name__})"))
    return out


def page_pdf(img) -> bytes:
    """One cleaned page as a one-page PDF (kept compressed, so long documents do not fill the memory)."""
    buf = io.BytesIO()
    res = (img.info.get("dpi") or (300, 300))[0] or 300
    img.save(buf, "PDF", resolution=float(res))
    return buf.getvalue()


def save_pdf(page_bytes: list[bytes], out: Path) -> Path:
    """All cleaned pages in one PDF, through a temporary file, never replacing a file."""
    from pypdf import PdfReader, PdfWriter

    from smallapps_win.files import unique_path
    from smallapps_win.pdf import save

    w = PdfWriter()
    for b in page_bytes:
        w.add_page(PdfReader(io.BytesIO(b)).pages[0])
    return save(w, unique_path(out))

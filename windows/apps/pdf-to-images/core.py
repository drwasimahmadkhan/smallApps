"""PDF to Images core: which pages, how many pixels at the chosen DPI, the Windows renderer script, and saving
each picture safely.

The pages are drawn by the PDF renderer built into Windows 10 and 11 (Windows.Data.Pdf, the one the Edge and
Photos apps use), called from Windows PowerShell. This app works out the size of every page itself from the PDF
(pypdf reads its crop box, rotation and UserUnit): pixels = points / 72 × DPI, so an A4 page (595.28 × 841.89 pt)
at 150 DPI is 1240 × 1754 pixels and a Letter page (612 × 792 pt) is 1275 × 1650. The renderer writes a PNG into
a temporary folder; the app then checks the picture, stores the DPI in it (so it prints at the page's real size)
and saves it as PNG or JPG under a name that never replaces an existing file.

Where Windows.Data.Pdf is not available (Windows 7/8, Windows Server without the desktop experience, or a
non-Windows PC) the app says so plainly instead of making blank pictures.
"""
from __future__ import annotations

import base64
import json
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from smallapps_win.files import page_ranges, remove_partial, split_paths, unique_path, write_error_message
from smallapps_win.pdf import open_pdf
from smallapps_win.spec import InputError, Result, fail, number

FORMATS = {"PNG (sharp text, bigger files)": ".png", "JPG (smaller files)": ".jpg"}
MAX_PAGES = 1000
MAX_SIDE = 16000           # pixels on the longest side of one picture
MAX_PIXELS = 60_000_000    # 60 megapixels per picture keeps memory use sensible
MAX_FILES = 20


@dataclass
class Page:
    pdf: Path
    index: int          # 0-based page number in the PDF
    width: int          # pixels
    height: int
    out: Path | None = None
    problem: str = ""
    result: str = ""


def page_pixels(width_pt: float, height_pt: float, rotation: int, dpi: float, user_unit: float = 1.0) -> tuple[int, int]:
    """Picture size in whole pixels for a page box in PDF points (1/72 inch) at `dpi`. A page turned 90 or 270
    degrees swaps width and height. UserUnit (rare, large-format PDFs) multiplies the point size."""
    w = abs(float(width_pt)) * user_unit * dpi / 72.0
    h = abs(float(height_pt)) * user_unit * dpi / 72.0
    if int(rotation) % 180 == 90:
        w, h = h, w
    return max(1, int(w + 0.5)), max(1, int(h + 0.5))


def size_problem(w: int, h: int) -> str:
    if max(w, h) > MAX_SIDE or w * h > MAX_PIXELS:
        return (f"too large at this DPI ({w:,} × {h:,} pixels; the limit is {MAX_SIDE:,} pixels a side and "
                f"{MAX_PIXELS // 1_000_000} megapixels). Choose a lower DPI")
    return ""


def dpi_value(value) -> int:
    return int(number(value, "Resolution (DPI)", integer=True, minimum=36, maximum=600))


def quality_value(value) -> int:
    return int(number(value, "JPG quality", integer=True, minimum=30, maximum=100))


def digits(total: int) -> int:
    return max(2, len(str(total)))


def plan_pages(pdf: Path, password: str, pages_spec: str, dpi: int) -> tuple[list[Page], int]:
    """The chosen pages of one PDF with their picture sizes, and the PDF's page count."""
    reader = open_pdf(pdf, password or None)
    try:
        total = len(reader.pages)
    except Exception as e:  # noqa: BLE001 - a damaged page tree
        fail(f"{pdf.name} could not be read as a PDF ({e}).")
    if total == 0:
        fail(f"{pdf.name} has no pages.")
    out = []
    seen = set()
    for i in page_ranges(pages_spec, total):
        if i in seen:
            continue
        seen.add(i)
        try:
            page = reader.pages[i]
            box = page.cropbox
            unit = float(page.get("/UserUnit", 1) or 1)
            w, h = page_pixels(box.width, box.height, page.rotation or 0, dpi, unit if 0 < unit < 100 else 1.0)
            out.append(Page(pdf, i, w, h, problem=size_problem(w, h)))
        except Exception as e:  # noqa: BLE001 - one damaged page does not stop the others
            out.append(Page(pdf, i, 0, 0, problem=f"the page could not be read ({e.__class__.__name__})"))
    return out, total


def name_for(pdf: Path, index: int, total: int, suffix: str) -> str:
    return f"{pdf.stem}-page{index + 1:0{digits(total)}d}{suffix}"


RENDER_SCRIPT = r"""$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$job = ConvertFrom-Json ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('__JOB__')))
function Deepest($e) { while ($e.InnerException) { $e = $e.InnerException }; return ($e.Message -replace '\s+', ' ') }
try {
  Add-Type -AssemblyName System.Runtime.WindowsRuntime
  $null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
  $null = [Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType = WindowsRuntime]
  $null = [Windows.Data.Pdf.PdfPageRenderOptions, Windows.Data.Pdf, ContentType = WindowsRuntime]
  $null = [Windows.Graphics.Imaging.BitmapEncoder, Windows.Graphics.Imaging, ContentType = WindowsRuntime]
  $null = [Windows.Storage.Streams.InMemoryRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime]
  $ext = [System.WindowsRuntimeSystemExtensions].GetMethods()
  $asOp = $ext | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
  $asAct = $ext | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' } | Select-Object -First 1
} catch { Write-Output ("NOWINRT`t" + (Deepest $_.Exception)); exit 3 }
function Await($op, [Type]$type) { $t = $asOp.MakeGenericMethod($type).Invoke($null, @($op)); $null = $t.Wait(-1); $t.Result }
function AwaitAction($op) { $t = $asAct.Invoke($null, @($op)); $null = $t.Wait(-1) }
try {
  $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync([string]$job.pdf)) ([Windows.Storage.StorageFile])
  if ([string]$job.password) {
    $doc = Await ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($file, [string]$job.password)) ([Windows.Data.Pdf.PdfDocument])
  } else {
    $doc = Await ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($file)) ([Windows.Data.Pdf.PdfDocument])
  }
} catch { Write-Output ("NOPDF`t" + (Deepest $_.Exception)); exit 4 }
foreach ($p in $job.pages) {
  $mem = $null; $in = $null; $fs = $null
  try {
    $page = $doc.GetPage([uint32]$p.i)
    $opts = [Windows.Data.Pdf.PdfPageRenderOptions]::new()
    $opts.DestinationWidth = [uint32]$p.w
    $opts.DestinationHeight = [uint32]$p.h
    $opts.BitmapEncoderId = [Windows.Graphics.Imaging.BitmapEncoder]::PngEncoderId
    $mem = [Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
    AwaitAction ($page.RenderToStreamAsync($mem, $opts))
    $page.Dispose()
    $in = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($mem.GetInputStreamAt(0))
    $fs = [System.IO.File]::Open([string]$p.out, [System.IO.FileMode]::CreateNew)
    $in.CopyTo($fs)
    Write-Output ("OK`t" + $p.i)
  } catch {
    Write-Output ("ERR`t" + $p.i + "`t" + (Deepest $_.Exception))
  } finally {
    if ($fs) { $fs.Dispose() }; if ($in) { $in.Dispose() }; if ($mem) { $mem.Dispose() }
  }
}
"""


def render_script(pdf: Path, password: str, pages: list[tuple[int, int, int, Path]]) -> str:
    """PowerShell that renders (page index, width, height, png path) for one PDF. Everything the user typed
    (paths, the password) travels as base64 JSON, so nothing can break out of the script."""
    job = {"pdf": str(pdf), "password": password or "",
           "pages": [{"i": i, "w": w, "h": h, "out": str(out)} for i, w, h, out in pages]}
    data = base64.b64encode(json.dumps(job, ensure_ascii=True).encode("utf-8")).decode("ascii")
    return RENDER_SCRIPT.replace("__JOB__", data)


def parse_render_output(text: str, indexes: list[int]) -> dict[int, str]:
    """Renderer output -> {page index: '' when drawn, else the reason}."""
    got: dict[int, str] = {}
    for line in (text or "").replace("\r", "").split("\n"):
        parts = line.split("\t")
        if parts[0] == "NOWINRT":
            fail("This PC has no Windows PDF renderer (Windows.Data.Pdf, part of Windows 10 and 11). "
                 "Nothing was exported." + (f" Windows said: {parts[1][:200]}" if len(parts) > 1 else ""))
        if parts[0] == "NOPDF":
            msg = parts[1] if len(parts) > 1 else ""
            if "password" in msg.lower():
                fail("Windows could not open the PDF with that password. Type the password to open it.")
            fail("Windows could not open the PDF" + (f": {msg[:200]}" if msg else "."))
        if parts[0] in ("OK", "ERR") and len(parts) >= 2 and parts[1].strip().isdigit():
            got[int(parts[1])] = "" if parts[0] == "OK" else ("Windows could not draw this page: "
                                                             + (parts[2][:200] if len(parts) > 2 else "no reason"))
    return {i: got.get(i, "the renderer stopped before this page") for i in indexes}


def finish(png: Path, final: Path, want: tuple[int, int], dpi: int, quality: int) -> str:
    """Check the rendered PNG and save it at `final` (PNG or JPG, the DPI stored). '' or the reason it failed."""
    from smallapps_win.images import open_image, save_image

    try:
        img = open_image(png, upright=False)
    except ValueError as e:
        return f"the renderer wrote no usable picture ({e})"
    if img.size != want:
        return f"the renderer made {img.width} × {img.height} pixels instead of {want[0]} × {want[1]}"
    try:
        save_image(img, final, quality=quality, dpi=(dpi, dpi), icc_profile=b"")
    except InputError as e:
        return str(e)
    return ""


def run(v: dict, render: Callable[[Path, str, list], dict[int, str]] | None) -> Result:
    """render(pdf, password, [(index, w, h, png path)]) -> {index: reason or ''} draws the pages."""
    pdfs = split_paths(v.get("files", ""), "PDF files", suffixes=(".pdf",))
    if len(pdfs) > MAX_FILES:
        fail(f"Choose at most {MAX_FILES} PDFs at a time.")
    dpi = dpi_value(v.get("dpi", 150))
    fmt = v.get("format") or next(iter(FORMATS))
    if fmt not in FORMATS:
        fail("Choose PNG or JPG.")
    suffix = FORMATS[fmt]
    quality = quality_value(v.get("quality", 90))
    password = str(v.get("password") or "")
    plans = []
    for pdf in pdfs:
        pages, total = plan_pages(pdf, password, v.get("pages", ""), dpi)
        plans.append((pdf, pages, total))
    count = sum(len(p) for _, p, _ in plans)
    if count > MAX_PAGES:
        fail(f"That is {count:,} pages; export at most {MAX_PAGES:,} at a time (use Pages, like 1-200).")
    if render is None:
        fail("PDF to Images draws pages with the PDF renderer built into Windows 10 and 11, so it works on Windows "
             "only.")
    target = str(v.get("out") or "").strip().strip('"')
    rows, saved, folders = [], 0, []
    for pdf, pages, total in plans:
        out_dir = Path(target) if target else unique_path(pdf.parent / f"{pdf.stem} pages")
        made_dir = not out_dir.exists()
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            fail(write_error_message(out_dir, e))
        folders.append(str(out_dir))
        tmp = Path(tempfile.mkdtemp(prefix=".pdf-to-images-", dir=out_dir))
        try:
            todo = [p for p in pages if not p.problem]
            jobs = [(p.index, p.width, p.height, tmp / f"p{p.index}.png") for p in todo]
            reasons = render(pdf, password, jobs) if jobs else {}
            for p, (_, _, _, png) in zip(todo, jobs):
                p.result = reasons.get(p.index, "not drawn")
                if p.result:
                    continue
                final = unique_path(out_dir / name_for(pdf, p.index, total, suffix))
                p.result = finish(png, final, (p.width, p.height), dpi, quality)
                if not p.result:
                    p.out, saved = final, saved + 1
                remove_partial(png)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
            if made_dir and not any(p.out for p in pages):
                try:
                    out_dir.rmdir()            # nothing was saved: do not leave an empty folder behind
                    folders.pop()
                except OSError:
                    pass
        for p in pages:
            rows.append([pdf.name, p.index + 1, f"{p.width} × {p.height}" if p.width else "",
                         p.out.name if p.out else "", "saved" if p.out else (p.problem or p.result)])
    items = [("Pictures saved", f"{saved} of {count}"), ("Size", f"{dpi} DPI, {suffix[1:].upper()}"),
             ("Saved in", "; ".join(dict.fromkeys(folders)) or "nothing saved"), ("PDFs", str(len(pdfs)))]
    note = (f"At {dpi} DPI one inch of the page is {dpi} pixels. 150 suits screens and sharing, 300 suits "
            "printing and reading small text. Existing files were never replaced.")
    if saved < count:
        note = f"{count - saved} page(s) were not saved; the table says why. " + note
    return Result(items=items, columns=["PDF", "Page", "Pixels", "Saved as", "Result"], rows=rows, note=note)

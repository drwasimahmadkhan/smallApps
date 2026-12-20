"""Barcode Label Maker — product barcode labels (EAN-13, EAN-8, Code 128) as a PDF to print."""
from pathlib import Path

import core
from smallapps_win.files import is_write_error, move_no_replace, output_file, remove_partial, unique_path, write_error_message
from smallapps_win.spec import Input, Result, fail, number

SHEET_NAMES = list(core.SHEETS)
PDF = [("PDF file", "*.pdf")]


def save_bytes(data: bytes, out: Path) -> Path:
    tmp = unique_path(out.with_name(out.name + ".part"))
    try:
        tmp.write_bytes(data)
        move_no_replace(tmp, out)
    except FileExistsError:
        remove_partial(tmp)
        fail(f"A file named {out.name} appeared while the labels were being made. Run again.")
    except OSError as e:
        remove_partial(tmp)
        fail(write_error_message(out, e) if is_write_error(e) else f"Cannot write {out} ({e}).")
    return out


def compute(v: dict) -> Result:
    typed = (v["items"] or "").strip()
    list_file = (v["list_file"] or "").strip()
    if typed and list_file:
        fail("Use either the typed products or a list file, not both.")
    if list_file:
        headers, rows = core.read_table(list_file, "product list")
        items = core.items_from_table(headers, rows)
    else:
        items = core.parse_items(typed)
    if v["sheet"] not in core.SHEETS:
        fail("Choose the label size.")
    sheet = core.SHEETS[v["sheet"]]
    per_page = sheet[2] * sheet[3]
    start = int(number(v["start"] or "1", "Start at label number", integer=True, minimum=1, maximum=per_page))
    shop = core.check_text(v["shop"], "Shop name")
    currency = core.check_text(v["currency"], "Currency")[:6]
    pages, table, designs = core.make(items, v["symbology"], sheet, shop, currency, bool(v["price"]), start,
                                      bool(v["outlines"]))
    if not list_file and not (v["out"] or "").strip():
        fail("Choose where to save the labels PDF.")
    default = Path(list_file.strip('"')).with_name("barcode labels.pdf") if list_file else Path("barcode labels.pdf")
    out = output_file(v["out"], default, ".pdf")
    save_bytes(core.pdf_bytes(pages, sheet[0], sheet[1]), out)
    pictures = 0
    if v["png"]:
        for human, ops in designs.items():
            img = core.render_png(ops, sheet[4], sheet[5])
            dest = unique_path(out.with_name(f"{out.stem} {core.safe_file(human)}.png"))
            try:
                img.save(dest, dpi=(203, 203))
                pictures += 1
            except OSError as e:
                why = write_error_message(dest, e) if is_write_error(e) else f"Cannot write {dest} ({e})."
                fail(f"{why} The labels PDF itself was saved as {out}; {pictures} label picture(s) were saved.")
    labels = sum(r[4] for r in table)
    notes = ["Print at 100% / actual size (not 'fit to page'), then scan one label to check before printing many."]
    if core.is_roll(sheet):
        notes.append("Set the label printer's paper size to the label size in its Windows printer settings.")
    else:
        used = start - 1 + labels
        notes.append(f"Empty labels left on the last sheet: {len(pages) * per_page - used}.")
    if pictures:
        notes.append(f"Saved {pictures} label picture(s) (203 dpi PNG) next to the PDF.")
    return Result(items=[("Labels", f"{labels:,}"), ("Pages", f"{len(pages):,}"), ("Products", f"{len(table):,}"),
                         ("Saved as", str(out))],
                  columns=["Barcode", "Type", "Name", "Price", "Copies"], rows=table, note=" ".join(notes))


SPEC = {
    "slug": "barcode-label-maker",
    "name": "Barcode Label Maker",
    "tagline": "Product barcode labels to print",
    "button": "Make labels",
    "inputs": [
        Input("items", "Products, one per line: code, name, price, copies", "multiline",
              value="8964000123454, Mineral water 1.5L, 100, 3\nSKU-1042, Basmati rice 5kg, 2450",
              help="Only the code is needed. Prices without commas or in quotes. 12 digits get the EAN-13 check digit "
                   "added; a 13-digit code is checked"),
        Input("list_file", "Or a product list (Excel .xlsx or CSV)", "file", filetypes=core.TABLE_TYPES,
              help="Columns: Code (or Barcode, SKU), Name, Price, Copies"),
        Input("symbology", "Barcode type", "select", value=core.AUTO, options=core.SYMBOLOGIES),
        Input("sheet", "Label size", "select", value=SHEET_NAMES[0], options=SHEET_NAMES),
        Input("start", "Start at label number (sheets)", value="1", help="To use a part-used sheet: 5 = skip the first 4"),
        Input("shop", "Shop name on each label (optional)"),
        Input("currency", "Currency", value="Rs"),
        Input("price", "Print the price", "check", value=True),
        Input("outlines", "Draw label outlines (for a test print on plain paper)", "check", value=False),
        Input("png", "Also save a picture (PNG) of each label for label printer software", "check", value=False),
        Input("out", "Save PDF as (empty = 'barcode labels.pdf' next to the list file)", "savefile", filetypes=PDF),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

"""Event Ticket Generator — numbered tickets with QR codes, and a door check that admits each ticket once."""
import secrets
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.files import is_write_error, move_no_replace, output_file, remove_partial, unique_path, write_error_message
from smallapps_win.spec import Input, Result, fail

PDF = [("PDF file", "*.pdf")]
LAYOUT_NAMES = list(core.LAYOUTS)


def save_pdf(data: bytes, out: Path) -> Path:
    tmp = unique_path(out.with_name(out.name + ".part"))
    try:
        tmp.write_bytes(data)
        move_no_replace(tmp, out)
    except FileExistsError:
        remove_partial(tmp)
        fail(f"A file named {out.name} appeared while the tickets were being made. Run again.")
    except OSError as e:
        remove_partial(tmp)
        fail(write_error_message(out, e) if is_write_error(e) else f"Cannot write {out} ({e}).")
    return out


def run(v: dict, now: datetime, choice=secrets.choice) -> Result:
    action = v.get("action") or core.MAKE
    if action not in core.ACTIONS:
        fail("Choose what to do.")
    list_file = core.list_path(v.get("list_file"))
    if action == core.CHECK:
        result, t, detail = core.check(list_file, v.get("scan"), now)
        total, admitted = core.door_counts(list_file)
        items = [("Result", result), ("Ticket", t["Ticket"] if t else "-"),
                 ("Type", t.get("Type", "") if t else "-"), ("Admitted so far", f"{admitted:,} of {total:,}")]
        return Result(items=items, note=f"{detail} Door log: {core.log_path(list_file).name}.")
    if v.get("layout") not in core.LAYOUTS:
        fail("Choose the ticket size.")
    existing = core._read(list_file, core.LIST_COLUMNS)
    tickets = core.plan(v, existing, choice, now)
    info = {"event": core.text(v.get("event"), "Event name"), "when": core.text(v.get("when"), "Date and time"),
            "venue": core.text(v.get("venue"), "Venue", required=False),
            "org": core.text(v.get("org"), "Organiser", required=False)}
    layout = core.LAYOUTS[v["layout"]]
    pages = core.pages(tickets, info, layout)
    out = output_file(v.get("out"), list_file.with_name(f"{info['event']} tickets.pdf"
                                                         if core.re.fullmatch(r"[\w .-]+", info["event"]) else "tickets.pdf"), ".pdf")
    save_pdf(core.pdf_bytes(pages), out)
    try:
        core._append(list_file, core.LIST_COLUMNS, tickets)
    except BaseException:
        remove_partial(out)  # tickets that are not in the list would be turned away at the door
        raise
    rows = [[t["Ticket"], t["Code"], t["Type"], core.show_money(t["_price"])] for t in tickets]
    return Result(items=[("Tickets made", f"{len(tickets):,}"), ("Numbers", f"{tickets[0]['Ticket']} to {tickets[-1]['Ticket']}"),
                         ("Pages", f"{len(pages):,}"), ("Saved as", str(out))],
                  columns=["Ticket", "Code", "Type", "Price"], rows=rows,
                  note=f"Added to the ticket list {list_file.name}; keep it safe, the door check needs it. "
                       "Print at 100% (actual size) and cut along the grey lines.")


def compute(v: dict) -> Result:
    return run(v, datetime.now())


SPEC = {
    "slug": "event-ticket-generator",
    "name": "Event Ticket Generator",
    "tagline": "Numbered tickets with QR codes",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.MAKE, options=core.ACTIONS),
        Input("list_file", "Ticket list (.csv)", "file", value=str(Path.home() / "Documents" / "Event tickets.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Every ticket made is added here; the door check reads it. Type a new name to start a new list"),
        Input("event", "Event name", value="Annual Qawwali Night"),
        Input("when", "Date and time (as printed)", value="Sat 26 Dec 2026, 8:00 PM"),
        Input("venue", "Venue", value="Alhamra Hall, Lahore"),
        Input("org", "Organiser (optional)"),
        Input("kind", "Ticket type", value="General"),
        Input("price", "Price (empty = not printed, 0 = Free)", value="1500"),
        Input("prefix", "Ticket number prefix", value="QN26-"),
        Input("first", "First ticket number", value="1"),
        Input("count", "How many tickets", value="50"),
        Input("layout", "Ticket size", "select", value=LAYOUT_NAMES[0], options=LAYOUT_NAMES),
        Input("out", "Save tickets PDF as (empty = next to the list)", "savefile", filetypes=PDF),
        Input("scan", "At the door: scan the QR code or type the 8-letter code",
              help="A USB scanner types the code here; then press Go"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run as run_window

    run_window(SPEC)

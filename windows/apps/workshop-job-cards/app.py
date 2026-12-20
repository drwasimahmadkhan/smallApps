"""Workshop Job Cards — repair jobs with parts, labour, payments and a printable job card."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "workshop-job-cards",
    "name": "Workshop Job Cards",
    "tagline": "Repair jobs with parts and labour",
    "button": "Go",
    "inputs": [
        Input("book", "Job book file (.csv)", "file", value=str(Path.home() / "Documents" / "Workshop jobs.csv"),
              filetypes=core.CSV_TYPES,
              help="Entries are added to the end of this file; old rows are never changed. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.OPEN, options=core.ACTIONS),
        Input("job", "Job no", help="e.g. J-12. Empty with New job = the next number"),
        Input("customer", "Customer (new job)"),
        Input("phone", "Phone (new job)", help="Optional, e.g. 0300-1234567"),
        Input("vehicle", "Vehicle / item (new job)", help="e.g. Corolla 2015 LEA-1234, or Haier AC 1.5 ton"),
        Input("description", "Description",
              help="New job: the complaint. Part: part name. Labour: the work done. Payment: optional note"),
        Input("qty", "Qty", "number", value="1", help="Part: how many. Labour: hours or 1 for a fixed charge"),
        Input("rate", "Rate (Rs)", "number", help="Price of one part, or labour per hour / per job"),
        Input("amount", "Amount (Rs)", "number", help="New job: estimate (optional). Discount or Payment: the amount"),
        Input("status", "Status", "select", value=core.STATUSES[1], options=core.STATUSES,
              help="Used with Add: Status"),
        Input("date", "Date of this entry", help="Day first. Empty = today"),
        Input("start", "Jobs opened from", help="Optional filter for the job lists, e.g. 01-12-2026"),
        Input("end", "Jobs opened up to", help="Optional"),
        Input("business", "Workshop name (job card PDF)"),
        Input("details", "Workshop address / phone (job card PDF)", "multiline"),
        Input("out", "Save job card as (PDF)", "savefile", filetypes=core.PDF_TYPES,
              help="Optional, with Job card. An existing file is never replaced"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

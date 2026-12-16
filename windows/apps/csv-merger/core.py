"""CSV Merger core: read CSV files (any common delimiter and encoding) and write one combined CSV."""
from __future__ import annotations

import csv
import io
from pathlib import Path

from smallapps_win.spec import fail

MODES = ["Same columns (any order)", "All columns (blank where missing)"]
DELIMS = {",": "comma", ";": "semicolon", "\t": "tab", "|": "pipe"}
MAX_BYTES = 500 * 1024 * 1024
MAX_TOTAL = 1024 * 1024 * 1024
csv.field_size_limit(16 * 1024 * 1024)


def decode(data: bytes) -> tuple[str, str]:
    """(text, encoding name). Excel's 'CSV UTF-8' has a BOM; plain 'CSV' from Excel is Windows-1252."""
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8", errors="replace"), "UTF-8"
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace"), "UTF-16"
    try:
        return data.decode("utf-8"), "UTF-8"
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace"), "Windows-1252"


def sniff_delimiter(text: str) -> str:
    """The delimiter that splits the header line into the most columns (outside quotes)."""
    first = next((l for l in text.splitlines() if l.strip()), "")
    best, count = ",", 0
    for d in DELIMS:
        n = len(next(csv.reader([first], delimiter=d), []))
        if n > count:
            best, count = d, n
    return best


def read_csv(path: Path) -> dict:
    """{"header": [...], "rows": [[...]], "delimiter": ",", "encoding": "UTF-8"}; refuses ragged rows."""
    try:
        size = path.stat().st_size
        if size > MAX_BYTES:
            fail(f"{path.name} is larger than {MAX_BYTES // (1024 * 1024)} MB.")
        data = path.read_bytes()
    except OSError as e:
        fail(f"Could not read {path.name}: {e.strerror or e}")
    text, enc = decode(data)
    if b"\0" in data[:4096] and enc != "UTF-16":
        fail(f"{path.name} is not a text CSV file (it looks like an Excel .xlsx or other binary file).")
    delim = sniff_delimiter(text)
    try:
        records = [r for r in csv.reader(io.StringIO(text, newline=""), delimiter=delim)]
    except csv.Error as e:
        fail(f"{path.name} could not be read as CSV: {e}")
    records = [r for r in records if any(c.strip() for c in r)]  # skip blank lines
    if not records:
        fail(f"{path.name} is empty.")
    header = [h.strip() for h in records[0]]
    while header and header[-1] == "":  # trailing delimiter on the header line
        header.pop()
    if not header or any(h == "" for h in header):
        fail(f"{path.name} has a blank column name in its first line. Every column needs a name.")
    seen = set()
    for h in header:
        if h.casefold() in seen:
            fail(f'{path.name} has the column "{h}" twice.')
        seen.add(h.casefold())
    rows = []
    for no, r in enumerate(records[1:], 2):
        if len(r) > len(header):
            if any(c.strip() for c in r[len(header):]):
                fail(f"{path.name}, row {no} has {len(r)} values but there are only {len(header)} columns. "
                     "Check for an unquoted comma in that row.")
            r = r[: len(header)]
        rows.append(r + [""] * (len(header) - len(r)))
    return {"header": header, "rows": rows, "delimiter": delim, "encoding": enc}


def merge(paths: list[Path], mode: str, add_source: bool, dedupe: bool) -> dict:
    """Combine the files. Columns are matched by name without regard to case or spaces around them; the first
    file's spelling and order are used. Returns {"header", "rows", "per_file", "duplicates", "repeated_headers"}."""
    if mode not in MODES:
        fail("Choose how to match the columns.")
    try:
        total = sum(p.stat().st_size for p in paths)
    except OSError as e:
        fail(f"Could not read a file: {e.strerror or e}")
    if total > MAX_TOTAL:
        fail("Together the files are over 1 GB; merge them in smaller groups.")
    files = [read_csv(p) for p in paths]
    header: list[str] = list(files[0]["header"])
    keys = [h.casefold() for h in header]
    for p, f in zip(paths[1:], files[1:]):
        fk = [h.casefold() for h in f["header"]]
        missing = [h for h, k in zip(header, keys) if k not in fk]
        extra = [h for h, k in zip(f["header"], fk) if k not in keys]
        if mode == MODES[0] and (missing or extra):
            bits = []
            if missing:
                bits.append("missing " + ", ".join(f'"{m}"' for m in missing))
            if extra:
                bits.append("has extra " + ", ".join(f'"{x}"' for x in extra))
            fail(f"{p.name} does not have the same columns as {paths[0].name}: {'; '.join(bits)}. "
                 f"Choose '{MODES[1]}' to merge anyway.")
        for h, k in zip(f["header"], fk):
            if k not in keys:
                header.append(h)
                keys.append(k)
    out_header = header + (["Source file"] if add_source else [])
    if add_source and "source file" in keys:
        fail('The files already have a "Source file" column; untick "Add the source file name".')
    rows, per_file, seen = [], [], set()
    duplicates = repeated = 0
    for p, f in zip(paths, files):
        pos = {h.casefold(): i for i, h in enumerate(f["header"])}
        header_cells = [h.casefold() for h in f["header"]]
        kept = 0
        for r in f["rows"]:
            if [c.strip().casefold() for c in r] == header_cells:
                repeated += 1  # a header line pasted again in the middle of the file
                continue
            out = [r[pos[k]] if k in pos else "" for k in keys]
            if dedupe:
                key = tuple(out)
                if key in seen:
                    duplicates += 1
                    continue
                seen.add(key)
            rows.append(out + ([p.name] if add_source else []))
            kept += 1
        per_file.append((p.name, len(f["rows"]), kept, DELIMS[f["delimiter"]], f["encoding"]))
    return {"header": out_header, "rows": rows, "per_file": per_file, "duplicates": duplicates,
            "repeated_headers": repeated}


def write_csv(header: list[str], rows: list[list[str]], out: Path) -> None:
    """Comma-separated UTF-8 with a BOM, so Excel shows Urdu text correctly. Values are written exactly as read."""
    tmp = out.with_name(out.name + ".part")
    try:
        with open(tmp, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)
        tmp.replace(out)
    except OSError as e:
        try:
            tmp.unlink()
        except OSError:
            pass
        fail(f"Could not save {out.name}: {e.strerror or e}")

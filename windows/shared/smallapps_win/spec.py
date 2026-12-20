"""Declarative app spec shared by every Windows app.

SPEC = {
    "name": "Bulk File Renamer", "tagline": "...", "slug": "bulk-file-renamer",
    "inputs": [Input(...), ...],
    "button": "Rename",            # label of the run button
    "compute": callable(values) -> Result,
    "confirm": callable(values) -> str | None,  # optional "are you sure?" text
}
"""
from __future__ import annotations

import math
import numbers
import re
from dataclasses import dataclass, field
from typing import Any, Callable

INPUT_TYPES = {"text", "number", "multiline", "select", "check", "folder", "file", "files", "savefile", "password"}


class InputError(Exception):
    """A problem with what the user entered; shown as a friendly message."""


def fail(message: str) -> None:
    raise InputError(message)


@dataclass
class Input:
    id: str
    label: str
    type: str = "text"
    value: Any = ""
    options: list[str] = field(default_factory=list)
    help: str = ""
    filetypes: list[tuple[str, str]] = field(default_factory=list)
    # "file" inputs only: Browse… opens a Save-as style dialog that also takes a new file name (for books and
    # registers where "type a new name to start a new book"); picking an existing file does not ask to replace it.
    new_ok: bool = False

    def __post_init__(self) -> None:
        if self.type not in INPUT_TYPES:
            raise ValueError(f"unknown input type {self.type!r}")
        if self.type == "select" and not self.options:
            raise ValueError(f"select input {self.id!r} needs options")
        if self.new_ok and self.type != "file":
            raise ValueError(f"new_ok is only for file inputs, not {self.type!r} ({self.id!r})")


def browse_dialog(inp: Input) -> tuple[str, dict[str, Any]]:
    """Which tkinter.filedialog function the Browse… button of `inp` calls, and its keyword arguments.
    Pure (no window needed), so the choice is testable without a screen."""
    ft = list(inp.filetypes) or [("All files", "*.*")]
    if inp.type == "folder":
        return "askdirectory", {}
    if inp.type == "files":
        return "askopenfilenames", {"filetypes": ft}
    if inp.type == "file" and not inp.new_ok:
        return "askopenfilename", {"filetypes": ft}
    ext = re.split(r"[\s;]+", ft[0][1].strip())[0].replace("*", "")  # "*.csv *.txt" -> ".csv"
    kw: dict[str, Any] = {"filetypes": ft, "defaultextension": "" if ext in ("", ".") else ext}
    if inp.type == "file":  # an existing book is opened and added to, never replaced
        kw["confirmoverwrite"] = False
    return "asksaveasfilename", kw


@dataclass
class Result:
    items: list[tuple[str, str]] = field(default_factory=list)
    text: str | None = None
    columns: list[str] = field(default_factory=list)
    rows: list[list[Any]] = field(default_factory=list)
    note: str = ""


MAX_TABLE_ROWS = 5000  # the window shows at most this many table rows; Copy and Export CSV take them all


def table_rows_note(total: int, shown: int = MAX_TABLE_ROWS) -> str:
    """'' when every row fits in the window, else a line saying how many rows were left out of the view."""
    if total <= shown:
        return ""
    left = total - shown
    return (f"Showing the first {shown:,} of {total:,} rows; {left:,} more {'row is' if left == 1 else 'rows are'} "
            "not shown here. Copy and Export CSV include every row.")


def with_rows_note(note: str, total: int, shown: int = MAX_TABLE_ROWS) -> str:
    """The result's own note followed by table_rows_note (if any)."""
    extra = table_rows_note(total, shown)
    return " ".join(x for x in ((note or "").strip(), extra) if x)


def clipboard_text(res: Result) -> str:
    """What the window's Copy button copies: the summary lines, then the text, then the WHOLE table (tab
    separated, including rows the window does not show)."""
    parts = [f"{a}: {b}" for a, b in res.items]
    if res.text:
        parts.append(res.text)
    if res.columns:
        parts.append("\t".join(res.columns))
        parts += ["\t".join(map(str, row)) for row in res.rows]
    return "\n".join(parts)


def defaults(spec: dict) -> dict:
    return {i.id: i.value for i in spec["inputs"]}


def validate_spec(spec: dict) -> None:
    for key in ("slug", "name", "tagline", "inputs", "compute"):
        if key not in spec:
            raise ValueError(f"spec is missing {key!r}")
    ids = [i.id for i in spec["inputs"]]
    if len(ids) != len(set(ids)):
        raise ValueError("input ids must be unique")
    if not callable(spec["compute"]):
        raise ValueError("compute must be callable")


# Plain decimal, the same rule as the web apps' L.toNumber: optional sign, ASCII digits with an optional
# decimal point. Commas only as thousands grouping (1,234,567) or lakh grouping (1,23,45,678). No "1_000",
# "nan", "inf", hex, Unicode digits or inner spaces, and no exponent unless the caller asks for it.
_PLAIN_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")
_EXPONENT = re.compile(r"[eE][+-]?[0-9]+")
_GROUPED_INT = re.compile(r"[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3}")
_NUMBER_PARTS = re.compile(r"([+-]?)([0-9,]*)((?:\.[0-9]*)?(?:[eE][+-]?[0-9]+)?)")


def read_number(value: Any, *, exponent: bool = False) -> float | None:
    """The number in a user-typed value, or None when it is not a plain decimal (see number())."""
    if isinstance(value, bool):
        return None
    if isinstance(value, numbers.Real):
        try:
            n = float(value)
        except OverflowError:
            return None
        return n if math.isfinite(n) else None
    s = str(value).strip()
    if "," in s:
        m = _NUMBER_PARTS.fullmatch(s)
        if not m or not _GROUPED_INT.fullmatch(m.group(2)):
            return None
        s = m.group(1) + m.group(2).replace(",", "") + m.group(3)
    body = s
    if exponent:
        e = _EXPONENT.search(s)
        if e and e.end() == len(s):
            body = s[:e.start()]
    if not _PLAIN_NUMBER.fullmatch(body) or (body != s and not exponent):
        return None
    try:
        n = float(s)
    except (ValueError, OverflowError):
        return None
    return n if math.isfinite(n) else None


def number(value: Any, label: str, *, minimum: float | None = None, maximum: float | None = None,
           integer: bool = False, positive: bool = False, exponent: bool = False) -> float:
    """A user-typed number: a plain decimal, with commas only as thousands or lakh grouping (1,234,567 or
    1,23,45,678). Surrounding spaces are ignored. Anything else ("1_000", "nan", "inf", "1,5", "1 000")
    is refused with a message naming the field. exponent=True also accepts "1e3" / "3.6E-2"."""
    n = read_number(value, exponent=exponent)
    if n is None:
        s = str(value).strip()
        if "," in s and re.fullmatch(r"[+-]?[0-9,.]+", s):
            fail(f"Commas in {label} may only group thousands, like 1,234,567 or 1,23,45,678. "
                 "Use a point for decimals, like 1.5.")
        fail(f"Enter a valid number for {label}.")
    if positive and n <= 0:
        fail(f"{label} must be greater than 0.")
    if minimum is not None and n < minimum:
        fail(f"{label} must be at least {minimum:g}.")
    if maximum is not None and n > maximum:
        fail(f"{label} must be at most {maximum:g}.")
    if integer:
        if n != int(n):
            fail(f"{label} must be a whole number.")
        return int(n)
    return n


def human_size(num_bytes: float) -> str:
    """1536 -> '1.5 KB' (binary units, as Windows Explorer shows)."""
    n = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"

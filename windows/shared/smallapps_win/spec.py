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

    def __post_init__(self) -> None:
        if self.type not in INPUT_TYPES:
            raise ValueError(f"unknown input type {self.type!r}")
        if self.type == "select" and not self.options:
            raise ValueError(f"select input {self.id!r} needs options")


@dataclass
class Result:
    items: list[tuple[str, str]] = field(default_factory=list)
    text: str | None = None
    columns: list[str] = field(default_factory=list)
    rows: list[list[Any]] = field(default_factory=list)
    note: str = ""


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


def number(value: Any, label: str, *, minimum: float | None = None, maximum: float | None = None,
           integer: bool = False, positive: bool = False) -> float:
    try:
        n = float(str(value).replace(",", "").strip())
    except ValueError:
        fail(f"Enter a valid number for {label}.")
    if n != n or n in (float("inf"), float("-inf")):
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

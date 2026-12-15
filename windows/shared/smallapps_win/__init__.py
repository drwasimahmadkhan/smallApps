"""Shared building blocks for smallApps Windows apps.

`spec` and `fmt` have no GUI imports so app logic stays testable anywhere.
`gui.run(SPEC)` renders a spec as a tkinter window (imported lazily).
"""
from .spec import InputError, fail, Result  # noqa: F401

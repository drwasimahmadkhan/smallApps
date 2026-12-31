"""tkinter window of a category suite: a search box and the member apps by group; opening one shows that app's
own window (its form, or its live window for clocks, timers and notes) in a window of its own, exactly as its
single .exe does. The logic (reading suite.txt, loading members, search) is in suite.py and has no tkinter."""
from __future__ import annotations

import sys
from datetime import datetime

import tkinter as tk
from tkinter import messagebox, ttk

from .suite import Member, Suite, load_member, load_members, prepare, read_suite, run_flag_member, search

BG, INK, MUTED = "#f6f7fb", "#1d2433", "#5d6679"


def open_app(master: tk.Misc, spec: dict) -> tk.Toplevel:
    """What gui.run(SPEC) does, in a new Toplevel instead of the process's main window."""
    from .gui import SpecApp

    top = tk.Toplevel(master)
    started = False
    if spec.get("live") and spec.get("start") == "live":  # the live window is the app's main window
        from .live import start_live
        started = start_live(top, spec)
    if not started:
        SpecApp(top, spec)
    return top


class SuiteWindow:
    def __init__(self, root: tk.Tk, suite: Suite, members: list[Member]):
        self.root, self.suite, self.members = root, suite, members
        self.by_slug = {m.slug: m for m in members}
        self.open: dict[str, tk.Toplevel] = {}
        root.title(f"{suite.name} · smallApps")
        root.configure(bg=BG)
        root.minsize(640, 480)
        s = ttk.Style(root)
        try:
            s.theme_use("clam")
        except tk.TclError:
            pass
        s.configure(".", font=("Segoe UI", 10), background=BG, foreground=INK)
        s.configure("Title.TLabel", background=BG, foreground=INK, font=("Segoe UI Semibold", 18))
        s.configure("Tag.TLabel", background=BG, foreground=MUTED, font=("Segoe UI", 11))
        s.configure("Treeview", rowheight=26)

        outer = ttk.Frame(root, padding=16)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text=f"{suite.name} suite", style="Title.TLabel").pack(anchor="w")
        ttk.Label(outer, text=f"{len(members)} apps in one window. Double-click an app (or press Enter) to open it.",
                  style="Tag.TLabel").pack(anchor="w", pady=(0, 10))
        row = ttk.Frame(outer)
        row.pack(fill="x")
        ttk.Label(row, text="Search").pack(side="left")
        self.query = tk.StringVar()
        entry = ttk.Entry(row, textvariable=self.query)
        entry.pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(row, text="Open", command=self.open_selected).pack(side="left")
        self.count = ttk.Label(outer, text="", style="Tag.TLabel")
        self.count.pack(anchor="w", pady=(6, 4))

        box = ttk.Frame(outer)
        box.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(box, columns=("tagline",), show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="App")
        self.tree.heading("tagline", text="What it does")
        self.tree.column("#0", width=260, stretch=False)
        self.tree.column("tagline", width=380, stretch=True)
        bar = ttk.Scrollbar(box, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        bar.pack(side="left", fill="y")
        self.tree.bind("<Double-1>", lambda e: self.open_selected())
        self.tree.bind("<Return>", lambda e: self.open_selected())
        entry.bind("<Return>", lambda e: self.open_first())
        entry.bind("<Down>", lambda e: self._focus_list())
        self.query.trace_add("write", lambda *_: self.refresh())
        self.refresh()
        entry.focus_set()

    def refresh(self) -> None:
        self.tree.delete(*self.tree.get_children())
        hits = search(self.query.get(), self.members)
        shown = {m.slug for m in hits}
        if self.query.get().strip():  # search results: best first, each with its group
            for m in hits:
                self._row("", m, f"{m.tagline}  ({m.group})")
        else:
            for group, slugs in self.suite.groups:
                node = self.tree.insert("", "end", text=f"{group} ({len(slugs)})", open=True)
                for s in slugs:
                    if s in shown:
                        self._row(node, self.by_slug[s], self.by_slug[s].tagline)
        self.count.configure(text=f"{len(hits)} of {len(self.members)} apps" if self.query.get().strip()
                             else f"{len(self.members)} apps in {len(self.suite.groups)} groups")

    def _row(self, parent, m: Member, text: str) -> None:
        name = m.name if not m.error else f"{m.name} (could not load)"
        self.tree.insert(parent, "end", iid=f"app:{m.slug}", text=name, values=(text if not m.error else m.error,))

    def _focus_list(self) -> None:
        first = next((i for i in self._app_rows()), None)
        if first:
            self.tree.focus_set()
            self.tree.selection_set(first)
            self.tree.focus(first)

    def _app_rows(self):
        for top in self.tree.get_children():
            if top.startswith("app:"):
                yield top
            for child in self.tree.get_children(top):
                yield child

    def open_first(self) -> None:
        first = next(self._app_rows(), None)
        if first:
            self.open_member(first[4:])

    def open_selected(self) -> None:
        sel = self.tree.selection()
        if sel and sel[0].startswith("app:"):
            self.open_member(sel[0][4:])

    def open_member(self, slug: str) -> None:
        win = self.open.get(slug)
        if win is not None and win.winfo_exists():  # already open: bring it forward instead of a second copy
            win.deiconify()
            win.lift()
            return
        m = self.by_slug[slug]
        try:
            self.open[slug] = open_app(self.root, prepare(m))
        except Exception as e:  # noqa: BLE001 - say what is wrong, keep the suite open
            messagebox.showerror(self.suite.name, f"{m.name} could not be opened: {e}", parent=self.root)


def main(slug: str, argv: list[str] | None = None) -> None:
    argv = sys.argv if argv is None else argv
    suite = read_suite(slug)
    run_member = run_flag_member(suite, argv)
    if run_member:  # started by Task Scheduler for a member (Backup Scheduler): work without a window, as it does
        m = load_member(run_member)
        if m.module is None:
            sys.exit(1)
        code, _msg = m.module.core.cli(argv[1:], datetime.now())
        sys.exit(code)
    try:  # crisp text on high-DPI Windows screens
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    SuiteWindow(root, suite, load_members(suite))
    root.mainloop()

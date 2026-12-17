"""tkinter renderer for a smallApps spec. Clean light look, no extra deps."""
from __future__ import annotations

import csv
import threading
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .files import csv_safe_cell, write_error_message
from .spec import (MAX_TABLE_ROWS, InputError, Result, browse_dialog, clipboard_text, defaults, validate_spec,
                   with_rows_note)

BG, CARD, INK, MUTED, BRAND, LINE, ERR = "#f6f7fb", "#ffffff", "#1d2433", "#5d6679", "#3554d1", "#e3e7ef", "#b42318"
FONT = ("Segoe UI", 10)


class SpecApp:
    def __init__(self, root: tk.Tk, spec: dict):
        validate_spec(spec)
        self.root, self.spec = root, spec
        self.vars: dict[str, tk.Variable] = {}
        self.texts: dict[str, tk.Text] = {}
        self.result: Result | None = None
        root.title(f"{spec['name']} · smallApps")
        root.configure(bg=BG)
        root.minsize(760, 520)
        self._style()
        self._build()

    # ---------- layout ----------
    def _style(self) -> None:
        s = ttk.Style(self.root)
        try:
            s.theme_use("clam")
        except tk.TclError:
            pass
        s.configure(".", font=FONT, background=BG, foreground=INK)
        s.configure("Card.TFrame", background=CARD)
        s.configure("Card.TLabel", background=CARD, foreground=INK)
        s.configure("Muted.TLabel", background=CARD, foreground=MUTED, font=("Segoe UI", 9))
        s.configure("Title.TLabel", background=BG, foreground=INK, font=("Segoe UI Semibold", 18))
        s.configure("Tag.TLabel", background=BG, foreground=MUTED, font=("Segoe UI", 11))
        s.configure("Error.TLabel", background=CARD, foreground=ERR)
        s.configure("Accent.TButton", background=BRAND, foreground="#ffffff", padding=(14, 6))
        s.map("Accent.TButton", background=[("active", "#2a46b8"), ("disabled", "#9aa8e8")])
        s.configure("TButton", padding=(10, 5))
        s.configure("Card.TCheckbutton", background=CARD)
        s.configure("Treeview", rowheight=24)

    def _build(self) -> None:
        sp = self.spec
        outer = ttk.Frame(self.root, padding=16)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text=sp["name"], style="Title.TLabel").pack(anchor="w")
        ttk.Label(outer, text=sp["tagline"], style="Tag.TLabel").pack(anchor="w", pady=(0, 12))
        body = ttk.Panedwindow(outer, orient="horizontal")
        body.pack(fill="both", expand=True)

        form = ttk.Frame(body, style="Card.TFrame", padding=14)
        out = ttk.Frame(body, style="Card.TFrame", padding=14)
        body.add(form, weight=1)
        body.add(out, weight=1)

        for inp in sp["inputs"]:
            self._input(form, inp)
        btns = ttk.Frame(form, style="Card.TFrame")
        btns.pack(fill="x", pady=(12, 0))
        self.run_btn = ttk.Button(btns, text=sp.get("button", "Run"), style="Accent.TButton", command=self.run)
        self.run_btn.pack(side="left")
        ttk.Button(btns, text="Reset", command=self.reset).pack(side="left", padx=6)
        if sp.get("live"):  # apps with a live window (clocks, timers, notes): see live.py
            ttk.Button(btns, text=sp.get("live_button", "Open live window"), command=self.open_live).pack(side="left")
        self.progress = ttk.Progressbar(btns, mode="indeterminate", length=120)

        self.error = ttk.Label(out, text="", style="Error.TLabel", wraplength=360)
        self.error.pack(anchor="w")
        self.items = ttk.Frame(out, style="Card.TFrame")
        self.items.pack(fill="x")
        self.textout = tk.Text(out, height=8, wrap="word", relief="flat", bg="#0f172a", fg="#e2e8f0",
                               insertbackground="#e2e8f0", font=("Consolas", 10), padx=8, pady=8)
        self.tree = ttk.Treeview(out, show="headings")
        self.note = ttk.Label(out, text="", style="Muted.TLabel", wraplength=360)
        tools = ttk.Frame(out, style="Card.TFrame")
        tools.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Button(tools, text="Copy", command=self.copy).pack(side="left")
        ttk.Button(tools, text="Export CSV", command=self.export).pack(side="left", padx=6)
        self.note.pack(side="bottom", anchor="w")

    def _input(self, parent: ttk.Frame, inp) -> None:
        box = ttk.Frame(parent, style="Card.TFrame")
        box.pack(fill="x", pady=4)
        if inp.type != "check":
            ttk.Label(box, text=inp.label, style="Card.TLabel").pack(anchor="w")
        if inp.type == "multiline":
            t = tk.Text(box, height=6, wrap="word", relief="solid", borderwidth=1, font=("Consolas", 10))
            t.insert("1.0", str(inp.value))
            t.pack(fill="x")
            self.texts[inp.id] = t
        elif inp.type == "check":
            v = tk.BooleanVar(value=bool(inp.value))
            ttk.Checkbutton(box, text=inp.label, variable=v, style="Card.TCheckbutton").pack(anchor="w")
            self.vars[inp.id] = v
        elif inp.type == "select":
            v = tk.StringVar(value=str(inp.value or inp.options[0]))
            ttk.Combobox(box, textvariable=v, values=inp.options, state="readonly").pack(fill="x")
            self.vars[inp.id] = v
        else:
            v = tk.StringVar(value=str(inp.value))
            row = ttk.Frame(box, style="Card.TFrame")
            row.pack(fill="x")
            ttk.Entry(row, textvariable=v, show="•" if inp.type == "password" else "").pack(side="left", fill="x", expand=True)
            if inp.type in ("folder", "file", "files", "savefile"):
                ttk.Button(row, text="Browse…", command=lambda i=inp, var=v: self._browse(i, var)).pack(side="left", padx=(6, 0))
            self.vars[inp.id] = v
        if inp.help:
            ttk.Label(box, text=inp.help, style="Muted.TLabel", wraplength=340).pack(anchor="w")

    def open_live(self) -> None:
        from .live import open_live
        self.error.configure(text="")
        open_live(self.root, self.spec, self.values(), self.show_error)

    def _browse(self, inp, var: tk.StringVar) -> None:
        name, kw = browse_dialog(inp)
        p = getattr(filedialog, name)(**kw)
        if name == "askopenfilenames":
            p = ";".join(p)
        if p:
            var.set(p)

    # ---------- actions ----------
    def values(self) -> dict:
        v = {k: var.get() for k, var in self.vars.items()}
        v.update({k: t.get("1.0", "end-1c") for k, t in self.texts.items()})
        return v

    def reset(self) -> None:
        for k, val in defaults(self.spec).items():
            if k in self.vars:
                self.vars[k].set(val)
            elif k in self.texts:
                self.texts[k].delete("1.0", "end")
                self.texts[k].insert("1.0", str(val))

    def run(self) -> None:
        values = self.values()
        confirm = self.spec.get("confirm")
        try:
            question = confirm(values) if confirm else None
        except InputError as e:
            self.show_error(str(e))
            return
        if question and not messagebox.askyesno(self.spec["name"], question):
            return
        self.run_btn.state(["disabled"])
        self.progress.pack(side="left", padx=8)
        self.progress.start(12)

        def work() -> None:
            try:
                res = self.spec["compute"](values)
                self.root.after(0, self.show, res)
            except InputError as e:
                self.root.after(0, self.show_error, str(e))
            except Exception as e:  # unexpected: show, never crash the window
                self.root.after(0, self.show_error, f"Unexpected error: {e}")

        threading.Thread(target=work, daemon=True).start()

    def _done(self) -> None:
        self.progress.stop()
        self.progress.pack_forget()
        self.run_btn.state(["!disabled"])

    def show_error(self, msg: str) -> None:
        self._done()
        self.error.configure(text=msg)

    def show(self, res: Result) -> None:
        self._done()
        self.result = res
        self.error.configure(text="")
        for w in self.items.winfo_children():
            w.destroy()
        for i, (label, value) in enumerate(res.items):
            ttk.Label(self.items, text=label, style="Muted.TLabel").grid(row=i, column=0, sticky="w", pady=2)
            ttk.Label(self.items, text=str(value), style="Card.TLabel",
                      font=("Segoe UI Semibold", 14 if i == 0 else 10)).grid(row=i, column=1, sticky="w", padx=12)
        self.textout.pack_forget()
        self.tree.pack_forget()
        if res.text is not None:
            self.textout.delete("1.0", "end")
            self.textout.insert("1.0", res.text)
            self.textout.pack(fill="both", expand=True, pady=(8, 0))
        if res.columns:
            self.tree.delete(*self.tree.get_children())
            self.tree["columns"] = res.columns
            for c in res.columns:
                self.tree.heading(c, text=c)
                self.tree.column(c, width=120, stretch=True)
            for r in res.rows[:MAX_TABLE_ROWS]:
                self.tree.insert("", "end", values=[str(x) for x in r])
            self.tree.pack(fill="both", expand=True, pady=(8, 0))
        # say how many rows did not fit in the table instead of dropping them silently
        self.note.configure(text=with_rows_note(res.note, len(res.rows)) if res.columns else res.note)

    def copy(self) -> None:
        if not self.result:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(clipboard_text(self.result))

    def export(self) -> None:
        if not self.result or not self.result.columns:
            messagebox.showinfo(self.spec["name"], "There is no table to export yet.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if path:
            try:
                with open(path, "w", newline="", encoding="utf-8-sig") as f:
                    w = csv.writer(f)
                    w.writerow([csv_safe_cell(c) for c in self.result.columns])
                    w.writerows([[csv_safe_cell(c) for c in row] for row in self.result.rows])
            except OSError as e:  # open in Excel, read-only, disk full...
                messagebox.showerror(self.spec["name"], write_error_message(Path(path), e))


def run(spec: dict) -> None:
    try:  # crisp text on high-DPI Windows screens
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    started = False
    if spec.get("live") and spec.get("start") == "live":  # the live window is the main window
        from .live import start_live
        started = start_live(root, spec)
    if not started:
        SpecApp(root, spec)
    root.mainloop()

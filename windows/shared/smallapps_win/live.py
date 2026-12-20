"""Live windows: apps whose window updates by itself (clocks, timers, alarms, sticky notes).

The normal smallApps window is a form with a Run button. A live app also declares, in its SPEC:

    "live": make_view,          # callable(values: dict) -> LiveView; values are the form's values
    "live_button": "Start",     # label of the form button that opens the live window (optional)
    "start": "live",            # optional: open the live window first instead of the form

The form keeps working as usual (it is what CI tests), and gets a button that opens the live window with
the form's current values. With "start": "live" the app opens straight into the live window, built from
the form's default values, and the live window has a "Settings…" button that opens the form.

All timing and state logic lives in the app's LiveView (a plain class in core.py): it is given explicit
times in a Tick and never reads the clock itself, so it is tested with pytest without a screen. The
window (tkinter, imported lazily) only calls view.render(tick) every view.tick_ms milliseconds with
root.after() (no threads), shows the Display it gets back in big readable text, and passes button presses
and text-box edits back to the view.

Honest limits, true for every live app: nothing runs while the window is closed. There is no tray icon,
no background service and no start with Windows (a user can put a shortcut in their Startup folder
themselves). A sleeping or hibernating PC does not run the window either; views see the time jump on the
next tick and decide what to do (an alarm that is long past is reported as missed, not rung late).

State is saved only for apps whose job needs it (sticky notes, alarms): view.state_file names a JSON file
in the user's app data folder (%APPDATA%\\smallApps\\<slug> on Windows), written atomically (a temporary
file in the same folder, flushed, then os.replace), so a crash or power cut leaves the old or the new file,
never half of one. A file that cannot be read is set aside (never overwritten) and the user is told.
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from .files import unique_path, write_error_message
from .spec import InputError, fail

TONES = ("normal", "warn", "alert", "done")


# ---------- what a view is given and gives back ----------

@dataclass(frozen=True)
class Tick:
    """The time at one tick. mono: seconds from a steady clock (time.monotonic), for timers, which must not
    jump when the PC clock is changed. utc: aware UTC time, for world clocks. local: naive local wall time,
    for alarms and countdowns to a date."""
    mono: float
    utc: datetime
    local: datetime

    @staticmethod
    def now() -> "Tick":
        import time
        utc = datetime.now(timezone.utc)
        return Tick(time.monotonic(), utc, utc.astimezone().replace(tzinfo=None))

    @staticmethod
    def at(local: datetime, mono: float = 0.0, utc_offset_minutes: int = 300) -> "Tick":
        """A Tick for tests: a local time (naive) in a zone `utc_offset_minutes` ahead of UTC (default
        Pakistan, UTC+5) and a steady-clock reading."""
        from datetime import timedelta
        utc = (local - timedelta(minutes=utc_offset_minutes)).replace(tzinfo=timezone.utc)
        return Tick(float(mono), utc, local)


@dataclass
class Display:
    """What the live window shows at one tick.

    big: the main line in very large type. sub: a line under it. lines: smaller lines (a list of cities,
    the agenda...). tone: normal, warn (amber), alert (red) or done (green). chime: ring once at this
    tick. text/text_id: for views with a text box, the text to put in the box; the box is only replaced
    when text_id changes (so typing is never overwritten). disabled: ids of buttons to grey out."""
    big: str = ""
    sub: str = ""
    lines: list[str] = field(default_factory=list)
    tone: str = "normal"
    chime: bool = False
    text: str | None = None
    text_id: Any = None
    disabled: set = field(default_factory=set)


class LiveView:
    """Base class for an app's live logic. Override render(); the rest is optional."""
    title: str = ""
    buttons: tuple = (("start", "Start"), ("pause", "Pause"), ("reset", "Reset"))
    tick_ms: int = 250
    big_font: int = 54
    on_top: bool = False          # start with "Keep on top" ticked
    raise_on_chime: bool = False  # bring the window to the front when it chimes (alarms, break reminders)
    text_box: bool = False        # show an editable text box under the display
    text_label: str = ""
    state_file: str | None = None  # JSON file name in the app data folder, only when the job needs saving

    def render(self, t: Tick) -> Display:
        raise NotImplementedError

    def press(self, button: str, t: Tick) -> str | None:
        """A button was pressed. Return a short message to show, or raise InputError for a problem."""
        return None

    def confirm(self, button: str) -> str | None:
        """A yes/no question to ask before the press (e.g. before deleting a note), or None."""
        return None

    def text_changed(self, text: str, t: Tick) -> None:
        """The user edited the text box (views with text_box = True)."""

    def state(self) -> Any:
        """What to save in state_file (JSON-able)."""
        return None

    def restore(self, data: Any, from_form: bool) -> None:
        """Saved state read back when the window opens. from_form is True when the user opened the window
        from the form, whose values should then win over what was saved."""


def check_display(d: Display) -> Display:
    if d.tone not in TONES:
        raise ValueError(f"unknown tone {d.tone!r}")
    return d


# ---------- pure helpers for timers ----------

class Stopwatch:
    """Elapsed running time from explicit steady-clock readings; pausing stops it, starting resumes it."""

    def __init__(self) -> None:
        self.base = 0.0
        self.since: float | None = None

    @property
    def running(self) -> bool:
        return self.since is not None

    def start(self, mono: float) -> None:
        if self.since is None:
            self.since = mono

    def pause(self, mono: float) -> None:
        if self.since is not None:
            self.base += max(0.0, mono - self.since)
            self.since = None

    def reset(self) -> None:
        self.base, self.since = 0.0, None

    def elapsed(self, mono: float) -> float:
        return self.base + (max(0.0, mono - self.since) if self.since is not None else 0.0)


def clock(seconds: float) -> str:
    """Whole seconds as mm:ss, or h:mm:ss from an hour; negative values get a minus sign.
    Fractions are dropped (use countdown() for time left, which rounds up)."""
    neg = seconds < 0
    s = int(math.floor(abs(seconds)))
    h, rest = divmod(s, 3600)
    m, sec = divmod(rest, 60)
    body = f"{h}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"
    return ("-" if neg and s else "") + body


def countdown(remaining: float) -> str:
    """Time left, rounded UP to the second, so 00:00 shows only when the time is really up (0.4 s left
    still shows 00:01). Negative remaining (overtime) shows as +mm:ss over."""
    if remaining > 0:
        return clock(math.ceil(remaining - 1e-9))
    over = -remaining
    return "+" + clock(over) if over >= 1 else "00:00"


def crossed(before: float, after: float, mark: float) -> bool:
    """True when a value counting down went from above `mark` to at or below it between two ticks."""
    return before > mark >= after


# ---------- reading times typed by the user ----------

def parse_time_of_day(text, label: str) -> tuple[int, int]:
    """'7:05', '07:05', '19:30', '19.30', '7:05 pm', '7 a.m.' -> (hour, minute) on the 24-hour clock."""
    t = re.sub(r"([ap])\.\s*m\.?$", r"\1m", " ".join(str(text or "").lower().split()))
    if not t:
        fail(f"Type {label}, like 09:30 or 9:30 am.")
    m = re.fullmatch(r"(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)?", t)
    if not m or (m[2] is None and m[3] is None):
        fail(f"{label}: \"{text}\" is not a time of day. Write 09:30, 21:30 or 9:30 pm.")
    h, mi = int(m[1]), int(m[2] or 0)
    if m[3]:
        if not 1 <= h <= 12:
            fail(f"{label}: with am/pm the hour is 1 to 12.")
        h = h % 12 + (12 if m[3] == "pm" else 0)
    if h > 23 or mi > 59:
        fail(f"{label}: \"{text}\" is not a time of day (hours 0-23, minutes 0-59).")
    return h, mi


_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
                                        "nov", "dec"), 1)}


def parse_date_time(text, label: str, *, need_time: bool = True) -> datetime:
    """'2026-12-31 18:00', '31-12-2026 6:00 pm', '31/12/2026 18:00' or '31 Dec 2026 18:00' (day first,
    as written in Pakistan) -> a naive datetime. With need_time=False a bare date means midnight."""
    t = " ".join(str(text or "").split())
    if not t:
        fail(f"Type {label}, like 2026-12-31 18:00 or 31-12-2026 6:00 pm.")
    m = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:[ T](.+))?", t)
    if m:
        y, mo, d, rest = int(m[1]), int(m[2]), int(m[3]), m[4]
    else:
        m = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})(?: (.+))?", t)
        if m:
            d, mo, y, rest = int(m[1]), int(m[2]), int(m[3]), m[4]
        else:
            m = re.fullmatch(r"(\d{1,2})[ -]([A-Za-z]{3,9})[ -,]+(\d{4})(?: (.+))?", t)
            if not m or m[2][:3].lower() not in _MONTHS:
                fail(f"{label}: \"{text}\" is not a date and time. Write 2026-12-31 18:00 or 31-12-2026 18:00.")
            d, mo, y, rest = int(m[1]), _MONTHS[m[2][:3].lower()], int(m[3]), m[4]
    if not 1900 <= y <= 2200:
        fail(f"{label}: the year must be between 1900 and 2200.")
    try:
        day = datetime(y, mo, d)
    except ValueError:
        fail(f"{label}: {text} is not a real date.")
    if rest is None:
        if need_time:
            fail(f"{label}: add the time too, like {t} 18:00.")
        return day
    h, mi = parse_time_of_day(rest, label)
    return day.replace(hour=h, minute=mi)


# ---------- saved state ----------

def app_data_dir(slug: str, *, env: dict | None = None, platform: str | None = None,
                 home: Path | None = None) -> Path:
    """The user's app data folder for one app: %APPDATA%\\smallApps\\<slug> on Windows,
    ~/Library/Application Support/smallApps/<slug> on macOS, $XDG_DATA_HOME (or ~/.local/share)/smallApps/<slug>
    elsewhere. Pure: the environment, platform and home folder can be passed in for tests."""
    env = os.environ if env is None else env
    platform = sys.platform if platform is None else platform
    home = Path.home() if home is None else Path(home)
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug or ""):
        raise ValueError(f"bad app slug {slug!r}")
    if platform == "win32":
        base = Path(env["APPDATA"]) if env.get("APPDATA") else home / "AppData" / "Roaming"
    elif platform == "darwin":
        base = home / "Library" / "Application Support"
    else:
        base = Path(env["XDG_DATA_HOME"]) if env.get("XDG_DATA_HOME") else home / ".local" / "share"
    return base / "smallApps" / slug


def save_json(path: Path, data: Any) -> None:
    """Write JSON atomically: a temporary file next to `path`, flushed to disk, then os.replace. Only for
    the app's own state file. Raises InputError with a plain message when the folder cannot be written."""
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except OSError as e:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise InputError(write_error_message(path, e)) from e


def load_json(path: Path, default: Any = None) -> tuple[Any, str]:
    """(data, warning). A missing file gives (default, ""). A file that is not valid JSON is renamed to
    '<name>.broken.json' (never overwritten or deleted) and gives (default, a message saying so). A file
    that cannot be read at all raises InputError: the caller must then not save over it."""
    path = Path(path)
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return default, ""
    except OSError as e:
        raise InputError(f"Cannot read {path} ({e.strerror or e}). Nothing will be saved until it can be read, "
                         "so it is not overwritten.") from e
    try:
        return json.loads(raw.decode("utf-8-sig")), ""
    except (UnicodeDecodeError, ValueError):
        aside = unique_path(path.with_name(path.stem + ".broken.json"))
        try:
            os.rename(path, aside)
        except OSError as e:
            raise InputError(f"{path} could not be read and could not be set aside ({e.strerror or e}). "
                             "Nothing will be saved, so it is not overwritten.") from e
        return default, f"Your saved file could not be read. It was kept as {aside.name} and a new one was started."


# ---------- sound ----------

def chime(kind: str = "alert", platform: str | None = None) -> bool:
    """Play a short system sound without blocking (winsound on Windows). Elsewhere, or when sound is not
    available, stays silent and returns False; the window flashes its display instead."""
    if (platform or sys.platform) != "win32":
        return False
    try:
        import winsound
        alias = {"alert": "SystemExclamation", "done": "SystemAsterisk"}.get(kind, "SystemDefault")
        winsound.PlaySound(alias, winsound.SND_ALIAS | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        return True
    except Exception:
        try:
            import winsound
            winsound.MessageBeep()
            return True
        except Exception:
            return False


# ---------- the window (tkinter imported only here) ----------

TONE_COLORS = {"normal": ("#ffffff", "#1d2433"), "warn": ("#fff4ce", "#7a4b00"),
               "alert": ("#b42318", "#ffffff"), "done": ("#e7f6ec", "#05603a")}
_windows: dict[str, "LiveWindow"] = {}


def make_view(spec: dict, values: dict) -> LiveView:
    maker = spec.get("live")
    if not callable(maker):
        raise ValueError(f"{spec.get('slug')}: SPEC['live'] must be a callable that returns a LiveView")
    view = maker(values)
    if not isinstance(view, LiveView):
        raise ValueError(f"{spec.get('slug')}: SPEC['live'] returned {type(view).__name__}, not a LiveView")
    return view


class LiveWindow:
    """A tkinter window (a Tk root or a Toplevel) that shows a LiveView and ticks it with after()."""

    def __init__(self, win, spec: dict, view: LiveView, *, from_form: bool, open_form: Callable | None = None):
        import tkinter as tk
        from tkinter import ttk

        self.tk, self.ttk = tk, ttk
        self.win, self.spec, self.open_form = win, spec, open_form
        self.after_id = None
        self.closed = False
        win.title(f"{spec['name']} · smallApps")
        win.configure(bg="#f6f7fb")
        win.minsize(420, 300)
        self.on_top = tk.BooleanVar(value=view.on_top)
        self.frame = None
        self.set_view(view, from_form)
        win.protocol("WM_DELETE_WINDOW", self.close)
        win.bind("<Destroy>", self._destroyed, add="+")
        _windows[spec["slug"]] = self

    # ----- building -----
    def set_view(self, view: LiveView, from_form: bool) -> None:
        tk, ttk = self.tk, self.ttk
        if self.frame is not None:
            self.save(force=True)
            self.frame.destroy()
        self.view = view
        self.save_path: Path | None = None
        self.can_save = False
        self.last_saved: str | None = None
        self.last_save_mono = 0.0
        self.dirty = False
        self.shown_text_id = object()
        self.last_text: str | None = None
        warning = ""
        if view.state_file:
            self.save_path = app_data_dir(self.spec["slug"]) / view.state_file
            try:
                data, warning = load_json(self.save_path)
                self.can_save = True
            except InputError as e:
                data, warning = None, str(e)
            view.restore(data, from_form)
            # saved only after presses and typing; form values that replace what was saved are saved at once
            self.dirty = from_form
            if not from_form:
                self.last_saved = json.dumps(view.state(), ensure_ascii=False, sort_keys=True)

        self.frame = f = tk.Frame(self.win, bg="#ffffff", padx=18, pady=14)
        f.pack(fill="both", expand=True, padx=12, pady=12)
        tk.Label(f, text=view.title or self.spec["name"], bg="#ffffff", fg="#5d6679",
                 font=("Segoe UI", 12)).pack(anchor="w")
        self.big = tk.Label(f, text="", font=("Segoe UI Semibold", view.big_font), bg="#ffffff", fg="#1d2433")
        self.big.pack(fill="x", pady=(4, 0))
        self.sub = tk.Label(f, text="", font=("Segoe UI", 15), bg="#ffffff", fg="#1d2433", wraplength=700)
        self.sub.pack(fill="x")
        self.lines = tk.Label(f, text="", font=("Consolas", 12), bg="#ffffff", fg="#1d2433", justify="left",
                              anchor="w")
        self.lines.pack(fill="x", pady=(8, 0))
        self.box = None
        if view.text_box:
            if view.text_label:
                tk.Label(f, text=view.text_label, bg="#ffffff", fg="#5d6679", font=("Segoe UI", 9),
                         anchor="w").pack(fill="x", pady=(8, 0))
            self.box = tk.Text(f, height=9, wrap="word", font=("Segoe UI", 12), relief="solid", borderwidth=1,
                               undo=True)
            self.box.pack(fill="both", expand=True, pady=(2, 0))
        row = tk.Frame(f, bg="#ffffff")
        row.pack(fill="x", pady=(10, 0))
        self.btns = {}
        for bid, label in view.buttons:
            b = ttk.Button(row, text=label, command=lambda b=bid: self.press(b))
            b.pack(side="left", padx=(0, 6))
            self.btns[bid] = b
        ttk.Checkbutton(row, text="Keep on top", variable=self.on_top, command=self._apply_top).pack(side="left",
                                                                                                    padx=6)
        if self.open_form:
            ttk.Button(row, text=self.spec.get("form_button", "Settings…"), command=self.open_form).pack(side="right")
        self.msg = tk.Label(f, text=warning, bg="#ffffff", fg="#b42318", font=("Segoe UI", 9), anchor="w",
                            justify="left", wraplength=700)
        self.msg.pack(fill="x", pady=(6, 0))
        self._apply_top()
        self._tick()

    def _apply_top(self) -> None:
        try:
            self.win.attributes("-topmost", bool(self.on_top.get()))
        except self.tk.TclError:
            pass

    # ----- running -----
    def _tick(self) -> None:
        if self.closed:
            return
        t = Tick.now()
        try:
            if self.box is not None:
                text = self.box.get("1.0", "end-1c")
                if self.last_text is not None and text != self.last_text:
                    self.dirty = True
                    self.view.text_changed(text, t)
                self.last_text = text
            self.show(check_display(self.view.render(t)))
            self.save()
        except InputError as e:
            self.msg.configure(text=str(e))
        except Exception as e:  # never let one bad tick stop the clock
            self.msg.configure(text=f"Unexpected error: {e}")
        self.after_id = self.win.after(max(50, int(self.view.tick_ms)), self._tick)

    def show(self, d: Display) -> None:
        bg, fg = TONE_COLORS[d.tone]
        self.big.configure(text=d.big, bg=bg, fg=fg)
        self.sub.configure(text=d.sub)
        self.lines.configure(text="\n".join(d.lines))
        for bid, b in self.btns.items():
            b.state(["disabled"] if bid in d.disabled else ["!disabled"])
        if self.box is not None and d.text is not None and d.text_id != self.shown_text_id:
            self.box.delete("1.0", "end")
            self.box.insert("1.0", d.text)
            self.box.edit_reset()
            self.shown_text_id = d.text_id
            self.last_text = d.text
        if d.chime:
            chime(d.tone)  # silent where there is no winsound: the coloured display is then the signal
            if self.view.raise_on_chime:
                try:
                    self.win.deiconify()
                    self.win.lift()
                except self.tk.TclError:
                    pass

    def press(self, bid: str) -> None:
        from tkinter import messagebox
        q = self.view.confirm(bid)
        if q and not messagebox.askyesno(self.spec["name"], q, parent=self.win):
            return
        t = Tick.now()
        try:
            if self.box is not None:  # give the view the latest typing before the press
                text = self.box.get("1.0", "end-1c")
                if text != self.last_text:
                    self.dirty = True
                    self.view.text_changed(text, t)
                    self.last_text = text
            self.dirty = True
            msg = self.view.press(bid, t)
            self.msg.configure(text=msg or "", fg="#5d6679")
            self.show(check_display(self.view.render(t)))
            self.save(force=True)
        except InputError as e:
            self.msg.configure(text=str(e), fg="#b42318")

    def save(self, force: bool = False) -> None:
        """Write view.state() when a press or typing may have changed it (at most once a second while
        typing; at once after a press and when the window closes)."""
        if not (self.save_path and self.can_save and (self.dirty or force)):
            return
        import time
        now = time.monotonic()
        if not force and now - self.last_save_mono < 1.0:
            return
        self.last_save_mono = now
        state = self.view.state()
        data = json.dumps(state, ensure_ascii=False, sort_keys=True)
        if data == self.last_saved:
            self.dirty = False
            return
        try:
            save_json(self.save_path, state)
            self.last_saved, self.dirty = data, False
        except InputError as e:  # shown; tried again after the next change
            self.msg.configure(text=str(e), fg="#b42318")

    def _destroyed(self, event) -> None:
        """The window went away without close() (its main window was closed): keep what was typed."""
        if event.widget is self.win and not self.closed:
            self.closed = True
            self.save(force=True)
            if _windows.get(self.spec["slug"]) is self:
                _windows.pop(self.spec["slug"], None)

    def close(self) -> None:
        if self.box is not None:
            text = self.box.get("1.0", "end-1c")
            if text != self.last_text:
                try:
                    self.view.text_changed(text, Tick.now())
                except InputError:
                    pass
        self.save(force=True)
        self.closed = True
        if self.after_id is not None:
            try:
                self.win.after_cancel(self.after_id)
            except self.tk.TclError:
                pass
        if _windows.get(self.spec["slug"]) is self:
            _windows.pop(self.spec["slug"], None)
        self.win.destroy()


def open_live(master, spec: dict, values: dict, report: Callable[[str], None]) -> LiveWindow | None:
    """Open (or update) the live window from the form, with the form's values."""
    try:
        view = make_view(spec, values)
    except InputError as e:
        report(str(e))
        return None
    w = _windows.get(spec["slug"])
    if w is not None and not w.closed:
        w.set_view(view, from_form=True)
        w.win.deiconify()
        w.win.lift()
        return w
    import tkinter as tk
    return LiveWindow(tk.Toplevel(master), spec, view, from_form=True)


def start_live(root, spec: dict) -> bool:
    """Open the live window as the app's main window, built from the form's default values. Returns False
    (and the caller shows the form instead) when those values do not make a live view."""
    import tkinter as tk
    from .spec import defaults

    try:
        view = make_view(spec, defaults(spec))
    except InputError:
        return False
    holder: dict = {}

    def open_form():
        from .gui import SpecApp
        top = holder.get("form")
        if top is not None and top.winfo_exists():
            top.deiconify()
            top.lift()
            return
        holder["form"] = top = tk.Toplevel(root)
        SpecApp(top, spec)

    LiveWindow(root, spec, view, from_form=False, open_form=open_form)
    return True

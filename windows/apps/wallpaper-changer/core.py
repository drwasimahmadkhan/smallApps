"""Wallpaper Changer core: find the pictures in a folder, choose the next one, and describe the change.

app.py does the Windows part: it sets HKCU\\Control Panel\\Desktop WallpaperStyle / TileWallpaper (how the
picture fits the screen) and calls SystemParametersInfoW(SPI_SETDESKWALLPAPER), the documented way to change
the wallpaper for the signed-in user. No administrator rights are needed, and nothing outside the wallpaper
setting is changed. The rotation runs while the app is open (Windows' own Slideshow setting keeps running
without it; this app adds name/date order, any interval and a skip of broken pictures).
"""
from __future__ import annotations

import os
import random
from datetime import datetime, timedelta
from pathlib import Path

from smallapps_win.files import WalkStats, need_folder, walk_files
from smallapps_win.spec import Result, fail, human_size, number

NEXT, ROTATE, STOP, LIST, RESTORE, STATUS = ("Change to the next picture now", "Rotate every few minutes",
                                             "Stop rotating", "List the pictures", "Put back the wallpaper from before",
                                             "Show status")
ACTIONS = [NEXT, ROTATE, STOP, LIST, RESTORE, STATUS]
BY_NAME, NEWEST, SHUFFLE = "By name", "Newest first", "Shuffle (each picture once per round)"
ORDERS = [BY_NAME, NEWEST, SHUFFLE]
# (WallpaperStyle, TileWallpaper) registry values, as Settings > Personalisation > Background writes them
STYLES = {"Fill": ("10", "0"), "Fit": ("6", "0"), "Stretch": ("2", "0"), "Tile": ("0", "1"), "Centre": ("0", "0"),
          "Span (one picture across all screens)": ("22", "0")}
# what the Windows Background setting accepts (WebP and HEIC need extra codecs on many PCs, so they are left out)
PICTURE_EXT = (".jpg", ".jpeg", ".jpe", ".jfif", ".png", ".bmp", ".dib", ".gif", ".tif", ".tiff")
MAX_MINUTES = 24 * 60
MAX_TRIES = 20


def style(value) -> tuple[str, str]:
    if value not in STYLES:
        fail("Choose how the picture should fit the screen.")
    return STYLES[value]


def minutes(value) -> int:
    return int(number(value, "Change every (minutes)", integer=True, minimum=1, maximum=MAX_MINUTES))


def pictures(folder_value, subfolders: bool, stats: WalkStats | None = None) -> list[Path]:
    """Wallpaper pictures in the folder (links and junctions are not followed), by name."""
    folder = need_folder(folder_value, "folder of pictures")
    found = [p for p in walk_files(folder, subfolders, stats=stats) if p.suffix.lower() in PICTURE_EXT]
    if not found:
        fail(f"No pictures found in {folder} ({', '.join(e.lstrip('.').upper() for e in PICTURE_EXT[:7])}...).")
    return sorted(found, key=lambda p: (str(p.parent).lower(), p.name.lower(), p.name))


def _same(a, b) -> bool:
    return bool(a) and bool(b) and os.path.normcase(os.path.abspath(str(a))) == os.path.normcase(os.path.abspath(str(b)))


def ordered(files: list[Path], order: str, mtimes: dict | None = None) -> list[Path]:
    if order not in ORDERS:
        fail("Choose the order of the pictures.")
    if order == NEWEST:
        def when(p):
            if mtimes is not None:
                return mtimes.get(p, 0)
            try:
                return p.stat().st_mtime
            except OSError:
                return 0
        return sorted(files, key=lambda p: (-when(p), p.name.lower()))
    return list(files)


def next_after(files: list[Path], current) -> int:
    """Index of the picture after the current wallpaper; the first one when the wallpaper is not in the list."""
    for i, p in enumerate(files):
        if _same(p, current):
            return (i + 1) % len(files)
    return 0


def new_round(files: list[Path], current, rng: random.Random) -> list[Path]:
    """A shuffled round where every picture comes once, never starting with the picture already showing."""
    deck = list(files)
    rng.shuffle(deck)
    if len(deck) > 1 and _same(deck[0], current):
        deck.append(deck.pop(0))
    return deck


class Chooser:
    """Picks pictures one after another for the chosen order. For shuffle it deals rounds of the whole folder."""

    def __init__(self, files: list[Path], order: str, current=None, rng: random.Random | None = None,
                 mtimes: dict | None = None):
        self.files = ordered(files, order, mtimes)
        self.order = order
        self.rng = rng or random.Random()
        self.deck: list[Path] = []
        self.pos = next_after(self.files, current) if order != SHUFFLE else 0
        self.current = current

    def next(self) -> Path:
        if self.order == SHUFFLE:
            if not self.deck:
                self.deck = new_round(self.files, self.current, self.rng)
            p = self.deck.pop(0)
        else:
            p = self.files[self.pos % len(self.files)]
            self.pos = (self.pos + 1) % len(self.files)
        self.current = p
        return p


def readable(path: Path) -> str:
    """'' when Pillow can read the picture's header and size, else why not."""
    from PIL import Image, UnidentifiedImageError

    try:
        with Image.open(path) as im:
            w, h = im.size
            im.verify()
    except Image.DecompressionBombError:
        return "too large to open safely"
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as e:
        return f"not a readable picture ({e.__class__.__name__})"
    if w < 1 or h < 1:
        return "has no pixels"
    return ""


def pick_readable(chooser: Chooser, tries: int = MAX_TRIES) -> tuple[Path, list[tuple[Path, str]]]:
    """The next picture that opens, and the broken ones skipped on the way."""
    skipped: list[tuple[Path, str]] = []
    for _ in range(min(tries, max(1, len(chooser.files)))):
        p = chooser.next()
        why = readable(p)
        if not why:
            return p, skipped
        skipped.append((p, why))
    fail("None of the pictures tried could be opened: " + "; ".join(f"{p.name}: {w}" for p, w in skipped[:5]))


def describe_change(path: Path | None, style_name: str, current, count: int = 0) -> str:
    """The confirmation question. path None: a shuffled pick from `count` pictures."""
    now = f" The wallpaper now is {Path(str(current)).name}." if current else ""
    what = path.name if path is not None else f"a random one of the {count} pictures"
    return (f"Change the desktop wallpaper to {what} ({style_name})?{now} It is remembered, so "
            f"'{RESTORE}' can bring it back while this app is open.")


def describe_rotation(count: int, folder, every: int, order: str, style_name: str) -> str:
    return (f"Change the desktop wallpaper every {every} minute{'s' if every != 1 else ''}, {order.lower()}, from "
            f"{count} picture{'s' if count != 1 else ''} in {folder} ({style_name}), while this window is open?")


def listing(files: list[Path], current, stats: WalkStats | None = None) -> Result:
    from PIL import Image

    rows, total = [], 0
    for i, p in enumerate(files, 1):
        try:
            st = p.stat()
            size = st.st_size
            total += size
            when = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
        except OSError:
            size, when = 0, "?"
        try:
            with Image.open(p) as im:
                dims = f"{im.width} × {im.height}"
        except Exception:
            dims = "cannot be read"
        rows.append([i, p.name, dims, human_size(size), when, "showing now" if _same(p, current) else ""])
    items = [("Pictures", str(len(files))), ("Total size", human_size(total)),
             ("Wallpaper now", Path(str(current)).name if current else "unknown")]
    note = ""
    if stats and (stats.links or stats.unreadable):
        note = (f"Left out: {stats.links} linked folder(s)/file(s) not followed, "
                f"{stats.unreadable} place(s) that could not be read.")
    return Result(items=items, columns=["#", "Picture", "Size (pixels)", "File size", "Modified", ""], rows=rows,
                  note=note)


def status(state: dict, now: datetime) -> Result:
    items = [("Rotating", "yes" if state.get("running") else "no")]
    if state.get("running"):
        items.append(("Every", f"{state['every']} minute{'s' if state['every'] != 1 else ''}"))
        nxt = state.get("next_at")
        if nxt:
            left = max(0, int((nxt - now).total_seconds() // 60))
            items.append(("Next change", f"{nxt:%H:%M} (in about {left} min)"))
    items.append(("Changed so far", str(state.get("count", 0))))
    if state.get("last"):
        items.append(("Last picture", Path(str(state["last"])).name))
    if state.get("before"):
        items.append(("Wallpaper from before", Path(str(state["before"][0])).name or "(none, a plain colour)"))
    if state.get("error"):
        items.append(("Last problem", state["error"]))
    return Result(items=items, columns=["Time", "Picture"], rows=[[t, n] for t, n in state.get("log", [])][::-1],
                  note="Newest first. The rotation stops when this window closes.")


def next_time(now: datetime, every: int) -> datetime:
    return now + timedelta(minutes=every)

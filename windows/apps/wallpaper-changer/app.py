"""Wallpaper Changer — set the next picture from a folder as the desktop wallpaper, or rotate them on a timer."""
import os
import threading
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.files import WalkStats
from smallapps_win.spec import Input, fail


def _pictures_folder() -> str:
    """The user's Pictures folder (also when OneDrive keeps it), else the home folder."""
    home = os.path.expanduser("~")
    for d in (os.path.join(home, "Pictures"), os.path.join(home, "OneDrive", "Pictures")):
        if os.path.isdir(d):
            return d
    return home

SPI_GETDESKWALLPAPER, SPI_SETDESKWALLPAPER = 0x0073, 0x0014
SPIF_UPDATEINIFILE, SPIF_SENDCHANGE = 0x01, 0x02
_state = {"running": False, "every": 0, "next_at": None, "count": 0, "last": None, "before": None, "error": "",
          "log": [], "stop": None, "thread": None}
_lock = threading.Lock()


def _windows():
    if os.name != "nt":
        fail("Wallpaper Changer changes the Windows desktop; it works on Windows only.")


def _spi():
    import ctypes

    f = ctypes.windll.user32.SystemParametersInfoW
    f.argtypes = [ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
    f.restype = ctypes.c_int
    return f


def _current():
    """(wallpaper path, WallpaperStyle, TileWallpaper) as Windows has them now."""
    import ctypes
    import winreg

    buf = ctypes.create_unicode_buffer(1024)
    _spi()(SPI_GETDESKWALLPAPER, len(buf), buf, 0)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop") as k:
            st = str(winreg.QueryValueEx(k, "WallpaperStyle")[0])
            tile = str(winreg.QueryValueEx(k, "TileWallpaper")[0])
    except OSError:
        st, tile = "10", "0"
    return buf.value, st, tile


def _set(path: str, style_values) -> None:
    import ctypes
    import winreg

    wall_style, tile = style_values
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop", 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "WallpaperStyle", 0, winreg.REG_SZ, wall_style)
            winreg.SetValueEx(k, "TileWallpaper", 0, winreg.REG_SZ, tile)
    except OSError as e:
        fail(f"Windows did not let the app change the picture position setting ({e.strerror or e}).")
    if not _spi()(SPI_SETDESKWALLPAPER, 0, ctypes.create_unicode_buffer(path), SPIF_UPDATEINIFILE | SPIF_SENDCHANGE):
        fail(f"Windows did not accept {Path(path).name} as the wallpaper (error {ctypes.GetLastError()}). "
             "A group policy set by your organisation may lock the wallpaper.")


def _remember_before():
    with _lock:
        if _state["before"] is None:
            _state["before"] = _current()


def _record(path: Path):
    with _lock:
        _state["count"] += 1
        _state["last"] = str(path)
        _state["log"] = (_state["log"] + [(datetime.now().strftime("%H:%M:%S"), path.name)])[-200:]


def _rotate(chooser, style_values, every, stop):
    while not stop.wait(every * 60):
        try:
            p, _ = core.pick_readable(chooser)
            _set(str(p), style_values)
            _record(p)
            with _lock:
                _state["error"] = ""
                _state["next_at"] = core.next_time(datetime.now(), every)
        except Exception as e:  # a picture deleted meanwhile, a locked setting...: keep going, show it in Status
            with _lock:
                _state["error"] = str(e)
                _state["next_at"] = core.next_time(datetime.now(), every)
    with _lock:
        if _state["stop"] is stop:
            _state.update(running=False, next_at=None, stop=None, thread=None)


def _stop():
    with _lock:
        stop = _state["stop"]
    if stop:
        stop.set()
        return True
    return False


def _setup(v, stats=None):
    files = core.pictures(v.get("folder"), bool(v.get("subfolders")), stats)
    return files, core.style(v.get("style"))


def confirm(v: dict):
    action = v.get("action")
    if action not in (core.NEXT, core.ROTATE, core.RESTORE) or os.name != "nt":
        return None
    if action == core.RESTORE:
        before = _state["before"]
        return (f"Put back the wallpaper from before ({Path(before[0]).name or 'a plain colour'})?" if before else None)
    files, _ = _setup(v)
    current = _current()[0]
    if action == core.ROTATE:
        return core.describe_rotation(len(files), v.get("folder"), core.minutes(v.get("minutes")), v.get("order"),
                                      v.get("style"))
    if v.get("order") == core.SHUFFLE:
        return core.describe_change(None, v.get("style"), current, len(files))
    p, _ = core.pick_readable(core.Chooser(files, v.get("order"), current))
    return core.describe_change(p, v.get("style"), current)


def compute(v: dict):
    action = v.get("action")
    if action not in core.ACTIONS:
        fail("Choose what to do.")
    if action == core.LIST:
        stats = WalkStats()
        files, _ = _setup(v, stats)
        cur = _current()[0] if os.name == "nt" else None
        return core.listing(core.ordered(files, v.get("order")), cur, stats)
    _windows()
    if action == core.STATUS:
        return core.status(dict(_state), datetime.now())
    if action == core.STOP:
        was = _stop()
        res = core.status(dict(_state, running=False), datetime.now())
        res.items.insert(0, ("Stopped", "yes" if was else "it was not rotating"))
        return res
    if action == core.RESTORE:
        before = _state["before"]
        if before is None:
            fail("This app has not changed the wallpaper since it was opened, so there is nothing to put back.")
        _stop()
        path, wall_style, tile = before
        _set(path, (wall_style, tile))
        return core.Result(items=[("Put back", Path(path).name or "a plain colour (no picture)"),
                                  ("Rotation", "stopped")])
    files, style_values = _setup(v)
    current = _current()[0]
    chooser = core.Chooser(files, v.get("order"), current)
    every = core.minutes(v.get("minutes")) if action == core.ROTATE else None
    _remember_before()
    p, skipped = core.pick_readable(chooser)
    _set(str(p), style_values)
    _record(p)
    items = [("Wallpaper now", p.name), ("Folder", str(p.parent)), ("Fit", v.get("style")),
             ("Pictures in the folder", str(len(files)))]
    if skipped:
        items.append(("Skipped", "; ".join(f"{s.name} ({why})" for s, why in skipped)))
    if action == core.ROTATE:
        _stop()
        stop = threading.Event()
        t = threading.Thread(target=_rotate, args=(chooser, style_values, every, stop), daemon=True)
        with _lock:
            _state.update(running=True, every=every, next_at=core.next_time(datetime.now(), every), stop=stop,
                          thread=t, error="")
        t.start()
        items.append(("Next change", f"in {every} minute{'s' if every != 1 else ''}"))
        return core.Result(items=items, note="Keep this window open (you can minimise it); closing it stops the "
                                             "rotation and leaves the last picture as the wallpaper.")
    return core.Result(items=items)


SPEC = {
    "slug": "wallpaper-changer",
    "name": "Wallpaper Changer",
    "tagline": "Rotate desktop wallpapers from a folder",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.NEXT, options=core.ACTIONS),
        Input("folder", "Folder of pictures", "folder", value=_pictures_folder()),
        Input("subfolders", "Include subfolders", "check", value=False),
        Input("order", "Order", "select", value=core.BY_NAME, options=core.ORDERS),
        Input("minutes", "Change every (minutes)", "number", value="30", help="1 to 1440 (a day)"),
        Input("style", "Fit", "select", value="Fill", options=list(core.STYLES),
              help="Fill crops to cover the screen; Fit shows the whole picture with bars"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

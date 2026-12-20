"""Display Resolution Switcher — list the modes a display offers and switch quickly, with an automatic way back."""
import ctypes
import os
import threading

import core
from smallapps_win.spec import Input, fail

_trial = {"timer": None, "device": None, "before": None, "after": None}
_lock = threading.Lock()


def _user32():
    if os.name != "nt":
        fail("Display Resolution Switcher changes Windows display settings; it works on Windows only.")
    u = ctypes.windll.user32
    u.EnumDisplayDevicesW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.POINTER(core.DISPLAY_DEVICEW),
                                      ctypes.c_uint32]
    u.EnumDisplaySettingsW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.POINTER(core.DEVMODEW)]
    u.ChangeDisplaySettingsExW.argtypes = [ctypes.c_wchar_p, ctypes.POINTER(core.DEVMODEW), ctypes.c_void_p,
                                           ctypes.c_uint32, ctypes.c_void_p]
    u.ChangeDisplaySettingsExW.restype = ctypes.c_long
    return u


def _displays(u):
    out, i = [], 0
    while True:
        dd = core.DISPLAY_DEVICEW()
        dd.cb = ctypes.sizeof(dd)
        if not u.EnumDisplayDevicesW(None, i, ctypes.byref(dd), 0):
            break
        if dd.StateFlags & core.DISPLAY_DEVICE_ATTACHED_TO_DESKTOP:
            dev = core.wstr(dd.DeviceName)
            mon = core.DISPLAY_DEVICEW()       # the monitor's own name ("Generic PnP Monitor", "DELL P2419H")
            mon.cb = ctypes.sizeof(mon)
            name = core.wstr(dd.DeviceString)
            if u.EnumDisplayDevicesW(dev, 0, ctypes.byref(mon), 0) and core.wstr(mon.DeviceString):
                name = core.wstr(mon.DeviceString)
            out.append({"device": dev, "name": name or dev,
                        "primary": bool(dd.StateFlags & core.DISPLAY_DEVICE_PRIMARY_DEVICE)})
        i += 1
    return out


def _all_modes(u, device):
    raw, devmodes, i = [], {}, 0
    while True:
        dm = core.new_devmode()
        if not u.EnumDisplaySettingsW(device, i, ctypes.byref(dm)):
            break
        i += 1
        if dm.dmDisplayFlags & core.DM_INTERLACED:   # old TV modes (1080i): flicker, never the right choice
            continue
        m = core.mode_of(dm)
        raw.append(m)
        devmodes.setdefault(m, dm)
    cur = core.new_devmode()
    if not u.EnumDisplaySettingsW(device, core.ENUM_CURRENT_SETTINGS, ctypes.byref(cur)):
        fail("Windows did not give the current display mode.")
    return raw, devmodes, cur


def _apply(u, device, dm, flags):
    dm.dmFields = core.DM_PELSWIDTH | core.DM_PELSHEIGHT | core.DM_BITSPERPEL | core.DM_DISPLAYFREQUENCY
    return u.ChangeDisplaySettingsExW(device, ctypes.byref(dm), None, flags, None)


def _go_back():
    with _lock:
        t, device, before = _trial["timer"], _trial["device"], _trial["before"]
        _trial.update(timer=None, device=None, before=None, after=None)
    if t is not None:
        t.cancel()
    if before is None:
        return None
    return _apply(_user32(), device, before, 0)


def _setup(v):
    u = _user32()
    displays = _displays(u)
    chosen = core.pick_display(displays, v.get("display"))
    raw, devmodes, cur = _all_modes(u, chosen["device"])
    return u, displays, chosen, raw, devmodes, cur


def confirm(v: dict):
    if v.get("action") != core.CHANGE or os.name != "nt":
        return None
    w, h, hz = core.parse_mode(v.get("mode"))
    back = core.seconds(v.get("seconds"))
    _, _, chosen, raw, _, cur = _setup(v)
    core.check_orientation(cur.dmDisplayOrientation)
    target = core.choose(core.modes(raw), w, h, hz, core.mode_of(cur))
    return core.describe(chosen, core.mode_of(cur), target, back)


def compute(v: dict):
    action = v.get("action")
    if action not in core.ACTIONS:
        fail("Choose what to do.")
    if action == core.CHANGE:
        w, h, hz = core.parse_mode(v.get("mode"))
        back = core.seconds(v.get("seconds"))
    u, displays, chosen, raw, devmodes, cur = _setup(v)
    current = core.mode_of(cur)
    available = core.modes(raw)
    if action == core.LIST:
        return core.listing(displays, chosen, available, current)
    if action == core.BACK:
        code = _go_back()
        if code is None:
            fail("There is no change waiting to be kept or undone.")
        return core.Result(items=[("Went back", core.change_message(code))])
    if action == core.KEEP:
        with _lock:
            t, device, after = _trial["timer"], _trial["device"], _trial["after"]
            if t is None:
                fail("There is no change waiting to be kept (it may already have gone back).")
            t.cancel()
            _trial.update(timer=None, device=None, before=None, after=None)
        code = _apply(u, device, after, core.CDS_UPDATEREGISTRY)
        if code != 0:
            fail("The new resolution stays for now but could not be saved: " + core.change_message(code) + ".")
        w0, h0, _, hz0 = core.mode_of(after)
        return core.Result(items=[("Kept", f"{w0} x {h0} at {hz0} Hz"), ("Saved", "yes, it stays after a restart")])
    core.check_orientation(cur.dmDisplayOrientation)
    target = core.choose(available, w, h, hz, current)
    if (target[0], target[1], target[2]) == (current[0], current[1], current[3]):
        return core.Result(items=[("Nothing to change", f"{chosen['name']} is already {w} x {h} at {target[2]} Hz")])
    _go_back()                                  # an earlier trial is undone first
    raw_key = (target[0], target[1], core.deepest_bits(raw, *target), target[2])
    dm = devmodes.get(raw_key)
    if dm is None:
        fail("That mode disappeared from the driver's list. Run List resolutions again.")
    code = _apply(u, chosen["device"], dm, core.CDS_TEST)
    if code != 0:
        fail(f"Windows tested the mode and said: {core.change_message(code)}. Nothing was changed.")
    before = core.new_devmode()
    ctypes.memmove(ctypes.byref(before), ctypes.byref(cur), ctypes.sizeof(cur))
    code = _apply(u, chosen["device"], dm, 0)  # this session only, not saved yet
    if code != 0:
        fail(f"The resolution was not changed: {core.change_message(code)}.")
    t = threading.Timer(back, _go_back)
    t.daemon = True
    with _lock:
        _trial.update(timer=t, device=chosen["device"], before=before, after=dm)
    t.start()
    return core.Result(items=[("Changed to", f"{target[0]} x {target[1]} at {target[2]} Hz"),
                              ("Was", f"{current[0]} x {current[1]} at {current[3]} Hz"),
                              ("Goes back", f"in {back} seconds unless you choose '{core.KEEP}' and press Go")],
                       note="Not saved yet: like Windows' own Display settings, it goes back by itself if you do "
                            "nothing, so a blank screen fixes itself.")


SPEC = {
    "slug": "display-resolution-switcher",
    "name": "Display Resolution Switcher",
    "tagline": "Change resolution quickly",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.LIST, options=core.ACTIONS),
        Input("mode", "New resolution", value="1920x1080", help="e.g. 1920x1080, or 1920x1080 @ 60 for a refresh rate"),
        Input("display", "Display", help="Empty = main display; or its number or name from List resolutions"),
        Input("seconds", "Go back after (seconds)", "number", value="15", help="5 to 120"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

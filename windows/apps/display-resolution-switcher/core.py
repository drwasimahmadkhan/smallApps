"""Display Resolution Switcher core: read the display modes Windows lists, pick the one asked for, and describe
the change. Also the exact Windows structures (DEVMODEW, DISPLAY_DEVICEW), so their layout is tested anywhere.

app.py calls EnumDisplayDevicesW / EnumDisplaySettingsW to list modes and ChangeDisplaySettingsExW to switch.
A change is first tested (CDS_TEST), then made for this session only; like Windows' own Display settings it
goes back by itself after a few seconds unless "Keep" is chosen, which then saves it (CDS_UPDATEREGISTRY).
Only modes the graphics driver lists can be chosen, so the screen is never sent a mode it does not offer.
"""
from __future__ import annotations

import ctypes
import math
import re

from smallapps_win.spec import Result, fail, number

LIST, CHANGE, KEEP, BACK = ("List resolutions", "Change resolution (goes back unless kept)",
                            "Keep the new resolution", "Go back now")
ACTIONS = [LIST, CHANGE, KEEP, BACK]
MAX_SIDE = 16384
# ChangeDisplaySettingsEx flags and DEVMODE field bits
CDS_UPDATEREGISTRY, CDS_TEST = 0x00000001, 0x00000002
DM_BITSPERPEL, DM_PELSWIDTH, DM_PELSHEIGHT, DM_DISPLAYFREQUENCY = 0x00040000, 0x00080000, 0x00100000, 0x00400000
ENUM_CURRENT_SETTINGS = 0xFFFFFFFF
DISPLAY_DEVICE_ATTACHED_TO_DESKTOP, DISPLAY_DEVICE_PRIMARY_DEVICE = 0x1, 0x4
DISP_CHANGE = {
    0: "changed",
    1: "Windows needs a restart for this mode",
    -1: "the graphics driver could not set this mode",
    -2: "this display does not support that mode",
    -3: "Windows could not save the setting (registry)",
    -4: "Windows refused the request (bad flags)",
    -5: "Windows refused the request (bad settings)",
    -6: "Windows refused: this PC's displays are set up as one combined display",
}
COMMON_RATIOS = {"16:9": 16 / 9, "16:10": 16 / 10, "4:3": 4 / 3, "5:4": 5 / 4, "3:2": 3 / 2, "21:9": 64 / 27,
                 "32:9": 32 / 9, "1:1": 1.0}

WCHAR32 = ctypes.c_uint16 * 32
WCHAR128 = ctypes.c_uint16 * 128


class DEVMODEW(ctypes.Structure):
    """wingdi.h DEVMODEW, display form of the union (220 bytes). Names are UTF-16 code units so the layout is
    the same on every system (ctypes' c_wchar is 4 bytes outside Windows)."""
    _fields_ = [("dmDeviceName", WCHAR32), ("dmSpecVersion", ctypes.c_uint16), ("dmDriverVersion", ctypes.c_uint16),
                ("dmSize", ctypes.c_uint16), ("dmDriverExtra", ctypes.c_uint16), ("dmFields", ctypes.c_uint32),
                ("dmPositionX", ctypes.c_int32), ("dmPositionY", ctypes.c_int32),
                ("dmDisplayOrientation", ctypes.c_uint32), ("dmDisplayFixedOutput", ctypes.c_uint32),
                ("dmColor", ctypes.c_int16), ("dmDuplex", ctypes.c_int16), ("dmYResolution", ctypes.c_int16),
                ("dmTTOption", ctypes.c_int16), ("dmCollate", ctypes.c_int16), ("dmFormName", WCHAR32),
                ("dmLogPixels", ctypes.c_uint16), ("dmBitsPerPel", ctypes.c_uint32), ("dmPelsWidth", ctypes.c_uint32),
                ("dmPelsHeight", ctypes.c_uint32), ("dmDisplayFlags", ctypes.c_uint32),
                ("dmDisplayFrequency", ctypes.c_uint32), ("dmICMMethod", ctypes.c_uint32),
                ("dmICMIntent", ctypes.c_uint32), ("dmMediaType", ctypes.c_uint32), ("dmDitherType", ctypes.c_uint32),
                ("dmReserved1", ctypes.c_uint32), ("dmReserved2", ctypes.c_uint32),
                ("dmPanningWidth", ctypes.c_uint32), ("dmPanningHeight", ctypes.c_uint32)]


class DISPLAY_DEVICEW(ctypes.Structure):
    """wingdi.h DISPLAY_DEVICEW (840 bytes)."""
    _fields_ = [("cb", ctypes.c_uint32), ("DeviceName", WCHAR32), ("DeviceString", WCHAR128),
                ("StateFlags", ctypes.c_uint32), ("DeviceID", WCHAR128), ("DeviceKey", WCHAR128)]


def new_devmode() -> DEVMODEW:
    dm = DEVMODEW()
    dm.dmSize = ctypes.sizeof(DEVMODEW)
    return dm


def wstr(arr) -> str:
    """A fixed WCHAR array -> text up to the first NUL."""
    units = list(arr)
    if 0 in units:
        units = units[:units.index(0)]
    return b"".join(u.to_bytes(2, "little") for u in units).decode("utf-16-le", errors="replace")


def mode_of(dm: DEVMODEW) -> tuple[int, int, int, int]:
    """(width, height, colour bits, refresh Hz)."""
    return int(dm.dmPelsWidth), int(dm.dmPelsHeight), int(dm.dmBitsPerPel), int(dm.dmDisplayFrequency)


def ratio(w: int, h: int) -> str:
    """'16:9' for 1920 x 1080; '≈16:9' for 1366 x 768 (683:384, close to 16:9); else the exact ratio."""
    g = math.gcd(w, h) or 1
    exact = f"{w // g}:{h // g}"
    if exact in COMMON_RATIOS:
        return exact
    r = w / h
    name, val = min(COMMON_RATIOS.items(), key=lambda kv: abs(kv[1] - r))
    return f"≈{name}" if abs(val - r) / val < 0.015 else exact


def parse_mode(text) -> tuple[int, int, int | None]:
    """'1920x1080', '1920 × 1080 @ 60', '1366x768 59Hz' -> (width, height, refresh or None)."""
    t = str(text or "").strip().lower()
    if not t:
        fail("Type the resolution, e.g. 1920x1080 or 1920x1080 @ 60.")
    m = re.fullmatch(r"(\d{2,5})\s*[x×*]\s*(\d{2,5})(?:\s*(?:@|,|\s)\s*(\d{2,3})\s*(?:hz)?)?", t)
    if not m:
        fail(f'"{text}" is not a resolution. Type it like 1920x1080 or 1920x1080 @ 60.')
    w = int(number(m[1], "Width", integer=True, minimum=320, maximum=MAX_SIDE))
    h = int(number(m[2], "Height", integer=True, minimum=200, maximum=MAX_SIDE))
    hz = int(number(m[3], "Refresh rate", integer=True, minimum=20, maximum=600)) if m[3] else None
    return w, h, hz


def seconds(value) -> int:
    return int(number(value, "Go back after (seconds)", integer=True, minimum=5, maximum=120))


def modes(raw: list[tuple[int, int, int, int]]) -> list[tuple[int, int, int]]:
    """Distinct (width, height, Hz), biggest first, each refresh rate once. Only the deepest colour depth
    Windows lists for a size and rate is kept (8- and 16-bit modes are left from old drivers)."""
    best: dict[tuple[int, int, int], int] = {}
    for w, h, bits, hz in raw:
        if w > 0 and h > 0:
            best[(w, h, hz)] = max(bits, best.get((w, h, hz), 0))
    return sorted(best, key=lambda m: (-m[0] * m[1], -m[0], -m[2]))


def deepest_bits(raw, w: int, h: int, hz: int) -> int:
    return max((b for (rw, rh, b, rhz) in raw if (rw, rh, rhz) == (w, h, hz)), default=32)


def choose(available: list[tuple[int, int, int]], w: int, h: int, hz: int | None,
           current: tuple[int, int, int, int]) -> tuple[int, int, int]:
    """The listed mode to switch to. Without a refresh rate: the current rate if that size has it, else the
    highest rate for that size."""
    same = [m for m in available if m[0] == w and m[1] == h]
    if not same:
        near = sorted({(m[0], m[1]) for m in available}, key=lambda s: abs(s[0] * s[1] - w * h))[:5]
        fail(f"This display does not offer {w}x{h}. Nearest it offers: " + ", ".join(f"{a}x{b}" for a, b in near) + ".")
    if hz is None:
        cur_hz = current[3]
        return next((m for m in same if m[2] == cur_hz), max(same, key=lambda m: m[2]))
    m = next((m for m in same if m[2] == hz), None)
    if m is None:
        fail(f"{w}x{h} is offered at {', '.join(str(x[2]) + ' Hz' for x in same)}, not {hz} Hz.")
    return m


DM_INTERLACED = 0x2
ORIENTATIONS = {0: "landscape", 1: "portrait (turned 90°)", 2: "landscape (flipped)", 3: "portrait (turned 270°)"}


def check_orientation(orientation: int) -> None:
    """Only landscape displays are changed: a mode from the driver's list is in landscape form, and sending it to a
    portrait-turned display could turn it back or fail."""
    if orientation in (1, 3):
        fail(f"This display is turned to {ORIENTATIONS[orientation]}. Change its resolution in Windows Settings > "
             "System > Display, which handles turned screens.")


def change_message(code: int) -> str:
    return DISP_CHANGE.get(code, f"Windows answered with code {code}")


def pick_display(displays: list[dict], value) -> dict:
    """displays: [{'device': '\\\\.\\DISPLAY1', 'name': ..., 'primary': bool}]; value: '' (main), a number or a name."""
    if not displays:
        fail("Windows did not list any display attached to the desktop.")
    t = str(value or "").strip()
    if not t or t.lower() in ("main", "main display", "primary"):
        return next((d for d in displays if d["primary"]), displays[0])
    if t.isdigit():
        n = int(t)
        if not 1 <= n <= len(displays):
            fail(f"There is no display {n}; this PC has {len(displays)} (see List resolutions).")
        return displays[n - 1]
    hits = [d for d in displays if t.lower() in (d["device"] + " " + d["name"]).lower()]
    if len(hits) != 1:
        fail(f'"{t}" does not name exactly one display. Use its number from the list, or leave it empty for the '
             "main display.")
    return hits[0]


def listing(displays: list[dict], chosen: dict, available: list[tuple[int, int, int]],
            current: tuple[int, int, int, int]) -> Result:
    cw, ch, _, chz = current
    rows = [[f"{w} x {h}", ratio(w, h), f"{hz} Hz", "in use" if (w, h, hz) == (cw, ch, chz) else ""]
            for w, h, hz in available]
    items = [("Now", f"{cw} x {ch} at {chz} Hz"), ("Display", f"{chosen['name']} ({chosen['device']})"),
             ("Modes offered", str(len(available)))]
    if len(displays) > 1:
        items.append(("All displays", "; ".join(f"{i}: {d['name']}{' (main)' if d['primary'] else ''}"
                                                for i, d in enumerate(displays, 1))))
    return Result(items=items, columns=["Resolution", "Shape", "Refresh", ""], rows=rows,
                  note="The biggest resolution is usually the screen's own (sharpest). Others are scaled and look softer.")


def describe(chosen: dict, current: tuple[int, int, int, int], target: tuple[int, int, int], back_after: int) -> str:
    cw, ch, _, chz = current
    w, h, hz = target
    return (f"Change {chosen['name']} from {cw} x {ch} at {chz} Hz to {w} x {h} at {hz} Hz? If the screen goes "
            f"blank or looks wrong, wait: it goes back by itself after {back_after} seconds unless you choose "
            f"'{KEEP}'.")

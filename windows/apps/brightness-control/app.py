"""Brightness Control — see and change screen brightness: built-in screens through WMI, monitors through DDC/CI."""
import base64
import os
import subprocess

import core
from smallapps_win.spec import Input, fail


def _windows():
    if os.name != "nt":
        fail("Brightness Control changes Windows screens; it works on Windows only.")


def _powershell(script, timeout=30):
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    try:
        done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                              capture_output=True, timeout=timeout,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        return 1, f"Windows PowerShell did not answer within {timeout} seconds"
    except OSError as e:
        return 1, f"Windows PowerShell could not run ({e})"
    out = (done.stdout or b"").decode("utf-8", errors="replace")
    err = (done.stderr or b"").decode("utf-8", errors="replace").strip()
    return done.returncode, out if done.returncode == 0 else (err or out)


# ---------- external monitors: DDC/CI ----------

def _ddc_monitors():
    """[(description, handle)] for every physical monitor; call _ddc_release with the arrays afterwards."""
    import ctypes
    from ctypes import wintypes

    class PHYSICAL_MONITOR(ctypes.Structure):
        _fields_ = [("hPhysicalMonitor", wintypes.HANDLE), ("szPhysicalMonitorDescription", wintypes.WCHAR * 128)]

    u, dx = ctypes.windll.user32, ctypes.windll.dxva2
    dx.GetNumberOfPhysicalMonitorsFromHMONITOR.argtypes = [wintypes.HMONITOR, ctypes.POINTER(wintypes.DWORD)]
    dx.GetPhysicalMonitorsFromHMONITOR.argtypes = [wintypes.HMONITOR, wintypes.DWORD, ctypes.c_void_p]
    dx.GetMonitorBrightness.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.DWORD)] * 3
    dx.SetMonitorBrightness.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    dx.DestroyPhysicalMonitors.argtypes = [wintypes.DWORD, ctypes.c_void_p]
    handles = []
    proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT),
                                   wintypes.LPARAM)

    def each(hmon, _hdc, _rect, _lp):
        n = wintypes.DWORD()
        if dx.GetNumberOfPhysicalMonitorsFromHMONITOR(hmon, ctypes.byref(n)) and n.value:
            arr = (PHYSICAL_MONITOR * n.value)()
            if dx.GetPhysicalMonitorsFromHMONITOR(hmon, n.value, arr):
                handles.append(arr)
        return True

    u.EnumDisplayMonitors(None, None, proc_type(each), 0)
    return dx, handles


def _ddc_rows(action, amount):
    import ctypes
    from ctypes import wintypes

    rows = []
    try:
        dx, arrays = _ddc_monitors()
    except (AttributeError, OSError):
        return rows
    try:
        for arr in arrays:
            for i, m in enumerate(arr, 1):
                name = (m.szPhysicalMonitorDescription or "Monitor").strip() or "Monitor"
                lo, cur, hi = wintypes.DWORD(), wintypes.DWORD(), wintypes.DWORD()
                if not dx.GetMonitorBrightness(m.hPhysicalMonitor, ctypes.byref(lo), ctypes.byref(cur), ctypes.byref(hi)):
                    continue          # no DDC/CI (often the laptop's own panel, which WMI handles)
                before = core.to_percent(cur.value, lo.value, hi.value)
                row = {"name": name, "kind": "DDC/CI", "before": before, "after": None, "status": "read"}
                if action != core.SHOW:
                    target = core.new_level(before, action, amount)
                    if dx.SetMonitorBrightness(m.hPhysicalMonitor, core.from_percent(target, lo.value, hi.value)):
                        row.update(after=target, status="changed")
                    else:
                        row["status"] = "the monitor refused (switch on DDC/CI in its menu)"
                rows.append(row)
    finally:
        for arr in arrays:
            dx.DestroyPhysicalMonitors(len(arr), arr)
    return rows


# ---------- built-in screens: WMI ----------

def _wmi_rows(action, amount):
    code, out = _powershell(core.READ_SCRIPT)
    screens = core.parse_wmi(out) if code == 0 else []
    rows = []
    for s in screens:
        row = {"name": core.friendly_name(s["name"]), "kind": "Windows (WMI)", "before": s["current"], "after": None,
               "status": "read"}
        if action != core.SHOW:
            target = core.snap(core.new_level(s["current"], action, amount), s["levels"])
            c, msg = _powershell(core.set_script(target))
            if c == 0:
                row.update(after=target, status="changed")
            else:
                row["status"] = "Windows refused: " + (msg.splitlines()[0] if msg else f"code {c}")
        rows.append(row)
    return rows


def confirm(v: dict):
    action, amount = core.wanted(v)
    if action == core.SHOW:
        return None
    if action == core.SET and amount < core.LOW:
        return core.describe(action, amount, v.get("which", core.ALL))
    return core.describe(action, amount, v.get("which", core.ALL)) if v.get("ask") else None


def compute(v: dict):
    action, amount = core.wanted(v)
    _windows()
    which = v.get("which", core.ALL)
    rows = []
    if which in (core.ALL, core.BUILT_IN):
        rows += _wmi_rows(action, amount)
    if which in (core.ALL, core.EXTERNAL):
        rows += _ddc_rows(action, amount)
    return core.table(rows, action)


SPEC = {
    "slug": "brightness-control",
    "name": "Brightness Control",
    "tagline": "Adjust screen brightness quickly",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.SHOW, options=core.ACTIONS),
        Input("preset", "Preset", "select", value=next(iter(core.PRESETS)), options=list(core.PRESETS),
              help="For 'Set to a level'"),
        Input("level", "Level (%)", "number", value="60", help="0 to 100, when no preset is chosen"),
        Input("step", "Step (%)", "number", value="10", help="For brighter or dimmer: 1 to 100"),
        Input("which", "Screens", "select", value=core.ALL, options=core.WHICH),
        Input("ask", "Ask before changing", "check", value=True,
              help=f"Levels under {core.LOW}% are always asked about first"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

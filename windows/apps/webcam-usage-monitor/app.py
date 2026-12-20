"""Webcam Usage Monitor — which apps used the camera or microphone, when, and whether one is using it now."""
import os
from datetime import datetime, timezone

import core
from smallapps_win.spec import Input, fail

STORE_KEY = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore"


def _values(wr, key):
    out, i = {}, 0
    while True:
        try:
            name, data, _kind = wr.EnumValue(key, i)
        except OSError:
            return out
        out[name] = data
        i += 1


def _subkeys(wr, key):
    out, i = [], 0
    while True:
        try:
            out.append(wr.EnumKey(key, i))
        except OSError:
            return out
        i += 1


def read_records():
    """Every app record under the camera and microphone consent stores, of this user and of the PC."""
    if os.name != "nt":
        fail("Webcam Usage Monitor reads Windows' own camera records; it works on Windows only.")
    import winreg as wr

    records = []
    for scope, hive in ((core.THIS_USER, wr.HKEY_CURRENT_USER), (core.WHOLE_PC, wr.HKEY_LOCAL_MACHINE)):
        for store in core.STORE_NAMES:
            path = STORE_KEY + "\\" + store
            try:
                root = wr.OpenKey(hive, path, 0, wr.KEY_READ | wr.KEY_WOW64_64KEY)
            except OSError:
                continue
            with root:
                records.append({"store": store, "scope": scope, "key": "", "values": _values(wr, root)})
                for sub in _subkeys(wr, root):
                    try:
                        with wr.OpenKey(root, sub) as k:
                            records.append({"store": store, "scope": scope, "key": sub, "values": _values(wr, k)})
                            if sub.lower() == "nonpackaged":
                                for exe in _subkeys(wr, k):
                                    try:
                                        with wr.OpenKey(k, exe) as e:
                                            records.append({"store": store, "scope": scope,
                                                            "key": sub + "\\" + exe, "values": _values(wr, e)})
                                    except OSError:
                                        continue
                    except OSError:
                        continue
    return records


def compute(v: dict):
    return core.run(v, read_records(), datetime.now(timezone.utc), lambda d: d.astimezone())


SPEC = {
    "slug": "webcam-usage-monitor",
    "name": "Webcam Usage Monitor",
    "tagline": "See which app used the camera",
    "button": "Check",
    "inputs": [
        Input("device", "Device", "select", value=core.CAMERA, options=core.DEVICES),
        Input("days", "Only uses in the last (days)", "number", value="0", help="0 = everything Windows recorded"),
        Input("search", "Only apps whose name or path contains", help="e.g. zoom, chrome, teams"),
        Input("never_used", "Also list apps that have permission but never used it", "check", value=False),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

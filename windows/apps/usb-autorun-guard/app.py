"""USB Autorun Guard — check USB drives for autorun.inf files and shortcut-virus tricks, and neutralise them."""
import os

import core
from smallapps_win.spec import Input, fail

DRIVE_REMOVABLE = 2
SETTABLE = 0x1 | 0x2 | 0x4 | 0x20 | 0x100 | 0x1000 | 0x2000   # attributes SetFileAttributesW accepts
FILE_ATTRIBUTE_NORMAL = 0x80


def _need_windows():
    if os.name != "nt":
        fail("USB Autorun Guard checks Windows drives; it works on Windows only.")


class WindowsTools:
    @staticmethod
    def usb_drives():
        _need_windows()
        import ctypes
        k32 = ctypes.windll.kernel32
        mask = k32.GetLogicalDrives()
        out = []
        for i in range(26):
            if mask & (1 << i):
                root = f"{chr(65 + i)}:\\"
                if k32.GetDriveTypeW(ctypes.c_wchar_p(root)) == DRIVE_REMOVABLE and os.path.isdir(root):
                    out.append(root)
        return out

    @staticmethod
    def attrs(path):
        try:
            return getattr(os.stat(path, follow_symlinks=False), "st_file_attributes", 0)
        except OSError:
            return 0

    @staticmethod
    def set_attrs(path, value):
        _need_windows()
        import ctypes
        value &= SETTABLE
        ok = ctypes.windll.kernel32.SetFileAttributesW(ctypes.c_wchar_p(str(path)), value or FILE_ATTRIBUTE_NORMAL)
        return "" if ok else (ctypes.WinError().strerror or "Windows refused the change")

    @staticmethod
    def autorun_policy():
        import winreg as wr
        value = None
        for hive in (wr.HKEY_LOCAL_MACHINE, wr.HKEY_CURRENT_USER):
            try:
                with wr.OpenKey(hive, r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer") as k:
                    n = wr.QueryValueEx(k, "NoDriveTypeAutoRun")[0]
                    if isinstance(n, int):
                        value = (value or 0) | n
            except OSError:
                pass
        try:
            with wr.OpenKey(wr.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\AutoplayHandlers") as k:
                off = wr.QueryValueEx(k, "DisableAutoplay")[0] == 1
        except FileNotFoundError:
            off = False
        except OSError:
            off = None
        return core.policy_text(value, off)


def confirm(v: dict):
    if (v.get("action") or core.CHECK) == core.CHECK:
        return None
    places = core.roots(v, WindowsTools.usb_drives() if (v.get("where") or core.ALL_USB) == core.ALL_USB else [])
    found = []
    for r in places:
        found += core.scan_root(r, WindowsTools.attrs)[0]
    return core.describe(core.plan(found, v.get("action")))


def compute(v: dict):
    _need_windows()
    return core.run(v, WindowsTools)


SPEC = {
    "slug": "usb-autorun-guard",
    "name": "USB Autorun Guard",
    "tagline": "Warn about autorun files on USB drives",
    "button": "Check",
    "inputs": [
        Input("where", "Check", "select", value=core.ALL_USB, options=core.WHERE,
              help="USB hard disks count as fixed drives: choose them as a drive"),
        Input("folder", "Drive or folder", "folder", help="Only for 'A drive or folder I choose', e.g. E:\\"),
        Input("action", "Then", "select", value=core.CHECK, options=core.ACTIONS,
              help="Fixes only rename autorun.inf and unhide folders; nothing is deleted"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

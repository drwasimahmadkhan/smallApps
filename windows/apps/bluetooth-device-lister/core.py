"""Bluetooth Device Lister core: the Bluetooth devices paired with this PC, one row per device, with its address,
kind, Windows' status and (where Windows recorded it) when it was last connected.

Windows keeps several Plug and Play entries for each paired device: one for the device and one per service it
offers (audio, hands-free, keyboard, file transfer...). PowerShell's Get-PnpDevice lists them (as JSON):
  BTHENUM\\DEV_001A7DDA7113\\...                                  a classic (BR/EDR) device
  BTHENUM\\{0000110b-...-00805f9b34fb}_LOCALMFG&0002\\7&..&0&001A7DDA7113_C00000000   one of its services
  BTHLE\\DEV_E1234567890A\\...                                    a Bluetooth Low Energy device
  BTHLEDEVICE\\{00001812-...}_DEV_VID&02046D_PID&B023_REV&0007_E1234567890A\\...       one of its services
The 12 hex digits outside the {GUID} are the device's Bluetooth address, which ties the entries together.
The PC's own adapter has Class "Bluetooth" and a USB or PCI id. Last-connected times come from
HKLM\\SYSTEM\\CurrentControlSet\\Services\\BTHPORT\\Parameters\\Devices\\<address> (values LastConnected and
LastSeen, Windows FILETIME), which exist for classic devices on Windows 10 and 11.
Status is what Windows reports: OK means the device's driver is loaded; some headsets stay OK while switched off.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from smallapps_win.spec import Result, fail

ALL, NOW, NOT_NOW, PROBLEM = "All paired devices", "Ready now", "Not connected", "With a problem"
SHOWS = [ALL, NOW, NOT_NOW, PROBLEM]
DEVICE_BUSES = ("BTHENUM", "BTHLE", "BTHLEDEVICE", "BTHHFENUM", "BTHMODEM")
GUID = re.compile(r"\{[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}\}")
ADDRESS = re.compile(r"(?<![0-9A-Fa-f])([0-9A-Fa-f]{12})(?![0-9A-Fa-f])")
# Service entries whose names say nothing about the device itself.
GENERIC = re.compile(r"(generic attribute|generic access|device identification|device information|"
                     r"avrcp transport|audio gateway|hands-?free audio gateway|service|profile|"
                     r"bluetooth le device|bluetooth device \(rfcomm|personal area network|enumerator)",
                     re.IGNORECASE)
KIND_BY_CLASS = [({"audioendpoint", "media"}, "Audio (headphones, speaker)"),
                 ({"keyboard"}, "Keyboard"), ({"mouse"}, "Mouse or touchpad"),
                 ({"hidclass"}, "Input device (keyboard, mouse, pen or controller)"),
                 ({"ports"}, "Serial port (COM)"), ({"modem"}, "Phone or modem"),
                 ({"image", "camera"}, "Camera")]
EPOCH_1601 = datetime(1601, 1, 1, tzinfo=timezone.utc)
MAX_SEARCH = 200


@dataclass
class Entry:
    name: str
    cls: str
    status: str
    present: bool
    instance: str

    @property
    def bus(self) -> str:
        return self.instance.split("\\", 1)[0].upper()


@dataclass
class Device:
    address: str
    entries: list[Entry] = field(default_factory=list)
    reg_name: str = ""
    last_connected: datetime | None = None

    @property
    def low_energy(self) -> bool:
        return any(e.bus in ("BTHLE", "BTHLEDEVICE") for e in self.entries)

    @property
    def main(self) -> Entry | None:
        return next((e for e in self.entries if re.match(r"BTH(LE|ENUM)\\DEV_", e.instance, re.IGNORECASE)), None)

    @property
    def name(self) -> str:
        m = self.main
        if m and m.name:
            return m.name
        if self.reg_name:
            return self.reg_name
        names = Counter(e.name for e in self.entries if e.name and not GENERIC.search(e.name))
        if names:
            return names.most_common(1)[0][0]
        return next((e.name for e in self.entries if e.name), "(no name)")

    @property
    def kind(self) -> str:
        classes = {e.cls.lower() for e in self.entries}
        for wanted, label in KIND_BY_CLASS:
            if classes & wanted:
                return label
        return "Other"

    @property
    def state(self) -> str:
        es = [self.main] if self.main else self.entries
        if any(e.status.upper() in ("ERROR", "DEGRADED") and e.present for e in self.entries):
            return "Problem (driver error)"
        if any(e.present and e.status.upper() == "OK" for e in es):
            return "Ready"
        return "Not connected"


def address_of(instance: str) -> str | None:
    """'BTHENUM\\{...}_LOCALMFG&0002\\7&2D1A8F6C&0&001A7DDA7113_C00000000' -> '00:1A:7D:DA:71:13'."""
    s = str(instance or "")
    if s.split("\\", 1)[0].upper() not in DEVICE_BUSES:
        return None
    found = ADDRESS.findall(GUID.sub("", s))
    if not found:
        return None
    a = found[-1].upper()
    if a in ("000000000000", "FFFFFFFFFFFF"):
        return None
    return ":".join(a[i:i + 2] for i in range(0, 12, 2))


def filetime(value) -> datetime | None:
    if isinstance(value, (bytes, bytearray)) and len(value) == 8:
        value = int.from_bytes(value, "little")
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0 or value > 2650467743999999999:
        return None
    return EPOCH_1601 + timedelta(microseconds=value // 10)


def reg_name(value) -> str:
    """The Name value under BTHPORT\\...\\Devices\\<address>: UTF-8 bytes ending in a zero byte."""
    if isinstance(value, str):
        return value.strip("\x00 ").strip()
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).split(b"\x00", 1)[0].decode("utf-8", errors="replace").strip()
    return ""


def parse(text: str) -> list[Entry]:
    t = str(text or "").strip().lstrip("\ufeff")
    if not t:
        return []
    try:
        data = json.loads(t)
    except json.JSONDecodeError:
        fail("Windows gave an unreadable device list. Try again.")
    if isinstance(data, dict) and "value" in data and "Count" in data:
        data = data["value"]
    if isinstance(data, dict):
        data = [data]
    out = []
    for d in data if isinstance(data, list) else []:
        if isinstance(d, dict) and d.get("InstanceId"):
            out.append(Entry(" ".join(str(d.get("FriendlyName") or "").split()), str(d.get("Class") or ""),
                             str(d.get("Status") or "Unknown"), d.get("Present") is True, str(d["InstanceId"])))
    return out


def group(entries: list[Entry], registry: dict) -> tuple[list[Device], list[Entry]]:
    """(paired devices, the PC's own Bluetooth adapters). registry: {'001A7DDA7113': {name: value}}."""
    devices: dict[str, Device] = {}
    adapters = []
    for e in entries:
        a = address_of(e.instance)
        if a:
            devices.setdefault(a, Device(a)).entries.append(e)
        elif e.cls.lower() == "bluetooth" and e.bus not in DEVICE_BUSES and e.bus != "BTH" and e.name:
            adapters.append(e)        # BTH\\MS_BTHBRB... are Windows' own enumerators, not hardware
    for key, vals in (registry or {}).items():
        k = re.sub(r"[^0-9A-Fa-f]", "", str(key)).upper()
        if len(k) != 12 or not isinstance(vals, dict):
            continue
        a = ":".join(k[i:i + 2] for i in range(0, 12, 2))
        dev = devices.get(a)
        if dev is None:
            continue                  # Windows forgot the device (no entries left): it is no longer paired
        dev.reg_name = reg_name(vals.get("Name"))
        times = [t for t in (filetime(vals.get("LastConnected")), filetime(vals.get("LastSeen"))) if t]
        dev.last_connected = filetime(vals.get("LastConnected")) or (max(times) if times else None)
    return sorted(devices.values(), key=lambda d: d.name.lower()), adapters


def run(v: dict, pnp_json: str, registry: dict, to_local=None) -> Result:
    to_local = to_local or (lambda d: d)
    show = v.get("show") or ALL
    if show not in SHOWS:
        fail("Choose which devices to show.")
    search = " ".join(str(v.get("search") or "").split()).lower()
    if len(search) > MAX_SEARCH:
        fail(f"The search can have at most {MAX_SEARCH} characters.")
    entries = parse(pnp_json)
    devices, adapters = group(entries, registry)
    if not devices and not adapters:
        fail("Windows lists no Bluetooth adapter or device. Check that Bluetooth is turned on in Settings, "
             "or that this PC has Bluetooth at all.")
    shown = []
    for d in devices:
        if search and search not in d.name.lower() and search not in d.address.lower().replace(":", "") \
                and search not in d.address.lower():
            continue
        st = d.state
        if show == NOW and st != "Ready" or show == NOT_NOW and st != "Not connected" or \
                show == PROBLEM and not st.startswith("Problem"):
            continue
        shown.append(d)
    if v.get("details"):
        rows = [[d.name, d.address, e.name or "(no name)", e.cls, e.status, "yes" if e.present else "no", e.instance]
                for d in shown for e in d.entries]
        columns = ["Device", "Address", "Windows entry", "Class", "Status", "Present", "Instance ID"]
    else:
        rows = [[d.name, d.address, d.kind, "Bluetooth LE" if d.low_energy else "Classic", d.state,
                 to_local(d.last_connected).strftime("%Y-%m-%d %H:%M") if d.last_connected else "",
                 len(d.entries)] for d in shown]
        columns = ["Device", "Address", "Kind", "Type", "Status", "Last connected", "Windows entries"]
    def adapter_state(a: Entry) -> str:
        if not a.present:
            return "not plugged in"
        return "working" if a.status.upper() == "OK" else a.status.lower()

    radio = "; ".join(f"{a.name} ({adapter_state(a)})" for a in sorted(adapters, key=lambda a: not a.present)) \
        or "none found (Bluetooth may be off or missing)"
    items = [("Paired devices", str(len(devices))),
             ("Ready now", str(sum(d.state == "Ready" for d in devices))),
             ("With a problem", ", ".join(d.name for d in devices if d.state.startswith("Problem")) or "none"),
             ("This PC's Bluetooth adapter", radio)]
    note = ("'Ready' means Windows has the device's driver loaded; some classic headsets stay Ready while "
            "switched off. Last connected is shown only where Windows recorded it (mostly classic devices). "
            "To remove a device, use Settings > Bluetooth & devices.")
    if not shown:
        note = "No device matches. " + note
    return Result(items=items, columns=columns, rows=rows, note=note)

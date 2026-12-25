"""Temperature Monitor core: read the temperatures Windows itself reports, over a few readings, and say
plainly when the PC reports none.

Windows exposes two standard readings (read by app.py with Windows PowerShell, parsed here):
  MSAcpi_ThermalZoneTemperature (namespace root/wmi)   CurrentTemperature and CriticalTripPoint in tenths of
                                                       a kelvin; needs administrator rights
  Win32_PerfFormattedData_Counters_ThermalZoneInformation   Temperature in kelvin, HighPrecisionTemperature
                                                       in tenths of a kelvin; no administrator needed
°C = tenths of kelvin / 10 - 273.15 (3010 -> 27.85 °C); °F = °C x 9/5 + 32.
These are the motherboard's ACPI "thermal zones". On many laptops one of them follows the CPU, but it is
not the per-core sensor that tools with their own drivers read, and many desktops report no zone at all
or a fixed value that never changes. This app installs no driver and says so instead of guessing.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from smallapps_win.spec import Result, fail, number

C, F = "°C", "°F"
UNITS = [C, F]
MAX_READINGS, MAX_INTERVAL, MAX_TOTAL = 60, 60, 600
PLAUSIBLE = (-20.0, 150.0)  # a reading outside this is not a real temperature


@dataclass
class Zone:
    key: str
    name: str
    source: str
    readings: list[float] = field(default_factory=list)
    critical: float | None = None
    bad: int = 0


def kelvin_tenths_to_c(v) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    if x <= 0:
        return None
    return round(x / 10 - 273.15, 2)


def to_unit(c: float, unit: str) -> float:
    return c * 9 / 5 + 32 if unit == F else c


def fmt(c: float | None, unit: str) -> str:
    return "—" if c is None else f"{to_unit(c, unit):.1f} {unit}"


def zone_key(name: str) -> str:
    """'ACPI\\ThermalZone\\THM0_0' and '\\_TZ.THM0' are the same zone: THM0.
    Only the ACPI list numbers its instances (THM0_0); in the counters TZ_0 and TZ_1 are different zones."""
    name = str(name or "").strip()
    last = re.split(r"[\\.]", name)[-1]
    if name.upper().startswith("ACPI\\"):
        last = re.sub(r"_\d+$", "", last)
    return last.upper() or "?"


def _items(x) -> list:
    if isinstance(x, dict) and "value" in x and "Count" in x:  # Windows PowerShell 5.1's way of writing arrays
        x = x["value"]
    if isinstance(x, dict):
        return [x]
    return [d for d in x if isinstance(d, dict)] if isinstance(x, list) else []


def parse_samples(text: str) -> tuple[list[dict], str]:
    """The readings PowerShell took: a list of {Acpi: [...], Perf: [...], AcpiError: '...'}."""
    t = str(text or "").strip().lstrip("\ufeff")
    if not t:
        return [], ""
    try:
        data = json.loads(t)
    except json.JSONDecodeError:
        fail("Windows gave unreadable temperature data. Try again.")
    samples = _items(data)
    errors = " ".join(str(s.get("AcpiError") or "") for s in samples).strip()
    return samples, errors


def collect(samples: list[dict]) -> list[Zone]:
    zones: dict[str, Zone] = {}
    for s in samples:
        seen = set()
        for d in _items(s.get("Acpi")):
            key = zone_key(d.get("InstanceName"))
            z = zones.setdefault(key, Zone(key, str(d.get("InstanceName") or key), "ACPI thermal zone"))
            c = kelvin_tenths_to_c(d.get("CurrentTemperature"))
            crit = kelvin_tenths_to_c(d.get("CriticalTripPoint"))
            if crit is not None and PLAUSIBLE[0] < crit <= PLAUSIBLE[1]:
                z.critical = crit
            _add(z, c)
            seen.add(key)
        for d in _items(s.get("Perf")):
            key = zone_key(d.get("Name"))
            if key in seen:  # the same zone already read from ACPI (which also gives the shutdown point)
                continue
            z = zones.setdefault(key, Zone(key, str(d.get("Name") or key), "Thermal zone counter"))
            hp = d.get("HighPrecisionTemperature")
            c = kelvin_tenths_to_c(hp) if hp not in (None, 0, "0") else \
                (kelvin_tenths_to_c(float(d["Temperature"]) * 10) if _is_num(d.get("Temperature")) else None)
            _add(z, c)
            seen.add(key)
    return sorted(zones.values(), key=lambda z: z.key)


def _is_num(v) -> bool:
    try:
        float(v)
        return True
    except (TypeError, ValueError):
        return False


def _add(z: Zone, c: float | None) -> None:
    if c is None or not PLAUSIBLE[0] <= c <= PLAUSIBLE[1]:
        z.bad += 1
    else:
        z.readings.append(c)


def settings(v: dict) -> dict:
    n = int(number(v.get("readings", "5"), "Number of readings", minimum=1, maximum=MAX_READINGS, integer=True))
    every = int(number(v.get("every", "2"), "Seconds between readings", minimum=1, maximum=MAX_INTERVAL,
                       integer=True))
    if (n - 1) * every > MAX_TOTAL:
        fail(f"That would take {(n - 1) * every} seconds; keep it under {MAX_TOTAL} (10 minutes).")
    unit = v.get("unit") or C
    if unit not in UNITS:
        fail("Choose °C or °F.")
    warn = number(v.get("warn", "85"), "Warn at (°C)", minimum=30, maximum=120)
    return dict(readings=n, every=every, unit=unit, warn=warn)


def status(z: Zone, warn: float) -> str:
    if not z.readings:
        return "no usable reading (the value Windows gave is not a real temperature)"
    hi = max(z.readings)
    if z.critical is not None and hi >= z.critical - 5:
        return "CRITICAL: within 5 °C of the shutdown temperature"
    if hi >= warn:
        return f"HOT: reached {hi:.1f} °C (your warning is {warn:g} °C)"
    if len(z.readings) >= 3 and len(set(z.readings)) == 1:
        return "same value every time: may be a fixed value from the firmware, not a live sensor"
    return "normal"


def report(text: str, s: dict) -> Result:
    samples, acpi_error = parse_samples(text)
    denied = bool(acpi_error and re.search(r"(?i)denied|0x80041003|privilege", acpi_error))
    zones = collect(samples)
    unit, warn = s["unit"], s["warn"]
    if not any(z.readings for z in zones):
        why = ("Windows has no temperature reading for this PC. Many desktops and some laptops do not report "
               "one to Windows; reading the CPU's own sensors needs a hardware driver, which this app does not "
               "install.")
        if denied:
            why = ("Windows refused the ACPI temperature reading: it needs administrator rights. Right-click the "
                   "app and choose 'Run as administrator'. " + why)
        elif zones:
            why = "Windows reported a thermal zone, but its value is not a real temperature. " + why
        return Result(items=[("Temperature", "not reported by this PC"), ("Thermal zones found", str(len(zones))),
                             ("Readings taken", str(len(samples)))], note=why)
    live = [z for z in zones if z.readings]
    now = max(live, key=lambda z: z.readings[-1])
    hottest = max(max(z.readings) for z in live)
    states = [status(z, warn) for z in live]
    overall = ("CRITICAL" if any(x.startswith("CRITICAL") for x in states) else
               "HOT" if any(x.startswith("HOT") for x in states) else "Normal")
    rows = [[z.key, z.source, fmt(z.readings[-1] if z.readings else None, unit),
             fmt(min(z.readings) if z.readings else None, unit),
             fmt(sum(z.readings) / len(z.readings) if z.readings else None, unit),
             fmt(max(z.readings) if z.readings else None, unit), fmt(z.critical, unit), status(z, warn)]
            for z in zones]
    note = ("These are the motherboard's ACPI thermal zones as Windows reports them: on many laptops one follows "
            "the CPU, but they are not the per-core CPU sensors, and some PCs report a fixed value. Normal under "
            "light use is roughly 35-60 °C; long periods near 90 °C or more call for cleaning the vents and fan.")
    if denied:
        note = ("Only the counters that need no administrator rights were read; run as administrator to also see "
                "the shutdown temperature. " + note)
    return Result(items=[("Hottest zone now", f"{fmt(now.readings[-1], unit)} ({now.key})"),
                         ("Highest during the readings", fmt(hottest, unit)),
                         ("Status", overall),
                         ("Readings taken", f"{len(samples)} ({s['every']} s apart)" if len(samples) > 1
                          else "1")],
                  columns=["Zone", "Source", "Now", "Lowest", "Average", "Highest", "Shutdown at", "Status"],
                  rows=rows, note=note)

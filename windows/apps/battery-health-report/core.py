"""Battery Health Report core: how much charge a laptop battery still holds compared with when it was new.

Windows' own `powercfg /batteryreport /xml` writes the battery's design capacity (what it held when new) and
its full charge capacity (what it holds now), in mWh, plus a history of the full charge capacity. Health is
full charge / design x 100; wear is 100 - health. The same figures can be read from a report someone else made
(the XML, or the usual battery-report.html), which helps when checking a second-hand laptop before buying.
"""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET

from smallapps_win.spec import Result, fail, number

THIS_PC, SAVED = "This PC (make a new report)", "A saved battery report (.xml or .html)"
SOURCES = [THIS_PC, SAVED]
MAX_MWH = 10_000_000          # 10 kWh: far above any laptop; bigger numbers are not real readings
MAX_REPORT_BYTES = 50_000_000


def report_args(path: str) -> list[str]:
    return ["powercfg", "/batteryreport", "/xml", "/output", path]


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _child(el, name: str) -> str:
    for c in el:
        if _local(c.tag) == name.lower():
            return (c.text or "").strip()
    return ""


def _mwh(s) -> int | None:
    t = re.sub(r"[\s,.\u00a0\u202f']", "", str(s or ""))
    if not re.fullmatch(r"\d{1,9}", t):
        return None
    n = int(t)
    return n if 0 < n <= MAX_MWH else None


def parse_xml(text: str) -> tuple[list[dict], list[dict]]:
    """(batteries, history) from a powercfg /batteryreport /xml file."""
    body = re.sub(r"^\s*<\?xml[^>]*\?>", "", text)      # the declaration may name another encoding
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        fail("The battery report could not be read: it is not a complete XML file.")
    if _local(root.tag) != "batteryreport":
        fail("This file is not a Windows battery report (made by powercfg /batteryreport).")
    bats, hist = [], []
    for el in root.iter():
        name = _local(el.tag)
        if name == "battery":
            bats.append({"id": _child(el, "Id"), "maker": _child(el, "Manufacturer"),
                         "chemistry": _child(el, "Chemistry"), "design": _mwh(_child(el, "DesignCapacity")),
                         "full": _mwh(_child(el, "FullChargeCapacity")), "cycles": _child(el, "CycleCount"),
                         "relative": _child(el, "RelativeCapacity") == "1"})
        elif name == "historyentry":
            a = {k.lower(): v for k, v in el.attrib.items()}
            a.update({_local(c.tag): (c.text or "").strip() for c in el})
            day = (a.get("localenddate") or a.get("enddate") or a.get("localstartdate") or a.get("startdate") or "")[:10]
            full, design = _mwh(a.get("fullchargecapacity")), _mwh(a.get("designcapacity"))
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) and full and design:
                hist.append({"date": day, "full": full, "design": design})
    return bats, hist


_NUM = r"\d[\d.,\s\u00a0\u202f']*?\s*mWh"


def _values_after(plain: str, label: str) -> list[str]:
    """The mWh values right after a label: one per battery, as the report has a column for each battery
    ("DESIGN CAPACITY 45,000 mWh 23,480 mWh"). The capacity history table puts dates after its headings, so it
    gives nothing here."""
    m = re.search(r"\b" + label + r"((?:\s+" + _NUM + r")+)", plain, re.I)
    return re.findall(r"(\d[\d.,\s\u00a0\u202f']*?)\s*mWh", m.group(1)) if m else []


def _words_after(plain: str, label: str, nxt: str, n: int) -> list[str]:
    """Text values between a label and the next one: split per battery when the count fits, else ''."""
    m = re.search(r"\b" + label + r"\s+(.*?)\s+" + nxt + r"\b", plain, re.I)
    if not m:
        return [""] * n
    seg = m.group(1).strip()
    if n == 1:
        return [seg]
    parts = seg.split()
    return parts if len(parts) == n else [""] * n


def parse_html(text: str) -> list[dict]:
    """Batteries from the usual battery-report.html (its 'Installed batteries' table, one column per battery)."""
    plain = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text)).split())
    designs = [_mwh(m) for m in _values_after(plain, "DESIGN CAPACITY")]
    fulls = [_mwh(m) for m in _values_after(plain, "FULL CHARGE CAPACITY")]
    if not designs or len(designs) != len(fulls):
        fail("No battery capacities were found in this report. Make the report again with "
             "'powercfg /batteryreport' (or choose the .xml version).")
    n = len(designs)
    m = re.search(r"\bCYCLE COUNT((?:\s+(?:\d+|-))+)", plain, re.I)
    cycles = m.group(1).split()[:n] if m else []
    cycles += [""] * (n - len(cycles))
    chem = _words_after(plain, "CHEMISTRY", "DESIGN CAPACITY", n)
    maker = _words_after(plain, "MANUFACTURER", "(?:SERIAL NUMBER|CHEMISTRY)", n)
    return [{"id": f"Battery {i}", "maker": maker[i - 1], "chemistry": chem[i - 1], "design": d, "full": f,
             "cycles": cycles[i - 1], "relative": False}
            for i, (d, f) in enumerate(zip(designs, fulls), 1)]


def parse_report(text: str) -> tuple[list[dict], list[dict]]:
    t = (text or "").lstrip("\ufeff").strip()
    if not t:
        fail("The battery report is empty.")
    if re.search(r"<html\b", t[:5000], re.I):
        return parse_html(t), []
    if re.search(r"<(\w+:)?BatteryReport\b", t[:5000]):
        return parse_xml(t)
    fail("This file is not a Windows battery report (choose the .xml or .html file powercfg made).")


def health(full: int | None, design: int | None) -> float | None:
    if not full or not design:
        return None
    return 100.0 * full / design


def verdict(h: float | None, limit: float) -> str:
    if h is None:
        return "Unknown (Windows did not report the capacities)"
    if h >= limit:
        return "Good"
    if h >= limit - 20:
        return "Worn: lasts noticeably less than new"
    return "Weak: consider replacing the battery"


def evaluate_options(v: dict) -> tuple[float, float | None]:
    """(worn-out level %, battery life when new in hours or None), refused kindly when not sensible."""
    limit = number(str(v.get("limit") or "").strip() or "80", "Worn-out level", minimum=10, maximum=100)
    hours_t = str(v.get("hours") or "").strip()
    hours = number(hours_t, "Battery life when new", positive=True, maximum=48) if hours_t else None
    return limit, hours


def evaluate(text: str, v: dict) -> Result:
    limit, hours = evaluate_options(v)
    bats, hist = parse_report(text)
    if not bats:
        fail("No battery was found. This looks like a desktop PC, or the battery is not connected.")
    items: list[tuple[str, str]] = []
    rows: list[list[str]] = []
    notes = []
    for i, b in enumerate(bats, 1):
        h = health(b["full"], b["design"])
        tag = "" if len(bats) == 1 else f" {i}"
        unit = " (relative units)" if b["relative"] else " mWh"
        items.append((f"Battery health{tag}", f"{h:.0f}%" if h is not None else "unknown"))
        items.append((f"Wear{tag}", f"{max(0.0, 100 - h):.0f}%" if h is not None else "unknown"))
        items.append((f"Verdict{tag}", verdict(h, limit)))
        if hours is not None and h is not None:
            items.append((f"Expected battery life now{tag}", f"about {hours * min(h, 100) / 100:.1f} hours "
                          f"(was {hours:g} when new)"))
        cyc = str(b["cycles"] or "")
        cyc = (cyc if cyc != "0" else "0 (many batteries do not report cycles)") if re.fullmatch(r"\d{1,6}", cyc) \
            else "not reported"
        name = " ".join(x for x in (b["maker"], b["id"]) if x) or f"Battery{tag}"
        rows += [[name, "Design capacity (when new)", f"{b['design']:,}{unit}" if b["design"] else "not reported"],
                 [name, "Full charge capacity (now)", f"{b['full']:,}{unit}" if b["full"] else "not reported"],
                 [name, "Charge cycles", cyc],
                 [name, "Chemistry", b["chemistry"] or "—"]]
        if h is not None and h > 100:
            notes.append("Health above 100% is normal for a new battery: it holds a little more than its rating.")
    if v.get("history") and hist:
        hist = sorted(hist, key=lambda e: e["date"])
        first, last = hist[0], hist[-1]
        h0, h1 = health(first["full"], first["design"]), health(last["full"], last["design"])
        items.append(("Change in the report's history", f"{h0:.0f}% on {first['date']} to {h1:.0f}% on {last['date']}"))
        rows += [["History", e["date"], f"{e['full']:,} of {e['design']:,} mWh ({health(e['full'], e['design']):.0f}%)"]
                 for e in hist]
    notes.append(f"Health = full charge capacity / design capacity. Below {limit:g}% a battery is usually "
                 "considered worn out. Readings move a few percent between full charges; calibrate by charging to "
                 "100% after a full discharge if a reading looks odd.")
    return Result(items=items, columns=["Battery", "Detail", "Value"], rows=rows, note=" ".join(notes))


def read_report_file(path) -> str:
    from pathlib import Path
    p = Path(str(path or "").strip().strip('"'))
    if not str(path or "").strip():
        fail("Choose the saved battery report file.")
    if not p.is_file():
        fail(f"File not found: {p}")
    if p.stat().st_size > MAX_REPORT_BYTES:
        fail("This file is too big to be a battery report.")
    return decode(p.read_bytes())


def decode(raw: bytes) -> str:
    """Report bytes as text: UTF-16 when it starts with a byte-order mark, else UTF-8, else Windows-1252."""
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")

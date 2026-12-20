"""UUID and Token Generator core: UUIDs (v4 random, v7 time-ordered per RFC 9562, v5/v3 from a name), ULIDs,
NanoIDs and random hex / URL-safe tokens, plus reading what an existing UUID or ULID says about itself."""
from __future__ import annotations

import base64
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from smallapps_win.spec import fail

KINDS = ["UUID v4 (random)", "UUID v7 (time-ordered)", "UUID v5 (from a name, SHA-1)", "UUID v3 (from a name, MD5)",
         "ULID", "NanoID", "Hex token", "URL-safe token", "Read existing UUIDs or ULIDs"]
STYLES = ["lower-case", "UPPER-CASE", "no hyphens", "{braces} (Windows GUID)"]
NAMESPACES = {"dns": uuid.NAMESPACE_DNS, "url": uuid.NAMESPACE_URL, "oid": uuid.NAMESPACE_OID,
              "x500": uuid.NAMESPACE_X500}
CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
NANO_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-"
MAX_COUNT = 1000
MAX_MS = (1 << 48) - 1
GREGORIAN = datetime(1582, 10, 15, tzinfo=timezone.utc)
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def style(u: uuid.UUID, how: str) -> str:
    s = str(u)
    if how == "lower-case":
        return s
    if how == "UPPER-CASE":
        return s.upper()
    if how == "no hyphens":
        return u.hex
    if how == "{braces} (Windows GUID)":
        return "{" + s.upper() + "}"
    fail("Choose how to write the UUIDs.")


def uuid7(unix_ms: int, rand_a: int, rand_b: int) -> uuid.UUID:
    """RFC 9562 section 5.7: 48-bit Unix milliseconds, version 7, 12 random bits, variant 10, 62 random bits."""
    if not 0 <= unix_ms <= MAX_MS:
        fail("The time for UUID v7 must be between 1970 and the year 10889.")
    value = (unix_ms << 80) | (0x7 << 76) | ((rand_a & 0xFFF) << 64) | (0b10 << 62) | (rand_b & ((1 << 62) - 1))
    return uuid.UUID(int=value)


def ulid(unix_ms: int, randomness: int) -> str:
    """ULID spec: 48-bit Unix milliseconds then 80 random bits, as 26 Crockford Base32 characters."""
    if not 0 <= unix_ms <= MAX_MS:
        fail("The time for a ULID must be between 1970 and the year 10889.")
    value = (unix_ms << 80) | (randomness & ((1 << 80) - 1))
    return "".join(CROCKFORD[(value >> (5 * i)) & 31] for i in range(25, -1, -1))


def namespace(text: str) -> uuid.UUID:
    t = (text or "").strip()
    if t.lower().replace(".", "").replace("-", "") in NAMESPACES:
        return NAMESPACES[t.lower().replace(".", "").replace("-", "")]
    try:
        return parse_uuid(t)
    except ValueError:
        fail("The namespace must be DNS, URL, OID, X500 or a UUID (for example your app's own namespace UUID).")


def parse_uuid(text: str) -> uuid.UUID:
    """Any common way of writing a UUID: plain, upper case, without hyphens, {braces} or urn:uuid:."""
    t = (text or "").strip()
    if t.lower().startswith("urn:uuid:"):
        t = t[9:]
    t = t.strip("{}")
    if not re.fullmatch(r"[0-9a-fA-F]{8}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{12}", t):
        raise ValueError("not a UUID")
    return uuid.UUID(t.replace("-", ""))


def _date(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3] + " UTC"


def ms_date(ms: int) -> str:
    """Unix milliseconds as a UTC date; times after 9999 (possible in a 48-bit field) are said so, not crashed on."""
    try:
        return _date(EPOCH + timedelta(milliseconds=ms))
    except OverflowError:
        return "after the year 9999 (not a real creation time)"


def parse_time(value: str, now_ms: int) -> int:
    """'' -> now_ms; '1645557742000' -> Unix milliseconds; '2022-02-22 19:22:22Z' (or +05:00) -> that moment;
    a date without an offset is read as UTC."""
    s = (value or "").strip()
    if not s:
        return now_ms
    if re.fullmatch(r"\d+", s):
        ms = int(s)
    else:
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00").replace("z", "+00:00"))
        except ValueError:
            fail("Type the time as Unix milliseconds (1645557742000) or as 2022-02-22 19:22:22Z.")
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        ms = (dt - EPOCH) // timedelta(milliseconds=1)
    if not 0 <= ms <= MAX_MS:
        fail("The time must be after 1 January 1970 (Unix milliseconds of at most 15 digits).")
    return ms


def describe(text: str) -> list[str]:
    """[value as written, what it is, the time inside it if any] for a UUID or ULID."""
    t = text.strip()
    if re.fullmatch(r"[0-7][0-9A-HJKMNP-TV-Za-hjkmnp-tv-z]{25}", t):  # 26 Crockford characters, at most 128 bits
        value = 0
        for ch in t.upper():
            value = value * 32 + CROCKFORD.index(ch)
        return [t.upper(), "ULID", ms_date(value >> 80)]
    try:
        u = parse_uuid(t)
    except ValueError:
        fail(f'"{t[:60]}" is not a UUID or a ULID. A UUID looks like 123e4567-e89b-12d3-a456-426614174000.')
    if u.int == 0:
        return [str(u), "Nil UUID (all zeros)", ""]
    if u.int == (1 << 128) - 1:
        return [str(u), "Max UUID (all ones)", ""]
    if u.variant != uuid.RFC_4122:
        kind = {uuid.RESERVED_NCS: "old NCS", uuid.RESERVED_MICROSOFT: "old Microsoft COM",
                uuid.RESERVED_FUTURE: "reserved"}.get(u.variant, "unknown")
        return [str(u), f"Not a standard UUID ({kind} variant)", ""]
    v = u.version
    names = {1: "v1 (time and computer address)", 2: "v2 (DCE security)", 3: "v3 (from a name, MD5)",
             4: "v4 (random)", 5: "v5 (from a name, SHA-1)", 6: "v6 (time-ordered v1)", 7: "v7 (time-ordered)",
             8: "v8 (custom)"}
    when = ""
    if v == 1:
        when = _date(GREGORIAN + timedelta(microseconds=u.time // 10))
    elif v == 6:
        ts = ((u.int >> 80) << 12) | ((u.int >> 64) & 0xFFF)  # time_high(32) time_mid(16), then time_low(12)
        when = _date(GREGORIAN + timedelta(microseconds=ts // 10))
    elif v == 7:
        when = ms_date(u.int >> 80)
    return [str(u), f"UUID {names.get(v, f'version {v}')}", when]


def generate(kind: str, count: int, length: int, names: list[str], ns_text: str, how: str,
             now_ms: int, rand_bits=secrets.randbits, choice=secrets.choice) -> list[list]:
    """Rows of [#, value, detail]."""
    if kind == KINDS[8]:
        values = [n for n in names if n.strip()]
        if not values:
            fail("Paste the UUIDs or ULIDs to read, one per line.")
        if len(values) > MAX_COUNT:
            fail(f"Paste at most {MAX_COUNT:,} at a time.")
        return [[i, *describe(t)] for i, t in enumerate(values, 1)]
    if kind in (KINDS[2], KINDS[3]):
        values = [n.strip() for n in names if n.strip()]
        if not values:
            fail("Type the names to turn into UUIDs, one per line (for example a web address or an e-mail).")
        if len(values) > MAX_COUNT:
            fail(f"Type at most {MAX_COUNT:,} names at a time.")
        ns = namespace(ns_text)
        make = uuid.uuid5 if kind == KINDS[2] else uuid.uuid3
        return [[i, style(make(ns, n), how), f"name: {n}"] for i, n in enumerate(values, 1)]
    if not 1 <= count <= MAX_COUNT:
        fail(f"Make 1 to {MAX_COUNT:,} at a time.")
    if kind == KINDS[0]:
        return [[i, style(uuid.UUID(int=rand_bits(128), version=4), how), "122 random bits"]
                for i in range(1, count + 1)]
    if kind == KINDS[1]:
        made = sorted(uuid7(now_ms, rand_bits(12), rand_bits(62)) for _ in range(count))  # sorted: same ms, in order
        when = ms_date(now_ms)
        return [[i, style(u, how), when] for i, u in enumerate(made, 1)]
    if kind == KINDS[4]:
        made = sorted(ulid(now_ms, rand_bits(80)) for _ in range(count))
        when = ms_date(now_ms)
        return [[i, u, when] for i, u in enumerate(made, 1)]
    if kind == KINDS[5]:
        if not 8 <= length <= 256:
            fail("A NanoID must be 8 to 256 characters long (21 is the usual length).")
        return [[i, "".join(choice(NANO_ALPHABET) for _ in range(length)), f"{length * 6} random bits"]
                for i in range(1, count + 1)]
    if kind in (KINDS[6], KINDS[7]):
        if not 8 <= length <= 1024:
            fail("A token must be 8 to 1024 random bytes long (32 bytes is a common choice).")
        rows = []
        for i in range(1, count + 1):
            raw = rand_bits(length * 8).to_bytes(length, "big")
            text = raw.hex() if kind == KINDS[6] else base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
            rows.append([i, text, f"{length * 8} random bits, {len(text)} characters"])
        return rows
    fail("Choose what to generate.")


def bits_of_randomness(kind: str, length: int) -> str:
    return {KINDS[0]: "122", KINDS[1]: "74 (plus the time)", KINDS[2]: "none (same name, same UUID)",
            KINDS[3]: "none (same name, same UUID)", KINDS[4]: "80 (plus the time)",
            KINDS[5]: str(length * 6), KINDS[6]: str(length * 8), KINDS[7]: str(length * 8)}.get(kind, "")

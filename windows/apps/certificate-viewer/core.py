"""Certificate Viewer core: fetch a site's TLS (SSL) certificate chain, or read certificate files, and describe
them: who it is for, who issued it, when it expires, which names it covers, its key and fingerprints.

Trust is checked the way Windows programs do (Python's default context uses the Windows certificate store);
when a site is not trusted, the reason is reported and the certificates are fetched again without checking,
so they can still be looked at. Only the address the user types is contacted, with a timeout.
"""
from __future__ import annotations

import hashlib
import math
import ipaddress
import socket
import ssl
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from smallapps_win.spec import fail, number

MAX_FILE = 1024 * 1024


@dataclass
class Fetched:
    host: str
    port: int
    chain: list[bytes]
    trusted: bool
    problem: str
    protocol: str
    cipher: str


def parse_target(text: str, port_value) -> tuple[str, int]:
    """'example.com', 'https://example.com:8443/x', 'example.com:8443' or '[::1]:443' -> (host, port)."""
    t = (text or "").strip()
    if not t:
        fail("Type the site address, for example example.com or https://bank.example.pk")
    if any(c.isspace() for c in t):
        fail("The address cannot contain spaces.")
    parts = urlsplit(t if "://" in t else "https://" + t)
    if parts.scheme.lower() not in ("https", "http", "wss", "ldaps", "smtps", "imaps", "ftps"):
        fail(f"{parts.scheme}:// addresses are not supported; type the host name.")
    try:
        host, port = parts.hostname, parts.port
    except ValueError:
        fail("The port must be a number from 1 to 65535.")
    if not host:
        fail("Could not find a host name in the address.")
    try:
        host.encode("idna")
    except UnicodeError:
        fail(f"{host} is not a valid host name.")
    if port is None:
        port = int(number(port_value, "Port", minimum=1, maximum=65535, integer=True)) if str(port_value).strip() else 443
    if not 1 <= port <= 65535:
        fail("The port must be a number from 1 to 65535.")
    return host, port


def _chain_of(sock: ssl.SSLSocket) -> list[bytes]:
    fn = getattr(sock, "get_unverified_chain", None)  # Python 3.13+
    if fn is None:
        fn = getattr(getattr(sock, "_sslobj", None), "get_unverified_chain", None)  # 3.10-3.12
    out: list[bytes] = []
    if fn is not None:
        try:
            for c in fn() or []:
                if isinstance(c, (bytes, bytearray)):
                    out.append(bytes(c))
                elif hasattr(c, "public_bytes"):
                    import _ssl
                    out.append(c.public_bytes(getattr(_ssl, "ENCODING_DER", 2)))
        except (ssl.SSLError, ValueError, TypeError):
            out = []
    if not out:
        leaf = sock.getpeercert(binary_form=True)
        out = [leaf] if leaf else []
    return out


def _connect(host, port, ctx, timeout):
    raw = socket.create_connection((host, port), timeout=timeout)
    try:
        s = ctx.wrap_socket(raw, server_hostname=host)
    except BaseException:
        raw.close()
        raise
    return s


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def fetch(host: str, port: int, timeout: float = 10, cafile: str | None = None) -> Fetched:
    ctx = ssl.create_default_context(cafile=cafile)
    trusted, problem = True, ""
    try:
        try:
            s = _connect(host, port, ctx, timeout)
        except ssl.SSLCertVerificationError as e:
            trusted, problem = False, (e.verify_message or str(e.reason or e))
            loose = ssl.create_default_context()
            loose.check_hostname = False
            loose.verify_mode = ssl.CERT_NONE
            s = _connect(host, port, loose, timeout)
        with s:
            return Fetched(host, port, _chain_of(s), trusted, problem, s.version() or "?",
                           (s.cipher() or ("?",))[0])
    except socket.gaierror:
        fail(f"Could not find {host}. Check the spelling and your internet connection.")
    except ConnectionRefusedError:
        fail(f"{host} refused the connection on port {port}. Is that the right port (443 for websites)?")
    except (socket.timeout, TimeoutError):
        fail(f"No answer from {host}:{port} within {timeout:g} seconds.")
    except ssl.SSLError as e:
        fail(f"{host}:{port} did not start a secure (TLS) connection ({e.reason or e}). Is it an https port?")
    except OSError as e:
        fail(f"Could not connect to {host}:{port} ({e.strerror or e}).")


def load_file(path_value: str) -> list[bytes]:
    """DER certificates from a .pem/.crt/.cer (PEM, one or more) or .der/.cer (binary) file."""
    from cryptography import x509

    p = Path((path_value or "").strip().strip('"'))
    if not p.is_file():
        fail(f"File not found: {p}")
    if p.stat().st_size > MAX_FILE:
        fail(f"{p.name} is too large to be a certificate file (over 1 MB).")
    data = p.read_bytes()
    if b"-----BEGIN" in data:
        try:
            certs = x509.load_pem_x509_certificates(data)
        except ValueError:
            certs = []
        if not certs:
            if b"PRIVATE KEY" in data:
                fail(f"{p.name} holds a private key, not a certificate. Keep it secret.")
            fail(f"{p.name} has no readable certificate in it.")
        from cryptography.hazmat.primitives.serialization import Encoding
        return [c.public_bytes(Encoding.DER) for c in certs]
    try:
        x509.load_der_x509_certificate(data)
    except ValueError:
        fail(f"{p.name} is not a certificate (PEM or DER).")
    return [data]


def match_hostname(host: str, dns_names: list[str], ips: list[str]) -> bool:
    """RFC 6125 rules: a * may stand for the whole left-most label only and covers exactly one label;
    IP addresses must be listed as IP addresses."""
    h = host.rstrip(".").lower()
    if _is_ip(h):
        return any(ipaddress.ip_address(h) == ipaddress.ip_address(i) for i in ips)
    try:
        h = h.encode("idna").decode("ascii")
    except UnicodeError:
        return False
    for name in dns_names:
        n = name.rstrip(".").lower()
        if n == h:
            return True
        if n.startswith("*.") and "*" not in n[2:] and n.count(".") >= 2:
            first, _, rest = h.partition(".")
            if first and rest == n[2:]:
                return True
    return False


def _name_part(name, oid) -> str:
    vals = name.get_attributes_for_oid(oid)
    return vals[0].value if vals else ""


def describe(der: bytes, now: datetime) -> dict:
    from cryptography import x509
    from cryptography.hazmat.primitives.asymmetric import dsa, ec, ed448, ed25519, rsa
    from cryptography.x509.oid import NameOID

    c = x509.load_der_x509_certificate(der)
    nb, na = c.not_valid_before_utc, c.not_valid_after_utc
    days = (na - now).total_seconds() / 86400
    try:
        sans = c.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        dns, ips = sans.get_values_for_type(x509.DNSName), [str(i) for i in sans.get_values_for_type(x509.IPAddress)]
    except x509.ExtensionNotFound:
        dns, ips = [], []
    try:
        ca = c.extensions.get_extension_for_class(x509.BasicConstraints).value.ca
    except x509.ExtensionNotFound:
        ca = False
    k = c.public_key()
    key = (f"RSA {k.key_size}" if isinstance(k, rsa.RSAPublicKey) else
           f"EC {k.curve.name}" if isinstance(k, ec.EllipticCurvePublicKey) else
           "Ed25519" if isinstance(k, ed25519.Ed25519PublicKey) else "Ed448" if isinstance(k, ed448.Ed448PublicKey)
           else f"DSA {k.key_size}" if isinstance(k, dsa.DSAPublicKey) else type(k).__name__)
    try:
        sig = c.signature_hash_algorithm.name.upper() + " with " + key.split()[0] if c.signature_hash_algorithm else key
    except Exception:
        sig = c.signature_algorithm_oid._name
    if now < nb:
        state = "not valid yet"
    elif now > na:
        state = "EXPIRED"
    elif days < 30:
        state = "expires soon"
    else:
        state = "valid"
    subj_cn = _name_part(c.subject, NameOID.COMMON_NAME)
    return {"subject": subj_cn or c.subject.rfc4514_string() or "(empty)",
            "subject_org": _name_part(c.subject, NameOID.ORGANIZATION_NAME),
            "issuer": _name_part(c.issuer, NameOID.COMMON_NAME) or c.issuer.rfc4514_string(),
            "issuer_org": _name_part(c.issuer, NameOID.ORGANIZATION_NAME),
            "from": nb, "until": na, "days_left": math.floor(days), "state": state,
            "dns": dns, "ips": ips, "serial": f"{c.serial_number:X}", "key": key, "signature": sig,
            "sha256": ":".join(f"{b:02X}" for b in hashlib.sha256(der).digest()),
            "sha1": ":".join(f"{b:02X}" for b in hashlib.sha1(der).digest()),
            "self_signed": c.subject == c.issuer, "ca": ca, "version": c.version.name}


def when(d: datetime) -> str:
    return d.strftime("%d %b %Y %H:%M UTC")


def days_text(info: dict) -> str:
    d = info["days_left"]  # whole days, rounded down
    if info["state"] == "EXPIRED":
        ago = -d - 1  # e.g. 10.5 days ago gives days_left -11 and 10 whole days
        return "expired today" if ago == 0 else f"expired {ago} day(s) ago"
    if info["state"] == "not valid yet":
        return f"not valid until {when(info['from'])}"
    return f"{d} day(s) left"


def details_text(info: dict, host: str | None = None) -> str:
    lines = [f"Issued to:      {info['subject']}" + (f" ({info['subject_org']})" if info["subject_org"] else ""),
             f"Issued by:      {info['issuer']}" + (f" ({info['issuer_org']})" if info["issuer_org"] else ""),
             f"Valid from:     {when(info['from'])}",
             f"Valid until:    {when(info['until'])}  ({days_text(info)})",
             f"Names covered:  {', '.join(info['dns'] + info['ips']) or '(none listed: modern browsers refuse it)'}",
             f"Key:            {info['key']}",
             f"Signature:      {info['signature']}",
             f"Serial number:  {info['serial']}",
             f"SHA-256:        {info['sha256']}",
             f"SHA-1:          {info['sha1']}",
             f"Kind:           {'certificate authority' if info['ca'] else 'site / end certificate'}"
             f"{', self-signed' if info['self_signed'] else ''}"]
    if host:
        ok = match_hostname(host, info["dns"], info["ips"])
        lines.insert(4, f"Matches {host}: {'yes' if ok else 'NO'}")
    return "\n".join(lines)


def chain_rows(infos: list[dict]) -> list[list]:
    return [[i + 1, x["subject"], x["issuer"], x["until"].strftime("%Y-%m-%d"), x["days_left"], x["state"], x["key"],
             x["sha256"]] for i, x in enumerate(infos)]


COLUMNS = ["#", "Issued to", "Issued by", "Valid until", "Days left", "State", "Key", "SHA-256 fingerprint"]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def check_timeout(value) -> float:
    return number(value, "Timeout (seconds)", minimum=1, maximum=60)

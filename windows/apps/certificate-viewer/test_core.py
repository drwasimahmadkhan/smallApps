import hashlib
import ipaddress
import socket
import ssl
import threading
from datetime import datetime, timezone
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
NOW = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)


def make_cert(cn, sans=(), ips=(), issuer=None, ca=False, start=datetime(2026, 1, 1, tzinfo=timezone.utc),
              end=datetime(2027, 3, 1, tzinfo=timezone.utc)):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn), x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Test Org")])
    iname, ikey = (issuer[0].subject, issuer[1]) if issuer else (name, key)
    b = (x509.CertificateBuilder().subject_name(name).issuer_name(iname).public_key(key.public_key())
         .serial_number(0x1A2B).not_valid_before(start).not_valid_after(end)
         .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True))
    alt = [x509.DNSName(s) for s in sans] + [x509.IPAddress(ipaddress.ip_address(i)) for i in ips]
    if alt:
        b = b.add_extension(x509.SubjectAlternativeName(alt), critical=False)
    return b.sign(ikey, hashes.SHA256()), key


def pem(*certs):
    from cryptography.hazmat.primitives.serialization import Encoding
    return b"".join(c.public_bytes(Encoding.PEM) for c in certs)


def test_describe_worked_out_by_hand():
    cert, _ = make_cert("shop.example.pk", sans=["shop.example.pk", "*.shop.example.pk"])
    from cryptography.hazmat.primitives.serialization import Encoding
    der = cert.public_bytes(Encoding.DER)
    info = core.describe(der, NOW)
    # 17 Dec 12:00 -> 1 Jan = 14.5 days, + 31 (Jan) + 28 (Feb 2027) = 73.5 -> 73 whole days
    assert info["days_left"] == 73 and info["state"] == "valid" and core.days_text(info) == "73 day(s) left"
    assert info["subject"] == "shop.example.pk" and info["issuer_org"] == "Test Org" and info["self_signed"]
    assert info["key"] == "EC secp256r1" and info["signature"] == "SHA256 with EC" and info["serial"] == "1A2B"
    assert info["sha256"] == ":".join(f"{b:02X}" for b in hashlib.sha256(der).digest())
    old = core.describe(der, datetime(2027, 3, 11, 12, 0, tzinfo=timezone.utc))
    assert old["state"] == "EXPIRED" and core.days_text(old) == "expired 10 day(s) ago"
    soon = core.describe(der, datetime(2027, 2, 15, tzinfo=timezone.utc))
    assert soon["state"] == "expires soon" and soon["days_left"] == 14


def test_hostname_rules():
    dns = ["example.pk", "*.example.pk"]
    assert core.match_hostname("example.pk", dns, [])
    assert core.match_hostname("WWW.Example.PK.", dns, [])
    assert not core.match_hostname("a.b.example.pk", dns, [])  # * covers one label only
    assert not core.match_hostname("example.com", dns, [])
    assert not core.match_hostname("anything.pk", ["*.pk"], [])  # no wildcard over a public suffix like *.pk
    assert core.match_hostname("192.168.1.10", ["192.168.1.10"], ["192.168.1.10"])
    assert not core.match_hostname("192.168.1.10", ["192.168.1.10"], [])  # an IP must be listed as an IP


def test_reads_a_chain_from_a_file(tmp_path):
    ca, ca_key = make_cert("Test Root CA", ca=True, end=datetime(2036, 1, 1, tzinfo=timezone.utc))
    leaf, _ = make_cert("portal.example.pk", sans=["portal.example.pk"], issuer=(ca, ca_key))
    f = tmp_path / "chain.pem"
    f.write_bytes(pem(leaf, ca))
    res = app.compute({"site": "", "port": 443, "timeout": 10, "file": str(f)})
    assert [r[1:3] for r in res.rows] == [["portal.example.pk", "Test Root CA"], ["Test Root CA", "Test Root CA"]]
    assert res.rows[1][3] == "2036-01-01" and dict(res.items)["Issued by"] == "Test Root CA (Test Org)"
    assert "certificate authority, self-signed" not in res.text and "site / end certificate" in res.text
    key_file = tmp_path / "key.pem"
    key_file.write_bytes(b"-----BEGIN PRIVATE KEY-----\nMIIB\n-----END PRIVATE KEY-----\n")
    with pytest.raises(InputError, match="private key"):
        app.compute({"site": "", "port": 443, "timeout": 10, "file": str(key_file)})


@pytest.fixture
def tls_server(tmp_path):
    cert, key = make_cert("localhost", sans=["localhost"], ips=["127.0.0.1"])
    from cryptography.hazmat.primitives import serialization as s
    cf, kf = tmp_path / "c.pem", tmp_path / "k.pem"
    cf.write_bytes(pem(cert))
    kf.write_bytes(key.private_bytes(s.Encoding.PEM, s.PrivateFormat.PKCS8, s.NoEncryption()))
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cf, kf)
    lsock = socket.socket()
    lsock.bind(("127.0.0.1", 0))
    lsock.listen(5)
    stop = threading.Event()

    def serve():
        lsock.settimeout(0.2)
        while not stop.is_set():
            try:
                conn, _ = lsock.accept()
            except OSError:
                continue
            try:
                with ctx.wrap_socket(conn, server_side=True) as t:
                    t.recv(1)
            except (OSError, ssl.SSLError):
                pass

    th = threading.Thread(target=serve, daemon=True)
    th.start()
    yield lsock.getsockname()[1], str(cf)
    stop.set()
    th.join(2)
    lsock.close()


def test_fetches_from_a_local_tls_server(tls_server):
    port, cafile = tls_server
    res = app.compute({"site": f"https://127.0.0.1:{port}/login", "port": 443, "timeout": 5, "file": ""})
    items = dict(res.items)
    assert items["Trusted by this PC"].startswith("NO: ") and "self" in items["Trusted by this PC"]
    assert items["Valid for 127.0.0.1"] == "yes" and items["Issued to"] == "localhost"
    assert items["Connection"].startswith("TLSv1")
    got = core.fetch("127.0.0.1", port, 5, cafile=cafile)  # trusted when its own certificate is the root
    assert got.trusted and got.problem == "" and len(got.chain) >= 1
    assert core.describe(got.chain[0], NOW)["dns"] == ["localhost"]


def test_bad_input_is_refused(tmp_path):
    with pytest.raises(InputError, match="Type the site address"):
        core.parse_target("", 443)
    with pytest.raises(InputError, match="spaces"):
        core.parse_target("my site.pk", 443)
    with pytest.raises(InputError, match="1 to 65535|at most 65535"):
        core.parse_target("example.pk", 70000)
    assert core.parse_target("https://example.pk:8443/x", 443) == ("example.pk", 8443)
    assert core.parse_target("[::1]:9443", 443) == ("::1", 9443)
    assert core.parse_target("example.pk", "") == ("example.pk", 443)
    with pytest.raises(InputError, match="Timeout"):
        core.check_timeout("0")
    bad = tmp_path / "x.cer"
    bad.write_bytes(b"not a certificate")
    with pytest.raises(InputError, match="not a certificate"):
        core.load_file(str(bad))
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    with pytest.raises(InputError, match="refused"):
        core.fetch("127.0.0.1", port, 3)

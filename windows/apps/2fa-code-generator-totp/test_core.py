import base64
from pathlib import Path
from urllib.parse import quote

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

K1 = b"12345678901234567890"  # RFC 6238 Appendix B keys
K256 = b"12345678901234567890123456789012"
K512 = b"1234567890123456789012345678901234567890123456789012345678901234"
K1_B32 = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"


@pytest.fixture(autouse=True)
def quick_key(monkeypatch):
    monkeypatch.setattr(core, "LOG_N", 10)


def run(**kw):
    v = {"accounts": "", "qr": "", "action": "Show codes", "vault": "", "vault_password": "", "vault_confirm": "",
         "digits": "6", "period": "30", "algorithm": "SHA1", "time": "59"}
    v.update(kw)
    return app.compute(v)


def test_rfc_test_vectors():
    # RFC 4226 Appendix D (HOTP) and RFC 6238 Appendix B (TOTP, 8 digits)
    assert [core.hotp(K1, c) for c in (0, 1, 2, 9)] == ["755224", "287082", "359152", "520489"]
    assert [core.totp(K1, t, 30, 8) for t in (59, 1111111109, 1111111111, 1234567890, 2000000000, 20000000000)] == \
        ["94287082", "07081804", "14050471", "89005924", "69279037", "65353130"]
    assert core.totp(K256, 59, 30, 8, "SHA256") == "46119246"
    assert core.totp(K256, 1111111109, 30, 8, "SHA256") == "68084774"
    assert core.totp(K512, 59, 30, 8, "SHA512") == "90693936"
    assert core.totp(K512, 1111111109, 30, 8, "SHA512") == "25091201"


def test_setup_keys_links_and_table():
    spaced = "gezd gnbv gy3t qojq gezd gnbv gy3t qojq"  # as sites print it
    link = f"otpauth://totp/Bank%20Alfalah:ali%40example.pk?secret={K1_B32}&issuer=Bank%20Alfalah&digits=8&period=30"
    r = run(accounts=f"Gmail: {spaced}\n\n# a comment\n{link}", time="1111111111")
    assert r.rows[0][:4] == ["Gmail", "050471", 29, core.totp(K1, 1111111141)]  # 14050471 cut to 6 digits
    assert r.rows[1][0] == "Bank Alfalah:ali@example.pk" and r.rows[1][1] == "14050471"
    assert r.items[0] == ("Gmail", "050471") and dict(r.items)["Accounts"] == "2"
    assert dict(r.items)["Time used"] == "2005-03-18 01:58:31 UTC"
    assert run(accounts=K1_B32, time="2005-03-18T01:58:31Z").rows[0][1] == "050471"
    assert run(accounts=K1_B32, time="2005-03-18 06:58:31+05:00").rows[0][1] == "050471"


def test_google_authenticator_export_and_qr_picture(tmp_path):
    import cv2

    inner = (b"\x0a\x14" + K1 + b"\x12\x0balice@x.com" + b"\x1a\x04Bank"
             + b"\x20\x01\x28\x02\x30\x02")  # secret, name, issuer, SHA1, 8 digits, TOTP
    payload = b"\x0a" + bytes([len(inner)]) + inner + b"\x10\x01"
    uri = "otpauth-migration://offline?data=" + quote(base64.b64encode(payload).decode())
    r = run(accounts=uri)
    assert r.rows[0][0] == "Bank: alice@x.com" and r.rows[0][1] == "94287082"
    qr = cv2.QRCodeEncoder.create().encode(f"otpauth://totp/Shop?secret={K1_B32}")
    qr = cv2.resize(qr, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST)
    pic = tmp_path / "تصویر setup.png"
    pic.write_bytes(cv2.imencode(".png", qr)[1].tobytes())
    r = run(qr=str(pic))
    assert r.rows[0][0] == "Shop" and r.rows[0][1] == "287082"  # 94287082 cut to 6 digits


def test_vault_add_show_remove(tmp_path):
    vault = tmp_path / "my codes.totpvault"
    r = run(accounts=f"Gmail: {K1_B32}", action="Add these accounts to the vault", vault=str(vault),
            vault_password="vault-pass-1", vault_confirm="vault-pass-1")
    assert vault.exists() and K1_B32.encode() not in vault.read_bytes()  # the key is not stored in the clear
    assert "new vault with 1" in r.note
    r = run(accounts=f"Gmail: {K1_B32}\nGitHub: JBSWY3DPEHPK3PXP", action="Add these accounts to the vault",
            vault=str(vault), vault_password="vault-pass-1")
    assert "Added 1" in r.note and [row[0] for row in r.rows] == ["Gmail", "GitHub"]
    r = run(vault=str(vault), vault_password="vault-pass-1")
    assert [row[1] for row in r.rows][0] == "287082"
    with pytest.raises(InputError, match="Wrong vault password"):
        run(vault=str(vault), vault_password="vault-pass-2")
    r = run(accounts="gmail", action="Remove these accounts from the vault", vault=str(vault),
            vault_password="vault-pass-1")
    assert [row[0] for row in r.rows] == ["GitHub"] and (tmp_path / "my codes.totpvault.bak").exists()
    # a damaged header asking for 2^20 x 16 x 128 bytes = 2 GB of key memory is refused, not attempted
    data = vault.read_bytes()
    n = len(core.VAULT_MAGIC)
    vault.write_bytes(data[:n] + bytes([20, 16, 1]) + data[n + 3:])
    with pytest.raises(InputError, match="damaged"):
        run(vault=str(vault), vault_password="vault-pass-1")


def test_bad_input_refused_with_friendly_message(tmp_path):
    with pytest.raises(InputError, match="Line 1: .*'1'"):
        run(accounts="Gmail: GEZD1NBV")
    with pytest.raises(InputError, match="cannot be right"):
        run(accounts="ABC")
    with pytest.raises(InputError, match="HOTP"):
        run(accounts=f"otpauth://hotp/x?secret={K1_B32}&counter=1")
    with pytest.raises(InputError, match="10 to 300"):
        run(accounts=K1_B32, period="0")
    with pytest.raises(InputError, match="Unix seconds"):
        run(accounts=K1_B32, time="yesterday")
    with pytest.raises(InputError, match="between 1970"):
        run(accounts=K1_B32, time="-5")
    with pytest.raises(InputError, match="Paste a setup key"):
        run()
    with pytest.raises(InputError, match="do not match"):
        run(accounts=K1_B32, action="Add these accounts to the vault", vault=str(tmp_path / "v.totpvault"),
            vault_password="vault-pass-1", vault_confirm="vault-pass-x")
    (tmp_path / "pic.png").write_bytes(b"not a picture")
    with pytest.raises(InputError, match="could not be opened as a picture"):
        run(qr=str(tmp_path / "pic.png"))


def test_damaged_exports_odd_settings_and_wrong_qr_codes(tmp_path):
    import cv2
    import numpy as np
    from PIL import Image

    # field 1 (the secret) written as a number instead of bytes must not become a key of zero bytes
    inner = b"\x08\x14" + b"\x12\x05alice"
    payload = b"\x0a" + bytes([len(inner)]) + inner
    with pytest.raises(InputError, match="could not be read"):
        run(accounts="otpauth-migration://offline?data=" + quote(base64.b64encode(payload).decode()))
    with pytest.raises(InputError, match="Seconds per code"):
        run(accounts=K1_B32, period="3_0")          # int() would read this as 30
    with pytest.raises(InputError, match="whole number"):
        run(accounts=f"otpauth://totp/x?secret={K1_B32}&period=30.5")
    assert run(accounts=K1_B32, period="60", time="59").rows[0][2] == 1   # 60 - 59 % 60 = 1 second left
    url_qr = cv2.resize(cv2.QRCodeEncoder.create().encode("https://example.pk/menu"), None, fx=8, fy=8,
                        interpolation=cv2.INTER_NEAREST)
    pic = tmp_path / "menu.png"
    pic.write_bytes(cv2.imencode(".png", url_qr)[1].tobytes())
    with pytest.raises(InputError, match="not a 2FA setup code"):
        run(qr=str(pic))
    # a screenshot with a see-through background: dark modules on transparent pixels must still read
    code = cv2.resize(cv2.QRCodeEncoder.create().encode(f"otpauth://totp/Shop?secret={K1_B32}"), None, fx=8, fy=8,
                      interpolation=cv2.INTER_NEAREST)
    code = cv2.copyMakeBorder(code, 32, 32, 32, 32, cv2.BORDER_CONSTANT, value=255)
    rgba = np.zeros(code.shape + (4,), np.uint8)
    rgba[..., 3] = np.where(code < 128, 255, 0)       # black modules opaque, white parts fully transparent
    see_through = tmp_path / "transparent.png"
    Image.fromarray(rgba, "RGBA").save(see_through)
    r = run(qr=str(see_through))
    assert r.rows[0][0] == "Shop" and r.rows[0][1] == "287082"   # RFC 4226 vector for counter 1, cut to 6 digits

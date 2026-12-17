import base64
import hashlib
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
PW = "chai at 4 pm"


@pytest.fixture(autouse=True)
def quick_key(monkeypatch):
    monkeypatch.setattr(core, "LOG_N", 10)  # the real cost (2^17) takes a moment; the format is the same


def run(**kw):
    v = {"mode": "Encrypt", "text": "", "password": PW, "confirm": PW}
    v.update(kw)
    return app.compute(v)


def test_layout_decrypts_with_an_independent_implementation():
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    line = core.encrypt("Bank PIN hint: Ammi's birthday", PW)
    assert line.startswith("smallapps-text1:")
    raw = base64.urlsafe_b64decode(line[16:] + "=" * (-len(line[16:]) % 4))
    # 32-byte header + 30 bytes of text + 16-byte tag
    assert len(raw) == 32 + 30 + 16 and raw[:4] == bytes([1, 10, 8, 1])
    key = hashlib.scrypt(PW.encode(), salt=raw[4:20], n=1024, r=8, p=1, dklen=32)
    assert AESGCM(key).decrypt(raw[20:32], raw[32:], raw[:32]) == b"Bank PIN hint: Ammi's birthday"


def test_round_trip_unicode_and_pasted_with_line_breaks():
    msg = "Locker code 4471\nسلام، کل ملتے ہیں\n🙂"
    r = run(text=msg)
    out = r.text
    assert dict(r.items)["Encrypted"] == f"{len(msg)} characters"
    assert run(text=msg).text != out  # fresh salt and nonce every time
    wrapped = "\n".join(out[i:i + 40] for i in range(0, len(out), 40)) + "\n"  # as an e-mail app wraps it
    r = run(mode="Decrypt", text=wrapped, confirm="")
    assert r.text == msg and dict(r.items)["Lines"] == "3"
    assert dict(r.items)["Characters"] == str(len(msg))


def test_wrong_password_and_changed_text_are_refused():
    out = core.encrypt("meet at 5", PW)
    with pytest.raises(InputError, match="Wrong password"):
        core.decrypt(out, "chai at 5 pm")
    i = len(out) - 10
    changed = out[:i] + ("A" if out[i] != "A" else "B") + out[i + 1:]
    with pytest.raises(InputError, match="changed or cut"):
        core.decrypt(changed, PW)
    with pytest.raises(InputError, match="incomplete|changed or cut"):
        core.decrypt(out[:30], PW)
    with pytest.raises(InputError, match="should start with"):
        core.decrypt("hello there", PW)
    with pytest.raises(InputError, match="do not belong"):
        core.decrypt(core.PREFIX + "abc$def", PW)


def test_bad_input_refused_with_friendly_message():
    with pytest.raises(InputError, match="Type or paste"):
        run(text="")
    with pytest.raises(InputError, match="at least 8"):
        run(text="x", password="1234", confirm="1234")
    with pytest.raises(InputError, match="do not match"):
        run(text="x", confirm="other one")
    with pytest.raises(InputError, match="Paste the encrypted"):
        run(mode="Decrypt", text="  \n ")
    with pytest.raises(InputError, match="longer than"):
        run(text="a" * (core.MAX_CHARS + 1))
    with pytest.raises(InputError, match="broken character"):
        run(text="half an emoji \ud83d")
    with pytest.raises(InputError, match="Choose Encrypt"):
        run(mode="Scramble", text="x")


def test_emoji_halves_from_the_text_box_are_joined_and_greedy_headers_refused():
    # Tk on Windows can hand an emoji over as its two UTF-16 halves; it must encrypt as the real emoji
    r = run(text="ok \ud83d\ude42")
    assert dict(r.items)["Encrypted"] == "4 characters"
    assert core.decrypt(r.text, PW) == "ok \U0001F642"
    raw = base64.urlsafe_b64decode(r.text[16:] + "=" * (-len(r.text[16:]) % 4))
    greedy = raw[:1] + bytes([20, 16, 1]) + raw[4:]  # 2^20 x 16 x 128 bytes = 2 GB of scrypt memory
    line = core.PREFIX + base64.urlsafe_b64encode(greedy).decode().rstrip("=")
    with pytest.raises(InputError, match="changed or cut"):
        core.decrypt(line, PW)

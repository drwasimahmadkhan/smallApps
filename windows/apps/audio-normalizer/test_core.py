import math
import wave
from pathlib import Path

import numpy as np
import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def write_wav(path, samples, rate=48000, width=2):
    """samples: float array (frames,) or (frames, channels) in -1..1."""
    x = np.asarray(samples, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, None]
    with wave.open(str(path), "wb") as w:
        w.setnchannels(x.shape[1])
        w.setsampwidth(width)
        w.setframerate(rate)
        if width == 2:
            w.writeframes(np.round(x * 32767).astype("<i2").tobytes())
        else:  # 24-bit, packed by hand
            v = np.round(x * 8388607).astype(np.int64).reshape(-1)
            v = np.where(v < 0, v + (1 << 24), v)
            w.writeframes(bytes(b for s in v for b in (s & 255, (s >> 8) & 255, (s >> 16) & 255)))
    return path


def read_wav(path):
    with wave.open(str(path), "rb") as w:
        assert w.getsampwidth() == 2
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, w.getnchannels())


def sine(freq=1000.0, amp=1.0, seconds=3.0, rate=48000):
    t = np.arange(int(rate * seconds)) / rate
    return amp * np.sin(2 * np.pi * freq * t)


def form(**kw):
    v = {"files": "", "folder": "", "subfolders": False, "mode": core.LOUDNESS, "target": -16, "ceiling": -1,
         "measure_only": False, "out": ""}
    v.update(kw)
    return v


def test_loudness_matches_the_bs1770_reference(tmp_path):
    # BS.1770-4: a 0 dBFS 1 kHz sine in one channel reads -3.01 LUFS; the same in two channels reads 0.00.
    _, m = core.measure(write_wav(tmp_path / "mono.wav", sine(amp=32767 / 32767)))
    assert abs(m.lufs - (-3.01)) < 0.02 and abs(m.peak - 32767 / 32768) < 1e-6
    _, m = core.measure(write_wav(tmp_path / "st.wav", np.stack([sine(amp=0.5)] * 2, axis=1)))
    assert abs(m.lufs - (-3.01 - 6.02 + 3.01)) < 0.02            # half amplitude -6.02 dB, two channels +3.01
    # 44.1 kHz gives the same answer for the same tone
    _, m = core.measure(write_wav(tmp_path / "cd.wav", sine(amp=0.5, rate=44100), rate=44100))
    assert abs(m.lufs - (-9.03)) < 0.02


def test_loudness_matches_time_domain_filtering(tmp_path):
    # an independent check: the standard 48 kHz K-weighting biquads run sample by sample
    b1, a1 = (1.53512485958697, -2.69169618940638, 1.19839281085285), (-1.69065929318241, 0.73248077421585)
    b2, a2 = (1.0, -2.0, 1.0), (-1.99004745483398, 0.99007225036621)

    def biquad(b, a, x):
        y, x1, x2, y1, y2 = [], 0.0, 0.0, 0.0, 0.0
        for v in x:
            o = b[0] * v + b[1] * x1 + b[2] * x2 - a[0] * y1 - a[1] * y2
            x2, x1, y2, y1 = x1, v, y1, o
            y.append(o)
        return np.array(y)

    rng = np.random.default_rng(5)
    t = np.arange(72000) / 48000
    sig = (0.3 * np.sin(2 * np.pi * 60 * t) + 0.2 * np.sin(2 * np.pi * 2500 * t)
           + 0.05 * rng.standard_normal(len(t))) * (0.6 + 0.4 * np.sin(2 * np.pi * 1.3 * t))
    p = write_wav(tmp_path / "mix.wav", sig)
    x = read_wav(p)[:, 0] / 32768.0
    y = biquad(b2, a2, biquad(b1, a1, x))
    ms = [float(np.mean(y[i * 4800:(i + 1) * 4800] ** 2)) for i in range(15)]
    blocks = [sum(ms[i:i + 4]) / 4 for i in range(12)]
    ref = -0.691 + 10 * math.log10(sum(blocks) / len(blocks))  # every block is above both gates here
    _, m = core.measure(p)
    assert abs(m.lufs - ref) < 0.05


def test_normalize_to_loudness_and_peak(tmp_path):
    quiet = write_wav(tmp_path / "quiet.wav", sine(amp=0.5))          # -9.03 LUFS, peak -6.02 dBFS
    soft = write_wav(tmp_path / "soft.wav", sine(amp=0.25, freq=440))
    r = core.run(form(files=f"{quiet};{soft}", target=-16))
    assert r["done"] == 2 and Path(r["out"]).name == "Normalized"
    out = read_wav(Path(r["out"]) / "quiet.wav")
    want = 0.5 * 10 ** ((-16 - (-9.03)) / 20) * 32767                  # -6.97 dB -> 7335
    assert abs(int(np.max(np.abs(out))) - want) < want * 0.005
    assert r["rows"][0][3] == "-7.0 dB" and r["rows"][0][4] == "-16.0 LUFS"
    assert abs(r["after"][0] - r["after"][1]) < 0.01                   # now equally loud
    r = core.run(form(files=str(soft), mode=core.PEAK, ceiling=-1))
    out = read_wav(Path(r["out"]) / "soft.wav")
    assert abs(int(np.max(np.abs(out))) - 0.8913 * 32767) <= 3         # -1 dBFS = 0.8913 of full scale
    assert Path(r["out"]).name == "Normalized (2)"                     # a second run never overwrites
    # a spiky file: the loudness target would clip, so the gain stops at the ceiling
    spiky = sine(amp=0.02)
    spiky[1000] = 0.9
    r = core.run(form(files=str(write_wav(tmp_path / "spiky.wav", spiky)), target=-10, ceiling=-1))
    assert "limited so peaks stay at -1 dBFS" in r["rows"][0][6]
    assert r["rows"][0][5] == "-1.0 dBFS"


def test_24_bit_measure_only_and_bad_input(tmp_path):
    p24 = write_wav(tmp_path / "hi.wav", sine(amp=0.5, seconds=1.0), width=3)
    r = core.run(form(files=str(p24), measure_only=True))
    assert r["rows"][0][1] == "-9.0 LUFS" and r["rows"][0][2] == "-6.0 dBFS" and r["out"] == ""
    assert "24-bit" in r["rows"][0][6]
    r = core.run(form(files=str(p24), target=-15))
    with wave.open(str(Path(r["out"]) / "hi.wav"), "rb") as w:
        assert w.getsampwidth() == 3 and w.getnframes() == 48000
    silent = write_wav(tmp_path / "silent.wav", np.zeros(48000))
    flt = tmp_path / "float.wav"   # a 32-bit float WAV (format 3), built by hand
    data = np.zeros(100, "<f4").tobytes()
    fmt = (3).to_bytes(2, "little") + (1).to_bytes(2, "little") + (48000).to_bytes(4, "little") \
        + (192000).to_bytes(4, "little") + (4).to_bytes(2, "little") + (32).to_bytes(2, "little")
    flt.write_bytes(b"RIFF" + (4 + 24 + 8 + len(data)).to_bytes(4, "little") + b"WAVEfmt "
                    + (16).to_bytes(4, "little") + fmt + b"data" + len(data).to_bytes(4, "little") + data)
    r = core.run(form(files=f"{silent};{flt}"))
    assert r["failed"] == 2 and "silent" in r["rows"][0][6] and "float" in r["rows"][1][6]
    with pytest.raises(InputError, match="valid number"):
        core.run(form(files=str(p24), target="loud"))
    with pytest.raises(InputError, match="at most -5"):
        core.run(form(files=str(p24), target=3))
    (tmp_path / "song.mp3").write_bytes(b"ID3")
    with pytest.raises(InputError, match="not a WAV"):
        core.run(form(files=str(tmp_path / "song.mp3")))
    res = app.compute(form(files=str(p24), measure_only=True))
    assert dict(res.items)["Written"] == "nothing (measure only)"


def test_ebu_reference_locked_file_and_own_output_folder(tmp_path, monkeypatch):
    # EBU Tech 3341 test 1: a 1 kHz sine at -23 dBFS in both stereo channels must read -23.0 LUFS (+-0.1)
    a = 10 ** (-23 / 20)
    src = tmp_path / "talks"
    src.mkdir()
    ref = write_wav(src / "ref.wav", np.column_stack([sine(amp=a, seconds=4.0)] * 2))
    _, m = core.measure(ref)
    assert abs(m.lufs - (-23.0)) < 0.1 and abs(core.db(m.peak) - (-23.0)) < 0.01
    write_wav(src / "locked.wav", sine(amp=0.25, seconds=1.0))
    real_open = core.wave.open

    def locked(f, mode=None):
        if str(f).endswith("locked.wav"):
            raise PermissionError(13, "Permission denied")
        return real_open(f, mode)

    monkeypatch.setattr(core.wave, "open", locked)
    out = src / "loud"                                      # a save folder chosen inside the source folder
    r = core.run(form(folder=str(src), subfolders=True, target=-20, out=str(out)))
    assert r["done"] == 1 and r["failed"] == 1               # one locked file is skipped, not a crash
    assert r["rows"][0][0] == "locked.wav" and "could not be opened" in r["rows"][0][6]
    assert r["rows"][1][3] == "+3.0 dB"                      # -23 LUFS to -20 LUFS
    r = core.run(form(folder=str(src), subfolders=True, target=-20, out=str(out), measure_only=True))
    assert [row[0] for row in r["rows"]] == ["locked.wav", "ref.wav"]   # loud/ref.wav is not picked up again

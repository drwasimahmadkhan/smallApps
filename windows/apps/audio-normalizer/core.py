"""Audio Normalizer core: make WAV files equally loud (or bring their peaks to one level).

Loudness is measured the way ITU-R BS.1770-4 / EBU R128 describe it (LUFS): each channel goes through the
standard "K-weighting" filter (a high shelf of about +4 dB above 2 kHz and a high-pass below about 40 Hz),
the mean square is taken over 400 ms blocks that overlap by 75 %, blocks quieter than -70 LUFS are ignored,
then blocks more than 10 LU below the average of the rest are ignored too, and
loudness = -0.691 + 10 * log10(sum over channels of weight * mean square).
The filter is applied per 100 ms piece in the frequency domain (its standard 48 kHz response, read at the real
frequency of each FFT bin, so any sample rate works); this matches time-domain filtering to about 0.01 LU on
test signals. A full-scale 1 kHz sine in one channel measures -3.01 LUFS, as the standard says it must.

Peaks are sample peaks (the largest sample value), not oversampled "true peaks", so keep the ceiling at -1 dBFS
or lower for files that will be converted to MP3 later. There is no limiter: when the loudness target would
push the peaks over the ceiling, the gain is reduced so nothing clips, and the table says so.

WAV only (8, 16, 24 or 32-bit integer PCM): MP3 and other compressed formats cannot be decoded without extra
software. The sound is changed only in level. Other chunks of the WAV (such as LIST tags) are not copied.
"""
from __future__ import annotations

import math
import os
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from smallapps_win.files import (WalkStats, is_link, move_no_replace, remove_partial, split_paths, unique_path,
                                 walk_files, write_error_message)
from smallapps_win.spec import fail, number

LOUDNESS, PEAK = "Loudness (LUFS, as streaming services measure)", "Peak level (loudest sample)"
MODES = [LOUDNESS, PEAK]
OUT_NAME = "Normalized"
MAX_GAIN = 30.0          # dB: raising a file further mostly raises its hiss
MAX_FILES = 2000
CHUNK_PIECES = 50        # 100 ms pieces read at a time (5 seconds)

# K-weighting at 48 kHz, from ITU-R BS.1770-4 (stage 1: high shelf, stage 2: RLB high-pass)
_B1, _A1 = (1.53512485958697, -2.69169618940638, 1.19839281085285), (1.0, -1.69065929318241, 0.73248077421585)
_B2, _A2 = (1.0, -2.0, 1.0), (1.0, -1.99004745483398, 0.99007225036621)


def k_weight_power(freqs: np.ndarray) -> np.ndarray:
    """|H(f)|^2 of the K-weighting filter at the given frequencies (Hz)."""
    z = np.exp(-2j * np.pi * np.minimum(freqs, 24000.0) / 48000.0)

    def h(b, a):
        return (b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)

    return np.abs(h(_B1, _A1) * h(_B2, _A2)) ** 2


def channel_weights(n: int) -> np.ndarray:
    """BS.1770 weights: 1.0 for front channels; for 5.1 (L R C LFE Ls Rs) the LFE is left out and the
    surrounds count 1.41. Other layouts weigh every channel 1.0."""
    if n == 6:
        return np.array([1.0, 1.0, 1.0, 0.0, 1.41, 1.41])
    return np.ones(n)


@dataclass
class Info:
    rate: int
    channels: int
    width: int           # bytes per sample
    frames: int


def wav_info(path: Path) -> Info:
    try:
        with wave.open(str(path), "rb") as w:
            info = Info(w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes())
    except wave.Error as e:
        msg = str(e)
        if "format" in msg:
            raise ValueError("not plain PCM (32-bit float or compressed WAVs are not supported)") from e
        raise ValueError(f"not a readable WAV file ({msg})") from e
    except EOFError as e:
        raise ValueError("the WAV file is cut short") from e
    except OSError as e:  # locked by another program, no permission, removed meanwhile: skip this one file
        raise ValueError(f"could not be opened ({e.strerror or e})") from e
    if info.width not in (1, 2, 3, 4):
        raise ValueError(f"{info.width * 8}-bit samples are not supported")
    if not 1 <= info.channels <= 8:
        raise ValueError(f"{info.channels} channels are not supported (1 to 8)")
    if not 4000 <= info.rate <= 384000:
        raise ValueError(f"sample rate {info.rate} Hz is not supported")
    return info


def to_float(raw: bytes, width: int, channels: int) -> np.ndarray:
    """PCM bytes -> float samples in -1..1, shape (frames, channels)."""
    if width == 1:
        x = (np.frombuffer(raw, np.uint8).astype(np.float64) - 128.0) / 128.0
    elif width == 2:
        x = np.frombuffer(raw, "<i2").astype(np.float64) / 32768.0
    elif width == 3:
        b = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.int32)
        v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        v = np.where(v >= 1 << 23, v - (1 << 24), v)
        x = v.astype(np.float64) / float(1 << 23)
    else:
        x = np.frombuffer(raw, "<i4").astype(np.float64) / float(1 << 31)
    return x.reshape(-1, channels)


def from_float(x: np.ndarray, width: int) -> bytes:
    """Float samples -> PCM bytes, rounded to the nearest step and kept inside the format's range."""
    flat = x.reshape(-1)
    if width == 1:
        return np.clip(np.rint(flat * 128.0) + 128, 0, 255).astype(np.uint8).tobytes()
    if width == 2:
        return np.clip(np.rint(flat * 32768.0), -32768, 32767).astype("<i2").tobytes()
    if width == 3:
        v = np.clip(np.rint(flat * float(1 << 23)), -(1 << 23), (1 << 23) - 1).astype(np.int32)
        v = np.where(v < 0, v + (1 << 24), v).astype(np.uint32)
        out = np.empty((len(v), 3), np.uint8)
        out[:, 0], out[:, 1], out[:, 2] = v & 0xFF, (v >> 8) & 0xFF, (v >> 16) & 0xFF
        return out.tobytes()
    return np.clip(np.rint(flat * float(1 << 31)), -(1 << 31), (1 << 31) - 1).astype("<i4").tobytes()


def db(x: float) -> float:
    return 20 * math.log10(x) if x > 0 else -math.inf


@dataclass
class Measure:
    lufs: float          # -inf when silent or below the gate
    peak: float          # largest absolute sample, 0..1
    seconds: float


def measure(path: Path) -> tuple[Info, Measure]:
    info = wav_info(path)
    n = max(1, round(info.rate * 0.1))         # one 100 ms piece
    weight = k_weight_power(np.fft.rfftfreq(n, 1.0 / info.rate))
    gains = channel_weights(info.channels)
    pieces: list[float] = []
    peak = 0.0
    tail = np.zeros((0, info.channels))
    with wave.open(str(path), "rb") as w:
        while True:
            raw = w.readframes(n * CHUNK_PIECES)
            if not raw:
                break
            x = to_float(raw[:len(raw) - len(raw) % (info.width * info.channels)], info.width, info.channels)
            if len(x):
                peak = max(peak, float(np.max(np.abs(x))))
            x = np.concatenate([tail, x]) if len(tail) else x
            whole = len(x) // n
            if whole:
                blocks = x[:whole * n].reshape(whole, n, info.channels)
                spec = np.abs(np.fft.rfft(blocks, axis=1)) ** 2          # (pieces, bins, channels)
                spec[:, 1:, :] *= 2                                      # one-sided spectrum
                if n % 2 == 0:
                    spec[:, -1, :] /= 2
                ms = (spec * weight[None, :, None]).sum(axis=1) / (n * n)   # mean square per piece and channel
                pieces.extend((ms * gains[None, :]).sum(axis=1).tolist())
            tail = x[whole * n:]
    seconds = info.frames / info.rate
    return info, Measure(gated_loudness(pieces), peak, seconds)


def gated_loudness(pieces: list[float]) -> float:
    """Integrated loudness from the weighted mean squares of 100 ms pieces (400 ms blocks, 75 % overlap)."""
    p = np.asarray(pieces, dtype=np.float64)
    if len(p) == 0:
        return -math.inf
    if len(p) < 4:                        # shorter than one block: use what there is
        blocks = np.array([p.mean()])
    else:
        c = np.concatenate([[0.0], np.cumsum(p)])
        blocks = (c[4:] - c[:-4]) / 4.0
    with np.errstate(divide="ignore"):
        lb = -0.691 + 10 * np.log10(blocks)
    kept = blocks[lb > -70.0]
    if not len(kept):
        return -math.inf
    rel = -0.691 + 10 * math.log10(kept.mean()) - 10.0
    kept = blocks[(lb > -70.0) & (lb > rel)]
    return -0.691 + 10 * math.log10(kept.mean())


def plan_gain(m: Measure, mode: str, target: float, ceiling: float) -> tuple[float, str]:
    """(gain in dB, why it was limited or '')."""
    if m.peak <= 0:
        raise ValueError("the file is silent")
    pk = db(m.peak)
    if mode == PEAK:
        gain, why = ceiling - pk, ""
    else:
        if m.lufs == -math.inf:
            raise ValueError("too quiet to measure (below -70 LUFS)")
        gain, why = target - m.lufs, ""
        if pk + gain > ceiling:
            gain, why = ceiling - pk, f"limited so peaks stay at {ceiling:g} dBFS"
    if gain > MAX_GAIN:
        gain, why = MAX_GAIN, f"raised by the most allowed ({MAX_GAIN:g} dB)"
    return gain, why


def write_gain(src: Path, info: Info, gain_db: float, out: Path) -> Path:
    g = 10 ** (gain_db / 20)
    dest = unique_path(out)
    tmp = unique_path(dest.with_name(dest.name + ".part"))
    try:
        with wave.open(str(src), "rb") as r, wave.open(str(tmp), "wb") as w:
            w.setnchannels(info.channels)
            w.setsampwidth(info.width)
            w.setframerate(info.rate)
            step = max(1, round(info.rate * 0.1)) * CHUNK_PIECES
            while True:
                raw = r.readframes(step)
                if not raw:
                    break
                raw = raw[:len(raw) - len(raw) % (info.width * info.channels)]
                w.writeframes(from_float(to_float(raw, info.width, info.channels) * g, info.width))
        move_no_replace(tmp, dest)
    except FileExistsError:
        remove_partial(tmp)
        raise ValueError(f"a file named {dest.name} appeared meanwhile; nothing written")
    except OSError as e:
        remove_partial(tmp)
        raise ValueError(write_error_message(dest, e)) from e
    except BaseException:
        remove_partial(tmp)
        raise
    return dest


def collect(files: str, folder: str, subfolders: bool, out: str = "") -> tuple[list[Path], WalkStats]:
    st = WalkStats()
    found: list[Path] = []
    if (files or "").strip():
        found += split_paths(files, "WAV files", suffixes=(".wav", ".wave"))
    f = (folder or "").strip().strip('"')
    if f:
        d = Path(f)
        if not d.is_dir():
            fail(f"Folder not found: {d}")
        # results of earlier runs ("Normalized", or the chosen save folder) are not normalized again
        found += sorted((p for p in walk_files(d, subfolders, skip=[out], skip_names=[OUT_NAME], stats=st)
                       if p.suffix.lower() in (".wav", ".wave")), key=lambda p: str(p).lower())
    if not (files or "").strip() and not f:
        fail("Choose some WAV files or a folder of WAV files.")
    seen, uniq = set(), []
    for p in found:
        k = os.path.normcase(os.path.abspath(p))
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    if not uniq:
        fail("No WAV files found there. This app works on WAV files only (not MP3).")
    if len(uniq) > MAX_FILES:
        fail(f"That is {len(uniq):,} files. Choose at most {MAX_FILES:,} at a time.")
    return uniq, st


def fmt(x: float, unit: str) -> str:
    return "silent" if x == -math.inf else f"{x:.1f} {unit}"


def run(v: dict) -> dict:
    mode = v.get("mode") or LOUDNESS
    if mode not in MODES:
        fail("Choose loudness or peak.")
    target = number(v.get("target"), "Target loudness", minimum=-40, maximum=-5)
    ceiling = number(v.get("ceiling"), "Highest peak", minimum=-20, maximum=0)
    only_measure = bool(v.get("measure_only"))
    paths, st = collect(v.get("files", ""), v.get("folder", ""), bool(v.get("subfolders")),
                        str(v.get("out") or "").strip().strip('"'))
    out_dir = None
    rows, done, failed, lufs_after = [], 0, 0, []
    for p in paths:
        try:
            if is_link(p):
                raise ValueError("it is a link, not a file")
            info, m = measure(p)
            before = [fmt(m.lufs, "LUFS"), fmt(db(m.peak), "dBFS")]
            if only_measure:
                rows.append([p.name, *before, "", "", "", f"{m.seconds:.1f} s, {info.rate} Hz, "
                             f"{info.width * 8}-bit, {info.channels} ch"])
                continue
            gain, why = plan_gain(m, mode, target, ceiling)
            if out_dir is None:
                o = str(v.get("out") or "").strip().strip('"')
                out_dir = Path(o) if o else unique_path(paths[0].parent / OUT_NAME)
                try:
                    out_dir.mkdir(parents=True, exist_ok=True)
                except OSError as e:
                    fail(f"Cannot make the folder {out_dir} ({e.strerror or e}). Choose another folder.")
            dest = write_gain(p, info, gain, out_dir / p.name)
            after = m.lufs + gain if m.lufs != -math.inf else -math.inf
            lufs_after.append(after)
            rows.append([p.name, *before, f"{gain:+.1f} dB", fmt(after, "LUFS"), fmt(db(m.peak) + gain, "dBFS"),
                         f"Saved as {dest.name}" + (f" ({why})" if why else "")])
            done += 1
        except ValueError as e:
            failed += 1
            rows.append([p.name, "", "", "", "", "", f"Skipped: {e}"])
    return {"rows": rows, "done": done, "failed": failed, "files": len(paths), "out": str(out_dir or ""),
            "measure_only": only_measure, "after": lufs_after, "links": st.links, "mode": mode}

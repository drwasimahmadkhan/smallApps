"""Audio Recorder: record the microphone to WAV with Windows' own MCI sound recorder (winmm, no extra
packages), and optionally turn the recording into MP3 with the user's FFmpeg. The MCI command strings, the WAV
header reader and the recorder's states are pure and tested without a microphone."""
from __future__ import annotations

import array
import atexit
import os
import queue
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from smallapps_win.files import move_no_replace, remove_partial, unique_path, walk_files, write_error_message
from smallapps_win.live import Display, LiveView, Stopwatch, Tick, clock
from smallapps_win.spec import InputError, Result, fail, human_size, number

QUALITIES = {
    "Voice (mono, 22,050 Hz)": (22050, 1),
    "Standard (mono, 44,100 Hz)": (44100, 1),
    "CD quality (stereo, 44,100 Hz)": (44100, 2),
    "Studio (stereo, 48,000 Hz)": (48000, 2),
}
FORMATS = ["WAV (works without anything else)", "MP3 (needs FFmpeg)"]
MP3_RATES = ["64 kbps (voice)", "128 kbps", "192 kbps"]
BITS = 16
MAX_MINUTES = 240
ORPHAN_SECONDS = 3.0   # the recorder window stopped updating (it was closed): stop and save the recording
ALIAS = "smallapps_rec"
FFMPEG_HINT = ("MP3 needs FFmpeg, a free program from https://ffmpeg.org/download.html (for Windows it links to "
               "ready-made builds such as gyan.dev's 'release essentials' zip; unzip it to C:\\ffmpeg, or run "
               "winget install Gyan.FFmpeg). Or choose WAV, which needs nothing else.")
PRIVACY_HINT = ("Check that a microphone is plugged in and chosen as the input in Settings > System > Sound, and "
                "that Settings > Privacy & security > Microphone lets desktop apps use it.")


# ---------- settings ----------

@dataclass
class Settings:
    folder: Path
    prefix: str
    rate: int
    channels: int
    mp3_kbps: int | None          # None = keep WAV
    max_seconds: float
    ffmpeg: Path | None = None
    keep_wav: bool = False

    @property
    def bytes_per_second(self) -> int:
        return self.rate * self.channels * BITS // 8


def clean_prefix(text: str) -> str:
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", str(text or "")).strip().rstrip(". ")
    return s[:60] or "Recording"


def read_settings(folder: str, prefix: str, quality: str, fmt: str, mp3_rate: str, max_minutes, ffmpeg: str = "",
                  keep_wav: bool = False, find_ffmpeg=None) -> Settings:
    v = (folder or "").strip().strip('"')
    if not v:
        fail("Choose the folder where recordings are saved.")
    if not Path(v).is_dir():
        fail(f"Folder not found: {v}")
    if quality not in QUALITIES:
        fail("Choose the recording quality.")
    if fmt not in FORMATS:
        fail("Choose WAV or MP3.")
    minutes = number(max_minutes, "Stop by itself after (minutes)", minimum=1, maximum=MAX_MINUTES)
    rate, ch = QUALITIES[quality]
    st = Settings(Path(v), clean_prefix(prefix), rate, ch, None, minutes * 60, None, bool(keep_wav))
    if fmt == FORMATS[1]:
        if mp3_rate not in MP3_RATES:
            fail("Choose the MP3 bitrate.")
        st.mp3_kbps = int(mp3_rate.split()[0])
        st.ffmpeg = (find_ffmpeg or locate_ffmpeg)(ffmpeg)   # checked now, before anything is recorded
    return st


def locate_ffmpeg(chosen: str = "", candidates: list[Path] | None = None) -> Path:
    """The user's ffmpeg: the chosen file (or a folder holding it), else PATH and the usual install folders."""
    v = (chosen or "").strip().strip('"')
    if v:
        p = Path(v)
        if p.is_dir():
            p = next((c for c in (p / "ffmpeg.exe", p / "bin" / "ffmpeg.exe", p / "ffmpeg") if c.is_file()), p)
        if not p.is_file():
            fail(f"FFmpeg program not found: {v}. " + FFMPEG_HINT)
        if p.stem.lower() != "ffmpeg":
            fail(f"{p.name} is not FFmpeg. Choose the file named ffmpeg.exe.")
        return p
    if candidates is None:
        exe = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
        found = shutil.which(exe)
        candidates = [Path(found)] if found else []
        if sys.platform == "win32":
            env = os.environ
            candidates += [Path(env.get("SystemDrive", "C:") + "\\") / "ffmpeg" / "bin" / exe]
            if env.get("LOCALAPPDATA"):
                candidates.append(Path(env["LOCALAPPDATA"]) / "Microsoft" / "WinGet" / "Links" / exe)
            if env.get("ProgramFiles"):
                candidates.append(Path(env["ProgramFiles"]) / "ffmpeg" / "bin" / exe)
            if env.get("ProgramData"):
                candidates.append(Path(env["ProgramData"]) / "chocolatey" / "bin" / exe)
            if env.get("USERPROFILE"):
                candidates.append(Path(env["USERPROFILE"]) / "scoop" / "shims" / exe)
    for c in candidates:
        if c.is_file():
            return c
    fail("FFmpeg was not found. " + FFMPEG_HINT)


# ---------- Windows MCI command strings ----------

def mci_commands(rate: int, channels: int, bits: int = BITS, alias: str = ALIAS) -> dict:
    """The MCI strings that record PCM sound: open a new waveaudio device, set its format (the order of the
    'set' words matters to MCI), record, stop, save and close."""
    align = channels * bits // 8
    return {
        "open": f"open new type waveaudio alias {alias}",
        "set": (f"set {alias} time format ms bitspersample {bits} channels {channels} samplespersec {rate} "
                f"bytespersec {rate * align} alignment {align}"),
        "record": f"record {alias}",
        "stop": f"stop {alias}",
        "close": f"close {alias}",
    }


def mci_save(path: Path | str, alias: str = ALIAS) -> str:
    p = str(path)
    if '"' in p:
        fail("The save path cannot contain a double quote.")
    return f'save {alias} "{p}"'


def win_mci_send(command: str) -> str:
    """Send one MCI string with winmm.mciSendStringW; a failure raises InputError with Windows' own words."""
    if sys.platform != "win32":
        fail("Recording uses Windows' sound recorder (MCI), so it works on Windows only.")
    import ctypes
    from ctypes import wintypes

    winmm = ctypes.windll.winmm
    winmm.mciSendStringW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.UINT, wintypes.HANDLE]
    winmm.mciSendStringW.restype = wintypes.DWORD
    winmm.mciGetErrorStringW.argtypes = [wintypes.DWORD, wintypes.LPWSTR, wintypes.UINT]
    buf = ctypes.create_unicode_buffer(512)
    err = winmm.mciSendStringW(command, buf, 512, None)
    if err:
        msg = ctypes.create_unicode_buffer(512)
        winmm.mciGetErrorStringW(err, msg, 512)
        raise InputError(f"Windows sound recorder error {err}: {msg.value or 'unknown'}")
    return buf.value


class MciThread:
    """Runs every MCI command on one thread of its own, because an MCI device belongs to the thread that
    opened it; buttons, the time limit and the closed-window check can then all stop the same recording."""

    def __init__(self, send=win_mci_send):
        self.send = send
        self.q: queue.Queue = queue.Queue()
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def _loop(self) -> None:
        while True:
            cmd, box, done = self.q.get()
            try:
                box["result"] = self.send(cmd)
            except Exception as e:
                box["error"] = e
            done.set()

    def __call__(self, cmd: str) -> str:
        if threading.current_thread() is self.thread:
            return self.send(cmd)
        box, done = {}, threading.Event()
        self.q.put((cmd, box, done))
        if not done.wait(600):          # saving a long recording can take a while
            fail("Windows' sound recorder did not answer for 10 minutes.")
        if "error" in box:
            raise box["error"]
        return box.get("result", "")


_MCI: MciThread | None = None


def mci_send(cmd: str) -> str:
    global _MCI
    if _MCI is None:
        _MCI = MciThread()
    return _MCI(cmd)


# ---------- reading WAV files ----------

@dataclass
class WavInfo:
    channels: int
    rate: int
    bits: int
    data_bytes: int
    peak: float | None = None     # loudest sample, 0..1 (16-bit PCM only)

    @property
    def seconds(self) -> float:
        frame = self.channels * self.bits // 8
        return self.data_bytes / frame / self.rate if frame and self.rate else 0.0

    @property
    def peak_db(self) -> float | None:
        import math
        if self.peak is None:
            return None
        return -math.inf if self.peak <= 0 else 20 * math.log10(self.peak)


def wav_info(path: Path | str, with_peak: bool = True) -> WavInfo:
    """Read a WAV file's header (RIFF/RF64 chunks, PCM or WAVE_FORMAT_EXTENSIBLE PCM) and, for 16-bit sound,
    the loudest sample, read in pieces so long recordings use little memory."""
    p = Path(path)
    try:
        f = open(p, "rb")
    except OSError as e:
        fail(f"Cannot open {p.name}: {e.strerror or e}")
    with f:
        head = f.read(12)
        if len(head) < 12 or head[:4] not in (b"RIFF", b"RF64") or head[8:12] != b"WAVE":
            fail(f"{p.name} is not a WAV file.")
        fmt = None
        size64 = None
        while True:
            ch = f.read(8)
            if len(ch) < 8:
                break
            cid, size = ch[:4], struct.unpack("<I", ch[4:])[0]
            if cid == b"ds64":
                body = f.read(size)
                size64 = struct.unpack("<Q", body[8:16])[0] if len(body) >= 16 else None
                f.seek(size & 1, 1)
                continue
            if cid == b"fmt ":
                body = f.read(size)
                if len(body) < 16:
                    fail(f"{p.name} has a damaged format header.")
                tag, channels, rate, _bps, _align, bits = struct.unpack("<HHIIHH", body[:16])
                if tag == 0xFFFE and len(body) >= 26:
                    tag = struct.unpack("<H", body[24:26])[0]
                if tag != 1:
                    fail(f"{p.name} is not plain PCM sound (format {tag}).")
                if not channels or not rate or bits not in (8, 16, 24, 32):
                    fail(f"{p.name} has an unreadable format header.")
                fmt = (channels, rate, bits)
                f.seek(size & 1, 1)
                continue
            if cid == b"data":
                if fmt is None:
                    fail(f"{p.name} has its sound before its format header.")
                if size == 0xFFFFFFFF and size64 is not None:
                    size = size64
                start = f.tell()
                f.seek(0, 2)
                size = min(size, f.tell() - start)     # a recording cut short keeps what is there
                info = WavInfo(*fmt, data_bytes=size)
                if with_peak and fmt[2] == 16:
                    f.seek(start)
                    info.peak = _peak16(f, size)
                return info
            f.seek(size + (size & 1), 1)
    fail(f"{p.name} has no sound data.")


def _peak16(f, size: int) -> float:
    peak, left = 0, size - size % 2
    while left > 0:
        chunk = f.read(min(left, 1 << 20))
        if not chunk:
            break
        chunk = chunk[: len(chunk) - len(chunk) % 2]
        left -= len(chunk)
        a = array.array("h")
        a.frombytes(chunk)
        if sys.byteorder == "big":
            a.byteswap()
        if a:
            peak = max(peak, max(a), -min(a))
    return min(1.0, peak / 32768)


def describe(info: WavInfo) -> str:
    ch = {1: "mono", 2: "stereo"}.get(info.channels, f"{info.channels} channels")
    return f"{clock(info.seconds)}, {info.rate:,} Hz {ch}, {info.bits}-bit"


def loudness_note(info: WavInfo) -> str:
    """A warning when the recording is silent (the microphone is blocked or not chosen) or clipped."""
    if info.peak is None:
        return ""
    if info.peak == 0:
        return "The recording is completely silent. " + PRIVACY_HINT
    db = info.peak_db
    if db < -40:
        return f"The recording is very quiet (loudest {db:.0f} dBFS). Speak closer or raise the microphone level."
    if info.peak >= 0.999:
        return "Some parts reached full scale and may sound distorted. Lower the microphone level a little."
    return ""


# ---------- names ----------

def recording_name(prefix: str, when: datetime, ext: str) -> str:
    return f"{clean_prefix(prefix)} {when:%Y-%m-%d %H-%M-%S}{ext}"


def mp3_command(ffmpeg: Path | str, wav: Path | str, out: Path | str, kbps: int) -> list[str]:
    return [str(ffmpeg), "-hide_banner", "-nostdin", "-n", "-loglevel", "error", "-i", str(wav),
            "-c:a", "libmp3lame", "-b:a", f"{kbps}k", str(out)]


def to_mp3(st: Settings, wav: Path, out: Path, run=subprocess.run) -> Path:
    """Convert the saved WAV to MP3 next to it (never replacing a file); raises InputError on failure."""
    tmp = unique_path(out.with_name(f"{out.stem}.partial-{os.getpid()}.mp3"))
    flags = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)} if sys.platform == "win32" else {}
    try:
        try:
            p = run(mp3_command(st.ffmpeg, wav, tmp, st.mp3_kbps), stdin=subprocess.DEVNULL, capture_output=True,
                    timeout=max(120, st.max_seconds), **flags)
        except subprocess.TimeoutExpired:
            fail("FFmpeg took too long to make the MP3.")
        except OSError as e:
            fail(f"Could not start FFmpeg: {e.strerror or e}")
        err = p.stderr.decode("utf-8", "replace") if isinstance(p.stderr, bytes) else str(p.stderr or "")
        if p.returncode != 0 or not tmp.is_file() or tmp.stat().st_size == 0:
            last = (err.strip().splitlines() or ["no output"])[-1][:200]
            if "Unknown encoder" in err or "Encoder not found" in err:
                fail("This FFmpeg has no MP3 encoder (libmp3lame). Get a full build from ffmpeg.org.")
            fail(f"FFmpeg could not make the MP3: {last}")
        final = unique_path(out)
        move_no_replace(tmp, final)
        return final
    finally:
        if tmp.exists():
            remove_partial(tmp)


# ---------- the recorder window ----------

class RecorderView(LiveView):
    """Record / Stop and save. Recording starts only when Record is pressed, and the window shows a red
    RECORDING line with the time while it runs."""
    title = "Audio Recorder"
    buttons = (("record", "● Record"), ("stop", "■ Stop and save"))
    tick_ms = 250
    big_font = 50

    def __init__(self, st: Settings, send=None, run=subprocess.run, start_thread=None, temp_dir: str | None = None,
                 watch_window: bool = True):
        self.st, self.send, self.run = st, send or mci_send, run
        self.start_thread = start_thread or (lambda fn: threading.Thread(target=fn, daemon=True).start())
        self.temp_dir, self.watch_window = temp_dir, watch_window
        self.watch = Stopwatch()
        self.state = "idle"            # idle, recording, converting
        self.started: datetime | None = None
        self.saved: list[str] = []
        self.message, self.warning = "", ""
        self.lock = threading.RLock()
        self._exit_hook = False
        self.heartbeat = 0.0

    # ----- buttons -----
    def press(self, button: str, t: Tick) -> str | None:
        if button == "record":
            return self._record(t)
        if button == "stop":
            return self._stop(t)
        return None

    def _record(self, t: Tick) -> str:
        if self.state == "recording":
            return "Already recording."
        if self.state == "converting":
            fail("Still making the MP3 of the last recording. Wait a moment.")
        cmds = mci_commands(self.st.rate, self.st.channels)
        self._quiet(cmds["close"])              # a device left open by a crash would block "open"
        try:
            self.send(cmds["open"])
        except InputError as e:
            fail(f"{e}. {PRIVACY_HINT}")
        try:
            self.send(cmds["set"])
            self.send(cmds["record"])
        except InputError as e:
            self._quiet(cmds["close"])
            fail(f"{e}. {PRIVACY_HINT}")
        self.watch.reset()
        self.watch.start(t.mono)
        self.started, self.state, self.warning, self.heartbeat = t.local, "recording", "", t.mono
        if not self._exit_hook:                 # closing the app while recording still saves the WAV
            atexit.register(self._save_on_exit)
            self._exit_hook = True
        if self.watch_window:
            threading.Thread(target=self._watch_window, daemon=True).start()
        return "Recording. Press Stop and save when you are done."

    def _watch_window(self) -> None:
        """Runs beside the window while recording: if the window stops updating (it was closed), the
        recording is stopped and saved, so the microphone is never recorded without the window showing it."""
        while self.state == "recording":
            time.sleep(0.5)
            self.check_orphan(time.monotonic())

    def check_orphan(self, now: float) -> bool:
        with self.lock:
            if self.state != "recording" or now - self.heartbeat <= ORPHAN_SECONDS:
                return False
            try:
                self.message = "The recorder window was closed, so the recording was stopped. " + \
                    self._stop(Tick(now, Tick.now().utc, Tick.now().local))
            except InputError as e:
                self.message = str(e)
            return True

    def _quiet(self, cmd: str) -> None:
        try:
            self.send(cmd)
        except InputError:
            pass

    def _stop(self, t: Tick, auto: bool = False) -> str:
        with self.lock:
            return self._stop_locked(t, auto)

    def _stop_locked(self, t: Tick, auto: bool) -> str:
        if self.state != "recording":
            return "Not recording." if self.state == "idle" else "Still making the MP3."
        cmds = mci_commands(self.st.rate, self.st.channels)
        self.watch.pause(t.mono)
        self._quiet(cmds["stop"])
        final_wav = unique_path(self.st.folder / recording_name(self.st.prefix, self.started, ".wav"))
        try:
            wav = self._save_wav(final_wav)
        finally:
            self._quiet(cmds["close"])
            self.state = "idle"
        info = wav_info(wav)
        self.warning = loudness_note(info)
        head = "Stopped at the time limit. " if auto else ""
        if self.st.mp3_kbps:
            self.state = "converting"
            self.start_thread(lambda: self._convert(wav, info))
            return head + f"Saved the WAV ({describe(info)}); making the MP3…"
        self._add_saved(f"{wav.name}  ({describe(info)}, {human_size(wav.stat().st_size)})")
        return head + f"Saved {wav.name}."

    def _save_wav(self, final: Path) -> Path:
        """MCI writes the WAV to a temporary name next to the final one (or, if it cannot write there, to the
        temp folder first); the file is then moved into place without replacing anything."""
        tmp = unique_path(final.with_name(f"{final.stem}.recording-{os.getpid()}.wav"))
        try:
            self.send(mci_save(tmp))
        except InputError as first:
            alt = Path(self.temp_dir or tempfile.gettempdir()) / f"smallapps-rec-{os.getpid()}.wav"
            alt = unique_path(alt)
            try:
                self.send(mci_save(alt))
                shutil.copyfile(alt, tmp)
            except (InputError, OSError) as e:
                remove_partial(tmp)
                fail(f"The recording could not be saved ({first}; then {e}). Choose another folder.")
            finally:
                remove_partial(alt)
        for _ in range(20):
            final = unique_path(final)
            try:
                move_no_replace(tmp, final)
                return final
            except FileExistsError:
                continue
            except OSError as e:
                fail(write_error_message(final, e) + f" The recording is kept as {tmp}.")
        fail(f"Could not find a free name; the recording is kept as {tmp}.")

    def _convert(self, wav: Path, info: WavInfo) -> None:
        try:
            mp3 = to_mp3(self.st, wav, wav.with_suffix(".mp3"), run=self.run)
            line = f"{mp3.name}  ({clock(info.seconds)}, MP3 {self.st.mp3_kbps} kbps, {human_size(mp3.stat().st_size)})"
            if self.st.keep_wav:
                line += f" + {wav.name}"
            else:
                remove_partial(wav)          # the app's own intermediate copy; the MP3 is saved
            msg = f"Saved {mp3.name}."
        except InputError as e:
            line = f"{wav.name}  ({describe(info)}; MP3 failed)"
            msg = f"{e} The WAV was kept: {wav.name}."
        with self.lock:
            self._add_saved(line)
            self.message, self.state = msg, "idle"

    def _add_saved(self, line: str) -> None:
        self.saved = ([line] + self.saved)[:5]

    def _save_on_exit(self) -> None:
        if self.state == "recording":
            try:
                self._stop(Tick.now())
            except Exception:
                pass

    # ----- display -----
    def render(self, t: Tick) -> Display:
        with self.lock:
            state, saved, msg = self.state, list(self.saved), self.message
        if state == "recording":
            self.heartbeat = t.mono
            elapsed = self.watch.elapsed(t.mono)
            if elapsed >= self.st.max_seconds:
                self.message = self._stop(t, auto=True)
                return self.render(t)
            size = human_size(elapsed * self.st.bytes_per_second)
            return Display(big="● " + clock(elapsed), sub="RECORDING from the microphone — press Stop and save",
                           tone="alert", disabled={"record"},
                           lines=[f"About {size} so far · stops by itself at {clock(self.st.max_seconds)}",
                                  f"Saving to {self.st.folder}"])
        lines = ([self.warning] if self.warning else []) + ([msg] if msg else [])
        lines += (["Saved:"] + saved) if saved else [f"Recordings are saved in {self.st.folder}"]
        if state == "converting":
            return Display(big="Saving…", sub="Making the MP3", lines=lines, disabled={"record", "stop"})
        rate = f"{self.st.rate:,} Hz {'mono' if self.st.channels == 1 else 'stereo'}"
        return Display(big="Ready" if not saved else "Saved", sub=f"Press Record to start ({rate}, "
                       f"{'MP3 ' + str(self.st.mp3_kbps) + ' kbps' if self.st.mp3_kbps else 'WAV'})",
                       lines=lines, tone="warn" if self.warning else ("done" if saved else "normal"),
                       disabled={"stop"})


# ---------- the form: list what is in the folder ----------

def list_recordings(folder: str, newest_first: bool = True) -> Result:
    v = (folder or "").strip().strip('"')
    if not v:
        fail("Choose the folder where recordings are saved.")
    if not Path(v).is_dir():
        fail(f"Folder not found: {v}")
    rows, total = [], 0.0
    files = [p for p in walk_files(v, recursive=False) if p.suffix.lower() in (".wav", ".mp3")
             and ".partial-" not in p.name and ".recording-" not in p.name]
    files.sort(key=lambda p: p.stat().st_mtime, reverse=newest_first)
    for p in files:
        st = p.stat()
        when = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
        if p.suffix.lower() == ".wav":
            try:
                info = wav_info(p, with_peak=False)
                total += info.seconds
                rows.append([p.name, clock(info.seconds), describe(info).split(", ", 1)[1], human_size(st.st_size), when])
            except InputError as e:
                rows.append([p.name, "?", str(e), human_size(st.st_size), when])
        else:
            rows.append([p.name, "—", "MP3", human_size(st.st_size), when])
    return Result(items=[("Recordings", str(len(rows))), ("WAV length in total", clock(total)), ("Folder", v)],
                  columns=["File", "Length", "Format", "Size", "Saved"], rows=rows,
                  note="" if rows else "No WAV or MP3 files here yet. Open the recorder and press Record.")

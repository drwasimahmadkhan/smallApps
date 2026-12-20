"""Video Compressor: make a video smaller for sharing (H.264 + AAC in MP4, which phones and chat apps play)
with the user's own FFmpeg, by a quality level or to fit a size in MB (two passes). Pure logic and the FFmpeg
runner; app.py only reads the form."""
from __future__ import annotations

import math
import ntpath
import os
import posixpath
import queue
import re
import subprocess
import shutil
import sys
import tempfile
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from smallapps_win.files import move_no_replace, remove_partial, unique_path, write_error_message
from smallapps_win.live import Display, LiveView, Tick, clock
from smallapps_win.spec import InputError, Result, fail, human_size, number

# ---- FFmpeg helpers: start ----
# ---------------------------------------------------------------------------------------------------------
# FFmpeg helpers (the same in every smallApps media app that uses FFmpeg): find the user's ffmpeg.exe, read
# what `ffmpeg -i` says about a file, run ffmpeg without a shell and read its -progress output, explain its
# errors in plain words, and never overwrite: output goes to a temporary name and is moved into place only
# when ffmpeg finished well.
# ---------------------------------------------------------------------------------------------------------

FFMPEG_HELP = (
    "FFmpeg was not found. This app uses FFmpeg, a free program, to read and write audio and video, and it is "
    "not included. Get it from the official site https://ffmpeg.org/download.html (under Windows it links to "
    "ready-made builds, for example the 'release essentials' zip from gyan.dev). Unzip it to C:\\ffmpeg so that "
    "C:\\ffmpeg\\bin\\ffmpeg.exe exists, or choose ffmpeg.exe with Browse… in the FFmpeg box. "
    "With winget you can instead run:  winget install Gyan.FFmpeg")

STALL_SECONDS = 180          # stop ffmpeg if it reports nothing for this long (a hung or blocked process)
MAX_JOB_SECONDS = 12 * 3600  # and never let one run go on for more than 12 hours
PROBE_TIMEOUT = 60


def _exe_name(platform: str) -> str:
    return "ffmpeg.exe" if platform == "win32" else "ffmpeg"


def ffmpeg_candidates(env: dict | None = None, platform: str | None = None, here: Path | None = None) -> list[Path]:
    """Where ffmpeg is looked for when the user did not choose it, in order: next to this app, on PATH, then
    the usual install folders (winget, C:\\ffmpeg, Program Files, Chocolatey, Scoop). Pure: the environment
    and platform can be passed in for tests."""
    env = dict(os.environ) if env is None else env
    platform = sys.platform if platform is None else platform
    exe = _exe_name(platform)
    join = ntpath.join if platform == "win32" else posixpath.join
    out: list[str] = []
    if here is None:
        here = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    out.append(join(str(here), exe))
    for d in (env.get("PATH") or "").split(";" if platform == "win32" else ":"):
        d = d.strip().strip('"')
        if d:
            out.append(join(d, exe))
    if platform == "win32":
        local = env.get("LOCALAPPDATA") or ""
        if local:
            out.append(join(local, "Microsoft", "WinGet", "Links", exe))
            if sys.platform == "win32":  # winget keeps the real program in a versioned folder
                pkgs = Path(local) / "Microsoft" / "WinGet" / "Packages"
                try:
                    out += [str(p) for p in sorted(pkgs.glob("Gyan.FFmpeg*/*/bin/" + exe), reverse=True)]
                    out += [str(p) for p in sorted(pkgs.glob("BtbN.FFmpeg*/*/bin/" + exe), reverse=True)]
                except OSError:
                    pass
        drive = (env.get("SystemDrive") or "C:") + "\\"
        out += [join(drive, "ffmpeg", "bin", exe), join(drive, "ffmpeg", exe)]
        for var in ("ProgramFiles", "ProgramFiles(x86)"):
            if env.get(var):
                out.append(join(env[var], "ffmpeg", "bin", exe))
        if env.get("ProgramData"):
            out.append(join(env["ProgramData"], "chocolatey", "bin", exe))
        if env.get("USERPROFILE"):
            out.append(join(env["USERPROFILE"], "scoop", "shims", exe))
    else:
        out += ["/usr/bin/ffmpeg", "/usr/local/bin/ffmpeg", "/opt/homebrew/bin/ffmpeg"]
    seen, uniq = set(), []
    for p in out:
        k = p.lower() if platform == "win32" else p
        if k not in seen:
            seen.add(k)
            uniq.append(Path(p))
    return uniq


def find_ffmpeg(chosen: str = "", candidates: list[Path] | None = None) -> Path:
    """The ffmpeg program to run: the one the user chose (the file, or a folder holding it or its bin folder),
    else the first one found by ffmpeg_candidates(). Only a file named ffmpeg(.exe) is accepted, so a wrongly
    picked program is never run."""
    v = (chosen or "").strip().strip('"')
    if v:
        p = Path(v)
        if p.is_dir():
            for c in (p / "ffmpeg.exe", p / "bin" / "ffmpeg.exe", p / "ffmpeg", p / "bin" / "ffmpeg"):
                if c.is_file():
                    return c
            fail(f"There is no ffmpeg.exe in {p} or its bin folder. " + FFMPEG_HELP.split(". ", 2)[2])
        if not p.is_file():
            fail(f"FFmpeg program not found: {p}. Leave the box empty to search the usual places.")
        if p.stem.lower() != "ffmpeg":
            fail(f"{p.name} is not FFmpeg. Choose the file named ffmpeg.exe (in the bin folder of the FFmpeg zip).")
        return p
    for c in (ffmpeg_candidates() if candidates is None else candidates):
        try:
            if c.is_file():
                return c
        except OSError:
            continue
    fail(FFMPEG_HELP)


def popen_options(platform: str | None = None) -> dict:
    """subprocess options for running ffmpeg: no shell, no console window on Windows, no keyboard input."""
    opts = {"stdin": subprocess.DEVNULL, "stdout": subprocess.PIPE, "stderr": subprocess.PIPE}
    if (platform or sys.platform) == "win32":
        opts["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return opts


def time_text(seconds: float | None) -> str:
    """Seconds as h:mm:ss.s or m:ss.s for tables ('—' when unknown)."""
    if seconds is None:
        return "—"
    ds = int(round(max(0.0, seconds) * 10))
    h, rest = divmod(ds, 36000)
    m, rest = divmod(rest, 600)
    s, d = divmod(rest, 10)
    return f"{h}:{m:02d}:{s:02d}.{d}" if h else f"{m}:{s:02d}.{d}"


def ff_seconds(seconds: float) -> str:
    """A time for ffmpeg's -ss / -t options, in plain seconds with millisecond precision."""
    return f"{max(0.0, seconds):.3f}"


@dataclass
class Stream:
    kind: str                 # "video", "audio", "subtitle", "data"
    codec: str = ""
    width: int = 0
    height: int = 0
    fps: float = 0.0
    sample_rate: int = 0
    channels: str = ""
    picture: bool = False     # an attached cover picture, not real video


@dataclass
class MediaInfo:
    duration: float | None = None
    streams: list[Stream] = field(default_factory=list)
    rotation: int = 0         # degrees the player turns the picture (phone videos), 0/90/180/270

    @property
    def video(self) -> Stream | None:
        return next((s for s in self.streams if s.kind == "video" and not s.picture), None)

    @property
    def audio(self) -> Stream | None:
        return next((s for s in self.streams if s.kind == "audio"), None)

    def display_size(self) -> tuple[int, int]:
        """Width and height as the picture is shown (turned for phone videos recorded sideways)."""
        v = self.video
        if not v:
            return 0, 0
        return (v.height, v.width) if self.rotation in (90, 270) else (v.width, v.height)


_DURATION = re.compile(r"^\s*Duration:\s*(?:(\d+):(\d{2}):(\d{2}(?:\.\d+)?)|N/A)", re.M)
_STREAM = re.compile(r"^\s*Stream #\d+:\d+(?:\[0x[0-9a-fA-F]+\])?(?:\([^)]*\))?(?:\[0x[0-9a-fA-F]+\])?:\s*"
                     r"(Video|Audio|Subtitle|Data|Attachment):\s*(.*)$", re.M)
_ROTATE = re.compile(r"(?:displaymatrix: rotation of (-?\d+(?:\.\d+)?) degrees|^\s*rotate\s*:\s*(-?\d+))", re.M)


def parse_probe(text: str) -> MediaInfo:
    """What `ffmpeg -hide_banner -i FILE` printed about the file: its duration, streams and rotation."""
    info = MediaInfo()
    m = _DURATION.search(text or "")
    if m and m.group(1) is not None:
        info.duration = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    for m in _STREAM.finditer(text or ""):
        kind, rest = m.group(1).lower(), m.group(2)
        s = Stream(kind=kind, codec=rest.split(",")[0].split()[0].strip() if rest.strip() else "")
        if kind == "video":
            size = re.search(r",\s*(\d{2,5})x(\d{2,5})\b", rest)
            if size:
                s.width, s.height = int(size.group(1)), int(size.group(2))
            fps = re.search(r",\s*(\d+(?:\.\d+)?)(k?)\s*fps\b", rest) or re.search(r",\s*(\d+(?:\.\d+)?)(k?)\s*tbr\b", rest)
            if fps:
                s.fps = float(fps.group(1)) * (1000 if fps.group(2) else 1)
            s.picture = "attached pic" in rest
        elif kind == "audio":
            hz = re.search(r",\s*(\d+)\s*Hz", rest)
            if hz:
                s.sample_rate = int(hz.group(1))
            ch = re.search(r"Hz,\s*([^,]+)", rest)
            if ch:
                s.channels = ch.group(1).strip()
        info.streams.append(s)
    r = _ROTATE.search(text or "")
    if r:
        deg = float(r.group(1) if r.group(1) is not None else r.group(2))
        info.rotation = int(round(deg)) % 360
    return info


def probe(ffmpeg: Path, path: Path, run=subprocess.run) -> MediaInfo:
    """Ask ffmpeg about a file. ffmpeg exits with an error here by design (no output file was given), so the
    text is read whatever the exit code; a file ffmpeg cannot open gives a friendly InputError."""
    opts = popen_options()
    try:
        p = run([str(ffmpeg), "-hide_banner", "-nostdin", "-i", str(path)], stdin=opts["stdin"],
                capture_output=True, timeout=PROBE_TIMEOUT, creationflags=opts.get("creationflags", 0))
    except subprocess.TimeoutExpired:
        fail(f"FFmpeg took too long to read {Path(path).name}.")
    except OSError as e:
        fail(f"Could not start FFmpeg ({ffmpeg}): {e.strerror or e}. " + FFMPEG_HELP.split(". ", 2)[2])
    text = p.stderr.decode("utf-8", "replace") if isinstance(p.stderr, bytes) else (p.stderr or "")
    if "Input #0" not in text:
        fail(f"{Path(path).name}: {explain_error(text)}")
    return parse_probe(text)


def parse_progress(lines) -> dict | None:
    """The newest complete block of `-progress` output (key=value lines ending with progress=...), as
    {"done": seconds written so far or None, "speed": times real time or None, "size": bytes, "end": bool}."""
    block: dict = {}
    last = None
    for line in lines:
        line = line.strip()
        if "=" not in line:
            continue
        k, _, v = line.partition("=")
        block[k.strip()] = v.strip()
        if k.strip() == "progress":
            last, block = block, {}
    if last is None:
        return None
    done = None
    us = last.get("out_time_us", "")
    if re.fullmatch(r"-?\d+", us):
        done = max(0.0, int(us) / 1e6)
    else:
        m = re.fullmatch(r"(-?)(\d+):(\d{2}):(\d{2}(?:\.\d+)?)", last.get("out_time", ""))
        if m:
            done = 0.0 if m.group(1) else int(m.group(2)) * 3600 + int(m.group(3)) * 60 + float(m.group(4))
    sp = re.fullmatch(r"(\d+(?:\.\d+)?)\s*x", last.get("speed", ""))
    size = last.get("total_size", "")
    return {"done": done, "speed": float(sp.group(1)) if sp else None,
            "size": int(size) if size.isdigit() else 0, "end": last.get("progress") == "end"}


_ERRORS = [
    (r"No such file or directory", "the file was not found (it may have been moved, renamed or deleted)."),
    (r"Invalid data found when processing input|moov atom not found",
     "FFmpeg cannot read this file. It may not be an audio or video file, or it is damaged or still downloading."),
    (r"Unknown encoder '([^']+)'|Encoder not found",
     "this copy of FFmpeg is missing the {0} encoder. Get a full build from https://ffmpeg.org/download.html "
     "(the gyan.dev 'essentials' build has MP3, AAC, Opus, Vorbis and H.264)."),
    (r"matches no streams|does not contain any stream|Output file #0 does not contain",
     "the file has no stream of the kind needed (for example no sound to convert, or no picture to cut)."),
    (r"Could not find tag for codec|codec not currently supported in container|not supported by this format",
     "the chosen file type cannot hold this kind of picture or sound without re-encoding. Choose the re-encode "
     "option, or keep the original file type."),
    (r"No space left on device|There is not enough space", "the disk is full. Free some space or choose another drive."),
    (r"Permission denied", "Windows refused access. Close the file if it is open in another program, or choose "
     "another folder."),
    (r"already exists", "the output file already exists. Nothing was overwritten."),
    (r"Error while opening encoder|Error initializing output stream",
     "the encoder did not accept these settings (bitrate, sample rate, channels or picture size). Try a more "
     "usual choice, such as 128 kbps at 44100 Hz."),
    (r"Invalid argument|Error parsing options|Option not found|Unrecognized option",
     "FFmpeg did not accept the settings (this FFmpeg may be too old; version 4 or newer is needed)."),
]


def explain_error(stderr_text: str, returncode: int | None = None) -> str:
    """A plain sentence for what went wrong, followed by FFmpeg's own most telling line."""
    text = stderr_text or ""
    reason = None
    for pat, msg in _ERRORS:
        m = re.search(pat, text)
        if m:
            enc = next((g for g in m.groups() if g), "required")
            reason = msg.format(enc)
            break
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    tell = [l for l in lines if re.search(r"error|invalid|unknown|not found|no such|denied|failed|exists|cannot|"
                                          r"could not|matches no|unable|unsupported", l, re.I)
            and not l.startswith(("Input #", "Stream #", "Duration:"))]
    detail = (tell[0] if tell else (lines[-1] if lines else "")).strip()
    detail = re.sub(r"^\[[^\]]*@ 0x[0-9a-f]+\]\s*", "", detail)[:300]
    if reason is None:
        reason = "FFmpeg stopped with an error" + (f" (exit code {returncode})" if returncode else "") + "."
    return reason[0].upper() + reason[1:] + (f" FFmpeg said: {detail}" if detail else "")


class Job:
    """One FFmpeg job shared by the worker (the form's Run button) and the progress window. Thread safe."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.cancel_event = threading.Event()
        self.state, self.title, self.name, self.message = "idle", "", "", ""
        self.step, self.steps, self.total, self.done, self.speed = 0, 0, None, None, None
        self.step_started = 0.0

    def begin(self, title: str, steps: int) -> None:
        with self.lock:
            if self.state == "running":
                fail("Another job is still running. Wait for it or cancel it in the progress window.")
            self.cancel_event = threading.Event()
            self.state, self.title, self.name, self.message = "running", title, "", ""
            self.step, self.steps, self.total, self.done, self.speed = 0, max(1, steps), None, None, None

    def start_step(self, name: str, total: float | None, mono: float) -> None:
        with self.lock:
            self.step = min(self.steps, self.step + 1)
            self.name, self.total, self.done, self.speed, self.step_started = name, total, None, None, mono

    def update(self, done: float | None, speed: float | None) -> None:
        with self.lock:
            if done is not None:
                self.done = done
            if speed is not None:
                self.speed = speed

    def finish(self, state: str, message: str = "") -> None:
        with self.lock:
            self.state, self.message = state, message

    def cancel(self) -> bool:
        with self.lock:
            running = self.state == "running"
        if running:
            self.cancel_event.set()
        return running

    @property
    def cancelled(self) -> bool:
        return self.cancel_event.is_set()

    def snapshot(self) -> dict:
        with self.lock:
            return {k: getattr(self, k) for k in ("state", "title", "name", "message", "step", "steps", "total",
                                                    "done", "speed", "step_started")}


def job_progress(s: dict, mono: float) -> tuple[float | None, float | None]:
    """(fraction of the whole job done 0..1 or None when unknown, seconds left in this step or None)."""
    if s["state"] != "running" or not s["steps"]:
        return (1.0 if s["state"] == "done" else None), None
    total, done = s["total"], s["done"]
    if not total or done is None:
        return (s["step"] - 1) / s["steps"] if s["step"] > 1 else None, None
    part = min(1.0, max(0.0, done / total))
    frac = (s["step"] - 1 + part) / s["steps"]
    rate = s["speed"]
    if not rate:
        elapsed = mono - s["step_started"]
        rate = done / elapsed if elapsed > 1 and done > 0 else None
    left = max(0.0, total - done) / rate if rate else None
    return frac, left


class ProgressView(LiveView):
    """The live progress window: percent done, the file being worked on, speed, time left and Cancel."""
    title = "Progress"
    buttons = (("cancel", "Cancel"),)
    tick_ms = 500
    big_font = 44

    def __init__(self, job: Job, idle_hint: str) -> None:
        self.job, self.idle_hint = job, idle_hint

    def render(self, t: Tick) -> Display:
        s = self.job.snapshot()
        if s["state"] == "idle":
            return Display(big="Ready", sub=self.idle_hint, disabled={"cancel"})
        if s["state"] != "running":
            tone = {"done": "done", "failed": "alert", "cancelled": "warn"}.get(s["state"], "normal")
            big = {"done": "Done", "failed": "Stopped", "cancelled": "Cancelled"}.get(s["state"], s["state"])
            return Display(big=big, sub=s["title"], lines=[s["message"]] if s["message"] else [], tone=tone,
                           disabled={"cancel"})
        frac, left = job_progress(s, t.mono)
        lines = []
        if s["total"]:
            lines.append(f"Processed {time_text(s['done'] or 0)} of {time_text(s['total'])}")
        if s["speed"]:
            lines.append(f"Speed {s['speed']:.2f}× real time")
        if left is not None:
            lines.append(f"About {clock(left)} left for this file")
        if self.job.cancelled:
            lines.append("Cancelling…")
        step = f"{s['step']} of {s['steps']}: " if s["steps"] > 1 else ""
        return Display(big=f"{int(frac * 100)}%" if frac is not None else "Working…",
                       sub=f"{s['title']} — {step}{s['name']}", lines=lines)

    def confirm(self, button: str) -> str | None:
        if button == "cancel" and self.job.snapshot()["state"] == "running":
            return "Stop now? The unfinished output file is deleted. Files that are already finished are kept."
        return None

    def press(self, button: str, t: Tick) -> str | None:
        if button == "cancel":
            return "Cancelling…" if self.job.cancel() else "Nothing is running."
        return None


def temp_output(out: Path) -> Path:
    """A temporary name next to the final file (same extension, so ffmpeg picks the same format)."""
    return unique_path(out.with_name(f"{out.stem}.partial-{os.getpid()}{out.suffix}"))


def run_ffmpeg(cmd: list[str], job: Job, *, popen=subprocess.Popen, clock_fn=time.monotonic,
               stall_seconds: float = STALL_SECONDS, max_seconds: float = MAX_JOB_SECONDS) -> tuple[int, str]:
    """Run one ffmpeg command (a list, never through a shell) and feed its -progress output to `job`.
    Returns (exit code, the last 200 lines ffmpeg wrote to stderr). Stops ffmpeg when the job is cancelled,
    when it reports nothing for `stall_seconds`, or after `max_seconds`."""
    try:
        proc = popen(cmd, **popen_options())
    except OSError as e:
        fail(f"Could not start FFmpeg ({cmd[0]}): {e.strerror or e}.")
    err_tail: deque = deque(maxlen=200)
    lines: queue.Queue = queue.Queue()

    def pump(stream, sink, mark_end: bool) -> None:
        try:
            for raw in iter(stream.readline, b""):
                sink(raw.decode("utf-8", "replace").rstrip("\r\n"))
        except (OSError, ValueError):
            pass
        finally:
            if mark_end:
                lines.put(None)

    t_err = threading.Thread(target=pump, args=(proc.stderr, err_tail.append, False), daemon=True)
    t_out = threading.Thread(target=pump, args=(proc.stdout, lines.put, True), daemon=True)
    t_err.start()
    t_out.start()
    started = last = clock_fn()
    block: list[str] = []
    stopped = ""
    while True:
        try:
            line = lines.get(timeout=0.5)
        except queue.Empty:
            line = ""
        now = clock_fn()
        if line is None:
            break
        if line:
            last = now
            block.append(line)
            if line.startswith("progress="):
                p = parse_progress(block)
                block = []
                if p:
                    job.update(p["done"], p["speed"])
        if job.cancelled:
            stopped = "cancelled"
        elif now - last > stall_seconds:
            stopped = f"FFmpeg reported nothing for {int(stall_seconds)} seconds and was stopped."
        elif now - started > max_seconds:
            stopped = f"FFmpeg ran for more than {int(max_seconds // 3600)} hours and was stopped."
        if stopped:
            try:
                proc.kill()
            except OSError:
                pass
            break
    try:
        code = proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        proc.kill()
        code = proc.wait(timeout=30)
    t_err.join(timeout=5)
    if stopped == "cancelled":
        raise Cancelled()
    if stopped:
        fail(stopped)
    return code, "\n".join(err_tail)


class Cancelled(Exception):
    """The user pressed Cancel in the progress window."""


def ffmpeg_to_file(cmd_for, out: Path, job: Job, *, popen=subprocess.Popen) -> Path:
    """Run ffmpeg writing to a temporary file next to `out`, then move it into place without replacing
    anything (a file that appeared at `out` meanwhile makes the result 'name (2).ext'). `cmd_for(tmp)`
    builds the command for a given output path. On any failure the temporary file is removed."""
    tmp = temp_output(out)
    try:
        code, err = run_ffmpeg(cmd_for(tmp), job, popen=popen)
        if "already exists" in err or code != 0 or not tmp.is_file() or tmp.stat().st_size == 0:
            fail(explain_error(err, code))
        final = out
        for _ in range(50):
            final = unique_path(final)
            try:
                move_no_replace(tmp, final)
                return final
            except FileExistsError:
                continue
            except OSError as e:
                fail(write_error_message(final, e))
        fail(f"Could not find a free name for {out.name}.")
    finally:
        if tmp.exists():
            remove_partial(tmp)
# ---- FFmpeg helpers: end ----

# ---------------------------------------------------------------------------------------------------------
# Video Compressor
# ---------------------------------------------------------------------------------------------------------

JOB = Job()
QUALITIES = ["Good quality, smaller (CRF 23)", "Smaller file (CRF 28)", "Much smaller, lower quality (CRF 32)",
             "Fit a size in MB (two passes)"]
CRF = {QUALITIES[0]: 23, QUALITIES[1]: 28, QUALITIES[2]: 32}
SIZES = ["Keep the picture size", "1080p", "720p", "480p", "360p"]
AUDIO = ["AAC 128 kbps", "AAC 96 kbps", "AAC 64 kbps (speech)", "Remove the sound"]
SPEEDS = ["Balanced (medium)", "Faster, a little bigger (veryfast)", "Slower, a little smaller (slow)"]
MIN_VIDEO_KBPS = 100         # below this a video is mostly blocks
CONTAINER_SHARE = 0.98       # keep 2 % of the target for the MP4 container itself
MB = 1024 * 1024             # sizes in MB as Windows shows them


@dataclass
class Plan:
    crf: int | None
    video_kbps: int | None
    audio_kbps: int          # 0 = no sound
    scale: str
    preset: str


def audio_kbps(choice: str) -> int:
    if choice not in AUDIO:
        fail("Choose what to do with the sound.")
    return 0 if choice == AUDIO[3] else int(choice.split()[1])


def preset(choice: str) -> str:
    if choice not in SPEEDS:
        fail("Choose the speed.")
    return choice[choice.rindex("(") + 1:-1]


def scale_filter(choice: str) -> str:
    """Never makes the picture bigger. '720p' makes the SHORTER side at most 720, so it works for upright
    phone videos too; the other side keeps the shape. Sizes stay even, as H.264 needs."""
    if choice not in SIZES:
        fail("Choose the picture size.")
    if choice == SIZES[0]:
        return "scale='trunc(iw/2)*2':'trunc(ih/2)*2'"
    n = int(choice[:-1])
    return (f"scale='if(gte(iw,ih),-2,trunc(min(iw,{n})/2)*2)':'if(gte(iw,ih),trunc(min(ih,{n})/2)*2,-2)'")


def target_video_kbps(target_mb: float, seconds: float, audio: int) -> int:
    """Video bitrate (kbps) that makes the file about target_mb: the whole size spread over the length,
    less the sound and a 2 % share for the MP4 container."""
    bits = target_mb * MB * 8 * CONTAINER_SHARE
    kbps = math.floor((bits / seconds - audio * 1000) / 1000)
    if kbps < MIN_VIDEO_KBPS:
        need = math.ceil((MIN_VIDEO_KBPS + audio) * 1000 * seconds / 8 / CONTAINER_SHARE / MB)
        fail(f"{target_mb:g} MB is too small for a video of {time_text(seconds)}: it needs at least about {need} MB "
             "(at very low quality). Choose a bigger size, remove the sound, or cut the video shorter first.")
    return kbps


def make_plan(quality: str, target_mb, seconds: float | None, size_choice: str, audio_choice: str,
              speed_choice: str, source_bytes: int) -> Plan:
    if quality not in QUALITIES:
        fail("Choose how much to compress.")
    a = audio_kbps(audio_choice)
    plan = Plan(CRF.get(quality), None, a, scale_filter(size_choice), preset(speed_choice))
    if quality == QUALITIES[3]:
        mb = number(target_mb, "Target size (MB)", minimum=1, maximum=100000)
        if not seconds:
            fail("FFmpeg could not tell how long this video is, so a size cannot be aimed for. Choose a quality "
                 "level instead.")
        if mb * MB >= source_bytes:
            fail(f"The video is already {human_size(source_bytes)}, which is under {mb:g} MB. Nothing to do.")
        plan.video_kbps = target_video_kbps(mb, seconds, a)
    return plan


def audio_args(plan: Plan) -> list[str]:
    return ["-c:a", "aac", "-b:a", f"{plan.audio_kbps}k"] if plan.audio_kbps else ["-an"]


def build_commands(ffmpeg, src, out, plan: Plan, passlog: str = "passlog") -> list[list[str]]:
    """One command for a quality level; two (an analysis pass that writes nothing, then the real one) for a
    size target."""
    base = [str(ffmpeg), "-hide_banner", "-nostdin", "-n", "-progress", "pipe:1", "-nostats", "-i", str(src)]
    video = ["-vf", plan.scale, "-c:v", "libx264", "-preset", plan.preset]
    tail = ["-pix_fmt", "yuv420p"]
    if plan.video_kbps is None:
        return [base + ["-map", "0:v:0", "-map", "0:a:0?"] + video + ["-crf", str(plan.crf)] + tail +
                audio_args(plan) + ["-movflags", "+faststart", str(out)]]
    rate = ["-b:v", f"{plan.video_kbps}k"]
    first = base + ["-map", "0:v:0"] + video + rate + ["-pass", "1", "-passlogfile", passlog] + tail + \
        ["-an", "-f", "null", "NUL" if sys.platform == "win32" else "/dev/null"]
    second = base + ["-map", "0:v:0", "-map", "0:a:0?"] + video + rate + ["-pass", "2", "-passlogfile", passlog] + \
        tail + audio_args(plan) + ["-movflags", "+faststart", str(out)]
    return [first, second]


def output_for(value: str, src: Path) -> Path:
    v = (value or "").strip().strip('"')
    p = Path(v) if v else src.with_name(f"{src.stem} small.mp4")
    if p.suffix.lower() != ".mp4":
        p = p.with_name(p.name + ".mp4")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return unique_path(p)


def compress(ffmpeg: Path, src: Path, quality: str, target_mb, size_choice: str, audio_choice: str,
             speed_choice: str, out_value: str = "", *, dry_run: bool = False, job: Job | None = None,
             popen=subprocess.Popen, probe_fn=None, now=time.monotonic) -> Result:
    job = job or JOB
    info = (probe_fn or probe)(ffmpeg, src)
    if not info.video:
        fail(f"{src.name} has no video picture. To make sound smaller, use Audio Converter.")
    before = src.stat().st_size
    plan = make_plan(quality, target_mb, info.duration, size_choice, audio_choice, speed_choice, before)
    out = output_for(out_value, src)
    w, h = info.display_size()
    how = (f"H.264 at {plan.video_kbps} kbps, two passes" if plan.video_kbps else f"H.264, CRF {plan.crf}") + \
        (f" + AAC {plan.audio_kbps} kbps" if plan.audio_kbps else ", no sound")
    items = [("Video", f"{src.name}: {time_text(info.duration)}, {w}×{h}, {human_size(before)}"), ("Method", how)]
    if dry_run:
        cmds = build_commands(ffmpeg, src, out, plan, "<temporary log>")
        return Result(items=[("Nothing compressed", "dry run: commands only")] + items + [("Would save as", str(out))],
                      text="\n\n".join(show_command(c) for c in cmds))
    logdir = Path(tempfile.mkdtemp(prefix="smallapps-compress-"))
    cmds = build_commands(ffmpeg, src, "{out}", plan, str(logdir / "pass"))
    job.begin(f"Compressing {src.name}", len(cmds))
    state, msg = "failed", ""
    try:
        if len(cmds) == 2:
            job.start_step("pass 1 of 2 (analysing)", info.duration, now())
            code, err = run_ffmpeg(cmds[0], job, popen=popen)
            if code != 0:
                fail(explain_error(err, code))
        job.start_step("pass 2 of 2 (writing)" if len(cmds) == 2 else out.name, info.duration, now())
        final = ffmpeg_to_file(lambda tmp: [str(tmp) if a == "{out}" else a for a in cmds[-1]], out, job, popen=popen)
        state, msg = "done", f"Saved {final.name}"
    except Cancelled:
        state, msg = "cancelled", "Cancelled: the unfinished file was removed."
        fail("Cancelled. The unfinished file was removed; the original video is unchanged.")
    except InputError as e:
        msg = str(e)
        raise
    finally:
        job.finish(state, msg)
        shutil.rmtree(logdir, ignore_errors=True)
    after = final.stat().st_size
    try:
        new = (probe_fn or probe)(ffmpeg, final)
        nw, nh = new.display_size()
    except InputError:
        nw = nh = 0
    change = (1 - after / before) * 100 if before else 0
    items = [("Saved as", str(final)),
             ("Size", f"{human_size(before)} → {human_size(after)} " +
              (f"({change:.0f}% smaller)" if change >= 0 else f"({-change:.0f}% BIGGER)"))] + items
    if nw:
        items.append(("Picture", f"{w}×{h} → {nw}×{nh}"))
    note = "The original video is not changed."
    if after >= before:
        note = ("The new file is not smaller: the original is already well compressed. Try 'Much smaller' or a "
                "smaller picture size. You can delete the new file. ") + note
    elif plan.video_kbps:
        note = "A size target lands within a few percent of the size asked for. " + note
    return Result(items=items, note=note)


def show_command(cmd: list[str]) -> str:
    """The command as it would be typed in a Windows Command Prompt (for the dry run)."""
    return subprocess.list2cmdline(cmd)

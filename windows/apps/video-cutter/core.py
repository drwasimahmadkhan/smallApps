"""Video Cutter: cut one or more clips out of a video with the user's own FFmpeg, by copying the streams
(fast, no quality loss, cuts on keyframes) or by re-encoding (exact cuts). Pure logic and the FFmpeg runner;
app.py only reads the form."""
from __future__ import annotations

import ntpath
import os
import posixpath
import queue
import re
import subprocess
import sys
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
# Video Cutter
# ---------------------------------------------------------------------------------------------------------

JOB = Job()
MAX_CLIPS = 100
MODES = ["Fast: copy, no re-encoding (cuts land on keyframes)", "Exact: re-encode (slower, cuts where you say)"]
COPY_NOTE = ("Fast mode copies the video without re-encoding, so nothing is lost, but each clip can only start "
             "on a keyframe: it starts at the keyframe at or before your start time (often 0 to a few seconds "
             "early). Choose Exact for cuts to the frame.")
_BAD_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def parse_time(text, label: str) -> float:
    """'90', '90.5', '1:30', '01:30.25', '1:02:03' or '1:02:03.5' -> seconds."""
    t = str(text or "").strip()
    m = re.fullmatch(r"(?:(?:(\d{1,3}):)?(\d{1,3}):)?(\d+(?:\.\d+)?)", t)
    if not m:
        fail(f"{label}: \"{t}\" is not a time. Write 1:30, 01:02:03 or 90 (seconds).")
    h, mi, s = int(m.group(1) or 0), int(m.group(2) or 0), float(m.group(3))
    if (m.group(2) is not None and s >= 60) or (m.group(1) is not None and mi >= 60):
        fail(f"{label}: \"{t}\" has more than 59 minutes or seconds in a part. Write 1:30 for 90 seconds.")
    total = h * 3600 + mi * 60 + s
    if total > 100 * 3600:
        fail(f"{label}: {t} is more than 100 hours.")
    return total


@dataclass
class Clip:
    start: float
    end: float | None          # None = to the end of the video
    name: str = ""
    line: int = 0

    def length(self, duration: float | None) -> float | None:
        stop = self.end if self.end is not None else duration
        return None if stop is None else stop - self.start


def parse_clips(text: str, duration: float | None) -> tuple[list[Clip], list[str]]:
    """One clip per line: 'start - end', 'start to end' or 'start - end' (empty end or 'end' = to the end of
    the video), optionally followed by '| file name'. Returns the clips and notes about adjusted ends."""
    clips, notes = [], []
    lines = [(n, l.strip()) for n, l in enumerate(str(text or "").splitlines(), 1) if l.strip()]
    if not lines:
        fail("Type the part to keep, like 1:30 - 2:45 (one clip per line).")
    if len(lines) > MAX_CLIPS:
        fail(f"Cut at most {MAX_CLIPS} clips at a time.")
    for n, line in lines:
        body, _, name = line.partition("|")
        m = re.fullmatch(r"\s*(\S+)\s*(?:-|–|—|to)\s*(\S*)\s*", body, re.I)
        if not m:
            fail(f"Line {n}: \"{line}\" is not a clip. Write start - end, like 1:30 - 2:45.")
        start = parse_time(m.group(1), f"Line {n} start")
        end = None if m.group(2).lower() in ("", "end") else parse_time(m.group(2), f"Line {n} end")
        if end is not None and end - start < 0.1:
            fail(f"Line {n}: the end ({time_text(end)}) must be after the start ({time_text(start)}).")
        if duration is not None:
            if start >= duration:
                fail(f"Line {n}: the clip starts at {time_text(start)} but the video is only {time_text(duration)} long.")
            if end is not None and end > duration:
                notes.append(f"Line {n} ends after the video ({time_text(duration)}), so it goes to the end.")
                end = None
        clips.append(Clip(start, end, clean_name(name), n))
    return clips, notes


def clean_name(name: str) -> str:
    """A file name typed by the user, without characters Windows does not allow."""
    s = _BAD_NAME.sub("", name or "").strip().rstrip(". ")
    if s.upper().split(".")[0] in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
                                     *(f"LPT{i}" for i in range(1, 10))}:
        s = "_" + s
    return s[:100]


def stamp(seconds: float) -> str:
    """90 -> '01m30s', 3723.5 -> '1h02m03.5s' (for file names)."""
    whole = int(seconds)
    frac = round(seconds - whole, 1)
    if frac >= 1:
        whole, frac = whole + 1, 0
    h, rest = divmod(whole, 3600)
    m, s = divmod(rest, 60)
    sec = f"{s:02d}" + (f"{frac:.1f}"[1:] if frac else "")
    return (f"{h}h{m:02d}m" if h else f"{m:02d}m") + sec + "s"


def output_path(src: Path, folder: Path | None, clip: Clip, exact: bool, duration: float | None) -> Path:
    ext = ".mp4" if exact else (src.suffix or ".mp4")
    if clip.name:
        name = clip.name
    else:
        end = clip.end if clip.end is not None else duration
        name = f"{src.stem} {stamp(clip.start)}-" + (stamp(end) if end is not None else "end")
    return unique_path((folder or src.parent) / (name + ext))


def build_command(ffmpeg, src, out, clip: Clip, exact: bool) -> list[str]:
    """The ffmpeg command for one clip. The start is given before -i (a fast seek); the length after it."""
    cmd = [str(ffmpeg), "-hide_banner", "-nostdin", "-n", "-progress", "pipe:1", "-nostats",
           "-ss", ff_seconds(clip.start), "-i", str(src)]
    if clip.end is not None:
        cmd += ["-t", ff_seconds(clip.end - clip.start)]
    cmd += ["-map", "0:v:0?", "-map", "0:a?"]
    if exact:
        cmd += ["-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]
    else:
        cmd += ["-c", "copy", "-avoid_negative_ts", "make_zero"]
        if Path(str(out)).suffix.lower() in (".mp4", ".m4v", ".mov"):
            cmd += ["-movflags", "+faststart"]
    return cmd + [str(out)]


def cut(ffmpeg: Path, src: Path, clips_text: str, mode: str, folder: Path | None, *, dry_run: bool = False,
        job: Job | None = None, popen=subprocess.Popen, probe_fn=None, now=time.monotonic) -> Result:
    if mode not in MODES:
        fail("Choose Fast or Exact.")
    exact = mode == MODES[1]
    job = job or JOB
    info = (probe_fn or probe)(ffmpeg, src)
    if not info.video:
        fail(f"{src.name} has no video picture. To cut sound only, use an audio editor.")
    clips, notes = parse_clips(clips_text, info.duration)
    rows, ok, failed, cancelled = [], 0, 0, False
    head = [("Video length", time_text(info.duration)), ("Mode", "Exact (re-encode)" if exact else "Fast (copy)")]
    if dry_run:
        for i, c in enumerate(clips, 1):
            out = output_path(src, folder, c, exact, info.duration)
            rows.append([i, time_text(c.start), time_text(c.end if c.end is not None else info.duration),
                         time_text(c.length(info.duration)), out.name,
                         show_command(build_command(ffmpeg, src, out, c, exact))])
        return Result(items=[("Clips", f"{len(clips)} (dry run: nothing cut)")] + head,
                      columns=["#", "From", "To", "Length", "Would save as", "FFmpeg command"], rows=rows,
                      note=" ".join(notes + ([] if exact else [COPY_NOTE])))
    job.begin(f"Cutting {src.name}", len(clips))
    try:
        for i, c in enumerate(clips, 1):
            frm, to = time_text(c.start), time_text(c.end if c.end is not None else info.duration)
            length = time_text(c.length(info.duration))
            if cancelled:
                rows.append([i, frm, to, length, "", "Skipped (cancelled)"])
                continue
            try:
                job.start_step(f"clip {frm} to {to}", c.length(info.duration), now())
                final = ffmpeg_to_file(lambda tmp: build_command(ffmpeg, src, tmp, c, exact),
                                       output_path(src, folder, c, exact, info.duration), job, popen=popen)
                ok += 1
                rows.append([i, frm, to, length, str(final), f"Saved ({human_size(final.stat().st_size)})"])
            except Cancelled:
                cancelled = True
                rows.append([i, frm, to, length, "", "Cancelled (unfinished file removed)"])
            except InputError as e:
                failed += 1
                rows.append([i, frm, to, length, "", f"Failed: {e}"])
    finally:
        job.finish("cancelled" if cancelled else ("done" if ok else "failed"),
                   f"{ok} of {len(clips)} clips saved" + (f", {failed} failed" if failed else ""))
    items = [("Clips saved", f"{ok} of {len(clips)}")] + head + [
        ("Saved in", str(folder or src.parent)), ("Failed", str(failed))]
    return Result(items=items, columns=["#", "From", "To", "Length", "Saved as", "Result"], rows=rows,
                  note=" ".join(notes + ([] if exact else [COPY_NOTE]) +
                                ["The original video is never changed and no file is replaced."]))


def show_command(cmd: list[str]) -> str:
    """The command as it would be typed in a Windows Command Prompt (for the dry run)."""
    return subprocess.list2cmdline(cmd)

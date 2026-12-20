import io
import math
import shutil
import struct
import subprocess
import wave
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

PROBE_MP3 = """Input #0, mp3, from 'C:\\Users\\Ali\\Music\\نعت.mp3':
  Metadata:
    title           : Naat
  Duration: 00:03:25.47, start: 0.025057, bitrate: 128 kb/s
  Stream #0:0: Audio: mp3, 44100 Hz, stereo, fltp, 128 kb/s
  Stream #0:1: Video: mjpeg (Baseline), yuvj420p(pc, bt470bg/unknown/unknown), 500x500 [SAR 1:1 DAR 1:1], 90k tbr, 90k tbn (attached pic)
At least one output file must be specified
"""
PROBE_VOICE_NOTE = """Input #0, ogg, from 'PTT-20261201-WA0003.opus':
  Duration: N/A, start: 0.000000, bitrate: N/A
  Stream #0:0(eng): Audio: opus, 48000 Hz, mono, fltp
At least one output file must be specified
"""
PROGRESS = (b"bitrate=N/A\ntotal_size=0\nout_time_us=N/A\nout_time=N/A\nspeed=N/A\nprogress=continue\n"
            b"bitrate= 192.0kbits/s\ntotal_size=2400000\nout_time_us=100000000\nout_time=00:01:40.000000\n"
            b"speed=  40.1x\nprogress=continue\n"
            b"bitrate= 192.0kbits/s\ntotal_size=4915200\nout_time_us=205470000\nout_time=00:03:25.470000\n"
            b"speed=41.2x\nprogress=end\n")


class FakeProc:
    """Stands in for ffmpeg: writes the output file (the last argument) and prints -progress lines."""

    def __init__(self, cmd, code=0, err=b"", out=PROGRESS, write=True, on_line=None):
        self.cmd, self.returncode = cmd, code
        if write:
            Path(cmd[-1]).write_bytes(b"\xff\xfb" + b"\0" * 999)
        self.stdout = _Lines(out, on_line)
        self.stderr = io.BytesIO(err)

    def wait(self, timeout=None):
        return self.returncode

    def kill(self):
        self.killed = True


class _Lines(io.BytesIO):
    def __init__(self, data, on_line):
        super().__init__(data)
        self.n, self.on_line = 0, on_line

    def readline(self, *a):
        self.n += 1
        if self.on_line:
            self.on_line(self.n)
        return super().readline(*a)


def test_settings_build_the_right_ffmpeg_command():
    st = core.read_settings("MP3", "192", "44100 Hz", "Mono (1 channel)", True)
    assert (st.kbps, st.rate, st.channels, st.ext) == (192, 44100, 1, ".mp3")
    cmd = core.build_command("ffmpeg.exe", r"C:\in\song.wav", r"C:\out\song.mp3", st)
    assert cmd == ["ffmpeg.exe", "-hide_banner", "-nostdin", "-n", "-progress", "pipe:1", "-nostats",
                   "-i", r"C:\in\song.wav", "-map", "0:a:0", "-vn", "-sn", "-dn", "-map_metadata", "0",
                   "-ar", "44100", "-ac", "1", "-c:a", "libmp3lame", "-b:a", "192k", r"C:\out\song.mp3"]
    flac = core.read_settings("FLAC (lossless)", "not used", core.RATES[0], core.CHANNELS[0], False)
    assert flac.kbps is None          # lossless: the bitrate box is not read
    c2 = core.build_command("ffmpeg", "a.m4a", "a.flac", flac)
    assert c2[c2.index("-map_metadata") + 1] == "-1" and "-b:a" not in c2 and "-ar" not in c2
    assert c2[-5:] == ["-c:a", "flac", "-compression_level", "5", "a.flac"]


def test_ogg_uses_the_nearest_vorbis_quality_level():
    # nominal Vorbis bitrates: q4 = 128, q5 = 160 kbps; 150 is nearer 160, 144 is half way (the lower wins)
    assert [core.vorbis_quality(k) for k in (45, 128, 150, 144, 500, 700)] == [-1, 4, 5, 4, 10, 10]
    st = core.read_settings("OGG (Vorbis)", "150", "22050 Hz", "Mono (1 channel)")
    cmd = core.build_command("ffmpeg", "a.wav", "a.ogg", st)
    assert cmd[-5:] == ["-c:a", "libvorbis", "-q:a", "5", "a.ogg"] and "-b:a" not in cmd
    err = ("[libopus @ 0x56] The bit rate 510000 bps is unsupported. Please choose a value between 500 and 256000.\n"
           "[aost#0:0/libopus @ 0x56] Error while opening encoder - maybe incorrect parameters such as bit_rate\n"
           "Error while filtering: Invalid argument\n")
    assert core.explain_error(err, 234) == (
        "The encoder did not accept these settings (bitrate, sample rate, channels or picture size). Try a more "
        "usual choice, such as 128 kbps at 44100 Hz. FFmpeg said: The bit rate 510000 bps is unsupported. "
        "Please choose a value between 500 and 256000.")


def test_bad_settings_are_refused_with_a_message():
    with pytest.raises(InputError, match="at most 320"):
        core.read_settings("MP3", "500", core.RATES[0], core.CHANNELS[0])
    with pytest.raises(InputError, match="valid number"):
        core.read_settings("M4A (AAC)", "128kbps", core.RATES[0], core.CHANNELS[0])
    with pytest.raises(InputError, match="Type a bitrate"):
        core.read_settings("OGG (Vorbis)", "  ", core.RATES[0], core.CHANNELS[0])
    with pytest.raises(InputError, match="at most 256"):
        core.read_settings("OPUS", "320", core.RATES[0], core.CHANNELS[0])
    with pytest.raises(InputError, match="48,000"):  # Opus has no 44.1 kHz mode
        core.read_settings("OPUS", "64", "44100 Hz", core.CHANNELS[0])
    with pytest.raises(InputError, match="Choose the format"):
        core.read_settings("MP4", "128", core.RATES[0], core.CHANNELS[0])
    with pytest.raises(InputError, match="Choose the audio"):
        app.compute({"files": "", "format": "MP3", "bitrate": "192", "rate": core.RATES[0],
                     "channels": core.CHANNELS[0]})


def test_ffmpeg_is_found_or_explained(tmp_path):
    exe = tmp_path / "ffmpeg" / "bin" / "ffmpeg.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"MZ")
    assert core.find_ffmpeg(str(tmp_path / "ffmpeg")) == exe          # a folder holding bin\ffmpeg.exe
    assert core.find_ffmpeg(f'"{exe}"') == exe                         # pasted with quotes
    assert core.find_ffmpeg("", candidates=[tmp_path / "nope.exe", exe]) == exe
    other = tmp_path / "ffprobe.exe"
    other.write_bytes(b"MZ")
    with pytest.raises(InputError, match="not FFmpeg"):
        core.find_ffmpeg(str(other))
    with pytest.raises(InputError, match="ffmpeg.org"):
        core.find_ffmpeg("", candidates=[tmp_path / "missing" / "ffmpeg.exe"])
    env = {"PATH": r"C:\Tools;C:\Windows", "LOCALAPPDATA": r"C:\Users\a\AppData\Local", "SystemDrive": "C:",
           "ProgramFiles": r"C:\Program Files", "ProgramData": r"C:\ProgramData", "USERPROFILE": r"C:\Users\a"}
    names = [str(p) for p in core.ffmpeg_candidates(env, "win32", Path("app"))]
    assert names[:3] == [r"app\ffmpeg.exe", r"C:\Tools\ffmpeg.exe", r"C:\Windows\ffmpeg.exe"]
    for want in (r"C:\Users\a\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe", r"C:\ffmpeg\bin\ffmpeg.exe",
                 r"C:\Program Files\ffmpeg\bin\ffmpeg.exe", r"C:\ProgramData\chocolatey\bin\ffmpeg.exe",
                 r"C:\Users\a\scoop\shims\ffmpeg.exe"):
        assert want in names
    assert core.popen_options("win32")["creationflags"] == 0x08000000
    assert "creationflags" not in core.popen_options("linux")


def test_ffmpeg_output_is_read_and_errors_explained():
    info = core.parse_probe(PROBE_MP3)
    assert info.duration == pytest.approx(3 * 60 + 25.47)
    assert info.audio.codec == "mp3" and info.audio.sample_rate == 44100 and info.audio.channels == "stereo"
    assert info.video is None            # the cover picture is not a video
    note = core.parse_probe(PROBE_VOICE_NOTE)
    assert note.duration is None and note.audio.codec == "opus" and note.audio.channels == "mono"
    p = core.parse_progress(PROGRESS.decode().splitlines())
    assert p == {"done": 205.47, "speed": 41.2, "size": 4915200, "end": True}
    assert core.parse_progress(["frame=12"]) is None
    err = "[aost#0:0 @ 0x55] Unknown encoder 'libmp3lame'\nError opening output files: Encoder not found\n"
    assert core.explain_error(err).startswith("This copy of FFmpeg is missing the libmp3lame encoder")
    assert "cannot read this file" in core.explain_error(
        "[in#0 @ 0x5] Error opening input: Invalid data found when processing input\n", 183)
    assert "Nothing was overwritten" in core.explain_error("File 'out.mp3' already exists. Exiting.")
    assert core.explain_error("", 1) == "FFmpeg stopped with an error (exit code 1)."
    assert core.time_text(205.47) == "3:25.5" and core.time_text(3725) == "1:02:05.0" and core.time_text(None) == "—"


def test_convert_all_saves_new_files_and_reports_failures(tmp_path):
    a, b = tmp_path / "voice.wav", tmp_path / "broken.wav"
    a.write_bytes(b"RIFF" + b"\0" * 2044)
    b.write_bytes(b"junk")
    (tmp_path / "voice.mp3").write_bytes(b"older file")           # must not be replaced
    st = core.read_settings("MP3", "128", core.RATES[0], core.CHANNELS[0])
    job = core.Job()
    calls = []

    def popen(cmd, **kw):
        calls.append(cmd)
        if "broken" in cmd[cmd.index("-i") + 1]:
            return FakeProc(cmd, code=183, write=False,
                            err=b"[in#0 @ 0x1] Error opening input: Invalid data found when processing input\n")
        return FakeProc(cmd)

    res = core.convert_all(Path("ffmpeg"), [a, b], None, st, job=job, popen=popen,
                           probe_fn=lambda f, p: core.parse_probe(PROBE_MP3))
    assert dict(res.items)["Converted"] == "1 of 2" and dict(res.items)["Failed"] == "1"
    assert res.rows[0][1] == "Converted" and res.rows[0][2] == str(tmp_path / "voice (2).mp3")
    assert res.rows[1][1].startswith("Failed: FFmpeg cannot read this file")
    assert (tmp_path / "voice.mp3").read_bytes() == b"older file"
    assert (tmp_path / "voice (2).mp3").stat().st_size == 1001
    assert sorted(p.name for p in tmp_path.iterdir()) == ["broken.wav", "voice (2).mp3", "voice.mp3", "voice.wav"]
    assert ".partial-" in calls[0][-1]                    # ffmpeg writes a temporary name first
    assert job.snapshot()["state"] == "done" and job.snapshot()["done"] == pytest.approx(205.47)


def test_cancel_removes_the_unfinished_file_and_skips_the_rest(tmp_path):
    files = [tmp_path / f"{n}.wav" for n in ("one", "two")]
    for f in files:
        f.write_bytes(b"RIFF")
    st = core.read_settings("WAV (16-bit, uncompressed)", "", core.RATES[0], core.CHANNELS[0])
    job = core.Job()
    popen = lambda cmd, **kw: FakeProc(cmd, on_line=lambda n: n == 3 and job.cancel())
    res = core.convert_all(Path("ffmpeg"), files, tmp_path, st, job=job, popen=popen,
                           probe_fn=lambda f, p: core.parse_probe(PROBE_MP3))
    assert [r[1] for r in res.rows] == ["Cancelled (unfinished file removed)", "Skipped (cancelled)"]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["one.wav", "two.wav"]
    assert job.snapshot()["state"] == "cancelled"


def test_progress_window_shows_percent_and_time_left():
    job = core.Job()
    view = core.ProgressView(job, "idle")
    t = Tick.at(datetime(2026, 12, 18, 10, 0), mono=100.0)
    assert view.render(t).big == "Ready" and view.press("cancel", t) == "Nothing is running."
    job.begin("Converting audio", 2)
    job.start_step("one.wav", 120.0, 90.0)
    job.start_step("two.wav", 120.0, 90.0)
    job.update(30.0, 2.0)
    d = view.render(t)
    # step 2 of 2, a quarter done: (1 + 30/120) / 2 = 62.5 %; (120 - 30) s left at 2x speed = 45 s
    assert d.big == "62%" and "2 of 2: two.wav" in d.sub
    assert "About 00:45 left for this file" in d.lines
    assert view.confirm("cancel") and view.press("cancel", t) == "Cancelling…"
    job.finish("done", "2 of 2 converted")
    assert view.render(t).tone == "done"


WANT = shutil.which("ffmpeg")


@pytest.mark.skipif(not WANT, reason="FFmpeg is not installed here")
def test_real_ffmpeg_converts_a_wav(tmp_path):
    src = tmp_path / "tone.wav"
    with wave.open(str(src), "wb") as w:            # 1.5 s of a 440 Hz tone, 22,050 Hz mono
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(22050)
        w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * 440 * i / 22050)))
                               for i in range(33075)))
    ff = core.find_ffmpeg(WANT)
    st = core.read_settings("FLAC (lossless)", "", "16000 Hz (speech)", core.CHANNELS[0])
    res = core.convert_all(ff, [src], None, st, job=core.Job())
    out = tmp_path / "tone.flac"
    assert res.rows[0][1] == "Converted" and out.is_file()
    info = core.probe(ff, out)
    assert info.audio.sample_rate == 16000 and info.duration == pytest.approx(1.5, abs=0.05)

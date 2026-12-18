import io
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

# what ffmpeg 6 prints for a phone video filmed upright (stored sideways, turned by the player)
PROBE_PHONE = """Input #0, mov,mp4,m4a,3gp,3g2,mj2, from 'D:\\Videos\\شادی کی ویڈیو.mp4':
  Metadata:
    major_brand     : mp42
    creation_time   : 2026-11-20T15:04:05.000000Z
  Duration: 00:05:00.00, start: 0.000000, bitrate: 17012 kb/s
  Stream #0:0[0x1](eng): Video: h264 (High) (avc1 / 0x31637661), yuv420p(tv, bt709, progressive), 1920x1080, 16788 kb/s, SAR 1:1 DAR 16:9, 29.97 fps, 30 tbr, 90k tbn (default)
    Metadata:
      handler_name    : VideoHandle
    Side data:
      displaymatrix: rotation of -90.00 degrees
  Stream #0:1[0x2](eng): Audio: aac (LC) (mp4a / 0x6134706D), 48000 Hz, stereo, fltp, 192 kb/s (default)
At least one output file must be specified
"""
PROGRESS = (b"frame=900\nfps=450.0\nstream_0_0_q=-1.0\nbitrate=17000.1kbits/s\ntotal_size=63750000\n"
            b"out_time_us=30000000\nout_time=00:00:30.000000\ndup_frames=0\ndrop_frames=0\nspeed=15.0x\n"
            b"progress=end\n")


class FakeProc:
    def __init__(self, cmd, code=0, err=b"", write=True):
        self.cmd, self.returncode = cmd, code
        if write:
            Path(cmd[-1]).write_bytes(b"\0" * 4096)
        self.stdout, self.stderr = io.BytesIO(PROGRESS), io.BytesIO(err)

    def wait(self, timeout=None):
        return self.returncode

    def kill(self):
        pass


def test_times_are_read_in_the_usual_ways():
    assert core.parse_time("1:30", "Start") == 90
    assert core.parse_time("01:02:03.5", "Start") == 3723.5
    assert core.parse_time(" 90.25 ", "Start") == 90.25
    assert core.parse_time("0:00", "Start") == 0
    for bad in ("1:75", "abc", "-5", "1:2:3:4", "", "1,30"):
        with pytest.raises(InputError):
            core.parse_time(bad, "Start")
    assert core.stamp(90) == "01m30s" and core.stamp(3723.5) == "1h02m03.5s" and core.stamp(59.97) == "01m00s"


def test_clip_lines_are_checked_against_the_video_length():
    clips, notes = core.parse_clips("1:30 - 2:45\n\n4:00 to end | Dua: part 2?\n4:30 - 6:00", 300.0)
    assert [(c.start, c.end, c.name) for c in clips] == [(90, 165, ""), (240, None, "Dua part 2"), (270, None, "")]
    assert notes == ["Line 4 ends after the video (5:00.0), so it goes to the end."]
    with pytest.raises(InputError, match="only 5:00.0 long"):
        core.parse_clips("5:10 - 5:20", 300.0)
    with pytest.raises(InputError, match="must be after the start"):
        core.parse_clips("2:00 - 1:00", 300.0)
    with pytest.raises(InputError, match="Type the part to keep"):
        core.parse_clips("  \n ", 300.0)
    with pytest.raises(InputError, match="is not a clip"):
        core.parse_clips("from the start please", None)
    assert core.clean_name('con') == "_con" and core.clean_name('a<b>"c".  ') == "abc"


def test_copy_and_exact_commands():
    c = core.Clip(90.0, 165.0)
    copy = core.build_command("ffmpeg.exe", r"C:\v\a.mkv", r"C:\v\a 01m30s-02m45s.mkv", c, exact=False)
    assert copy == ["ffmpeg.exe", "-hide_banner", "-nostdin", "-n", "-progress", "pipe:1", "-nostats",
                    "-ss", "90.000", "-i", r"C:\v\a.mkv", "-t", "75.000", "-map", "0:v:0?", "-map", "0:a?",
                    "-c", "copy", "-avoid_negative_ts", "make_zero", r"C:\v\a 01m30s-02m45s.mkv"]
    exact = core.build_command("ffmpeg", "a.mov", "a.mp4", core.Clip(10.5, None), exact=True)
    assert "-t" not in exact and exact[exact.index("-ss") + 1] == "10.500"
    assert exact[exact.index("-c:v") + 1] == "libx264" and exact[exact.index("-crf") + 1] == "18"
    assert exact[-3:] == ["-movflags", "+faststart", "a.mp4"]


def test_cut_saves_each_clip_without_replacing_anything(tmp_path):
    src = tmp_path / "wedding.mp4"
    src.write_bytes(b"\0" * 10)
    (tmp_path / "wedding 01m30s-02m45s.mp4").write_bytes(b"keep me")
    info = core.parse_probe(PROBE_PHONE)
    assert info.duration == 300 and info.rotation == 270 and info.display_size() == (1080, 1920)
    assert info.video.fps == pytest.approx(29.97) and info.audio.sample_rate == 48000
    seen = []

    def popen(cmd, **kw):
        seen.append(cmd)
        return FakeProc(cmd) if len(seen) == 1 else FakeProc(cmd, code=1, write=False,
                                                             err=b"Error opening output file x: Permission denied\n")

    job = core.Job()
    res = core.cut(Path("ffmpeg"), src, "1:30 - 2:45\n4:00 - end", core.MODES[0], None, job=job, popen=popen,
                   probe_fn=lambda f, p: info)
    assert res.rows[0][4] == str(tmp_path / "wedding 01m30s-02m45s (2).mp4") and res.rows[0][5] == "Saved (4.0 KB)"
    assert res.rows[1][2] == "5:00.0" and res.rows[1][5].startswith("Failed: Windows refused access")
    assert (tmp_path / "wedding 01m30s-02m45s.mp4").read_bytes() == b"keep me"
    assert dict(res.items)["Clips saved"] == "1 of 2" and "keyframe" in res.note
    assert seen[1][seen[1].index("-ss") + 1] == "240.000" and "-t" not in seen[1]
    assert job.snapshot()["state"] == "done"
    dry = core.cut(Path("ffmpeg"), src, "0:05-0:10", core.MODES[1], None, dry_run=True,
                   probe_fn=lambda f, p: info)
    assert dry.rows[0][4] == "wedding 00m05s-00m10s.mp4" and "libx264" in dry.rows[0][5]


def test_wrong_input_gives_friendly_messages(tmp_path):
    with pytest.raises(InputError, match="Choose the video"):
        app.compute({"video": "", "clips": "1-2"})
    with pytest.raises(InputError, match="Video not found"):
        app.compute({"video": str(tmp_path / "gone.mp4"), "clips": "1-2"})
    sound = core.parse_probe("Input #0, mp3, from 'a.mp3':\n  Duration: 00:00:10.00, start: 0.0, bitrate: 1 kb/s\n"
                             "  Stream #0:0: Audio: mp3, 44100 Hz, stereo, fltp, 128 kb/s\n")
    with pytest.raises(InputError, match="no video picture"):
        core.cut(Path("ffmpeg"), tmp_path / "a.mp3", "1-2", core.MODES[0], None, probe_fn=lambda f, p: sound)
    job = core.Job()
    job.begin("x", 1)
    with pytest.raises(InputError, match="still running"):
        job.begin("y", 1)
    view = core.ProgressView(job, "idle")
    job.start_step("clip", 60.0, 10.0)
    job.update(15.0, None)                     # no speed reported: 15 s done in 5 s of work -> 3x -> 15 s left
    d = view.render(Tick.at(datetime(2026, 12, 18, 9, 0), mono=15.0))
    assert d.big == "25%" and "About 00:15 left for this file" in d.lines


FF = shutil.which("ffmpeg")


@pytest.mark.skipif(not FF, reason="FFmpeg is not installed here")
def test_real_ffmpeg_cuts_exactly_and_by_keyframes(tmp_path):
    src = tmp_path / "test video.mp4"
    subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
                    "testsrc=size=320x240:rate=25:duration=8", "-f", "lavfi", "-i", "sine=duration=8",
                    "-c:v", "libx264", "-g", "50", "-sc_threshold", "0", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    "-shortest", str(src)], check=True, timeout=120)
    ff = core.find_ffmpeg(FF)
    exact = core.cut(ff, src, "3 - 5", core.MODES[1], None, job=core.Job())
    fast = core.cut(ff, src, "3 - 5 | fast clip", core.MODES[0], None, job=core.Job())
    e = core.probe(ff, Path(exact.rows[0][4]))
    f = core.probe(ff, tmp_path / "fast clip.mp4")
    assert e.duration == pytest.approx(2.0, abs=0.1)
    assert fast.rows[0][5].startswith("Saved") and f.duration >= 2.9   # starts at the keyframe at 2 s

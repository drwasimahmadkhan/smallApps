import io
import shutil
import subprocess
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

PROBE = """Input #0, mov,mp4,m4a,3gp,3g2,mj2, from 'VID-20261210-WA0007.mp4':
  Metadata:
    major_brand     : isom
  Duration: 00:02:00.00, start: 0.000000, bitrate: 8012 kb/s
  Stream #0:0[0x1](und): Video: h264 (Main) (avc1 / 0x31637661), yuv420p(tv, bt709, progressive), 1920x1080 [SAR 1:1 DAR 16:9], 7880 kb/s, 30 fps, 30 tbr, 90k tbn (default)
  Stream #0:1[0x2](und): Audio: aac (LC) (mp4a / 0x6134706D), 44100 Hz, stereo, fltp, 128 kb/s (default)
At least one output file must be specified
"""


class FakeProc:
    def __init__(self, cmd, size=3 * 1024 * 1024):
        self.cmd, self.returncode = cmd, 0
        if cmd[-1] not in ("NUL", "/dev/null"):
            Path(cmd[-1]).write_bytes(b"\0" * size)
        self.stdout = io.BytesIO(b"out_time_us=120000000\nspeed=3.0x\nprogress=end\n")
        self.stderr = io.BytesIO(b"")

    def wait(self, timeout=None):
        return 0

    def kill(self):
        pass


def test_size_target_bitrate_worked_out_by_hand():
    # 16 MB = 16 x 1,048,576 x 8 = 134,217,728 bits; 98 % of that over 120 s = 1,096,111 bit/s;
    # less 128 kbps of sound = 968,111 bit/s -> 968 kbps of video
    assert core.target_video_kbps(16, 120, 128) == 968
    # no sound: 1,096,111 bit/s -> 1096 kbps
    assert core.target_video_kbps(16, 120, 0) == 1096
    # 10 minutes with 64 kbps sound needs (100 + 64) kbps x 600 s / 8 / 0.98 = 12,551,020 bytes = 11.97 MB -> 12
    with pytest.raises(InputError, match="at least about 12 MB"):
        core.target_video_kbps(10, 600, 64)


def test_commands_for_quality_and_for_size():
    plan = core.make_plan(core.QUALITIES[1], "", 120.0, "720p", core.AUDIO[1], core.SPEEDS[0], 100 * core.MB)
    [cmd] = core.build_commands("ffmpeg", "in.mp4", "out.mp4", plan)
    assert cmd[cmd.index("-crf") + 1] == "28" and cmd[cmd.index("-b:a") + 1] == "96k"
    assert cmd[cmd.index("-vf") + 1] == ("scale='if(gte(iw,ih),-2,trunc(min(iw,720)/2)*2)':"
                                         "'if(gte(iw,ih),trunc(min(ih,720)/2)*2,-2)'")
    assert cmd[cmd.index("-preset") + 1] == "medium" and cmd[-3:] == ["-movflags", "+faststart", "out.mp4"]
    sized = core.make_plan(core.QUALITIES[3], "16", 120.0, core.SIZES[0], core.AUDIO[3], core.SPEEDS[1], 50 * core.MB)
    first, second = core.build_commands("ffmpeg", "in.mp4", "out.mp4", sized, "C:\\Temp\\pass")
    assert sized.video_kbps == 1096 and "-an" in first and first[-4:-1] == ["-an", "-f", "null"]
    assert first[first.index("-pass") + 1] == "1" and second[second.index("-pass") + 1] == "2"
    assert second[second.index("-b:v") + 1] == "1096k" and "-an" in second and "veryfast" in second
    assert core.scale_filter(core.SIZES[0]) == "scale='trunc(iw/2)*2':'trunc(ih/2)*2'"


def test_wrong_input_is_refused_with_a_reason(tmp_path):
    with pytest.raises(InputError, match="already 5.0 MB"):
        core.make_plan(core.QUALITIES[3], "16", 120.0, core.SIZES[0], core.AUDIO[0], core.SPEEDS[0], 5 * core.MB)
    with pytest.raises(InputError, match="valid number"):
        core.make_plan(core.QUALITIES[3], "sixteen", 120.0, core.SIZES[0], core.AUDIO[0], core.SPEEDS[0], core.MB)
    with pytest.raises(InputError, match="could not tell how long"):
        core.make_plan(core.QUALITIES[3], "16", None, core.SIZES[0], core.AUDIO[0], core.SPEEDS[0], 99 * core.MB)
    with pytest.raises(InputError, match="at least 1"):
        core.make_plan(core.QUALITIES[3], "0", 60.0, core.SIZES[0], core.AUDIO[0], core.SPEEDS[0], 99 * core.MB)
    with pytest.raises(InputError, match="Choose the video"):
        app.compute({"video": " "})
    with pytest.raises(InputError, match="Folder not found"):
        core.output_for(str(tmp_path / "missing" / "a.mp4"), tmp_path / "a.mp4")


def test_compress_runs_two_passes_and_keeps_the_original(tmp_path):
    src = tmp_path / "VID-20261210-WA0007.mp4"
    src.write_bytes(b"\0" * (30 * 1024 * 1024))
    cmds = []

    def popen(cmd, **kw):
        cmds.append(cmd)
        return FakeProc(cmd)

    job = core.Job()
    res = core.compress(Path("ffmpeg"), src, core.QUALITIES[3], "16", "720p", core.AUDIO[0], core.SPEEDS[0], "",
                        job=job, popen=popen, probe_fn=lambda f, p: core.parse_probe(PROBE))
    items = dict(res.items)
    assert items["Saved as"] == str(tmp_path / "VID-20261210-WA0007 small.mp4")
    assert items["Size"] == "30.0 MB → 3.0 MB (90% smaller)"
    assert items["Method"] == "H.264 at 968 kbps, two passes + AAC 128 kbps"
    assert len(cmds) == 2 and cmds[0][-1] in ("NUL", "/dev/null") and ".partial-" in cmds[1][-1]
    assert src.stat().st_size == 30 * 1024 * 1024
    assert job.snapshot()["state"] == "done" and job.snapshot()["steps"] == 2
    assert list(tmp_path.iterdir()) and len(list(tmp_path.iterdir())) == 2      # no pass logs left here
    bigger = core.compress(Path("ffmpeg"), src, core.QUALITIES[0], "", core.SIZES[0], core.AUDIO[0], core.SPEEDS[0],
                           "", job=core.Job(), popen=lambda c, **k: FakeProc(c, size=31 * 1024 * 1024),
                           probe_fn=lambda f, p: core.parse_probe(PROBE))
    assert "BIGGER" in dict(bigger.items)["Size"] and "not smaller" in bigger.note


FF = shutil.which("ffmpeg")


@pytest.mark.skipif(not FF, reason="FFmpeg is not installed here")
def test_real_ffmpeg_shrinks_an_upright_video(tmp_path):
    src = tmp_path / "upright.mp4"
    subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
                    "testsrc2=size=540x960:rate=25:duration=3,noise=alls=40:allf=t", "-c:v", "libx264", "-crf", "8", "-pix_fmt", "yuv420p",
                    str(src)], check=True, timeout=120)
    ff = core.find_ffmpeg(FF)
    res = core.compress(ff, src, core.QUALITIES[1], "", "480p", core.AUDIO[0], core.SPEEDS[1], "", job=core.Job())
    out = core.probe(ff, Path(dict(res.items)["Saved as"]))
    assert (out.video.width, out.video.height) == (480, 854)          # the shorter side is 480; 960*480/540 = 853.3
    assert out.audio is None and "smaller" in dict(res.items)["Size"]
    assert src.stat().st_size > 1.2 * core.MB                         # big enough to aim for 1 MB
    sized = core.compress(ff, src, core.QUALITIES[3], "1", "360p", core.AUDIO[3], core.SPEEDS[1],
                          str(tmp_path / "fit"), job=core.Job())
    fit = (tmp_path / "fit.mp4").stat().st_size
    assert dict(sized.items)["Method"].endswith("two passes, no sound") and 0.6 * core.MB < fit < 1.1 * core.MB

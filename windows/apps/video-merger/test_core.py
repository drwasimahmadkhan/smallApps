import io
import shutil
import subprocess
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def probe_text(name, size="1280x720", fps="30", audio="aac (LC), 48000 Hz, stereo, fltp, 128 kb/s", dur="00:00:10.00",
               codec="h264 (High)", rotation=None):
    t = (f"Input #0, mov,mp4,m4a,3gp,3g2,mj2, from '{name}':\n  Duration: {dur}, start: 0.000000, bitrate: 900 kb/s\n"
         f"  Stream #0:0[0x1](und): Video: {codec} (avc1 / 0x31637661), yuv420p(progressive), {size} [SAR 1:1 DAR 16:9], "
         f"800 kb/s, {fps} fps, {fps} tbr, 15360 tbn (default)\n")
    if rotation is not None:
        t += f"    Side data:\n      displaymatrix: rotation of {rotation} degrees\n"
    if audio:
        t += f"  Stream #0:1[0x2](und): Audio: {audio} (default)\n"
    return core.parse_probe(t)


class FakeProc:
    def __init__(self, cmd):
        self.cmd, self.returncode = cmd, 0
        Path(cmd[-1]).write_bytes(b"\0" * 2048)
        self.stdout = io.BytesIO(b"out_time_us=20000000\nspeed=8.0x\nprogress=end\n")
        self.stderr = io.BytesIO(b"")

    def wait(self, timeout=None):
        return 0

    def kill(self):
        pass


def test_concat_list_keeps_windows_paths_and_quotes():
    text = core.concat_list([Path(r"C:\Videos\Ali's birthday.mp4"), Path(r"D:\کلپ 2.mp4")])
    assert text == ("ffconcat version 1.0\n"
                    "file 'C:\\Videos\\Ali'\\''s birthday.mp4'\n"
                    "file 'D:\\کلپ 2.mp4'\n")


def test_clips_that_differ_are_named_and_sizes_worked_out():
    a = (Path("a.mp4"), probe_text("a.mp4"))
    same = (Path("b.mp4"), probe_text("b.mp4"))
    other = (Path("c.mp4"), probe_text("c.mp4", size="1920x1080", fps="29.97", audio=None))
    assert core.mismatches([a, same]) == []
    assert core.mismatches([a, same, other]) == [
        "c.mp4: size 1920×1080, not 1280×720; 29.97 frames a second, not 30; has no sound."]
    phone = probe_text("p.mp4", size="1920x1080", rotation="-90.00")
    assert core.canvas_size(phone, "Same as the first clip") == (1080, 1920)     # shown upright
    assert core.canvas_size(phone, "720p") == (720, 1280)
    assert core.canvas_size(a[1], "480p") == (854, 480)                          # 1280*480/720 = 853.3 -> even 854
    assert core.fps_text(other[1]) == "30000/1001" and core.fps_text(a[1]) == "30"


def test_reencode_command_adds_silence_for_clips_without_sound():
    clips = [(Path("a.mp4"), probe_text("a.mp4")), (Path("b.mp4"), probe_text("b.mp4", audio=None, dur="00:00:04.50"))]
    cmd = core.reencode_command("ffmpeg", clips, "out.mp4", (1280, 720), "30")
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert cmd[7:11] == ["-i", "a.mp4", "-i", "b.mp4"]
    assert ("[0:v:0]scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2:"
            "color=black,setsar=1,fps=30,format=yuv420p[v0]") in graph
    assert "anullsrc=channel_layout=stereo:sample_rate=48000,atrim=duration=4.500" in graph
    assert graph.endswith("[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]")
    assert cmd[-1] == "out.mp4" and cmd[cmd.index("-c:v") + 1] == "libx264"
    silent = core.reencode_command("ffmpeg", [(Path("x.mp4"), probe_text("x", audio=None))] * 2, "o.mp4", (2, 2), "25")
    assert "-c:a" not in silent and silent[silent.index("-filter_complex") + 1].endswith("concat=n=2:v=1:a=0[v]")


def test_merge_chooses_fast_or_reencode_and_never_replaces(tmp_path):
    a, b = tmp_path / "part1.mp4", tmp_path / "part2.mp4"
    a.write_bytes(b"x")
    b.write_bytes(b"y")
    (tmp_path / "part1 joined.mp4").write_bytes(b"old")
    infos = {a: probe_text("a"), b: probe_text("b")}
    cmds = []

    def popen(cmd, **kw):
        cmds.append(cmd)
        if "concat" in cmd:  # the list file exists while ffmpeg runs
            cmds.append(Path(cmd[cmd.index("concat") + 4]).read_text(encoding="utf-8"))
        return FakeProc(cmd)

    res = core.merge(Path("ffmpeg"), [a, b], core.MODES[0], core.SIZES[0], "", job=core.Job(), popen=popen,
                     probe_fn=lambda f, p: infos[p])
    assert dict(res.items)["Method"] == "Fast join (copy, no re-encoding)"
    assert dict(res.items)["Saved as"] == str(tmp_path / "part1 joined (2).mp4")
    assert dict(res.items)["Total length"] == "0:20.0"
    assert cmds[1] == f"ffconcat version 1.0\nfile '{a}'\nfile '{b}'\n"
    assert (tmp_path / "part1 joined.mp4").read_bytes() == b"old"
    infos[b] = probe_text("b", size="640x360")
    res2 = core.merge(Path("ffmpeg"), [a, b], core.MODES[0], core.SIZES[0], str(tmp_path / "all"), job=core.Job(),
                      popen=popen, probe_fn=lambda f, p: infos[p])
    assert dict(res2.items)["Method"] == "Re-encode to 1280×720, H.264 + AAC"
    assert dict(res2.items)["Saved as"] == str(tmp_path / "all.mp4") and "size 640×360" in res2.note


def test_bad_choices_are_refused(tmp_path):
    a = tmp_path / "a.mp4"
    a.write_bytes(b"x")
    with pytest.raises(InputError, match="at least two clips"):
        core.merge(Path("ffmpeg"), [a], core.MODES[0], core.SIZES[0], probe_fn=lambda f, p: probe_text("a"))
    b = tmp_path / "b.mp4"
    b.write_bytes(b"x")
    info = {a: probe_text("a"), b: probe_text("b", fps="25")}
    with pytest.raises(InputError, match="25 frames a second, not 30.*Choose Re-encode"):
        core.merge(Path("ffmpeg"), [a, b], core.MODES[1], core.SIZES[0], probe_fn=lambda f, p: info[p])
    with pytest.raises(InputError, match="Folder not found"):
        core.merge(Path("ffmpeg"), [a, b], core.MODES[2], core.SIZES[0], str(tmp_path / "no" / "x.mp4"),
                   probe_fn=lambda f, p: info[p])
    with pytest.raises(InputError, match="Choose the clips"):
        app.compute({"files": " ; ", "mode": core.MODES[0], "size": core.SIZES[0]})


FF = shutil.which("ffmpeg")


@pytest.mark.skipif(not FF, reason="FFmpeg is not installed here")
def test_real_ffmpeg_joins_different_clips(tmp_path):
    a, b = tmp_path / "one.mp4", tmp_path / "two.mp4"
    common = [FF, "-hide_banner", "-loglevel", "error"]
    subprocess.run(common + ["-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:duration=2", "-f", "lavfi", "-i",
                             "sine=duration=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
                             str(a)], check=True, timeout=120)
    subprocess.run(common + ["-f", "lavfi", "-i", "testsrc=size=640x360:rate=30:duration=1.5", "-c:v", "libx264",
                             "-pix_fmt", "yuv420p", str(b)], check=True, timeout=120)
    ff = core.find_ffmpeg(FF)
    res = core.merge(ff, [a, b], core.MODES[0], core.SIZES[0], "", job=core.Job())
    out = core.probe(ff, Path(dict(res.items)["Saved as"]))
    assert out.duration == pytest.approx(3.5, abs=0.15)
    assert (out.video.width, out.video.height) == (320, 240) and out.audio is not None
    same = core.merge(ff, [a, a], core.MODES[1], core.SIZES[0], str(tmp_path / "twice.mp4"), job=core.Job())
    assert core.probe(ff, tmp_path / "twice.mp4").duration == pytest.approx(4.0, abs=0.15)
    assert dict(same.items)["Method"].startswith("Fast join")

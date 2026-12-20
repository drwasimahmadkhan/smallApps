import math
import struct
import threading
import wave
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def write_wav(path, seconds=1.0, rate=8000, channels=1, amp=16384):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(channels), w.setsampwidth(2), w.setframerate(rate)
        frames = b"".join(struct.pack("<h", int(amp * math.sin(2 * math.pi * 50 * i / rate))) * channels
                          for i in range(int(seconds * rate)))
        w.writeframes(frames)
    return path


class FakeMci:
    """Stands in for winmm: records the command strings and writes a WAV when asked to save."""

    def __init__(self, seconds=2.0, fail_save_in=None, amp=16384):
        self.sent, self.seconds, self.fail_save_in, self.amp = [], seconds, fail_save_in, amp

    def __call__(self, cmd):
        self.sent.append(cmd)
        if cmd.startswith("save "):
            path = Path(cmd.split('"')[1])
            if self.fail_save_in and str(path).startswith(str(self.fail_save_in)):
                raise InputError("Windows sound recorder error 286: The file was not saved.")
            write_wav(path, self.seconds, amp=self.amp)
        return ""


def settings(tmp_path, **kw):
    base = dict(folder=str(tmp_path), prefix="Lecture", quality="Standard (mono, 44,100 Hz)", fmt=core.FORMATS[0],
                mp3_rate=core.MP3_RATES[0], max_minutes="60")
    base.update(kw)
    return core.read_settings(**base)


def at(sec, h=14, m=5, s=33):
    return Tick.at(datetime(2026, 12, 18, h, m, s), mono=1000.0 + sec)


def test_mci_command_strings():
    c = core.mci_commands(44100, 1)
    # 44,100 samples x 1 channel x 2 bytes = 88,200 bytes a second; a frame is 2 bytes
    assert c["set"] == ("set smallapps_rec time format ms bitspersample 16 channels 1 samplespersec 44100 "
                        "bytespersec 88200 alignment 2")
    assert core.mci_commands(48000, 2)["set"].endswith("bytespersec 192000 alignment 4")
    assert c["open"] == "open new type waveaudio alias smallapps_rec" and c["record"] == "record smallapps_rec"
    assert core.mci_save(r"C:\Users\Ali\Music\Lecture 1.wav") == r'save smallapps_rec "C:\Users\Ali\Music\Lecture 1.wav"'
    assert core.recording_name("Class: 9/B", datetime(2026, 12, 18, 9, 4, 5), ".wav") == "Class 9B 2026-12-18 09-04-05.wav"


def test_wav_header_and_level_are_read(tmp_path):
    info = core.wav_info(write_wav(tmp_path / "a.wav", seconds=1.5, rate=8000, amp=16384))
    assert (info.channels, info.rate, info.bits, info.data_bytes) == (1, 8000, 16, 24000)   # 1.5 s x 8000 x 2
    assert info.seconds == 1.5 and info.peak == pytest.approx(0.5, abs=0.001)
    assert info.peak_db == pytest.approx(-6.02, abs=0.01)                                   # 20 log10(0.5)
    # WAVE_FORMAT_EXTENSIBLE header, stereo 48 kHz 24-bit, as some Windows drivers write
    fmt = struct.pack("<HHIIHHHHIH14s", 0xFFFE, 2, 48000, 288000, 6, 24, 22, 24, 3, 1, b"\0" * 14)
    data = b"\0" * 6 * 4800
    body = b"WAVE" + b"fmt " + struct.pack("<I", len(fmt)) + fmt + b"data" + struct.pack("<I", len(data)) + data
    (tmp_path / "ext.wav").write_bytes(b"RIFF" + struct.pack("<I", len(body)) + body)
    ext = core.wav_info(tmp_path / "ext.wav")
    assert (ext.channels, ext.rate, ext.bits, ext.seconds, ext.peak) == (2, 48000, 24, 0.1, None)
    silent = core.wav_info(write_wav(tmp_path / "s.wav", amp=0))
    assert "completely silent" in core.loudness_note(silent) and "Privacy" in core.loudness_note(silent)


def test_broken_files_and_bad_settings_are_refused(tmp_path):
    (tmp_path / "x.wav").write_bytes(b"ID3\x03 not a wave at all")
    with pytest.raises(InputError, match="not a WAV file"):
        core.wav_info(tmp_path / "x.wav")
    (tmp_path / "f.wav").write_bytes(b"RIFF\x24\0\0\0WAVEfmt \x10\0\0\0" + struct.pack("<HHIIHH", 3, 1, 8000, 32000, 4, 32))
    with pytest.raises(InputError, match="not plain PCM"):
        core.wav_info(tmp_path / "f.wav")
    with pytest.raises(InputError, match="Choose the folder"):
        settings(tmp_path, folder="")
    with pytest.raises(InputError, match="at most 240"):
        settings(tmp_path, max_minutes="500")
    with pytest.raises(InputError, match="valid number"):
        settings(tmp_path, max_minutes="an hour")
    with pytest.raises(InputError, match="ffmpeg.org"):     # MP3 is checked before anything is recorded
        core.read_settings(str(tmp_path), "x", "Voice (mono, 22,050 Hz)", core.FORMATS[1], core.MP3_RATES[1], "5",
                           find_ffmpeg=lambda chosen: core.locate_ffmpeg(chosen, candidates=[]))
    with pytest.raises(InputError, match="Choose the folder"):
        app.make_view({"folder": "", "quality": "Voice (mono, 22,050 Hz)", "format": core.FORMATS[0],
                       "max_minutes": "60"})


def test_record_and_save_a_wav_without_replacing(tmp_path):
    (tmp_path / "Lecture 2026-12-18 14-05-33.wav").write_bytes(b"older recording")
    mci = FakeMci(seconds=2.0)
    view = core.RecorderView(settings(tmp_path), send=mci, watch_window=False)
    assert view.render(at(0)).big == "Ready" and view.press("stop", at(0)) == "Not recording."
    view.press("record", at(0))
    d = view.render(at(5.4))
    assert d.big == "● 00:05" and d.tone == "alert" and "RECORDING" in d.sub
    assert d.lines[0].startswith("About 465.1 KB so far")         # 5.4 s x 88,200 B/s = 476,280 B = 465.1 KB
    msg = view.press("stop", at(6))
    assert mci.sent[:4] == ["close smallapps_rec", "open new type waveaudio alias smallapps_rec",
                            core.mci_commands(44100, 1)["set"], "record smallapps_rec"]
    assert mci.sent[4] == "stop smallapps_rec" and ".recording-" in mci.sent[5] and mci.sent[6] == "close smallapps_rec"
    assert msg == "Saved Lecture 2026-12-18 14-05-33 (2).wav."
    assert sorted(p.name for p in tmp_path.iterdir()) == ["Lecture 2026-12-18 14-05-33 (2).wav",
                                                           "Lecture 2026-12-18 14-05-33.wav"]
    assert (tmp_path / "Lecture 2026-12-18 14-05-33.wav").read_bytes() == b"older recording"
    assert view.render(at(7)).big == "Saved"


def test_time_limit_mp3_and_save_fallback(tmp_path):
    def fake_ffmpeg(cmd, **kw):
        Path(cmd[-1]).write_bytes(b"\xff\xfb" * 500)
        return type("P", (), {"returncode": 0, "stderr": b""})()

    ff = tmp_path / "ffmpeg.exe"
    ff.write_bytes(b"MZ")
    st = settings(tmp_path, fmt=core.FORMATS[1], max_minutes="1", ffmpeg=str(ff))
    assert st.mp3_kbps == 64 and st.ffmpeg == ff
    view = core.RecorderView(st, send=FakeMci(), run=fake_ffmpeg, start_thread=lambda fn: fn(), watch_window=False)
    view.press("record", at(0))
    d = view.render(at(60.2))                         # one minute limit reached: stopped and saved by itself
    assert d.big == "Saved" and view.message.startswith("Stopped at the time limit")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["Lecture 2026-12-18 14-05-33.mp3", "ffmpeg.exe"]
    # MCI cannot write in the chosen folder: it saves in the temp folder and the file is copied over
    out = tmp_path / "out"
    out.mkdir()
    tmp = tmp_path / "temp"
    tmp.mkdir()
    view2 = core.RecorderView(settings(out), send=FakeMci(fail_save_in=out), temp_dir=str(tmp), watch_window=False)
    view2.press("record", at(0, m=6))
    assert view2.press("stop", at(3, m=6)) == "Saved Lecture 2026-12-18 14-06-33.wav."
    assert [p.name for p in out.iterdir()] == ["Lecture 2026-12-18 14-06-33.wav"] and not list(tmp.iterdir())


def test_closing_the_window_stops_and_saves_and_mci_runs_on_one_thread(tmp_path):
    view = core.RecorderView(settings(tmp_path), send=FakeMci(), watch_window=False)
    view.press("record", at(0))
    view.render(at(10))                              # the window is still updating: keep recording
    assert not view.check_orphan(1012.9)             # 2.9 s since the last update
    assert view.check_orphan(1013.1)                 # 3.1 s: the window is gone, so stop and save
    assert view.state == "idle" and view.message.startswith("The recorder window was closed")
    assert [p.name for p in tmp_path.iterdir()] == ["Lecture 2026-12-18 14-05-33.wav"]
    threads = []
    mci = core.MciThread(send=lambda cmd: threads.append(threading.current_thread()) or cmd.upper())
    assert mci("status x mode") == "STATUS X MODE" and threads == [mci.thread]
    with pytest.raises(InputError, match="boom"):
        core.MciThread(send=lambda cmd: core.fail("boom"))("open")


def test_list_recordings(tmp_path):
    write_wav(tmp_path / "one.wav", seconds=2.0)
    write_wav(tmp_path / "two.wav", seconds=3.0)
    (tmp_path / "song.mp3").write_bytes(b"\xff\xfb" * 10)
    (tmp_path / "notes.txt").write_text("x")
    res = core.list_recordings(str(tmp_path))
    assert dict(res.items)["Recordings"] == "3" and dict(res.items)["WAV length in total"] == "00:05"
    assert sorted(r[0] for r in res.rows) == ["one.wav", "song.mp3", "two.wav"]

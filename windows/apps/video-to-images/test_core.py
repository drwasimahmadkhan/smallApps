from pathlib import Path

import pytest

cv2 = pytest.importorskip("cv2")
np = pytest.importorskip("numpy")

from smallapps_win import loader  # noqa: E402
from smallapps_win.spec import InputError  # noqa: E402

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

W, H, FPS = 320, 180, 20


def slide(seed: int) -> "np.ndarray":
    rng = np.random.default_rng(seed)
    img = np.full((H, W, 3), rng.integers(40, 200, 3), np.uint8)
    for _ in range(8):
        x, y = int(rng.integers(0, W)), int(rng.integers(0, H))
        col = tuple(int(c) for c in rng.integers(0, 255, 3))
        cv2.rectangle(img, (x, y), (x + int(rng.integers(20, 120)), y + int(rng.integers(20, 80))), col, -1)
    cv2.putText(img, f"S{seed}", (20, 60), cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 255, 255), 4)
    return img


def make_video(path: Path, timeline) -> Path:
    """timeline: list of (image, seconds); a cross-fade of 0.5 s between some slides."""
    vw = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), FPS, (W, H))
    assert vw.isOpened(), "OpenCV cannot write test video"
    prev = None
    for img, sec, fade in timeline:
        if fade and prev is not None:
            n = int(fade * FPS)
            for i in range(n):
                a = (i + 1) / (n + 1)
                vw.write(cv2.addWeighted(prev, 1 - a, img, a, 0))
        for _ in range(int(sec * FPS)):
            vw.write(img)
        prev = img
    vw.release()
    return path


@pytest.fixture
def video(tmp_path):
    a, b, c = slide(1), slide(2), slide(3)
    black = np.zeros((H, W, 3), np.uint8)
    # A, B (cut), black screen, C (cross-fade), A again
    return make_video(tmp_path / "talk.avi", [(a, 1.5, 0), (b, 1.5, 0), (black, 1.0, 0), (c, 1.5, 0.5), (a, 1.5, 0)])


def nearest(img, truth):
    img = cv2.resize(img, (W, H)).astype(np.float32)
    return min(truth, key=lambda k: float(np.mean(np.abs(img - truth[k].astype(np.float32)))))


def test_extracts_distinct_slides_and_removes_repeat(video, tmp_path):
    out = tmp_path / "out"
    r = core.extract_images(str(video), str(out), core.Settings())
    truth = {"A": slide(1), "B": slide(2), "C": slide(3)}
    names = [nearest(cv2.imread(f), truth) for f in r.saved_files]
    assert names == ["A", "B", "C"]
    assert r.dropped["blank"] >= 1


def test_keeps_repeats_when_asked(video, tmp_path):
    r = core.extract_images(str(video), str(tmp_path / "o"), core.Settings(remove_duplicates=False))
    truth = {"A": slide(1), "B": slide(2), "C": slide(3)}
    assert [nearest(cv2.imread(f), truth) for f in r.saved_files] == ["A", "B", "C", "A"]


def test_sensitivity_threshold_monotonic():
    t = [core.Settings(sensitivity=s).threshold for s in range(1, 11)]
    assert t == sorted(t, reverse=True)
    assert core.Settings(sensitivity=99).threshold == core.Settings(sensitivity=10).threshold


def test_app_defaults_to_folder_next_to_video_and_never_overwrites(video):
    v = {i.id: i.value for i in app.SPEC["inputs"]}
    v["video"] = str(video)
    first = app.compute(v)
    assert first.items[0] == ("Images saved", "3")
    folder = Path(first.items[1][1])
    assert folder.name == "talk images" and len(list(folder.iterdir())) == 3
    second = app.compute(v)
    assert Path(second.items[1][1]).name == "talk images (2)"
    assert len(list(folder.iterdir())) == 3
    assert [row[0] for row in second.rows] == [1, 2, 3]


def test_jpg_format(video, tmp_path):
    v = {i.id: i.value for i in app.SPEC["inputs"]}
    v.update(video=str(video), out=str(tmp_path / "jpg"), format="JPG (smaller files)")
    r = app.compute(v)
    assert all(row[3].endswith(".jpg") for row in r.rows)


def test_invalid_inputs(tmp_path):
    v = {i.id: i.value for i in app.SPEC["inputs"]}
    with pytest.raises(InputError):
        app.compute(v)
    v["video"] = str(tmp_path / "missing.mp4")
    with pytest.raises(InputError):
        app.compute(v)
    (tmp_path / "x.mp4").write_text("not a video")
    v.update(video=str(tmp_path / "x.mp4"))
    with pytest.raises(InputError):
        app.compute(v)
    v.update(video=str(tmp_path / "x.mp4"), sensitivity="0")
    with pytest.raises(InputError):
        app.compute(v)


def test_every_n_seconds_mode(tmp_path):
    # 3 slides of 2 s each at 20 fps (frames 0-39 A, 40-79 B, 80-119 C); every 1.5 s -> t = 0, 1.5, 3, 4.5
    a, b, c = slide(1), slide(2), slide(3)
    vid = make_video(tmp_path / "v.avi", [(a, 2, 0), (b, 2, 0), (c, 2, 0)])
    v = {i.id: i.value for i in app.SPEC["inputs"]}
    v.update(video=str(vid), out=str(tmp_path / "every"), mode=app.MODES[1], every="1.5")
    r = app.compute(v)
    assert r.items[0] == ("Images saved", "4")
    assert [row[1] for row in r.rows] == ["00:00.00", "00:01.50", "00:03.00", "00:04.50"]
    truth = {"A": a, "B": b, "C": c}
    files = sorted((tmp_path / "every").iterdir())
    assert [nearest(cv2.imread(str(f)), truth) for f in files] == ["A", "A", "B", "C"]
    assert r.items[2] == ("Video length", "0m 6s")


def test_every_mode_bad_interval(tmp_path, video):
    v = {i.id: i.value for i in app.SPEC["inputs"]}
    v.update(video=str(video), mode=app.MODES[1], every="0")
    with pytest.raises(InputError, match="at least 0.05"):
        app.compute(v)
    v.update(every="abc")
    with pytest.raises(InputError, match="valid number"):
        app.compute(v)
    (tmp_path / "afile").write_text("x")
    v.update(every="1", out=str(tmp_path / "afile"))
    with pytest.raises(InputError, match="is a file"):
        app.compute(v)


def test_video_source_cleans_temp_copy_when_copy_or_open_fails(tmp_path, monkeypatch):
    import glob
    import os
    import tempfile

    src = tmp_path / "clip.mp4"
    src.write_bytes(b"not a real video")
    pattern = os.path.join(tempfile.gettempdir(), "v2i_*")

    before = set(glob.glob(pattern))
    monkeypatch.setattr(core._VideoSource, "_try", lambda self, p: False)
    with pytest.raises(RuntimeError, match="could not be opened"):
        core._VideoSource(str(src))
    assert set(glob.glob(pattern)) == before

    def broken_copy(a, b):
        Path(b).write_bytes(b"partial")
        raise OSError("disk full")

    monkeypatch.setattr(core.shutil, "copyfile", broken_copy)
    with pytest.raises(OSError, match="disk full"):
        core._VideoSource(str(src))
    assert set(glob.glob(pattern)) == before

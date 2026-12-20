import hashlib
import struct
import zlib
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"  # the empty tree; trees are never read


def commit_body(parents, who, ts, tz, msg):
    lines = [f"tree {TREE}"] + [f"parent {p}" for p in parents]
    lines += [f"author {who} {ts} {tz}", f"committer {who} {ts} {tz}"]
    return ("\n".join(lines) + f"\n\n{msg}\n").encode("utf-8")


def obj_sha(typ, body):
    return hashlib.sha1(f"{typ} {len(body)}\0".encode() + body).hexdigest()


def write_loose(git, typ, body):
    sha = obj_sha(typ, body)
    p = git / "objects" / sha[:2] / sha[2:]
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(zlib.compress(f"{typ} {len(body)}\0".encode() + body))
    return sha


def varint(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def entry_header(typ, size):
    b = [(typ << 4) | (size & 15)]
    size >>= 4
    while size:
        b[-1] |= 0x80
        b.append(size & 0x7F)
        size >>= 7
    return bytes(b)


def write_pack(git, full_body, delta_target):
    """A pack with one whole commit and a second commit stored as an OFS delta against it, plus its v2 .idx."""
    pack = bytearray(b"PACK" + struct.pack(">II", 2, 2))
    off1 = len(pack)
    pack += entry_header(1, len(full_body)) + zlib.compress(full_body)
    # delta: copy the first 46 bytes (the "tree ...\n" line) from the base, then insert the rest
    rest = delta_target[46:]
    assert full_body[:46] == delta_target[:46]
    delta = varint(len(full_body)) + varint(len(delta_target)) + bytes([0x80 | 0x10, 46])
    for i in range(0, len(rest), 127):
        part = rest[i:i + 127]
        delta += bytes([len(part)]) + part
    off2 = len(pack)
    rel = off2 - off1
    enc = [rel & 0x7F]
    rel >>= 7
    while rel:
        rel -= 1
        enc.insert(0, 0x80 | (rel & 0x7F))
        rel >>= 7
    pack += entry_header(6, len(delta)) + bytes(enc) + zlib.compress(delta)
    pack += hashlib.sha1(pack).digest()
    entries = sorted([(bytes.fromhex(obj_sha("commit", full_body)), off1),
                      (bytes.fromhex(obj_sha("commit", delta_target)), off2)])
    idx = bytearray(b"\xfftOc" + struct.pack(">I", 2))
    for i in range(256):
        idx += struct.pack(">I", sum(1 for s, _ in entries if s[0] <= i))
    idx += b"".join(s for s, _ in entries) + b"\0\0\0\0" * len(entries)
    idx += b"".join(struct.pack(">I", o) for _, o in entries) + pack[-20:]
    idx += hashlib.sha1(idx).digest()
    d = git / "objects" / "pack"
    d.mkdir(parents=True, exist_ok=True)
    (d / "pack-test.pack").write_bytes(bytes(pack))
    (d / "pack-test.idx").write_bytes(bytes(idx))


ALI = "Ali Raza <ali@example.pk>"
SARA = "Sara Khan <sara@example.pk>"


@pytest.fixture
def repo(tmp_path):
    work = tmp_path / "my project"
    git = work / ".git"
    (git / "refs" / "heads").mkdir(parents=True)
    (git / "refs" / "tags").mkdir(parents=True)
    # A (Ali, 5 Jan 2026 10:00 +0500) and B (Sara, 20 Jan 2026) are packed; B is a delta of A.
    a = commit_body([], ALI, 1767589200, "+0500", "Start the shop app")
    a_sha = obj_sha("commit", a)
    b = commit_body([a_sha], "sara <SARA@example.pk>", 1768903200, "+0500", "Add the stock page")
    write_pack(git, a, b)
    b_sha = obj_sha("commit", b)
    # C (Ali): 1 Feb 2026 02:00 in Karachi (+0500) is still 31 Jan in UTC; it must count in February.
    c_sha = write_loose(git, "commit", commit_body([b_sha], ALI, 1769893200, "+0500", "Fix totals"))
    # D (Sara on a branch, 2 Feb 02:40 UTC; same e-mail in another case) and the merge M (Ali, 1 Mar) on main
    d_sha = write_loose(git, "commit", commit_body([b_sha], SARA, 1770000000, "+0000", "Urdu labels"))
    m_sha = write_loose(git, "commit", commit_body([c_sha, d_sha], ALI, 1772366400, "+0500", "Merge branch urdu"))
    (git / "refs" / "heads" / "main").write_text(m_sha + "\n")
    (git / "packed-refs").write_text(f"# pack-refs with: peeled\n{d_sha} refs/heads/urdu\n")
    tag = f"object {c_sha}\ntype commit\ntag v1.0\ntagger {ALI} 1769893300 +0500\n\nRelease 1.0\n".encode()
    (git / "refs" / "tags" / "v1.0").write_text(write_loose(git, "tag", tag) + "\n")
    (git / "HEAD").write_text("ref: refs/heads/main\n")
    (work / "src").mkdir()
    return work


def form(folder, **kw):
    v = {i.id: i.value for i in app.SPEC["inputs"]}
    v["folder"] = str(folder)
    v.update(kw)
    return v


def test_contributors_by_hand(repo):
    r = app.compute(form(repo / "src"))  # a folder inside the project also works
    items = dict(r.items)
    # main: M, C, D, B, A = 5 commits; Ali has A, C, M; Sara has B and D (same e-mail, any case).
    # Sara wrote her name two ways once each: the newer spelling is shown.
    assert items["Commits"] == "5"
    assert items["Contributors"] == "2"
    assert items["Merge commits"] == "1 of 5"
    assert items["First commit"] == "05 Jan 2026"
    assert r.rows[0] == ["Ali Raza", "ali@example.pk", 3, "60.0%", "2026-01-05", "2026-03-01", 3]
    assert r.rows[1][:4] == ["Sara Khan", "sara@example.pk", 2, "40.0%"]


def test_months_follow_the_authors_time_zone(repo):
    r = app.compute(form(repo, view=app.MONTHS))
    assert [row[:2] for row in r.rows] == [["2026-01", 2], ["2026-02", 2], ["2026-03", 1]]
    # without merges: 4 commits, March is empty but still listed
    r = app.compute(form(repo, view=app.MONTHS, merges=False))
    assert [row[:2] for row in r.rows] == [["2026-01", 2], ["2026-02", 2]]
    assert dict(r.items)["Merge commits"] == "1 of 5 (left out)"


def test_branches_tags_and_dates(repo):
    r = app.compute(form(repo, which=app.NAMED, branch="v1.0", view=app.RECENT))
    # the annotated tag v1.0 points at C: C, B, A
    assert [row[3] for row in r.rows] == ["Fix totals", "Add the stock page", "Start the shop app"]
    r = app.compute(form(repo, which=app.NAMED, branch="urdu"))
    assert dict(r.items)["Commits"] == "3"  # D, B, A
    r = app.compute(form(repo, which=app.ALL, since="2026-01-15", until="2026-02-01"))
    assert dict(r.items)["Commits"] == "2"  # B (20 Jan) and C (1 Feb in Karachi); D (2 Feb) is after the range
    assert dict(r.items)["History of"] == "all 2 local branches"


def test_mailmap_and_damaged_objects(repo):
    # grouped by name, "sara" and "Sara Khan" are two people ...
    r = app.compute(form(repo, group="Name"))
    assert [row[0] for row in r.rows] == ["Ali Raza", "sara", "Sara Khan"]
    # ... until .mailmap gives both e-mails one proper name
    (repo / ".mailmap").write_text("Sara Khan Ahmed <sara@example.pk>\nSara Khan Ahmed <sara@example.pk> <SARA@example.pk>\n",
                                   encoding="utf-8")
    r = app.compute(form(repo, group="Name"))
    assert [row[:3] for row in r.rows] == [["Ali Raza", "ali@example.pk", 3], ["Sara Khan Ahmed", "sara@example.pk", 2]]
    assert "mailmap" in r.note
    # a commit whose stored bytes do not match its name is reported, not counted silently
    loose = sorted((repo / ".git" / "objects").glob("??/*"))
    target = next(p for p in loose if b"Fix totals" in zlib.decompress(p.read_bytes()))
    raw = zlib.decompress(target.read_bytes()).replace(b"Fix totals", b"Fix tota1s")
    target.write_bytes(zlib.compress(raw))
    with pytest.raises(InputError, match="damaged"):
        app.compute(form(repo))


def test_bad_input_is_refused(repo, tmp_path):
    with pytest.raises(InputError, match="No Git repository"):
        app.compute(form(tmp_path / "my project" / ".." / ".."))
    with pytest.raises(InputError, match="no branch or tag called"):
        app.compute(form(repo, which=app.NAMED, branch="relese"))
    with pytest.raises(InputError, match="not a date"):
        app.compute(form(repo, since="31/31/2026"))
    with pytest.raises(InputError, match="From date is after"):
        app.compute(form(repo, since="2026-03-01", until="2026-01-01"))

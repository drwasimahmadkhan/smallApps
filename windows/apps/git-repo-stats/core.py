"""Git Repo Stats core: read a Git repository's history straight from its .git folder (no git program needed)
and count commits per contributor, month, year and weekday.

The reader understands loose objects, pack files (.idx v1/v2 with OFS and REF deltas), packed-refs, annotated
tags, worktree/submodule ".git" files, alternates, shallow clones and a simple .mailmap. It only reads; the
repository is never changed. The commit walk is the same as `git rev-list`: every commit reachable from the
chosen tips, each counted once.
"""
from __future__ import annotations

import hashlib
import os
import re
import zlib
from collections import Counter, OrderedDict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from smallapps_win.spec import fail

HEX40 = re.compile(r"[0-9a-f]{40}")
AUTHOR_RE = re.compile(rb"^(.*?) ?<([^>]*)> (-?\d+) ([+-])(\d{2})(\d{2})")
MAX_COMMITS = 3_000_000
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
OBJ_TYPES = {1: "commit", 2: "tree", 3: "blob", 4: "tag", 6: "ofs-delta", 7: "ref-delta"}


class GitError(Exception):
    pass


# ---------- finding the repository ----------

def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace").strip()


def find_git_dir(folder) -> tuple[Path, Path, Path]:
    """(work folder, git dir, common dir) for a chosen folder: a repo root, a folder inside one, or a bare repo."""
    t = str(folder or "").strip().strip('"')
    if not t:
        fail("Choose the project folder (the one that holds the .git folder).")
    start = Path(t)
    if not start.is_dir():
        fail(f"Folder not found: {start}")
    start = start.resolve()
    for d in [start, *start.parents][:60]:
        dot = d / ".git"
        if dot.is_dir() and (dot / "HEAD").is_file():
            gd = dot
        elif dot.is_file():
            m = re.match(r"gitdir:\s*(.+)", _read(dot))
            if not m:
                fail(f"{dot} is not a valid .git file.")
            gd = Path(m.group(1).strip())
            gd = gd if gd.is_absolute() else (d / gd)
            gd = gd.resolve()
            if not (gd / "HEAD").is_file():
                fail(f"The .git file points to {gd}, which is not a Git folder (moved or deleted?).")
        elif (d / "HEAD").is_file() and (d / "objects").is_dir() and (d / "refs").is_dir():
            gd = d  # a bare repository
        else:
            continue
        common = gd
        if (gd / "commondir").is_file():
            c = Path(_read(gd / "commondir"))
            common = (c if c.is_absolute() else gd / c).resolve()
        return d, gd, common
    fail(f"No Git repository found in {start} or the folders above it. Choose the folder that has a .git folder.")


# ---------- objects ----------

def _varint_size(data: bytes, pos: int) -> tuple[int, int]:
    n = shift = 0
    while True:
        c = data[pos]
        pos += 1
        n |= (c & 0x7F) << shift
        shift += 7
        if not c & 0x80:
            return n, pos


def apply_delta(base: bytes, delta: bytes) -> bytes:
    src, pos = _varint_size(delta, 0)
    dst, pos = _varint_size(delta, pos)
    if src != len(base):
        raise GitError("delta base has the wrong size")
    out = bytearray()
    n = len(delta)
    while pos < n:
        op = delta[pos]
        pos += 1
        if op & 0x80:
            off = size = 0
            for i in range(4):
                if op & (1 << i):
                    off |= delta[pos] << (8 * i)
                    pos += 1
            for i in range(3):
                if op & (0x10 << i):
                    size |= delta[pos] << (8 * i)
                    pos += 1
            size = size or 0x10000
            if off + size > len(base):
                raise GitError("delta copies past the end of its base")
            out += base[off:off + size]
        elif op:
            out += delta[pos:pos + op]
            pos += op
        else:
            raise GitError("bad delta instruction")
    if len(out) != dst:
        raise GitError("delta result has the wrong size")
    return bytes(out)


class Pack:
    def __init__(self, idx_path: Path):
        self.idx_path = idx_path
        self.pack_path = idx_path.with_suffix(".pack")
        data = idx_path.read_bytes()
        if data[:4] == b"\xfftOc":
            if int.from_bytes(data[4:8], "big") != 2:
                raise GitError(f"{idx_path.name}: unknown index version")
            fan = 8
            self.count = int.from_bytes(data[fan + 255 * 4:fan + 256 * 4], "big")
            names = fan + 1024
            self.names = data[names:names + 20 * self.count]
            offs = names + 24 * self.count  # names + crc32s
            small = data[offs:offs + 4 * self.count]
            large = data[offs + 4 * self.count:]
            self._offsets = small
            self._large = large
            self.version = 2
        else:  # version 1: fanout, then (4-byte offset, 20-byte name) pairs
            fan = 0
            self.count = int.from_bytes(data[255 * 4:256 * 4], "big")
            body = data[1024:1024 + 24 * self.count]
            self.names = b"".join(body[i * 24 + 4:i * 24 + 24] for i in range(self.count))
            self._offsets = b"".join(body[i * 24:i * 24 + 4] for i in range(self.count))
            self._large = b""
            self.version = 1
        self.fanout = [int.from_bytes(data[fan + 4 * i:fan + 4 * i + 4], "big") for i in range(256)]
        self._fh = None

    def offset_of(self, sha: bytes) -> int | None:
        first = sha[0]
        lo = self.fanout[first - 1] if first else 0
        hi = self.fanout[first]
        names = self.names
        while lo < hi:
            mid = (lo + hi) // 2
            cand = names[mid * 20:mid * 20 + 20]
            if cand < sha:
                lo = mid + 1
            elif cand > sha:
                hi = mid
            else:
                off = int.from_bytes(self._offsets[mid * 4:mid * 4 + 4], "big")
                if self.version == 2 and off & 0x80000000:
                    i = off & 0x7FFFFFFF
                    off = int.from_bytes(self._large[i * 8:i * 8 + 8], "big")
                return off
        return None

    def raw_at(self, off: int):
        """(type number, data or delta, base offset or base sha) of the entry at `off`."""
        if self._fh is None:
            self._fh = open(self.pack_path, "rb")
        f = self._fh
        f.seek(off)
        head = f.read(32)
        c = head[0]
        typ = (c >> 4) & 7
        size = c & 15
        shift, pos = 4, 1
        while c & 0x80:
            c = head[pos]
            pos += 1
            size |= (c & 0x7F) << shift
            shift += 7
        base = None
        if typ == 6:
            c = head[pos]
            pos += 1
            b = c & 0x7F
            while c & 0x80:
                c = head[pos]
                pos += 1
                b = ((b + 1) << 7) | (c & 0x7F)
            base = off - b
        elif typ == 7:
            base = head[pos:pos + 20]
            pos += 20
        f.seek(off + pos)
        d = zlib.decompressobj()
        out = bytearray()
        while not d.eof:
            chunk = f.read(65536)
            if not chunk:
                raise GitError(f"{self.pack_path.name} is cut short")
            out += d.decompress(chunk)
        if len(out) != size:
            raise GitError(f"{self.pack_path.name}: object at {off} has the wrong size")
        return typ, bytes(out), base

    def close(self):
        if self._fh:
            self._fh.close()
            self._fh = None


class Repo:
    def __init__(self, folder):
        self.work, self.git, self.common = find_git_dir(folder)
        cfg = self.common / "config"
        if cfg.is_file() and re.search(r"objectformat\s*=\s*sha256", _read(cfg), re.I):
            fail("This repository uses SHA-256 object names, which this app does not read yet.")
        self.object_dirs = [self.common / "objects"]
        self._add_alternates(self.common / "objects", 0)
        self.packs: list[Pack] = []
        for od in self.object_dirs:
            pd = od / "pack"
            if pd.is_dir():
                for idx in sorted(pd.glob("*.idx")):
                    if idx.with_suffix(".pack").is_file():
                        try:
                            self.packs.append(Pack(idx))
                        except (OSError, GitError, IndexError):
                            pass
        self.shallow = set()
        sh = self.common / "shallow"
        if sh.is_file():
            self.shallow = {bytes.fromhex(x) for x in _read(sh).split() if HEX40.fullmatch(x)}
        self._cache: OrderedDict = OrderedDict()

    def _add_alternates(self, od: Path, depth: int) -> None:
        alt = od / "info" / "alternates"
        if depth > 5 or not alt.is_file():
            return
        for line in _read(alt).splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                p = Path(line)
                p = (p if p.is_absolute() else od / p).resolve()
                if p.is_dir() and p not in self.object_dirs:
                    self.object_dirs.append(p)
                    self._add_alternates(p, depth + 1)

    def close(self):
        for p in self.packs:
            p.close()

    # ----- object access -----
    def _remember(self, k, v):
        self._cache[k] = v
        if len(self._cache) > 512:
            self._cache.popitem(last=False)
        return v

    def _packed(self, pack: Pack, off: int):
        k = (id(pack), off)
        if k in self._cache:
            self._cache.move_to_end(k)
            return self._cache[k]
        chain = []
        typ, data, base = pack.raw_at(off)
        while typ in (6, 7):
            chain.append(data)
            if typ == 6:
                kk = (id(pack), base)
                if kk in self._cache:
                    typ, data = self._cache[kk]
                    break
                typ, data, base = pack.raw_at(base)
            else:
                typ, data = self.read(base)
                typ = {"commit": 1, "tree": 2, "blob": 3, "tag": 4}[typ]
                break
            if len(chain) > 10000:
                raise GitError("delta chain too long")
        for delta in reversed(chain):
            data = apply_delta(data, delta)
        return self._remember(k, (typ, data))

    def read(self, sha: bytes) -> tuple[str, bytes]:
        """(type name, body) of an object, or GitError when it is not in the repository."""
        hx = sha.hex()
        for od in self.object_dirs:
            p = od / hx[:2] / hx[2:]
            if p.is_file():
                raw = zlib.decompress(p.read_bytes())
                head, _, body = raw.partition(b"\0")
                typ = head.split(b" ")[0].decode("ascii", "replace")
                return typ, body
        for pack in self.packs:
            off = pack.offset_of(sha)
            if off is not None:
                typ, data = self._packed(pack, off)
                return OBJ_TYPES.get(typ, "?"), data
        raise GitError(f"object {hx} is missing")

    # ----- refs -----
    def packed_refs(self) -> dict[str, str]:
        out = {}
        p = self.common / "packed-refs"
        if p.is_file():
            for line in _read(p).splitlines():
                parts = line.split(" ", 1)
                if len(parts) == 2 and HEX40.fullmatch(parts[0]):
                    out[parts[1].strip()] = parts[0]
        return out

    def ref(self, name: str, depth: int = 0) -> str | None:
        """The commit/tag hash a ref name points to (following symbolic refs), or None."""
        if depth > 10:
            return None
        for base in ((self.git,) if name == "HEAD" else (self.git, self.common)):
            p = base / name
            if p.is_file():
                t = _read(p)
                if t.startswith("ref:"):
                    return self.ref(t[4:].strip(), depth + 1)
                if HEX40.fullmatch(t):
                    return t
        return self.packed_refs().get(name)

    def head_name(self) -> str:
        t = _read(self.git / "HEAD")
        if t.startswith("ref:"):
            return t[4:].strip().removeprefix("refs/heads/")
        return "detached HEAD " + t[:7]

    def branches(self) -> dict[str, str]:
        out = {k: v for k, v in self.packed_refs().items() if k.startswith("refs/heads/")}
        heads = self.common / "refs" / "heads"
        if heads.is_dir():
            for p in heads.rglob("*"):
                if p.is_file():
                    t = _read(p)
                    if HEX40.fullmatch(t):
                        out["refs/heads/" + p.relative_to(heads).as_posix()] = t
        return out

    def peel(self, hx: str) -> bytes:
        """A commit hash from a commit or (annotated) tag hash."""
        sha = bytes.fromhex(hx)
        for _ in range(20):
            typ, body = self.read(sha)
            if typ == "commit":
                return sha
            if typ != "tag":
                fail(f"{hx[:10]} is a {typ}, not a commit.")
            m = re.match(rb"object ([0-9a-f]{40})", body)
            if not m:
                raise GitError("bad tag object")
            sha = bytes.fromhex(m.group(1).decode())
        raise GitError("tag chain too long")

    def resolve(self, name: str) -> tuple[bytes, str]:
        n = name.strip()
        if HEX40.fullmatch(n.lower()):
            return self.peel(n.lower()), n[:10]
        for cand in (n, f"refs/heads/{n}", f"refs/tags/{n}", f"refs/remotes/{n}"):
            if cand == "HEAD" or cand.startswith("refs/"):
                hx = self.ref(cand)
                if hx:
                    return self.peel(hx), n
        names = sorted(k.removeprefix("refs/heads/") for k in self.branches())
        fail(f'There is no branch or tag called "{n}". Branches: {", ".join(names[:15]) or "none"}. '
             "A full 40-character commit hash also works.")


# ---------- commits ----------

class Commit:
    __slots__ = ("sha", "parents", "name", "email", "when", "committed", "subject")


def parse_commit(sha: bytes, body: bytes) -> Commit:
    c = Commit()
    c.sha = sha
    c.parents = []
    header, _, msg = body.partition(b"\n\n")
    enc = "utf-8"
    m = re.search(rb"^encoding (\S+)", header, re.M)
    if m:
        enc = m.group(1).decode("ascii", "replace")
    author = committer = None
    for line in header.split(b"\n"):
        if line.startswith(b"parent "):
            c.parents.append(bytes.fromhex(line[7:47].decode()))
        elif line.startswith(b"author "):
            author = line[7:]
        elif line.startswith(b"committer "):
            committer = line[10:]

    def who(raw):
        mm = AUTHOR_RE.match(raw or b"")
        if not mm:
            return "(unknown)", "", EPOCH
        try:
            nm = mm.group(1).decode(enc, "replace")
        except LookupError:
            nm = mm.group(1).decode("utf-8", "replace")
        sign = -1 if mm.group(4) == b"-" else 1
        off = timedelta(hours=int(mm.group(5)), minutes=int(mm.group(6))) * sign
        try:
            tz = timezone(off)
        except ValueError:
            tz = timezone.utc
        ts = max(min(int(mm.group(3)), 253402128000), -62135510400)  # inside years 1..9999 in any zone
        when = (EPOCH + timedelta(seconds=ts)).astimezone(tz)  # also fine before 1970 on Windows
        return nm.strip(), mm.group(2).decode("utf-8", "replace").strip(), when

    c.name, c.email, c.when = who(author)
    c.committed = who(committer or author)[2]
    try:
        c.subject = msg.decode(enc, "replace").strip().split("\n", 1)[0].strip()
    except LookupError:
        c.subject = msg.decode("utf-8", "replace").strip().split("\n", 1)[0].strip()
    return c


def walk(repo: Repo, tips: list[bytes]) -> tuple[list[Commit], int]:
    """Every commit reachable from tips (each once), and how many parents were missing (shallow/broken)."""
    seen: set[bytes] = set()
    stack = list(tips)
    out: list[Commit] = []
    missing = 0
    while stack:
        sha = stack.pop()
        if sha in seen:
            continue
        seen.add(sha)
        try:
            typ, body = repo.read(sha)
        except GitError:
            missing += 1
            continue
        except (OSError, zlib.error) as e:
            raise GitError(f"could not read object {sha.hex()[:10]} ({e})")
        if typ != "commit":
            continue
        if hashlib.sha1(b"commit %d\0" % len(body) + body).digest() != sha:
            raise GitError(f"commit {sha.hex()[:10]} is damaged (its content does not match its name)")
        c = parse_commit(sha, body)
        out.append(c)
        if len(out) > MAX_COMMITS:
            fail(f"This repository has more than {MAX_COMMITS:,} commits, which is too many for this app.")
        if sha not in repo.shallow:
            stack.extend(p for p in c.parents if p not in seen)
    return out, missing


# ---------- .mailmap ----------

MAILMAP_LINE = re.compile(r"^\s*(?:([^<#]*?)\s*)?<([^>]*)>(?:\s*([^<#]*?)\s*<([^>]*)>)?")


def read_mailmap(text: str) -> dict:
    """{(commit email, commit name or None): (proper name or None, proper email or None)}."""
    out = {}
    for line in text.splitlines():
        m = MAILMAP_LINE.match(line.split("#", 1)[0])
        if not m:
            continue
        n1, e1, n2, e2 = m.groups()
        if e2 is not None:  # Proper Name <proper> Commit Name <commit>
            out[(e2.lower(), (n2 or "").strip().lower() or None)] = ((n1 or "").strip() or None, e1)
        else:               # Proper Name <commit>
            out[(e1.lower(), None)] = ((n1 or "").strip() or None, None)
    return out


def map_person(mm: dict, name: str, email: str) -> tuple[str, str]:
    hit = mm.get((email.lower(), name.lower())) or mm.get((email.lower(), None))
    if hit:
        return hit[0] or name, hit[1] or email
    return name, email


# ---------- statistics ----------

def contributors(commits: list[Commit], by: str = "email") -> list[dict]:
    """One row per person: commits, first and last commit date, active days. People are matched by e-mail
    (case blind) or by name; the name shown is the one they used most (on a tie, the one used last)."""
    groups: dict[str, dict] = {}
    for c in commits:
        k = (c.email.lower() or c.name.lower()) if by == "email" else c.name.casefold()
        g = groups.setdefault(k, {"names": {}, "emails": {}, "commits": 0, "first": c.when,
                                  "last": c.when, "days": set()})
        for spot, val in (("names", c.name), ("emails", c.email)):
            n, latest = g[spot].get(val, (0, c.when))
            g[spot][val] = (n + 1, max(latest, c.when))
        g["commits"] += 1
        g["first"] = min(g["first"], c.when)
        g["last"] = max(g["last"], c.when)
        g["days"].add(c.when.date())
    out = []
    for g in groups.values():
        out.append({"name": max(g["names"], key=g["names"].get), "email": max(g["emails"], key=g["emails"].get),
                    "commits": g["commits"], "first": g["first"].date(), "last": g["last"].date(),
                    "days": len(g["days"])})
    out.sort(key=lambda r: (-r["commits"], r["name"].casefold()))
    return out


def by_period(commits: list[Commit], fmt: str) -> list[tuple[str, int, int]]:
    """(period, commits, authors) in time order; fmt '%Y-%m' (months) or '%Y'. Empty months in between are
    listed with 0 so gaps show."""
    cnt: Counter = Counter()
    who: dict[str, set] = {}
    for c in commits:
        k = c.when.strftime(fmt)
        cnt[k] += 1
        who.setdefault(k, set()).add(c.email.lower() or c.name)
    if not cnt:
        return []
    keys = sorted(cnt)
    if fmt == "%Y-%m":
        y, m = map(int, keys[0].split("-"))
        y2, m2 = map(int, keys[-1].split("-"))
        keys = []
        while (y, m) <= (y2, m2):
            keys.append(f"{y:04d}-{m:02d}")
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    else:
        keys = [str(y) for y in range(int(keys[0]), int(keys[-1]) + 1)]
    return [(k, cnt.get(k, 0), len(who.get(k, ()))) for k in keys]


def by_weekday(commits: list[Commit]) -> list[tuple[str, int, str]]:
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    cnt = Counter(c.when.weekday() for c in commits)
    out = []
    for i, d in enumerate(days):
        hours = Counter(c.when.hour for c in commits if c.when.weekday() == i)
        busiest = f"{hours.most_common(1)[0][0]:02d}:00" if hours else "-"
        out.append((d, cnt.get(i, 0), busiest))
    return out


def parse_day(value, label: str) -> date | None:
    t = str(value or "").strip()
    if not t:
        return None
    for f in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            d = datetime.strptime(t, f).date()
            return d
        except ValueError:
            continue
    fail(f'{label} "{t}" is not a date. Write it like 2026-01-31 or 31-01-2026.')

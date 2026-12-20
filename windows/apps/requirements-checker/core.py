"""Requirements Checker core: read requirements.txt (or pyproject.toml), compare each package with what is
installed in a Python environment and with the newest release on PyPI, and say which are outdated.

Versions are compared by the PEP 440 rules (1.10 > 1.9, 2.0rc1 < 2.0, 1.0.post1 > 1.0, epochs, local
versions) and specifiers by PEP 440 too (==, !=, <, <=, >, >=, ~=, ===, ==1.4.*). Only the Python standard
library is used, so the check also works where `packaging` is not installed.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from smallapps_win.spec import fail

MAX_FILE = 2 * 1024 * 1024
MAX_PACKAGES = 500
REQ_TYPES = [("Requirements", "*.txt *.in *.toml"), ("All files", "*.*")]

VERSION_RE = re.compile(r"""
    v?(?:(?P<epoch>[0-9]+)!)?(?P<release>[0-9]+(?:\.[0-9]+)*)
    (?P<pre>[-_.]?(?P<pre_l>alpha|beta|preview|pre|rc|a|b|c)[-_.]?(?P<pre_n>[0-9]+)?)?
    (?P<post>(?:-(?P<post_n1>[0-9]+))|(?:[-_.]?(?P<post_l>post|rev|r)[-_.]?(?P<post_n2>[0-9]+)?))?
    (?P<dev>[-_.]?(?P<dev_l>dev)[-_.]?(?P<dev_n>[0-9]+)?)?
    (?:\+(?P<local>[a-z0-9]+(?:[-_.][a-z0-9]+)*))?
""", re.VERBOSE | re.IGNORECASE)
INF = float("inf")


class Version:
    """A PEP 440 version that sorts the way pip sorts versions."""

    def __init__(self, text: str):
        m = VERSION_RE.fullmatch(text.strip())
        if not m:
            raise ValueError(f"not a PEP 440 version: {text!r}")
        self.text = text.strip()
        self.epoch = int(m["epoch"] or 0)
        self.release = tuple(int(x) for x in m["release"].split("."))
        pre_l = (m["pre_l"] or "").lower()
        self.pre = ({"alpha": "a", "beta": "b", "c": "rc", "pre": "rc", "preview": "rc"}.get(pre_l, pre_l),
                    int(m["pre_n"] or 0)) if m["pre"] else None
        self.post = int(m["post_n1"] or m["post_n2"] or 0) if m["post"] else None
        self.dev = int(m["dev_n"] or 0) if m["dev"] else None
        self.local = tuple(int(p) if p.isdigit() else p.lower() for p in re.split(r"[-_.]", m["local"])) \
            if m["local"] else None
        rel = list(self.release)
        while len(rel) > 1 and rel[-1] == 0:
            rel.pop()
        if self.pre is None and self.post is None and self.dev is not None:
            pre_key = (-INF,)
        elif self.pre is None:
            pre_key = (INF,)
        else:
            pre_key = ({"a": 0, "b": 1, "rc": 2}[self.pre[0]], self.pre[1])
        local_key = (-INF,) if self.local is None else tuple((i, "") if isinstance(i, int) else (-INF, i) for i in self.local)
        self.key = (self.epoch, tuple(rel), pre_key, -INF if self.post is None else self.post,
                    INF if self.dev is None else self.dev, local_key)
        self.public_key = self.key[:5]

    @property
    def is_pre(self) -> bool:
        return self.pre is not None or self.dev is not None

    @property
    def base(self) -> tuple:
        return (self.epoch, self.release)

    def __lt__(self, o): return self.key < o.key
    def __le__(self, o): return self.key <= o.key
    def __gt__(self, o): return self.key > o.key
    def __ge__(self, o): return self.key >= o.key
    def __eq__(self, o): return isinstance(o, Version) and self.key == o.key
    def __hash__(self): return hash(self.key)
    def __str__(self): return self.text
    def __repr__(self): return f"Version({self.text!r})"


def version(text) -> Version | None:
    try:
        return Version(str(text))
    except ValueError:
        return None


def _pad(a: tuple, n: int) -> tuple:
    return a + (0,) * (n - len(a))


class Spec:
    """One clause such as '>=2.0' or '==1.4.*'."""
    OPS = ("~=", "===", "==", "!=", "<=", ">=", "<", ">")

    def __init__(self, text: str):
        t = text.strip()
        op = next((o for o in ("===", "~=", "==", "!=", "<=", ">=", "<", ">") if t.startswith(o)), None)
        if op is None:
            raise ValueError(f'"{t}" has no comparison (use ==, >=, <=, ~=, != ...)')
        self.op, self.raw = op, t[len(op):].strip()
        self.wild = op in ("==", "!=") and self.raw.endswith(".*")
        if op == "===":
            return
        v = version(self.raw[:-2] if self.wild else self.raw)
        if v is None:
            raise ValueError(f'"{self.raw}" is not a valid version')
        if op == "~=" and len(v.release) < 2:
            raise ValueError(f'"~={self.raw}" needs at least two numbers, like ~=1.4')
        self.v = v

    def __str__(self):
        return self.op + self.raw

    def contains(self, c: Version) -> bool:
        op = self.op
        if op == "===":
            return c.text.lower() == self.raw.lower()
        v = self.v
        if self.wild:
            n = len(v.release)
            hit = c.epoch == v.epoch and _pad(c.release, n)[:n] == v.release
            return hit if op == "==" else not hit
        if op in ("==", "!="):
            if v.local is None:
                hit = c.public_key == v.public_key
            else:
                hit = c.key == v.key
            return hit if op == "==" else not hit
        if op == "~=":
            prefix = v.release[:-1]
            return c.public_key >= v.public_key and c.epoch == v.epoch and _pad(c.release, len(prefix))[:len(prefix)] == prefix
        if op == "<=":
            return c.public_key <= v.public_key
        if op == ">=":
            return c.public_key >= v.public_key
        if op == "<":
            if not c.public_key < v.public_key:
                return False
            # <3.0 does not take 3.0rc1 (a pre-release of the excluded version) unless 3.0rc1-like was asked for
            return v.is_pre or not (c.is_pre and c.base == v.base and _pad(c.release, 4) == _pad(v.release, 4))
        if op == ">":
            if not c.public_key > v.public_key:
                return False
            if c.post is not None and v.post is None and _pad(c.release, 4) == _pad(v.release, 4) and c.epoch == v.epoch:
                return False  # >1.0 does not take 1.0.post1
            if c.local is not None and c.public_key == v.public_key:
                return False
            return True
        return False


class Requirement:
    def __init__(self, line: str, source: str, lineno: int):
        self.line, self.source, self.lineno = line, source, lineno
        body, _, marker = line.partition(";")
        self.marker = marker.strip()
        m = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(\[[^\]]*\])?\s*(.*)$", body)
        if not m:
            raise ValueError("no package name")
        self.name = m.group(1)
        self.key = normalize(self.name)
        rest = m.group(3).strip()
        if rest.startswith("@"):
            self.url = rest[1:].strip()
            self.specs = []
            return
        self.url = ""
        rest = rest.strip("()")
        self.specs = [Spec(p) for p in rest.split(",") if p.strip()] if rest else []

    @property
    def wanted(self) -> str:
        return ",".join(str(s) for s in self.specs) or "any"

    def allows(self, v: Version) -> bool:
        return all(s.contains(v) for s in self.specs)

    def asks_pre(self) -> bool:
        return any(s.op != "===" and s.v.is_pre and s.op not in ("!=",) for s in self.specs)


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


# ---------- reading the requirements ----------

def _read_text(p: Path) -> str:
    try:
        if p.stat().st_size > MAX_FILE:
            fail(f"{p.name} is too large to be a requirements file.")
        raw = p.read_bytes()
    except OSError as e:
        fail(f"{p.name} could not be read ({e.strerror or e}).")
    for enc in ("utf-8-sig", "utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    fail(f"{p.name} is not a text file.")


def read_requirements(path, problems: list, depth: int = 0, seen: set | None = None) -> list[Requirement]:
    seen = seen if seen is not None else set()
    p = Path(path)
    key = str(p.resolve()).lower()
    if key in seen:
        return []
    seen.add(key)
    if p.suffix.lower() == ".toml":
        return read_pyproject(p, problems)
    text = _read_text(p)
    out: list[Requirement] = []
    lines = text.replace("\\\r\n", " ").replace("\\\n", " ").splitlines()
    for i, raw in enumerate(lines, 1):
        line = re.sub(r"(^|\s)#.*$", "", raw).strip()
        if not line:
            continue
        if line.startswith(("-r ", "--requirement", "-c ", "--constraint")):
            target = re.split(r"[\s=]+", line, maxsplit=1)[1].strip() if re.search(r"[\s=]", line) else ""
            sub = (p.parent / target) if target else None
            if depth < 5 and sub and sub.is_file():
                out += read_requirements(sub, problems, depth + 1, seen)
            else:
                problems.append([p.name, i, line, "included file not found"])
            continue
        if line.startswith(("-e", "--editable", "./", "../", ".\\")) or re.match(r"[A-Za-z][A-Za-z0-9+.-]*://", line) \
                or re.search(r"\.(whl|zip|tar\.gz)\s*(;|$)", line):
            problems.append([p.name, i, line, "editable or URL install: not checked"])
            continue
        if line.startswith("-"):
            continue  # --index-url, --hash, --pre and other pip options
        line = re.sub(r"\s--hash[= ]\S+", "", line)
        try:
            out.append(Requirement(line, p.name, i))
        except ValueError as e:
            problems.append([p.name, i, line, f"not understood: {e}"])
    return out


def read_pyproject(p: Path, problems: list) -> list[Requirement]:
    import tomllib
    try:
        data = tomllib.loads(_read_text(p))
    except tomllib.TOMLDecodeError as e:
        fail(f"{p.name} is not valid TOML: {e}")
    proj = data.get("project") or {}
    deps = list(proj.get("dependencies") or [])
    for group, items in (proj.get("optional-dependencies") or {}).items():
        deps += [f"{d}" for d in items]
    poetry = ((data.get("tool") or {}).get("poetry") or {}).get("dependencies")
    if not deps and poetry:
        fail(f"{p.name} uses Poetry's own dependency format, which this app does not read. "
             "Export it with poetry export -f requirements.txt first.")
    out = []
    for i, d in enumerate(deps, 1):
        try:
            out.append(Requirement(str(d), p.name, i))
        except ValueError as e:
            problems.append([p.name, i, str(d), f"not understood: {e}"])
    return out


# ---------- what is installed ----------

def site_packages(folder) -> list[Path]:
    t = str(folder or "").strip().strip('"')
    if not t:
        return []
    f = Path(t)
    if not f.is_dir():
        fail(f"Folder not found: {f}")
    cands = [f, f / "Lib" / "site-packages", f / "lib" / "site-packages", *sorted(f.glob("lib/python3*/site-packages")),
             *sorted(f.glob("Lib/python3*/site-packages"))]
    found = []
    for c in cands:
        if c.is_dir() and (any(c.glob("*.dist-info")) or any(c.glob("*.egg-info"))) and c not in found:
            found.append(c)
    if not found:
        fail(f"No installed packages found in {f}. Choose the virtual environment folder (it holds Lib\\site-packages) "
             "or the site-packages folder itself.")
    return found


def _meta(text: str) -> tuple[str, str]:
    name = ver = ""
    for line in text.splitlines():
        if not line.strip():
            break
        if line.lower().startswith("name:") and not name:
            name = line.split(":", 1)[1].strip()
        elif line.lower().startswith("version:") and not ver:
            ver = line.split(":", 1)[1].strip()
    return name, ver


def installed(folders: list[Path]) -> dict[str, tuple[str, str]]:
    """normalized name -> (name, version) from *.dist-info/METADATA and *.egg-info/PKG-INFO."""
    out: dict[str, tuple[str, str]] = {}
    for sp in folders:
        for d in sorted(sp.iterdir()):
            meta = d / "METADATA" if d.name.endswith(".dist-info") else d / "PKG-INFO" if d.name.endswith(".egg-info") else None
            if meta is None:
                continue
            name = ver = ""
            try:
                if meta.is_file():
                    with open(meta, encoding="utf-8", errors="replace") as fh:
                        name, ver = _meta(fh.read(65536))
                elif d.is_file():  # an .egg-info file rather than a folder
                    with open(d, encoding="utf-8", errors="replace") as fh:
                        name, ver = _meta(fh.read(65536))
            except OSError:
                pass
            if not name or not ver:
                m = re.match(r"(.+?)-([0-9][^-]*?)\.(dist|egg)-info$", d.name)
                if not m:
                    continue
                name, ver = m.group(1), m.group(2)
            out.setdefault(normalize(name), (name, ver))
    return out


# ---------- PyPI ----------

def pypi_fetch(name: str, timeout: float = 10.0):
    """PyPI's JSON for a package, None when PyPI has no such package. Raises ConnectionError offline."""
    url = f"https://pypi.org/pypi/{urllib.parse.quote(normalize(name))}/json"
    req = urllib.request.Request(url, headers={"User-Agent": "smallApps-requirements-checker/1.0",
                                               "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read(20 * 1024 * 1024).decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise ConnectionError(f"PyPI answered {e.code}")
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise ConnectionError(str(getattr(e, "reason", e)))


def releases(data: dict) -> list[Version]:
    """Every release that has files and is not yanked, oldest first."""
    out = []
    for txt, files in (data.get("releases") or {}).items():
        v = version(txt)
        if v is None or not files:
            continue
        if all(f.get("yanked") for f in files if isinstance(f, dict)):
            continue
        out.append(v)
    if not out:
        v = version((data.get("info") or {}).get("version") or "")
        if v:
            out.append(v)
    return sorted(out)


def newest(vs: list[Version], pre: bool, req: Requirement | None = None) -> Version | None:
    ok = [v for v in vs if (pre or not v.is_pre) and (req is None or req.allows(v))]
    if not ok and req is not None and (pre or req.asks_pre()):
        ok = [v for v in vs if req.allows(v)]
    return ok[-1] if ok else None


def fetch_all(names: list[str], fetch, workers: int = 6) -> dict:
    """name -> JSON, None (not on PyPI) or ConnectionError. Stops asking once the first answers show no internet."""
    out: dict = {}
    if not names:
        return out
    first = names[0]
    try:
        out[first] = fetch(first)
    except ConnectionError as e:
        return {n: e for n in names}
    def one(n):
        try:
            return n, fetch(n)
        except ConnectionError as e:
            return n, e
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for n, r in ex.map(one, names[1:]):
            out[n] = r
    return out


# ---------- the verdict ----------

def check(reqs: list[Requirement], inst: dict | None, pypi: dict | None, pre: bool = False) -> list[dict]:
    rows = []
    for r in reqs:
        row = {"name": r.name, "wanted": r.wanted, "installed": "", "latest": "", "allowed": "", "status": "",
               "kind": "ok", "marker": r.marker}
        if r.url:
            row.update(wanted="from " + r.url[:60], status="Installed from a URL: not checked", kind="skip")
            rows.append(row)
            continue
        iv = None
        if inst is not None:
            got = inst.get(r.key)
            if got:
                row["installed"] = got[1]
                iv = version(got[1])
        data = pypi.get(r.key) if pypi is not None else None
        latest = allowed = None
        if pypi is not None:
            if isinstance(data, ConnectionError):
                row["latest"] = "?"
            elif data is None:
                row["latest"] = "not on PyPI"
            else:
                vs = releases(data)
                latest = newest(vs, pre)
                allowed = newest(vs, pre, r)
                row["latest"] = str(latest) if latest else "-"
                row["allowed"] = str(allowed) if allowed else "none"
        # status, most urgent first
        if inst is not None and not row["installed"]:
            row.update(status="Not installed", kind="missing")
        elif row["installed"] and iv is None:
            row.update(status=f"Installed {row['installed']} is not a standard version, so it cannot be compared",
                       kind="unknown")
        elif iv is not None and r.specs and not r.allows(iv):
            row.update(status=f"Installed {iv} does not match {r.wanted}", kind="mismatch")
        elif pypi is not None and isinstance(data, ConnectionError):
            row.update(status="Could not reach PyPI", kind="unknown")
        elif pypi is not None and data is None:
            row.update(status="Not on PyPI (private or misspelt?)", kind="unknown")
        elif latest is None and pypi is not None:
            row.update(status="No usable release on PyPI", kind="unknown")
        elif iv is not None and latest is not None and iv < latest:
            if allowed is not None and iv < allowed:
                row.update(status=f"Outdated: {iv} → {allowed} allowed by your requirement"
                                  + (f" (newest {latest})" if allowed != latest else ""), kind="outdated")
            else:
                row.update(status=f"Outdated: newest is {latest}, but {r.wanted} keeps {iv}", kind="held")
        elif iv is None and latest is not None and not r.specs:
            row.update(status=f"Any version allowed; newest is {latest}", kind="ok")
        elif iv is None and latest is not None and r.specs:
            pins = [s for s in r.specs if s.op in ("==", "===") and not s.wild]
            if pins and version(pins[0].raw) and version(pins[0].raw) < latest:
                row.update(status=f"Pinned {pins[0].raw}; newest is {latest}", kind="held")
            elif allowed is None:
                row.update(status=f"No release matches {r.wanted}", kind="mismatch")
            elif allowed < latest:
                row.update(status=f"Newest {latest} is outside {r.wanted}", kind="held")
            else:
                row.update(status="Up to date", kind="ok")
        elif iv is not None and latest is not None and iv > latest:
            row.update(status="Newer than PyPI's latest (pre-release or local build)", kind="ok")
        else:
            row.update(status="Up to date" if pypi is not None or iv is not None else "Installed", kind="ok")
        rows.append(row)
    return rows

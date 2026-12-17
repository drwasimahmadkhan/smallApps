"""README Generator core: turn a short form into a tidy README.md (GitHub-flavoured Markdown).

What it can, it guesses from the project folder: install and run commands from the build files it finds
(requirements.txt, pyproject.toml, package.json, Cargo.toml, go.mod, *.csproj ...) and the license from a
LICENSE file. A README that already exists is never replaced unless the user picks that, and even then the
old one is kept as README.md.bak.
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from smallapps_win.files import is_write_error, write_error_message
from smallapps_win.spec import fail

PREVIEW, SAVE, REPLACE = ("Preview only", "Save README.md (stop if one exists)",
                          "Save, replacing the old README.md (kept as README.md.bak)")
ACTIONS = [PREVIEW, SAVE, REPLACE]
DETECT, NONE = "Detect from the LICENSE file", "No license yet"
LICENSES = {"MIT": "MIT License", "Apache-2.0": "Apache License 2.0", "GPL-3.0": "GNU General Public License v3.0",
            "BSD-3-Clause": "BSD 3-Clause License", "MPL-2.0": "Mozilla Public License 2.0", "Unlicense": "The Unlicense"}
LICENSE_CHOICES = [DETECT, *LICENSES, NONE]
MAX_LINES = 60


def clean_line(value, label: str, *, required: bool = False, max_len: int = 200) -> str:
    t = " ".join(str(value or "").split())
    if required and not t:
        fail(f"Enter the {label.lower()}.")
    if len(t) > max_len:
        fail(f"{label} is too long (at most {max_len} characters).")
    return t


def lines(value, label: str, max_len: int = 300) -> list[str]:
    out = []
    for raw in str(value or "").splitlines():
        t = re.sub(r"^\s*(?:[-*•+]|\d+[.)])\s+", "", raw).strip()
        if not t:
            continue
        if len(t) > max_len:
            fail(f"A line in {label} is too long (at most {max_len} characters): {t[:40]}…")
        out.append(t)
    if len(out) > MAX_LINES:
        fail(f"{label} has {len(out)} lines; keep it to {MAX_LINES} or fewer.")
    return out


def code_lines(value, label: str) -> list[str]:
    out = [ln.rstrip() for ln in str(value or "").replace("\r\n", "\n").split("\n")]
    while out and not out[0].strip():
        out.pop(0)
    while out and not out[-1].strip():
        out.pop()
    if len(out) > MAX_LINES:
        fail(f"{label} has {len(out)} lines; keep it to {MAX_LINES} or fewer.")
    return out


def repo_url(value) -> str:
    t = str(value or "").strip().rstrip("/")
    if not t:
        return ""
    if t.endswith(".git"):
        t = t[:-4]
    if not re.fullmatch(r"https?://[^\s/]+\.[^\s/]+(/[^\s]*)?", t):
        fail(f'"{t}" is not a web address. Write it like https://github.com/you/project.')
    return t


def email(value) -> str:
    t = str(value or "").strip()
    if t and not re.fullmatch(r"[^@\s<>]+@[^@\s<>]+\.[A-Za-z]{2,}", t):
        fail(f'"{t}" is not an e-mail address.')
    return t


def fence(code: list[str], lang: str = "") -> list[str]:
    """A fenced code block whose fence is longer than any run of backticks inside it."""
    longest = max([len(m) for ln in code for m in re.findall(r"`+", ln)] + [2])
    f = "`" * (longest + 1)
    return [f + lang, *code, f]


SHELL_WORDS = {"python", "python3", "py", "pip", "pip3", "npm", "npx", "node", "yarn", "pnpm", "cargo", "go", "dotnet",
               "java", "git", "cd", "docker", "make", "mvn", "gradle", "composer", "bundle", "ruby", "php", "set",
               "export", "source", "flask", "uvicorn", "pytest", "curl", "mkdir", "copy", "cp", "deno", "bun"}


def code_lang(code: list[str]) -> str:
    """'bash' when every line starts like a terminal command, else no language (shown as plain code)."""
    firsts = [re.split(r"\s+", ln.strip().lstrip("$> ").strip())[0].lower() for ln in code if ln.strip()]
    ok = all(f in SHELL_WORDS or f.startswith(("./", ".\\")) or f.endswith((".exe", ".bat", ".sh")) for f in firsts)
    return "bash" if firsts and ok else ""


def slug(heading: str) -> str:
    """GitHub's anchor for a heading: lower case, punctuation dropped, spaces to hyphens."""
    s = heading.strip().lower()
    s = re.sub(r"[^\w\- ]", "", s)
    return s.replace(" ", "-")


# ---------- guessing from the folder ----------

def guess(folder: Path | None) -> dict:
    """install / run commands and a license id from files in the project folder."""
    g = {"install": [], "run": [], "license": None, "found": []}
    if folder is None:
        return g
    names = {p.name.lower(): p for p in folder.iterdir() if p.is_file()} if folder.is_dir() else {}
    def has(n):
        return n in names
    if has("requirements.txt"):
        g["install"].append("pip install -r requirements.txt")
        g["found"].append("requirements.txt")
    elif has("pyproject.toml") or has("setup.py"):
        g["install"].append("pip install .")
        g["found"].append("pyproject.toml" if has("pyproject.toml") else "setup.py")
    if has("package.json"):
        g["found"].append("package.json")
        g["install"].append("npm install")
        try:
            pkg = json.loads(names["package.json"].read_text(encoding="utf-8-sig"))
            scripts = pkg.get("scripts") or {}
            if "start" in scripts:
                g["run"].append("npm start")
            elif "dev" in scripts:
                g["run"].append("npm run dev")
        except (OSError, ValueError, AttributeError):
            pass
    for f, inst, run in (("cargo.toml", "cargo build --release", "cargo run"), ("go.mod", "go build ./...", "go run ."),
                         ("pom.xml", "mvn package", ""), ("build.gradle", "./gradlew build", ""),
                         ("composer.json", "composer install", ""), ("gemfile", "bundle install", "")):
        if has(f):
            g["found"].append(names[f].name)
            g["install"].append(inst)
            if run:
                g["run"].append(run)
    if any(n.endswith((".sln", ".csproj")) for n in names):
        g["found"].append(".NET project")
        g["install"].append("dotnet build")
        g["run"].append("dotnet run")
    for main in ("main.py", "app.py", "manage.py", "run.py"):
        if has(main) and not g["run"]:
            g["run"].append(f"python {main}" + (" runserver" if main == "manage.py" else ""))
    for lic in ("license", "license.txt", "license.md", "copying", "licence", "licence.txt"):
        if has(lic):
            try:
                with open(names[lic], encoding="utf-8", errors="replace") as fh:
                    g["license"] = detect_license(fh.read(4000)) or "LICENSE"
            except OSError:
                g["license"] = "LICENSE"
            break
    return g


def detect_license(text: str) -> str | None:
    t = " ".join(text.split()).lower()
    if "permission is hereby granted, free of charge" in t or t.startswith("mit license"):
        return "MIT"
    if "apache license" in t and "version 2.0" in t:
        return "Apache-2.0"
    if "gnu general public license" in t and "version 3" in t and "lesser" not in t and "affero" not in t:
        return "GPL-3.0"
    if "mozilla public license" in t and "2.0" in t:
        return "MPL-2.0"
    if "redistribution and use in source and binary forms" in t and "neither the name" in t:
        return "BSD-3-Clause"
    if "this is free and unencumbered software released into the public domain" in t:
        return "Unlicense"
    return None


# ---------- the README ----------

def build(v: dict, folder: Path | None, today: date) -> tuple[str, list[str], dict]:
    """(markdown, section names, what was guessed)."""
    name = clean_line(v.get("name"), "Project name", required=True, max_len=100)
    desc = clean_line(v.get("description"), "Short description", required=True, max_len=300)
    feats = lines(v.get("features"), "Features")
    install = code_lines(v.get("install"), "Install steps")
    usage = code_lines(v.get("usage"), "Usage")
    author = clean_line(v.get("author"), "Author", max_len=100)
    mail = email(v.get("email"))
    url = repo_url(v.get("repo"))
    g = guess(folder)
    guessed = {}
    if not install and g["install"]:
        install = g["install"]
        guessed["install"] = ", ".join(g["found"])
    if not usage and g["run"]:
        usage = g["run"]
        guessed["usage"] = "project files"
    lic = v.get("license") or DETECT
    if lic not in LICENSE_CHOICES:
        fail("Choose a license.")
    if lic == DETECT:
        lic = g["license"] or NONE
        if g["license"]:
            guessed["license"] = "LICENSE file"
    body: list[tuple[str, list[str]]] = []
    if feats:
        body.append(("Features", [f"- {f}" for f in feats]))
    inst: list[str] = []
    if url:
        clone = url + ".git" if re.match(r"https://(github|gitlab)\.com/", url) else url
        folder_name = url.rsplit("/", 1)[-1] or "project"
        inst += fence([f"git clone {clone}", f"cd {folder_name}"], "bash") + [""]
    if install:
        inst += fence(install, code_lang(install))
    if inst:
        body.append(("Installation", inst))
    if usage:
        body.append(("Usage", fence(usage, code_lang(usage))))
    if url:
        body.append(("Contributing", ["Pull requests are welcome. For a big change, please open an issue first "
                                      f"to talk about what you would like to change: {url}/issues"]))
    year = today.year
    holder = author or name
    if lic == NONE:
        body.append(("License", ["No license has been chosen yet, so all rights are reserved by the author."]))
    elif lic == "LICENSE":
        body.append(("License", ["See the [LICENSE](LICENSE) file."]))
    else:
        body.append(("License", [f"[{LICENSES[lic]}](LICENSE) © {year} {holder}"]))
    if author or mail:
        who = author or "the author"
        body.append(("Author", [f"{who}" + (f" — <{mail}>" if mail else "")]))
    out = [f"# {name}", "", desc, ""]
    if len(body) >= 4:
        out += ["## Contents", ""] + [f"- [{h}](#{slug(h)})" for h, _ in body] + [""]
    for h, block in body:
        out += [f"## {h}", "", *block, ""]
    return "\n".join(out).rstrip() + "\n", [h for h, _ in body], {**guessed, "license_id": lic}


def target(folder: Path) -> Path | None:
    """The README already in the folder (any case of the name), or None."""
    for p in folder.iterdir():
        if p.is_file() and p.name.lower() == "readme.md":
            return p
    return None


def save(folder: Path, text: str, replace: bool) -> tuple[Path, Path | None]:
    old = target(folder)
    out = old or folder / "README.md"
    backup = None
    try:
        if old is not None:
            if not replace:
                fail(f"{old.name} already exists in {folder}. Choose 'Save, replacing' to replace it "
                     "(the old one is kept as README.md.bak), or Preview only and copy the text.")
            backup = folder / (old.name + ".bak")
            n = 2
            while backup.exists():
                backup = folder / f"{old.name}.{n}.bak"
                n += 1
            backup.write_bytes(old.read_bytes())
            out.write_text(text, encoding="utf-8", newline="\n")
        else:
            with open(out, "x", encoding="utf-8", newline="\n") as f:
                f.write(text)
    except FileExistsError:
        fail(f"{out.name} was created by another program just now. Try again.")
    except OSError as e:
        if is_write_error(e):
            fail(write_error_message(out, e))
        raise
    return out, backup

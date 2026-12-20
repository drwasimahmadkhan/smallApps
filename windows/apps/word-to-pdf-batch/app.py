"""Word to PDF (batch) — convert many Word documents to PDF with Microsoft Word or LibreOffice."""
import base64
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import core
from smallapps_win.spec import Input, number

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DOCS = [("Word documents", "*.docx *.doc *.docm *.rtf *.odt"), ("All files", "*.*")]


def has_word() -> bool:
    """Word registers Word.Application for automation; its CLSID key is there when Word is installed."""
    if os.name != "nt":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"Word.Application\CLSID"):
            return True
    except OSError:
        return False


def soffice_path():
    return core.find_soffice(shutil.which, os.path.isfile, dict(os.environ))


def make_word_runner(per_file: int):
    def run_word(pairs):
        script = core.word_script(pairs)
        encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
        limit = min(per_file * len(pairs) + 60, 6 * 3600)
        try:
            done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                                   "-EncodedCommand", encoded], capture_output=True, timeout=limit,
                                  creationflags=NO_WINDOW)
            out = (done.stdout or b"").decode("utf-8", errors="replace")
        except subprocess.TimeoutExpired as e:
            out = (e.stdout or b"").decode("utf-8", errors="replace") if isinstance(e.stdout, bytes) else ""
            out += "\n"
            reasons = core.parse_word_output(out, len(pairs))
            return {i: (r if not r.startswith("Word stopped") else
                        f"Word took longer than {limit} seconds; it may still be running (end WINWORD.EXE in Task "
                        "Manager if so)") for i, r in reasons.items()}
        except OSError as e:
            return {i: f"Windows PowerShell could not run ({e})" for i in range(len(pairs))}
        return core.parse_word_output(out, len(pairs))
    return run_word


def make_soffice_runner(soffice: str, per_file: int, profile: Path):
    def run_soffice(src, outdir):
        try:
            done = subprocess.run(core.soffice_command(soffice, src, outdir, profile), capture_output=True,
                                  timeout=per_file, creationflags=NO_WINDOW)
        except subprocess.TimeoutExpired:
            return f"LibreOffice took longer than {per_file} seconds"
        except OSError as e:
            return f"LibreOffice could not run ({e})"
        if done.returncode != 0:
            msg = (done.stderr or b"").decode("utf-8", errors="replace").strip().splitlines()
            return "LibreOffice could not convert it" + (f": {msg[-1][:200]}" if msg else "")
        return ""
    return run_soffice


def compute(v: dict):
    per_file = int(number(v.get("timeout", 120), "Time limit per document (seconds)", minimum=20, maximum=1800,
                          integer=True))
    soffice = soffice_path()
    word = has_word()
    profile = Path(tempfile.mkdtemp(prefix="smallapps-lo-profile-"))   # LibreOffice's own settings for this run
    try:
        return core.run(v, has_word=word, soffice=soffice, run_word=make_word_runner(per_file),
                        run_soffice=make_soffice_runner(soffice, per_file, profile) if soffice else None)
    finally:
        shutil.rmtree(profile, ignore_errors=True)


SPEC = {
    "slug": "word-to-pdf-batch",
    "name": "Word to PDF (batch)",
    "tagline": "Convert DOCX files to PDF",
    "button": "Convert",
    "inputs": [
        Input("files", "Documents (separated by ;)", "files", filetypes=DOCS,
              help=".docx, .doc, .docm, .rtf or .odt. Or choose a folder below"),
        Input("folder", "Or a folder of documents", "folder"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("out", "Save the PDFs in (empty = next to each document)", "folder",
              help="An existing PDF is never replaced: the new one is named 'report (2).pdf'"),
        Input("engine", "Convert with", "select", value=core.AUTO, options=core.ENGINES,
              help="Needs Microsoft Word or LibreOffice (free, libreoffice.org) installed on this PC"),
        Input("action", "What to do", "select", value=core.CONVERT, options=core.ACTIONS),
        Input("timeout", "Time limit per document (seconds)", "number", value="120",
              help="20 to 1800. Large documents with many pictures take longer"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

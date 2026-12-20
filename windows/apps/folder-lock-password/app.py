"""Folder Lock (password) — encrypt a whole folder into one password-protected vault file, and unlock it again."""
import os
from pathlib import Path

import core
from smallapps_win.files import need_folder, output_file, unique_path
from smallapps_win.spec import Input, Result, fail, human_size

HONEST = ("This is encryption, not hiding: the vault file can still be seen, copied or deleted, but nobody can "
          "read what is inside (names included) without the password. There is no way to recover a forgotten "
          "password, so keep it somewhere safe.")


def _vault_in(v: dict) -> Path:
    s = (v.get("vault") or "").strip().strip('"')
    if not s:
        fail("Choose the vault file to open.")
    p = Path(s)
    if not p.is_file():
        fail(f"Vault not found: {p}")
    return p


def _lock_target(v: dict, env: dict):
    folder = need_folder(v.get("folder"), "folder to lock")
    core.refuse_system_folder(folder, env)
    vault = output_file(v.get("vault"), core.default_vault(folder), core.SUFFIX)
    if core.is_inside(vault, folder):
        fail("Save the vault outside the folder being locked (for example next to it).")
    return folder, vault


def confirm(v: dict, env: dict | None = None):
    if v.get("mode") != core.LOCK or not v.get("delete"):
        return None
    folder, vault = _lock_target(v, dict(os.environ) if env is None else env)
    plan = core.plan_folder(folder, vault)
    return (f"Lock {len(plan.files):,} file(s) ({human_size(plan.total)}) from {folder} into {vault}, and then "
            "DELETE those originals?\n\nThey are deleted only after the whole vault has been read back and every "
            "file matched. They do not go to the Recycle Bin, and you will need the password to get them back. "
            "Go on?")


def compute(v: dict, env: dict | None = None, log_n: int | None = None) -> Result:
    env = dict(os.environ) if env is None else env
    mode = v.get("mode")
    if mode not in core.MODES:
        fail("Choose what to do: lock, unlock or check.")
    if mode == core.LOCK:
        return _lock(v, env, log_n)
    password = core.check_password(v.get("password", ""), None)
    vault = _vault_in(v)
    if mode == core.LIST:
        try:
            entries = core.read_vault(vault, password)
        except core.VaultError as e:
            fail(str(e))
        files = [e for e in entries if e.kind == "file"]
        return Result(items=[("Vault", "opens with this password and every part checks out"),
                             ("Files inside", f"{len(files):,}"),
                             ("Empty folders inside", f"{len(entries) - len(files):,}"),
                             ("Total size", human_size(sum(e.size for e in files)))],
                      columns=["Path inside the vault", "Size", "Kind"],
                      rows=[[e.path, human_size(e.size) if e.kind == "file" else "", e.kind] for e in entries],
                      note="Nothing was written. " + HONEST)
    base = (v.get("folder") or "").strip().strip('"')
    base_dir = need_folder(base, "folder to unlock into") if base else vault.parent
    dest = unique_path(base_dir / core.default_unlock_folder(vault).name)
    entries = core.unlock(vault, password, dest)
    files = [e for e in entries if e.kind == "file"]
    return Result(items=[("Unlocked into", str(dest)), ("Files", f"{len(files):,}"),
                         ("Empty folders", f"{len(entries) - len(files):,}"),
                         ("Total size", human_size(sum(e.size for e in files)))],
                  columns=["Path", "Size", "Kind"],
                  rows=[[e.path, human_size(e.size) if e.kind == "file" else "", e.kind] for e in entries],
                  note="The vault file was not changed. Every part was checked while unlocking, so a changed vault "
                       "would have been refused. Delete the unlocked copy when you are done if it should stay private.")


def _lock(v: dict, env: dict, log_n) -> Result:
    password = core.check_password(v.get("password", ""), v.get("confirm", ""))
    folder, vault = _lock_target(v, env)
    plan = core.plan_folder(folder, vault)
    if not plan.files and not plan.dirs:
        fail(f"{folder} has no files to lock.")
    res = core.lock(plan, vault, password, log_n)
    ok, why = core.verify(res, password)
    failed = dict(res.failed)
    deleted, kept = 0, []
    if v.get("delete"):
        if ok:
            deleted, kept = core.delete_originals(plan, res)
            originals = f"{deleted:,} deleted" + (f", {len(kept):,} kept (see table)" if kept else "")
        else:
            originals = "kept: the vault did not check out, so nothing was deleted"
    else:
        originals = "kept (nothing was deleted)"
    kept_d = dict(kept)
    rows = []
    for src, rel in plan.files:
        size = src.stat().st_size if src.exists() else ""
        status = failed.get(rel) or kept_d.get(rel) or ("locked, original deleted" if v.get("delete") and ok
                                                        and rel in res.hashes else "locked")
        rows.append([rel, human_size(size) if size != "" else "", status])
    rows += [[d + "/", "", "empty folder, locked"] for d in plan.dirs]
    rows += [[u, "", "NOT LOCKED: this name cannot be made on Windows"] for u in plan.unsafe]
    notes = [HONEST]
    if not v.get("delete"):
        notes.append("Your originals are still there. Open the vault with 'Check a vault' first, then delete them "
                     "yourself, or lock again with the delete option ticked.")
    else:
        notes.append("Deleted files are removed the normal way; recovery tools can sometimes bring back deleted "
                     "data. Use a file shredder if that matters.")
    if res.failed:
        notes.append(f"{len(res.failed)} file(s) could not be locked; see the table.")
    if plan.stats.links:
        notes.append(f"{plan.stats.links} link(s) or junction(s) were not followed and are not in the vault.")
    if plan.stats.unreadable:
        notes.append(f"{plan.stats.unreadable} place(s) could not be read and are not in the vault.")
    return Result(items=[("Vault saved as", str(res.vault)),
                         ("Files locked", f"{len(res.hashes):,} of {len(plan.files) + len(plan.unsafe):,}"),
                         ("Size locked", human_size(res.plain_bytes)),
                         ("Vault size", human_size(res.vault.stat().st_size)),
                         ("Checked by reading back", ("yes: " if ok else "NO: ") + why),
                         ("Originals", originals)],
                  columns=["Path", "Size", "Result"], rows=rows, note=" ".join(notes))


SPEC = {
    "slug": "folder-lock-password",
    "name": "Folder Lock (password)",
    "tagline": "Encrypt a folder into a password archive",
    "button": "Go",
    "inputs": [
        Input("mode", "What to do", "select", value=core.LOCK, options=core.MODES),
        Input("folder", "Folder", "folder",
              help="Lock: the folder to encrypt. Unlock: where to put the unlocked folder (empty = next to the vault)"),
        Input("vault", "Vault file", "file", new_ok=True, filetypes=[("Vault", "*.vault"), ("All files", "*.*")],
              help="Lock: where to save it (empty = next to the folder; an existing file is never replaced). "
                   "Unlock / check: the vault to open"),
        Input("password", "Password", "password", help=f"At least {core.MIN_PASSWORD} characters to lock"),
        Input("confirm", "Type the password again (to lock)", "password"),
        Input("delete", "After locking and checking, delete the original files", "check", value=False,
              help="Only if every file read back from the vault matches. Off by default"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

"""2FA Code Generator (TOTP) — the 6-digit sign-in codes of an authenticator app, made offline on this PC."""
from datetime import datetime, timezone
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail

ACTIONS = ["Show codes", "Add these accounts to the vault", "Remove these accounts from the vault"]
VAULT_TYPES = [("2FA vault", "*.totpvault"), ("All files", "*.*")]


def compute(v: dict) -> Result:
    action = v["action"]
    if action not in ACTIONS:
        fail("Choose what to do.")
    digits, period, algo = core.check_settings(v["digits"], v["period"], v["algorithm"])
    t = core.parse_time(v["time"])
    pasted = [] if action == ACTIONS[2] else core.parse_lines(v["accounts"], digits, period, algo)
    qr = (v["qr"] or "").strip().strip('"')
    if qr and action != ACTIONS[2]:
        if not Path(qr).is_file():
            fail(f"File not found: {qr}")
        pasted += core.parse_lines(core.qr_account_text(core.read_qr(Path(qr)), Path(qr).name), digits, period, algo)
    vault_value = (v["vault"] or "").strip().strip('"')
    vault = Path(vault_value) if vault_value else None
    notes, shown = [], list(pasted)
    if vault is None:
        if action != ACTIONS[0]:
            fail("Choose a vault file (or a name for a new one) to add accounts to or remove them from.")
    elif vault.exists():
        if vault.is_dir():
            fail(f"The vault must be a file, not a folder: {vault}")
        saved = core.read_vault(vault, v["vault_password"])
        if action == ACTIONS[1]:
            if not pasted:
                fail("Paste the setup keys or links to add, or choose a QR picture.")
            saved, added = core.merge(saved, pasted)
            if added:
                core.write_vault(vault, v["vault_password"], saved)
            notes.append(f"Added {added} account(s) to the vault; {len(pasted) - added} were already in it.")
            shown = saved
        elif action == ACTIONS[2]:
            saved, gone = core.remove(saved, v["accounts"].splitlines())
            core.write_vault(vault, v["vault_password"], saved)
            notes.append(f"Removed {', '.join(gone)}. The previous vault is kept as {vault.name}.bak.")
            shown = saved
        else:
            shown = saved + [a for a in pasted if a.secret not in {s.secret for s in saved}]
    else:
        if action != ACTIONS[1]:
            fail(f"Vault not found: {vault}. To make a new vault, paste the accounts and choose 'Add these accounts'.")
        if not pasted:
            fail("Paste the setup keys or links to put in the new vault, or choose a QR picture.")
        pw = v["vault_password"]
        if len(pw) < 8:
            fail("Use a vault password of at least 8 characters.")
        if pw != v["vault_confirm"]:
            fail("The two vault passwords do not match.")
        if not vault.parent.is_dir():
            fail(f"Folder not found: {vault.parent}")
        saved, _ = core.merge([], pasted)
        core.write_vault(vault, pw, saved)
        notes.append(f"Made a new vault with {len(saved)} account(s). Without its password nobody can open it, "
                     "so keep the password safe; keep a copy of the vault file too.")
        shown = saved
    if not shown:
        if action == ACTIONS[2]:
            return Result(items=[("Accounts left in the vault", "0")], note=" ".join(notes))
        fail("Paste a setup key or an otpauth:// link, choose a QR picture, or choose your vault.")
    if len(shown) > core.MAX_ACCOUNTS:
        fail(f"At most {core.MAX_ACCOUNTS} accounts at a time.")
    rows = core.codes(shown, t)
    if any(len(core.b32decode(a.secret)) < 10 for a in shown):
        notes.append("A setup key is shorter than 80 bits; check it was copied completely.")
    notes.append("Codes change every period: press Generate again for fresh ones. They are only right if this "
                 "computer's clock is right (Windows Settings > Time > Sync now).")
    when = datetime.fromtimestamp(int(t), timezone.utc)
    return Result(items=[(rows[0][0], rows[0][1]), ("Seconds left for this code", str(rows[0][2])),
                         ("Accounts", str(len(rows))),
                         ("Time used", when.strftime("%Y-%m-%d %H:%M:%S UTC"))],
                  columns=["Account", "Code", "Seconds left", "Next code", "Settings"], rows=rows,
                  note=" ".join(notes))


SPEC = {
    "slug": "2fa-code-generator-totp",
    "name": "2FA Code Generator (TOTP)",
    "tagline": "Offline authenticator codes",
    "button": "Generate",
    "inputs": [
        Input("accounts", "Accounts: one per line", "multiline",
              help="'Name: SETUP KEY', an otpauth:// link or a Google Authenticator export link. To remove "
                   "from the vault, type the account names here"),
        Input("qr", "Or a picture of the QR code (optional)", "file",
              filetypes=[("Pictures", "*.png *.jpg *.jpeg *.bmp *.webp"), ("All files", "*.*")]),
        Input("action", "What to do", "select", value=ACTIONS[0], options=ACTIONS),
        Input("vault", "Vault file (optional, keeps accounts locked with a password)", "savefile",
              filetypes=VAULT_TYPES),
        Input("vault_password", "Vault password", "password"),
        Input("vault_confirm", "Vault password again (only when making a new vault)", "password"),
        Input("digits", "Digits (for plain setup keys)", "select", value="6", options=core.DIGITS),
        Input("period", "Seconds per code (for plain setup keys)", value="30"),
        Input("algorithm", "Algorithm (for plain setup keys)", "select", value="SHA1", options=list(core.ALGOS)),
        Input("time", "Time (empty = now)", help="Or Unix seconds, or 2026-12-16 14:30 (this computer's time)"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

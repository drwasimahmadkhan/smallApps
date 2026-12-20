"""SSH Key Generator — make an SSH key pair (Ed25519, RSA or ECDSA) and show the public key to paste."""
import getpass
import os
import socket
import subprocess

import core
from smallapps_win.spec import Input, Result


def default_comment() -> str:
    try:
        return f"{getpass.getuser()}@{socket.gethostname()}"
    except Exception:
        return ""


def lock_down(priv) -> str:
    """Windows only: remove inherited permissions so only this user can read the private key."""
    if os.name != "nt":
        return "Saved readable only by you (file mode 600)."
    try:
        args = core.lock_down_command(priv, os.environ.get("USERNAME", ""))
        r = subprocess.run(args, capture_output=True, text=True, timeout=30,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as e:  # report, never hide
        return f"Could not limit who can read the key ({e}). If ssh says UNPROTECTED PRIVATE KEY FILE, fix its permissions."
    if r.returncode != 0:
        return ("Could not limit who can read the key (icacls: " + (r.stderr or r.stdout).strip()[:200] +
                "). If ssh says UNPROTECTED PRIVATE KEY FILE, fix its permissions.")
    return "Permissions set so only you can read the private key."


def compute(v: dict) -> Result:
    comment = v["comment"] if (v.get("comment") or "").strip() else default_comment()
    priv, pub, line, bits = core.make_key(v["kind"], comment, v["passphrase"], v["confirm"], v["save_as"])
    perm = lock_down(priv) if v.get("lock") else "Permissions left as the folder gives them."
    pw = bool(v["passphrase"])
    return Result(
        items=[("Fingerprint", core.fingerprint(line)),
               ("Key", f"{v['kind'].split(' (')[0]}, {bits} bits"),
               ("Private key (keep secret)", str(priv)),
               ("Public key (share this)", str(pub)),
               ("Passphrase", "yes (encrypted PKCS#8 PEM)" if pw else "none (OpenSSH format)")],
        text=line,
        note=("Paste the public key line above into GitHub/GitLab (Settings > SSH keys) or a server's "
              "~/.ssh/authorized_keys. Never share the private key file. " + perm +
              ("" if pw else " Without a passphrase anyone who copies the private key file can use it.")))


SPEC = {
    "slug": "ssh-key-generator",
    "name": "SSH Key Generator",
    "tagline": "Create SSH keys with a GUI",
    "button": "Create key",
    "inputs": [
        Input("kind", "Key type", "select", value=core.KEY_TYPES[0], options=core.KEY_TYPES,
              help="Ed25519 is short and modern; RSA 4096 for old servers; a passphrase needs RSA or ECDSA"),
        Input("comment", "Comment (empty = your user@computer)", "text",
              help="Shown at the end of the public key, e.g. ali@office-laptop"),
        Input("passphrase", "Passphrase (optional)", "password",
              help=f"At least {core.MIN_PASSPHRASE} characters; protects the key file if it is copied"),
        Input("confirm", "Passphrase again", "password"),
        Input("save_as", "Save private key as (empty = .ssh folder in your user folder)", "savefile",
              help="The public key is saved next to it with .pub added. Existing keys are never replaced."),
        Input("lock", "Make the private key readable only by me (Windows)", "check", value=True),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

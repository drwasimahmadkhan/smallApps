"""Random Key Generator — secret keys and SSH key pairs made offline with the system's secure random source."""
from pathlib import Path

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result, fail, number


def compute(v: dict) -> Result:
    kind = v["kind"]
    if kind not in core.KINDS:
        fail("Choose a kind of key.")
    if kind == core.KINDS[0]:
        bits = number(v["bits"], "Key size", integer=True)
        count = number(v["count"], "How many", integer=True)
        rows = core.secret_keys(bits, count, v["encoding"])
        return Result(items=[("Key size", f"{bits} bits ({bits // 8} bytes)"),
                             ("Written as", f"{v['encoding']}, {rows[0][2]} characters"),
                             ("Keys", str(len(rows))),
                             ("Guesses needed", f"2^{bits} (about 10^{round(bits * 0.30103)})")],
                      columns=["#", "Key", "Characters", "Check value"], rows=rows,
                      note="Made with the operating system's secure random generator; nothing is saved or sent. "
                           "The check value (start of the key's SHA-256) lets two people confirm they hold the "
                           "same key without reading the key itself aloud. Keep keys out of e-mail and chat.")
    bits = number(v["bits"], "Key size", integer=True) if kind == core.KINDS[2] else 256
    name = core.check_name(v["name"], kind)
    comment = core.check_comment(v["comment"])
    folder = need_folder(v["folder"], "folder to save the key pair in")
    if (folder / name).exists() or (folder / (name + ".pub")).exists():
        fail(f"{name} or {name}.pub already exists in {folder}. Choose another key file name; nothing was overwritten.")
    private, public = core.ssh_texts(core.make_ssh_key(kind, bits), comment)
    priv, pub = core.save_pair(Path(folder), name, private, public)
    return Result(items=[("Fingerprint", core.fingerprint(public)),
                         ("Private key (keep secret)", str(priv)),
                         ("Public key (safe to share)", str(pub)),
                         ("Type", f"{'Ed25519' if kind == core.KINDS[1] else f'RSA {bits} bits'}")],
                  text=public,
                  note="Paste the public key line above into GitHub, GitLab or a server's ~/.ssh/authorized_keys. "
                       "Never share the private key file. It has no passphrase; to add one, run "
                       f'ssh-keygen -p -f "{priv}" (Windows 10 and 11 include ssh-keygen).')


SPEC = {
    "slug": "random-key-generator",
    "name": "Random Key Generator",
    "tagline": "Secure keys and tokens",
    "button": "Generate",
    "inputs": [
        Input("kind", "Kind of key", "select", value=core.KINDS[0], options=core.KINDS),
        Input("bits", "Key size in bits", value="256",
              help="Secret keys: 64 to 8192, a multiple of 8 (128 or 256 for AES). RSA: 2048, 3072 or 4096. "
                   "Ed25519 is always 256"),
        Input("encoding", "Write secret keys as", "select", value="Hex", options=core.ENCODINGS),
        Input("count", "How many secret keys", value="5"),
        Input("folder", "Save SSH key pair in folder", "folder",
              help="Usually C:\\Users\\you\\.ssh. Existing key files are never overwritten"),
        Input("name", "SSH key file name", help="Empty = id_ed25519 or id_rsa; the public key gets .pub added"),
        Input("comment", "SSH key comment (optional)", help="Shown next to the key on servers, e.g. ali@office-laptop"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

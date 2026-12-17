"""Text Encryptor (desktop) — lock a text snippet with a password so it can be sent or stored safely."""
import core
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    mode = v["mode"]
    if mode not in core.MODES:
        fail("Choose Encrypt or Decrypt.")
    text = core.clean(v["text"])
    if mode == "Encrypt":
        core.check_password(v["password"], v["confirm"])
        out = core.encrypt(text, v["password"])
        return Result(items=[("Encrypted", f"{len(text):,} characters"),
                             ("Encrypted text length", f"{len(out):,} characters"),
                             ("Method", "AES-256-GCM, scrypt password key"),
                             ("Next", "Copy the text below and send or store it")],
                      text=out,
                      note="Send the password a different way (say, by phone), never with the encrypted text. "
                           "Each run gives different-looking text; all of them decrypt to the same message.")
    core.check_password(v["password"])
    plain = core.decrypt(text, v["password"])
    lines = plain.count("\n") + 1
    return Result(items=[("Decrypted", "Password correct, text not changed"),
                         ("Characters", f"{len(plain):,}"), ("Lines", f"{lines:,}")],
                  text=plain, note="Clear the box when you are done if others use this computer.")


SPEC = {
    "slug": "text-encryptor-desktop",
    "name": "Text Encryptor (desktop)",
    "tagline": "Encrypt text snippets",
    "button": "Go",
    "inputs": [
        Input("mode", "What to do", "select", value="Encrypt", options=core.MODES),
        Input("text", "Text (to encrypt), or the encrypted text (to decrypt)", "multiline"),
        Input("password", "Password", "password", help=f"At least {core.MIN_PASSWORD} characters to encrypt"),
        Input("confirm", "Type the password again (to encrypt)", "password"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

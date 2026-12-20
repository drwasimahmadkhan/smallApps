"""Steganography Tool — hide text inside a PNG image (optionally locked with a password) and read it back."""
import core
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    if v["mode"] == core.MODES[0]:
        r = core.hide(v["image"], v["message"], v["password"], v["save_as"])
        used = 100 * (r["bytes"] + core.HEADER.size) / (r["cap"] + core.HEADER.size)
        note = ("Share the PNG file itself (as a document or by e-mail): WhatsApp, Facebook and most sites "
                "re-compress pictures and wipe the text. ")
        note += ("The text is locked with the password (AES-256); without it nobody can read it. " if r["locked"] else
                 "Anyone with this app (or a similar tool) can read unlocked text. ")
        return Result(items=[("Saved as", str(r["saved"])), ("Image", f"{r['size'][0]}×{r['size'][1]} pixels"),
                             ("Hidden", f"{r['bytes']:,} bytes"), ("Space used", f"{used:.1f}% of {r['cap']:,} bytes"),
                             ("Password", "yes" if r["locked"] else "no")], note=note)
    if v["mode"] == core.MODES[1]:
        msg, locked, size = core.reveal(v["image"], v["password"])
        return Result(items=[("Hidden text found", f"{len(msg):,} characters"), ("Was locked", "yes" if locked else "no"),
                             ("Image", f"{size[0]}×{size[1]} pixels")],
                      text=msg, note="The image was not changed.")
    fail("Choose Hide or Read.")


SPEC = {
    "slug": "steganography-tool",
    "name": "Steganography Tool",
    "tagline": "Hide text inside images",
    "button": "Go",
    "inputs": [
        Input("mode", "What to do", "select", value=core.MODES[0], options=core.MODES),
        Input("image", "Image", "file", filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp"),
                                                   ("All files", "*.*")],
              help="To read, choose the PNG this app made"),
        Input("message", "Text to hide", "multiline", help="Urdu, English, anything; about 3 bits per pixel fit"),
        Input("password", "Password (optional)", "password",
              help=f"At least {core.MIN_PASSWORD} characters; needed again to read the text"),
        Input("save_as", "Save as (empty = next to the image, ' hidden.png')", "savefile",
              filetypes=[("PNG image", "*.png")]),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

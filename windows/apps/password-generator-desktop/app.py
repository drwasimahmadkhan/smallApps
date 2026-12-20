"""Password Generator (desktop) — strong random passwords made on this computer, never sent anywhere."""
import core
from smallapps_win.spec import Input, Result, number


def compute(v: dict) -> Result:
    length = number(v["length"], "Length", integer=True, minimum=core.MIN_LENGTH, maximum=core.MAX_LENGTH)
    count = number(v["count"], "How many", integer=True, minimum=1, maximum=core.MAX_COUNT)
    sets = core.build_sets(bool(v["lower"]), bool(v["upper"]), bool(v["digits"]), bool(v["symbols"]),
                           v["symbol_chars"], bool(v["no_lookalikes"]), v["exclude"])
    passwords = core.generate_many(length, count, sets)
    bits = core.entropy_bits(sets, length)
    pool = sum(len(s) for s in sets)
    return Result(
        items=[("Strength", core.strength(bits)), ("Entropy", f"{bits:.1f} bits"),
               ("Characters to choose from", str(pool)),
               ("Average time to crack", core.crack_time(bits))],
        columns=["#", "Password", "Length"],
        rows=[[i, p, len(p)] for i, p in enumerate(passwords, 1)],
        note="Made with the operating system's secure random generator; nothing is saved or sent. "
             "Crack time assumes 100 billion guesses a second against a stolen password file; "
             "use a different password for every site and keep them in a password manager.")


SPEC = {
    "slug": "password-generator-desktop",
    "name": "Password Generator (desktop)",
    "tagline": "Strong passwords offline",
    "button": "Generate",
    "inputs": [
        Input("length", "Length", value="16", help=f"{core.MIN_LENGTH} to {core.MAX_LENGTH} characters; 16 or more is a good choice"),
        Input("count", "How many", value="5"),
        Input("lower", "Lower-case letters (a-z)", "check", True),
        Input("upper", "Capital letters (A-Z)", "check", True),
        Input("digits", "Digits (0-9)", "check", True),
        Input("symbols", "Symbols", "check", True),
        Input("symbol_chars", "Symbols to use", value=core.DEFAULT_SYMBOLS,
              help="Some sites allow only certain symbols; keep just those"),
        Input("no_lookalikes", "Avoid look-alike characters (0 O 1 l I | ` ' \")", "check", False),
        Input("exclude", "Never use these characters (optional)"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

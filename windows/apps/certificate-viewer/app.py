"""Certificate Viewer — fetch and show the TLS (SSL) certificate of a website, or of a certificate file."""
import core
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    now = core.utc_now()
    file = (v.get("file") or "").strip()
    if file:
        chain = core.load_file(file)
        fetched = None
        host = None
    else:
        host, port = core.parse_target(v["site"], v["port"])
        fetched = core.fetch(host, port, core.check_timeout(v["timeout"]))
        chain = fetched.chain
    if not chain:
        fail("The server did not send a certificate.")
    infos = [core.describe(d, now) for d in chain]
    leaf = infos[0]
    items = [("Expires", f"{leaf['until']:%d %b %Y} ({core.days_text(leaf)})")]
    if fetched:
        ok = core.match_hostname(host, leaf["dns"], leaf["ips"])
        items = [("Trusted by this PC", "yes" if fetched.trusted else f"NO: {fetched.problem}"),
                 (f"Valid for {host}", "yes" if ok else "NO: the name is not in the certificate")] + items
        items.append(("Connection", f"{fetched.protocol}, {fetched.cipher}"))
    items += [("Issued to", leaf["subject"]), ("Issued by", leaf["issuer"] + (f" ({leaf['issuer_org']})" if leaf["issuer_org"] else ""))]
    note = ("Row 1 is the site's own certificate; the next rows are the certificates that vouch for it, as the "
            "server sent them. " if len(infos) > 1 else
            "Only one certificate was received. ")
    if fetched and not fetched.trusted:
        note += "The certificate was fetched again without checking, only so it can be shown here. "
    if leaf["state"] == "expires soon":
        note += "It expires within 30 days: renew it soon. "
    return Result(items=items, text=core.details_text(leaf, host), columns=core.COLUMNS,
                  rows=core.chain_rows(infos), note=note + "Times are in UTC.")


SPEC = {
    "slug": "certificate-viewer",
    "name": "Certificate Viewer",
    "tagline": "View SSL certificates of sites",
    "button": "View",
    "inputs": [
        Input("site", "Site address", "text", help="e.g. example.com, https://mysite.pk:8443 or 192.168.1.10"),
        Input("port", "Port (when the address has none)", "number", value=443),
        Input("timeout", "Timeout (seconds)", "number", value=10),
        Input("file", "Or open a certificate file (.pem, .crt, .cer, .der)", "file",
              filetypes=[("Certificates", "*.pem *.crt *.cer *.der"), ("All files", "*.*")],
              help="When a file is chosen, the site address is not used"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

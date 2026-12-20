"""Webhook Receiver — a local endpoint that records incoming webhooks so they can be read, checked and saved."""
import socket
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail

COLUMNS = ["#", "Time", "Method", "Path", "Reply", "Bytes", "Signature", "Body"]


def lan_addresses():
    try:
        return sorted({a for a in socket.gethostbyname_ex(socket.gethostname())[2] if not a.startswith("127.")})
    except OSError:
        return []


def confirm(v: dict):
    if v.get("action") == core.START and v.get("lan"):
        return ("Every device on your network (Wi-Fi) will be able to send requests to this receiver while it "
                "runs, and Windows may ask to allow it through the firewall. Continue?")
    return None


def compute(v: dict) -> Result:
    action = v.get("action") or core.START
    if action == core.START:
        port = core.check_port(v.get("port"))
        path = core.check_path(v.get("path"))
        status = core.check_status(v.get("status"))
        reply = core.check_reply(v.get("reply"))
        limit = core.check_limit(v.get("limit"))
        secret = str(v.get("secret") or "")
        if len(secret) > 1024:
            fail("The shared secret is too long (at most 1024 characters).")
        if v.get("strict") and not secret:
            fail("Type the shared secret to refuse requests with a wrong signature, or untick that option.")
        hdr = core.check_header_name(v.get("header"))
        info = core.start(port, path, status, reply, limit, secret, hdr, bool(v.get("strict")), bool(v.get("lan")))
        lan = ", ".join(f"http://{a}:{info['port']}{path or '/'}" for a in lan_addresses()) if v.get("lan") \
            else "no (only this computer)"
        return Result(items=[("Receiving at", info["url"]), ("On your network", lan or "on, but no address found"),
                             ("Reply", f"{status}" + (" with your JSON" if reply else " with no body")),
                             ("Signature check", f"HMAC-SHA256 in {hdr}" if secret else "off"),
                             ("Largest body", f"{limit // 1024:,} KB"),
                             ("Test from Command Prompt", core.test_command(info["url"]))],
                      note="Runs until you press Stop or close this window. A service on the internet cannot reach "
                           "127.0.0.1 by itself: point a tunnel (ngrok, cloudflared) at this port.")
    if action == core.STOP:
        info = core.stop()
        if not info:
            fail("The receiver is not running.")
        return Result(items=[("Stopped", info["url"]), ("Requests received", f"{info['received']:,}"),
                             ("Port", str(info["port"]))],
                      note="The captured webhooks stay in the list until you start again.")
    caps = core.captures()
    if action == core.LIST:
        info = core.running()
        bad = sum(1 for c in caps if c["signature"] in ("wrong", "missing"))
        return Result(items=[("Status", f"receiving at {info['url']}" if info else "stopped"),
                             ("Captured", f"{len(caps):,} (newest {core.MAX_CAPTURES} kept)"),
                             ("Refused (too large or wrong path)", str(sum(1 for c in caps if c["status"] in (404, 413)))),
                             ("Wrong or missing signature", str(bad))],
                      columns=COLUMNS, rows=core.rows(caps),
                      note="Newest first. Choose \"Show one webhook in full\" and type its number to see headers and body.")
    if action == core.SHOW:
        c = core.find(caps, v.get("number"))
        kind, _ = core.body_text(c["body"], core.header(c, "Content-Type"))
        return Result(items=[("Webhook", f"#{c['n']} {c['method']} {c['path']}"), ("Received", c["time"]),
                             ("From", c["client"]), ("Body", f"{c['size']:,} bytes ({kind})"),
                             ("Reply sent", str(c["status"])), ("Signature", c["signature"])],
                      text=core.full_text(c))
    if action == core.SAVE:
        out = core.save(caps, v.get("save_to"), Path.home() / "Documents")
        return Result(items=[("Saved", str(out)), ("Webhooks", str(len(caps))), ("Format", "JSON (one object each)")],
                      note="Bodies that are not UTF-8 text are saved as base64. The file may hold secrets "
                           "(tokens, customer details): keep it private.")
    fail("Choose what to do.")


SPEC = {
    "slug": "webhook-receiver",
    "name": "Webhook Receiver",
    "tagline": "Capture incoming webhooks locally",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.START, options=core.ACTIONS),
        Input("port", "Port", "number", value=8787, help="0 = any free port"),
        Input("path", "Only accept this path (optional)", value="/webhook",
              help="e.g. /webhook. Other paths get 404 (and are listed). Empty = any path"),
        Input("status", "Reply status", "number", value=200, help="Try 500 to see how the sender retries"),
        Input("reply", "Reply body (JSON, optional)", "multiline", value=core.DEFAULT_REPLY),
        Input("limit", "Largest body (KB)", "number", value=1024, help="Bigger requests get 413 and are not kept"),
        Input("secret", "Shared secret for signatures (optional)", "password",
              help="The webhook secret set at the sender. Checks HMAC-SHA256 of the body"),
        Input("header", "Signature header", value="X-Hub-Signature-256",
              help="GitHub: X-Hub-Signature-256. Shopify: X-Shopify-Hmac-Sha256"),
        Input("strict", "Answer 401 when the signature is wrong or missing", "check", value=False),
        Input("lan", "Let other devices on my network send to it", "check", value=False),
        Input("number", "Webhook number (to show one)", "number", value=1),
        Input("save_to", "Save to (.json)", "savefile", filetypes=[("JSON", "*.json")],
              help="Empty = a new file in Documents. An existing file is never replaced"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

"""API Tester — send an HTTP request (any method, headers, body) and see the status, headers and body."""
import core
from smallapps_win.spec import Input, Result, human_size


def compute(v: dict) -> Result:
    method = v["method"]
    headers = core.parse_headers(v["headers"])
    data, headers = core.build_body(method, v["body"], headers)
    timeout = core.check_timeout(v["timeout"])
    resp = core.send(method, v["url"], headers, data, timeout=timeout, follow=bool(v["follow"]),
                     verify=bool(v["verify"]))
    text, kind = core.body_text(resp, bool(v["pretty"]))
    notes = []
    if resp.truncated:
        notes.append(f"The response is larger than {core.MAX_RESPONSE // 1024 // 1024} MB; only the first "
                     f"{core.MAX_RESPONSE // 1024 // 1024} MB were kept.")
    if not v["verify"] and resp.url.startswith("https"):
        notes.append("The HTTPS certificate was NOT checked.")
    notes.append("The request goes straight to the server (no system proxy). The table lists the response headers.")
    return Result(
        items=[("Status", f"{resp.status} {resp.reason}"),
               ("Time", f"{resp.elapsed_ms:,.0f} ms"),
               ("Size", f"{human_size(len(resp.body))} ({len(resp.body):,} bytes, {kind})"),
               ("Content type", resp.header("Content-Type") or "(none)"),
               ("Redirects", "; ".join(resp.redirects) if resp.redirects else "none"),
               ("Final URL", resp.url)],
        text=text, columns=["Header", "Value"], rows=[[k, val] for k, val in resp.headers],
        note=" ".join(notes))


SPEC = {
    "slug": "api-tester",
    "name": "API Tester",
    "tagline": "Send HTTP requests and see responses",
    "button": "Send",
    "inputs": [
        Input("method", "Method", "select", value="GET", options=core.METHODS),
        Input("url", "URL", "text", value="http://127.0.0.1:8000/",
              help="http:// is added when missing, e.g. localhost:3000/api/users?page=2"),
        Input("headers", "Headers (one per line, Name: value)", "multiline",
              value="Accept: application/json\n# Authorization: Bearer <token>",
              help="Lines starting with # are skipped"),
        Input("body", "Body (for POST, PUT, PATCH)", "multiline",
              help="Sent as UTF-8; Content-Type becomes application/json when it is valid JSON"),
        Input("timeout", "Timeout (seconds)", "number", value=30),
        Input("follow", "Follow redirects", "check", value=True),
        Input("verify", "Check HTTPS certificate", "check", value=True,
              help="Untick only for your own test server with a self-made certificate"),
        Input("pretty", "Indent JSON responses", "check", value=True),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

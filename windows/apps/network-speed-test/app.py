"""Network Speed Test — measure download and upload speed against servers you choose (no hidden server)."""
import core
from smallapps_win.spec import Input, Result, human_size


def compute(v: dict, clock=None) -> Result:
    s = core.read_settings(v)
    kw = {} if clock is None else {"clock": clock}
    rows, down, up = [], None, None
    timeout = min(30.0, max(5.0, s["seconds"]))
    if s["down"]:
        down = core.download(s["down"], int(s["max_mb"] * core.MB), s["seconds"], timeout=timeout, **kw)
    if s["up"]:
        up = core.upload(s["up"], int(s["up_mb"] * core.MB), timeout=timeout, **kw)
    for m in (down, up):
        if m:
            rows.append([m.what, f"{m.bytes:,}", f"{m.seconds:.2f}", "" if m.mbps is None else f"{m.mbps:.2f}",
                         "" if m.mbps is None else f"{m.mbps / 8:.2f}", f"{m.first_answer_ms:.0f}",
                         m.stopped or "finished"])
    d = down.mbps if down else None
    items = [("Download speed", core.fmt_speed(d)),
             ("Upload speed", core.fmt_speed(up.mbps if up else None)),
             ("Server response time", f"{(down or up).first_answer_ms:.0f} ms"),
             ("Downloaded", f"{human_size(down.bytes)} in {down.seconds:.1f} s" if down else "—"),
             ("A 1 GB download would take", core.time_for_gb(d))]
    if s["plan"]:
        items.append(("Compared with your plan", "; ".join(x for x in (
            ("download " + core.of_plan(d, s["plan"])) if d else "",
            ("upload " + core.of_plan(up.mbps, s["plan"])) if up and up.mbps else "") if x) or "—"))
    note = ("Measured over one connection to the addresses you typed; nothing else was contacted. A nearby server "
            "and a wired connection give the fairest result, and Wi-Fi, other downloads on your network and the "
            "server's own speed all lower it. 1 MB/s = 8 Mbps.")
    if down and down.bytes < 1_000_000:
        note = ("The download was under 1 MB, too small to measure speed well; use a larger test file. " + note)
    return Result(items=items, columns=["Test", "Bytes", "Seconds", "Mbps", "MB/s", "Response (ms)", "Ended"],
                  rows=rows, note=note)


SPEC = {
    "slug": "network-speed-test",
    "name": "Network Speed Test",
    "tagline": "Download and upload speed",
    "button": "Test",
    "inputs": [
        Input("download_url", "Download address (http:// or https://)",
              help="A large file on a server you choose, e.g. your ISP's or your own; there is no built-in server"),
        Input("upload_url", "Upload address (optional)", help="An address that accepts an HTTP POST, e.g. your own server"),
        Input("max_mb", "Largest download (MB)", value="100", help=f"1 to {core.MAX_DOWNLOAD_MB:,}; stops after this much"),
        Input("seconds", "Time limit (seconds)", value="15", help=f"1 to {core.MAX_SECONDS}; the download stops after this"),
        Input("upload_mb", "Upload size (MB)", value="10", help=f"0.1 to {core.MAX_UPLOAD_MB} MB of random data"),
        Input("plan", "Your internet plan's speed in Mbps (optional)", help="e.g. 20, to see how close you get"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

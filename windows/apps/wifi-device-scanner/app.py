"""Wi-Fi Device Scanner — find the phones, laptops, TVs and other devices on your own network."""
import os
import socket
import subprocess
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime

import core
from smallapps_win.spec import Input, fail

FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _text(raw):
    raw = raw or b""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("oem" if os.name == "nt" else "cp437", errors="replace")


def _run(args, timeout):
    try:
        done = subprocess.run(args, capture_output=True, timeout=timeout, creationflags=FLAGS)
    except subprocess.TimeoutExpired:
        return 1, ""
    except OSError as e:
        fail(f"{args[0]} could not run ({e}).")
    return done.returncode, _text(done.stdout)


class WindowsTools:
    @staticmethod
    def ipconfig():
        return _run(["ipconfig", "/all"], 30)[1]

    @staticmethod
    def ping(ips, wait_ms):
        def one(ip):
            return ip if core.ping_ok(_run(core.ping_command(ip, wait_ms), wait_ms / 1000 + 5)[1]) else None
        with ThreadPoolExecutor(max_workers=64) as pool:
            return {ip for ip in pool.map(one, ips) if ip}

    @staticmethod
    def arp():
        return _run(["arp", "-a"], 30)[1]

    @staticmethod
    def names(ips):
        """Names that the router or the devices give for their addresses (at most 6 seconds in all)."""
        def one(ip):
            try:
                return ip, socket.gethostbyaddr(ip)[0]
            except (OSError, UnicodeError):
                return ip, ""
        pool = ThreadPoolExecutor(max_workers=32)
        futures = [pool.submit(one, ip) for ip in ips]
        done, _ = wait(futures, timeout=6)
        pool.shutdown(wait=False, cancel_futures=True)
        return {ip: name for ip, name in (f.result() for f in done) if name and name != ip}


def compute(v: dict):
    if os.name != "nt":
        fail("Wi-Fi Device Scanner uses Windows' ping, arp and ipconfig; it works on Windows only.")
    return core.run(v, WindowsTools, datetime.now())


SPEC = {
    "slug": "wifi-device-scanner",
    "name": "Wi\u2011Fi Device Scanner",
    "tagline": "Devices on your network",
    "button": "Scan",
    "inputs": [
        Input("range", "Range to scan (optional)",
              help="Empty = your own network. Or e.g. 192.168.1.0/24 or 192.168.1.1-100 (private addresses only)"),
        Input("wait", "Wait for each reply (ms)", "number", value="700", help="100 to 5000; raise it on slow Wi-Fi"),
        Input("known", "My known devices list (optional)", "file", new_ok=True,
              filetypes=[("CSV list", "*.csv"), ("All files", "*.*")],
              help="A .csv the app keeps for you: devices in it are marked known, others NEW. "
                   "Type a new name to start one; name your devices in its Name column"),
        Input("remember", "Add new devices to my list", "check", value=False),
        Input("names", "Look up device names (asks the DNS server this PC uses, usually your router)", "check",
              value=False),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)

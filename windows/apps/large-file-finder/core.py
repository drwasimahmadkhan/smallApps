"""Large File Finder: the N biggest files under a folder."""
from __future__ import annotations

import heapq
import os
from datetime import datetime
from pathlib import Path

from smallapps_win.spec import fail


def largest(folder: Path, top: int = 50, min_bytes: int = 0) -> list[tuple[int, Path, float]]:
    if not folder.is_dir():
        fail("Choose a folder that exists.")
    heap: list[tuple[int, str, float]] = []
    for dirpath, _dirs, files in os.walk(folder):
        for name in files:
            p = os.path.join(dirpath, name)
            try:
                st = os.stat(p, follow_symlinks=False)
            except OSError:
                continue
            if st.st_size < min_bytes:
                continue
            item = (st.st_size, p, st.st_mtime)
            if len(heap) < top:
                heapq.heappush(heap, item)
            elif item > heap[0]:
                heapq.heapreplace(heap, item)
    return [(s, Path(p), m) for s, p, m in sorted(heap, reverse=True)]


def age_text(mtime: float, now: float | None = None) -> str:
    days = int(((now or datetime.now().timestamp()) - mtime) // 86400)
    if days < 1:
        return "today"
    if days < 60:
        return f"{days} days ago"
    if days < 730:
        return f"{days // 30} months ago"
    return f"{days // 365} years ago"

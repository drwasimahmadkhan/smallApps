"""Split an image into a grid of tiles (for Instagram grids, posters, printing in parts)."""
from __future__ import annotations

from smallapps_win.spec import fail

NAMING = ["Row and column (r1c1)", "Instagram posting order (01 = post first)"]


def boxes(w: int, h: int, rows: int, cols: int) -> list[tuple[int, int, int, int]]:
    """Tile boxes (left to right, top to bottom) that cover the whole image exactly.

    Edges are placed at round(i * size / n), so tiles differ by at most 1 pixel."""
    if rows > h or cols > w:
        fail("The image is too small for that many tiles.")
    xs = [round(i * w / cols) for i in range(cols + 1)]
    ys = [round(j * h / rows) for j in range(rows + 1)]
    return [(xs[c], ys[r], xs[c + 1], ys[r + 1]) for r in range(rows) for c in range(cols)]


def tile_name(stem: str, k: int, rows: int, cols: int, naming: str) -> str:
    """Name for tile k (0 = top-left). Instagram shows the newest post top-left, so the
    bottom-right tile is posted first."""
    r, c = divmod(k, cols)
    if naming == NAMING[1]:
        order = rows * cols - k
        width = max(2, len(str(rows * cols)))
        return f"{stem} post {order:0{width}d}"
    return f"{stem} r{r + 1}c{c + 1}"

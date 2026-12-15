"""Split an image into a grid of tiles (for Instagram grids, posters, printing in parts)."""
from __future__ import annotations

from smallapps_win.spec import fail


def boxes(w: int, h: int, rows: int, cols: int) -> list[tuple[int, int, int, int]]:
    """Tile boxes that cover the whole image exactly; the last row/column absorbs rounding."""
    if rows > h or cols > w:
        fail("The image is too small for that many tiles.")
    xs = [round(i * w / cols) for i in range(cols + 1)]
    ys = [round(j * h / rows) for j in range(rows + 1)]
    return [(xs[c], ys[r], xs[c + 1], ys[r + 1]) for r in range(rows) for c in range(cols)]

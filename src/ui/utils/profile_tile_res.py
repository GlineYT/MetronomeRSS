"""
Resolution-aware grid sizing for the PROFILE SELECT screen.

Computes how many columns/rows of square profile tiles fit in the available
area (below the title, above the pagination band), based purely on the screen
size. Overlays such as the add-profile modal do not affect layout.

Usage:
    cols, rows, tile_w, tile_h, gap_x, gap_y = get_tile_grid(
        avail_w, avail_h,
    )
"""

# --- Tunables ---
BASE_TILE_SIZE = 300        # preferred tile size on large screens
MIN_TILE_SIZE = 150         # smallest tile the layout will shrink to
MAX_COLS = 4                # never more than 4 profile tiles per row
TILE_GAP = 5


def get_tile_grid(avail_w, avail_h, base_tile_size=BASE_TILE_SIZE,
                  min_tile_size=MIN_TILE_SIZE, max_cols=MAX_COLS,
                  gap=TILE_GAP):
    """
    Returns (cols, rows, tile_w, tile_h, gap_x, gap_y) for the profile grid.

    - cols: number of columns that fit in avail_w at the preferred tile size
      (at least 1; reduced further if tiles would drop below min_tile_size
      or above max_cols).
    - rows: number of rows that fit in avail_h at the preferred tile size
      (at least 1; reduced further if tiles would drop below min_tile_size).
    - tile_w / tile_h: square tile side, shrunk (to at least min_tile_size) so
      that `cols` columns and `rows` rows fit within the available area.
    - gap_x / gap_y: spacing between tiles.

    Args:
        avail_w / avail_h: usable area (pixels) the grid must fit into.
        base_tile_size: preferred tile size on large screens.
        min_tile_size: smallest tile side the layout will shrink to.
        max_cols: hard cap on columns.
        gap: spacing between tiles (both axes).
    """
    usable_w = max(1, int(avail_w))
    usable_h = max(1, int(avail_h))

    # --- Horizontal ---
    cols = max(1, int((usable_w + gap) // (base_tile_size + gap)))
    cols = min(cols, max_cols)

    # Shrink tiles down to min_tile_size; below that, drop columns instead.
    while cols > 1 and (usable_w - (cols - 1) * gap) // cols < min_tile_size:
        cols -= 1

    fit_w = (usable_w - (cols - 1) * gap) // cols

    # --- Vertical ---
    rows = max(1, int((usable_h + gap) // (base_tile_size + gap)))
    while rows > 1 and (usable_h - (rows - 1) * gap) // rows < min_tile_size:
        rows -= 1

    fit_h = (usable_h - (rows - 1) * gap) // rows

    # Square tiles: the smaller of the two fits, capped at the preferred size.
    tile_size = min(base_tile_size, fit_w, fit_h)

    return cols, rows, tile_size, tile_size, gap, gap

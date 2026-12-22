"""
Resolution-aware grid sizing for the main FEED screen.

Computes how many item-tile columns fit on screen and the square tile size to
use, based purely on the screen width (the open sidebar is an overlay and does
not affect layout).

Usage:
    cols, tile_size, tile_gap = get_tile_grid(screen.get_size())
"""

# --- Tunables ---
CONTENT_MARGIN_X = 20       # padding on each side of the grid area
BASE_TILE_SIZE = 300        # preferred tile size on large screens
MIN_TILE_SIZE = 150         # smallest tile the layout will shrink to
TILE_GAP = 10


def get_tile_grid(screen_size, items_per_page=None,
                  base_tile_size=BASE_TILE_SIZE, min_tile_size=MIN_TILE_SIZE,
                  margin_x=CONTENT_MARGIN_X, gap=TILE_GAP):
    """
    Returns (cols, tile_size, tile_gap) for the feed grid.

    - cols: number of columns that fit across the screen at the preferred
      tile size (at least 1; reduced further if tiles would drop below
      min_tile_size).
    - tile_size: square tile side. Equals base_tile_size when the screen is
      wide enough; shrinks so that `cols` tiles + gaps + margins fit
      horizontally when it isn't.
    - tile_gap: spacing between tiles.

    Args:
        screen_size: (width, height) of the screen surface. The sidebar is
            an overlay and is intentionally ignored.
        items_per_page: optional item count per page. When a divisor of it
            (>= 2) fits within the computed columns, columns are snapped down
            to that divisor so a full page forms whole rows. If no such
            divisor fits (e.g. 4 columns for 25 items), the fit count is used
            as-is so the grid never collapses to a single column.
    """
    screen_w = screen_size[0]
    usable_w = max(1, screen_w - margin_x * 2)

    # Preferred column count at the base tile size (min 1 so tiny screens drop cols).
    cols = max(1, int((usable_w + gap) // (base_tile_size + gap)))

    # Snap to a whole-row divisor only when that still leaves >= 2 columns.
    if items_per_page:
        aligned = [c for c in range(2, cols + 1) if items_per_page % c == 0]
        if aligned:
            cols = max(aligned)

    # Shrink tiles down to min_tile_size; below that, drop columns instead.
    while cols > 1 and (usable_w - (cols - 1) * gap) // cols < min_tile_size:
        cols -= 1

    fit_size = (usable_w - (cols - 1) * gap) // cols
    tile_size = min(base_tile_size, fit_size)

    return cols, tile_size, gap

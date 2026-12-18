"""
Resolution-aware grid sizing for the main feed.

Computes how many item-tile columns fit on screen and the tile size to use,
based purely on the screen size (the open sidebar is an overlay and does not
affect layout).

Usage:
    cols, tile_size, tile_gap = get_tile_grid(screen.get_size())
"""

# --- Tunables ---
CONTENT_MARGIN_X = 20       # padding on each side of the grid area
BASE_TILE_SIZE = 300        # preferred tile size on large screens
MIN_TILE_SIZE = 150         # smallest tile the layout will shrink to
TILE_GAP = 10


def get_tile_grid(screen_size, items_per_page=None):
    """
    Returns (cols, tile_size, tile_gap) for the feed grid.

    - cols: number of columns that fit across the screen at the preferred
      tile size (at least 1; reduced further if tiles would drop below
      MIN_TILE_SIZE).
    - tile_size: square tile side. Equals BASE_TILE_SIZE when the screen is
      wide enough; shrinks so that `cols` tiles + gaps + margins fit
      horizontally when it isn't.
    - tile_gap: spacing between tiles.

    Args:
        screen_size: (width, height) of the screen surface. The sidebar is
            an overlay and is intentionally ignored.
        items_per_page: optional cap so a full page forms whole rows
            (e.g. 25 items -> at most 5 cols). None disables the alignment.
    """
    screen_w = screen_size[0]
    usable_w = max(1, screen_w - CONTENT_MARGIN_X * 2)

    # Preferred column count at the base tile size (min 1 so tiny screens drop cols).
    cols = max(1, int((usable_w + TILE_GAP) // (BASE_TILE_SIZE + TILE_GAP)))

    # Optionally cap to a divisor of items_per_page for whole-row pages.
    if items_per_page:
        divisors = [c for c in range(1, items_per_page + 1) if items_per_page % c == 0]
        cols = max(1, max(c for c in divisors if c <= cols))

    # Shrink tiles down to MIN_TILE_SIZE; below that, drop columns instead.
    while cols > 1 and (usable_w - (cols - 1) * TILE_GAP) // cols < MIN_TILE_SIZE:
        cols -= 1

    fit_size = (usable_w - (cols - 1) * TILE_GAP) // cols
    tile_size = min(BASE_TILE_SIZE, fit_size)

    return cols, tile_size, TILE_GAP

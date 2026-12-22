"""
Resolution-aware grid sizing for the main feed.

This module is the original feed grid util and is kept for backward
compatibility; new code should use the screen-specific utilities:

    src.ui.utils.feed_tile_res     (feed screen)
    src.ui.utils.profile_tile_res  (profile select screen)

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
        items_per_page: optional cap so a full page forms whole rows
            (e.g. 25 items -> at most 5 cols). None disables the alignment.
    """
    screen_w = screen_size[0]
    usable_w = max(1, screen_w - margin_x * 2)

    # Preferred column count at the base tile size (min 1 so tiny screens drop cols).
    cols = max(1, int((usable_w + gap) // (base_tile_size + gap)))

    # Optionally cap to a divisor of items_per_page for whole-row pages.
    if items_per_page:
        divisors = [c for c in range(1, items_per_page + 1) if items_per_page % c == 0]
        cols = max(1, max(c for c in divisors if c <= cols))

    # Shrink tiles down to min_tile_size; below that, drop columns instead.
    while cols > 1 and (usable_w - (cols - 1) * gap) // cols < min_tile_size:
        cols -= 1

    fit_size = (usable_w - (cols - 1) * gap) // cols
    tile_size = min(base_tile_size, fit_size)

    return cols, tile_size, gap

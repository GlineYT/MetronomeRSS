import logging

import pygame

from src.ui.components import ptext
from src.user.config_crud import save_item_to_profile

logger = logging.getLogger(__name__)


# --- Menu geometry ---
DOTS_SIZE = 30
DOTS_MARGIN = 8
DOTS_DOT_SIZE = 4
DOTS_DOT_GAP = 5

MENU_WIDTH = 200
MENU_ROW_HEIGHT = 36
MENU_PADDING = 4
def draw_item_tile(screen, x, y, title, description,meta, mouse_pos, clicked, state, accent_color=(100, 149, 237), size=300, item_id=None):
    """
    Draws an item tile, plus a hoverable three-dot menu.

    Args:
        item_id: A unique identifier for this tile (used to track the menu).
                 If None, the tile position (x, y) is used as an id fallback.

    Returns:
        was_clicked: True if the tile body (not the menu) was clicked.
        Also stores menu interactions in `state["item_menu_action"]` if the menu is used.
    """
    if item_id is None:
        item_id = (x, y)

    tile_rect = pygame.Rect(x, y, size, size)
    is_hovered = tile_rect.collidepoint(mouse_pos)


    # --- BODY CLICK DETECTION ---
    # We need to know if the click landed on the three-dot button or on the body.
    dots_rect = pygame.Rect(
        x + size - DOTS_SIZE - DOTS_MARGIN,
        y + DOTS_MARGIN,
        DOTS_SIZE,
        DOTS_SIZE,
    )
    is_over_dots = dots_rect.collidepoint(mouse_pos)

    was_clicked = False
    if is_hovered and clicked and not is_over_dots:
        was_clicked = True

    # If the menu is open for this tile, the tile body isn't clickable
    menu_is_open = (state.get("item_menu_open") == item_id)
    if is_hovered and clicked and not is_over_dots and not menu_is_open:
        was_clicked = True

    # --- MENU STATE ---
    menu_open_for_this = (state.get("item_menu_open") == item_id)

    # --- DRAW TILE BACKGROUND ---
    tile_color = (40, 40, 40)
    pygame.draw.rect(screen, tile_color, tile_rect)

    if is_hovered:
        pygame.draw.rect(screen, (240, 240, 240), tile_rect, 3)

    # --- DRAW TITLE + DESCRIPTION (same as before) ---
    old_clip = screen.get_clip()
    screen.set_clip(tile_rect.inflate(-6, -6))

    title_surf, title_pos = ptext.draw(
        title,
        surf=screen,
        pos=(x + 10, y + 10),
        sysfontname="Arial",
        fontsize=28,
        color=(255, 255, 255),
        bold=True,
        width=size - 20,
        lineheight=1.2
    )
    title_bottom = title_pos[1] + title_surf.get_height() + 10

    desc_box = pygame.Rect(x, title_bottom, size, y + size - title_bottom)
    screen.set_clip(desc_box.inflate(-6, -6))

    ptext.draw(
        description,
        surf=screen,
        top=title_bottom,
        left=x + 10,
        sysfontname="Arial",
        fontsize=22,
        color=(200, 200, 200),
        width=size - 20,
        lineheight=1.2
    )

    screen.set_clip(old_clip)

    # --- DRAW THREE-DOT BUTTON (visible on hover or when menu is open) ---
    if is_hovered or menu_open_for_this:
        # Subtle background on hover
        if is_over_dots:
            pygame.draw.rect(screen, (60, 60, 60), dots_rect)
        # Three vertical squares
        dot_x = dots_rect.x + (DOTS_SIZE - DOTS_DOT_SIZE) // 2
        dot_y_start = dots_rect.y + (DOTS_SIZE - (DOTS_DOT_SIZE * 3 + DOTS_DOT_GAP * 2)) // 2
        for i in range(3):
            pygame.draw.rect(
                screen, (240, 240, 240),
                (dot_x, dot_y_start + i * (DOTS_DOT_SIZE + DOTS_DOT_GAP), DOTS_DOT_SIZE, DOTS_DOT_SIZE)
            )

    # --- THREE-DOT CLICK HANDLING ---
    if is_over_dots and clicked:
        if menu_open_for_this:
            # Close the menu
            state["item_menu_open"] = None
        else:
            # Open the menu for this tile, close any other
            state["item_menu_open"] = item_id

    # --- DRAW MENU (if open for this tile) ---
    if menu_open_for_this:
        _draw_tile_menu(screen, x + size - MENU_WIDTH - DOTS_MARGIN, y + DOTS_SIZE + DOTS_MARGIN * 2, state, accent_color, item_id, mouse_pos, clicked,title,description,meta)

    return was_clicked


def _draw_tile_menu(screen, menu_x, menu_y, state, accent_color, item_id, mouse_pos, clicked,title,description,meta):
    """Draws the menu for a specific tile."""
    menu_rect = pygame.Rect(menu_x, menu_y, MENU_WIDTH, MENU_ROW_HEIGHT + MENU_PADDING * 2)

    # Background and border (matches the modal aesthetic)
    pygame.draw.rect(screen, (34, 34, 34), menu_rect)
    pygame.draw.rect(screen, (51, 51, 51), menu_rect, 3)

    # --- ROW: "Save item" ---
    row_rect = pygame.Rect(
        menu_x + MENU_PADDING,
        menu_y + MENU_PADDING,
        MENU_WIDTH - MENU_PADDING * 2,
        MENU_ROW_HEIGHT,
    )
    row_hovered = row_rect.collidepoint(mouse_pos)

    if row_hovered:
        pygame.draw.rect(screen, (60, 60, 60), row_rect)

    font = pygame.font.SysFont("Arial", 20)
    label_surf = font.render("Save item", True, (255, 255, 255))
    label_y = row_rect.y + (row_rect.h - label_surf.get_height()) // 2
    screen.blit(label_surf, (row_rect.x + 10, label_y))

    # --- CLICK HANDLING ---
    if row_hovered and clicked:
        logger.info(f"Item {item_id} saved")
        state["item_menu_action"] = ("save", item_id)
        state["item_menu_open"] = None
        save_item_to_profile(state["selected_profile_path"],title,description,meta)

    # --- CLICK OUTSIDE CLOSES MENU ---
    # If the user clicks anywhere outside the menu, close it
    if clicked and not menu_rect.collidepoint(mouse_pos):
        state["item_menu_open"] = None

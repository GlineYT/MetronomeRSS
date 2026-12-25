import logging
import sys
from pathlib import Path

import pygame

from src.ui.components import (
    button,
    checkbox,
    dropdown,
    item_tile,
    modal,
    sidebar,
    text_input,
    topbar,
)
from src.ui.functions import feeds as feed_funcs
from src.ui.functions import net as net_funcs
from src.ui.utils import feed_tile_res
from src.user import config_crud

logger = logging.getLogger(__name__)

# --- Grid layout constants ---
# Columns, tile size and gap come from col_tile_res.get_tile_grid(screen_size)
# so the grid adapts to the screen resolution.
CONTENT_X = feed_tile_res.CONTENT_MARGIN_X
CONTENT_TOP = 60
ITEMS_PER_PAGE = 25
PAGINATION_HEIGHT = 50

def init(state):
    logger.info(f"Initializing feed screen for {state['selected_profile']}")
    state["feed_scroll"] = 0
    state["sidebar_open"] = False
    state["selected_section"] = "All RSS feeds"

    state["feed_items"] = []
    state["feed_title"] = ""
    state["feed_item_layout"] = []
    state["item_menu_open"] = None
    state["item_menu_action"] = None

    state["show_modal"] = False
    state["modal_title"] = ""
    state["modal_description"] = ""
    state["modal_rect"] = None
    state["modal_metadata"] = {}
    state["modal_title_scroll"] = 0

    state["downloading_feed"] = False
    state["download_text_buffer"] = [""]
    state["download_error"] = None

    state["block_background_input"] = False
    state["block_hover"] = False
    state["checkbox_add_to_feedlist"] = False

    state["scroll_offset"] = 0
    state["feed_page"] = 0

    state["download_in_progress"] = False
    state["download_result_pending"] = False

    state["choosing_source"] = False
    state["source_options"] = []
    state["selected_source_index"] = None
    state["selected_source_link"] = None

    _refresh_feed_items(state, force=False)

def _get_page_items(state):
    """Returns the slice of feed items for the current page."""
    items = state.get("feed_items", [])
    total_pages = max(1, (len(items) + ITEMS_PER_PAGE - 1) // ITEMS_PER_PAGE)
    page = max(0, min(state.get("feed_page", 0), total_pages - 1))
    state["feed_page"] = page
    start = page * ITEMS_PER_PAGE
    return items[start:start + ITEMS_PER_PAGE], page, total_pages


def _setup_item_layout(state, content_x, content_y, cols, tile_size, tile_gap):
    layout = []
    scroll = state.get("scroll_offset", 0)
    page_items, _, _ = _get_page_items(state)
    for i, (title, description, metadata) in enumerate(page_items):
        col = i % cols
        row = i // cols
        x = content_x + col * (tile_size + tile_gap)
        y = content_y + row * (tile_size + tile_gap) - scroll
        layout.append([x, y, tile_size, tile_size, title, description, metadata])
    state["feed_item_layout"] = layout

def _refresh_feed_items(state, force=False):
    """Reload feed items via the functions layer and update state."""
    profile_path = state.get("selected_profile_path")
    tmp_dir = Path(state["profile_directory"]) / "tmp"

    if force:
        items, count = feed_funcs.reload_feeds(profile_path, tmp_dir)
    else:
        items, count = feed_funcs.load_feeds(profile_path, tmp_dir)

    state["feed_items"] = items
    state["scroll_offset"] = 0
    state["feed_page"] = 0
    state["feed_title"] = f"All RSS feeds ({count} feeds)"


def _refresh_saved_items(state):
    """Load the profile's saved items and show them in the grid."""
    profile_path = state.get("selected_profile_path")
    items = config_crud.load_saved_items(profile_path)

    state["feed_items"] = items
    state["scroll_offset"] = 0
    state["feed_page"] = 0
    state["feed_title"] = f"Saved items ({len(items)} items)"


def _refresh_source_items(state, link):
    """Load items from a single feed source and show them in the grid."""
    tmp_dir = Path(state["profile_directory"]) / "tmp"
    items = feed_funcs.load_feed_items(link, tmp_dir)

    state["feed_items"] = items
    state["scroll_offset"] = 0
    state["feed_page"] = 0
    state["selected_source_link"] = link
    state["feed_title"] = f"Source: {link}"


def _open_source_picker(state):
    """Open the source-selection overlay with the profile's feed links."""
    profile_path = state.get("selected_profile_path")
    state["source_options"] = config_crud.load_feed_link_sources(profile_path)
    state["selected_source_index"] = None
    state["choosing_source"] = True


def _draw_source_overlay(state, mouse_pos, clicked, events, accent):
    """Dims the screen and shows the source-selection dropdown."""
    screen = state["screen"]
    font = state["font"]
    button_font = state["button_font"]

    # Escape cancels the picker.
    for event in events:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            state["choosing_source"] = False
            state["selected_source_index"] = None
            return

    # Dim the screen.
    dim = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
    dim.fill((0, 0, 0, 150))
    screen.blit(dim, (0, 0))

    screen_w, screen_h = screen.get_size()
    options = state.get("source_options", [])

    prompt_surf = button_font.render("Select a feed source:", True, (255, 255, 255))
    prompt_rect = prompt_surf.get_rect(center=(screen_w // 2, screen_h // 2 - 60))
    screen.blit(prompt_surf, prompt_rect)

    width = min(640, max(320, screen_w - 80))
    x = (screen_w - width) // 2
    y = screen_h // 2 - 10

    previous = state.get("selected_source_index")
    selected = dropdown.draw_dropdown(
        screen, x, y, width, options, previous, font,
        mouse_pos, clicked,
        accent_color=accent,
        placeholder="Choose a source..." if options else "No sources available",
        key=("sources_dropdown",),
    )

    if selected is not None and selected != previous:
        state["selected_source_index"] = selected
        if 0 <= selected < len(options):
            _refresh_source_items(state, options[selected])
            state["choosing_source"] = False
    else:
        state["selected_source_index"] = selected




def _draw_disabled_button(screen, x, y, label, text_surface, accent_color, height=40):
    """Draws a dimmed, non-interactive button for pagination edges."""
    width = text_surface.get_width() + 20
    rect = pygame.Rect(x, y, width, height)
    dim = tuple(int(c * 0.4) for c in accent_color)
    pygame.draw.rect(screen, dim, rect)
    text_x = x + (width - text_surface.get_width()) // 2
    text_y = y + (height - text_surface.get_height()) // 2
    screen.blit(text_surface, (text_x, text_y))


def _draw_download_overlay(state, mouse_pos, clicked, events, accent):
    """Draws the download URL input overlay."""
    error = ""
    screen = state["screen"]
    font = state["font"]
    button_font = state["button_font"]
    state["block_background_input"] = True
    state["block_hover"] = True

    # --- Dim the background ---
    dim = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
    dim.fill((0, 0, 0, 150))
    screen.blit(dim, (0, 0))

    # --- IF DOWNLOADING, SHOW SPINNER INSTEAD OF INPUT ---
    if state["download_in_progress"]:
        # Draw a dark box
        box_rect = pygame.Rect(screen.get_width() // 2 - 200, 450, 400, 100)
        pygame.draw.rect(screen, (50, 50, 50), box_rect)

        # Draw "Downloading..." text
        msg = state["button_font"].render("Downloading feed...", True, (255, 255, 255))
        msg_rect = msg.get_rect(center=box_rect.center)
        screen.blit(msg, msg_rect)
        return  # Skip input handling while downloading

    # --- Prompt ---
    prompt_surf = button_font.render(
        "Enter the URL of the RSS feed to download:", True, (255, 255, 255)
    )
    prompt_rect = prompt_surf.get_rect(center=(screen.get_width() // 2, 400))
    screen.blit(prompt_surf, prompt_rect)

    # --- Checkbox ---
    checkbox.draw_checkbox(
        screen,
        screen.get_width() // 2 - 320, 525,
        "Save to feeds?", state, "checkbox_add_to_feedlist",
        font, mouse_pos, clicked,accent
    )

    # --- Text input ---
    result = text_input.draw_text_input(
        screen,
        screen.get_width() // 2 - 320, 450, 640,
        font, mouse_pos, clicked, events,
        state["download_text_buffer"],
        accent_color=accent,
        placeholder="https://example.com/feed.xml",
    )

    # --- Error message ---
    if state.get("download_error"):
        error_surf = font.render(state["download_error"], True, (255, 100, 100))
        error_rect = error_surf.get_rect(center=(screen.get_width() // 2, 520))
        screen.blit(error_surf, error_rect)

    # --- Handle submission ---
    if result is not None and result.strip() != "":
        url = result.strip()
        tmp_dir = Path(state["profile_directory"]) / "tmp"

        save_to = None
        if state["checkbox_add_to_feedlist"]:
            save_to = state.get("selected_profile_path")

            net_funcs.start_download_async(url, tmp_dir, save_to_profile=save_to)

            state["download_in_progress"] = True
            state["download_text_buffer"][0] = ""
            state["checkbox_add_to_feedlist"] = False

        state["block_background_input"] = False
        state["block_hover"] = False
        state["checkbox_add_to_feedlist"] = False

        if error == "INF_ALL_OK":
            state["download_error"] = None
            state["downloading_feed"] = False
            state["download_text_buffer"][0] = ""
            _refresh_feed_items(state, force=False)
        else:
            state["download_error"] = f"Download failed: {error}"
            state["download_text_buffer"][0] = ""

    # --- Handle cancel (Escape key) ---
    for event in events:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            state["downloading_feed"] = False
            state["download_error"] = None
            state["download_text_buffer"][0] = ""
            state["block_background_input"] = False
            state["block_hover"] = False
            state["checkbox_add_to_feedlist"] = False
            return


def draw(state, mouse_pos, clicked, events):
    screen = state["screen"]
    title_font = pygame.font.SysFont(None, 48)
    button_font = state["button_font"]
    small_font = state["font"]
    accent = state.get("accent_color", state["button_color"])
    profile_name = state["selected_profile"]
    section = state.get("selected_section", "All RSS feeds")

    tmp_dir = Path(state["profile_directory"]) / "tmp"


    # --- 1. POLL FOR COMPLETED DOWNLOADS ---
    result = net_funcs.poll_download_result()
    if result:
        status, paths, error = result
        state["download_in_progress"] = False
        state["downloading_feed"] = False

        if status == "done" and error == "INF_DL_ALL_OK":
            logger.info(f"Download finished: {paths}")
            state["download_error"] = None
            state["download_result_pending"] = True
        else:
            logger.error(f"Download failed: {error}")
            state["download_error"] = f"Download failed: {error}"
            state["downloading_feed"] = True
            state["download_text_buffer"][0] = ""

    # --- 2. POLL FOR COMPLETED RELOADS ---
    reload_result = net_funcs.poll_reload_result()
    if reload_result:
        status, items, count = reload_result
        state["reload_in_progress"] = False
        if status == "done":
            logger.info(f"Reload finished: {count} feeds")
            # Only overwrite the grid if the user is still viewing feeds.
            if state.get("selected_section") == "All RSS feeds":
                state["feed_items"] = items
                state["feed_title"] = f"All RSS feeds ({count} feeds)"
        else:
            logger.error("Reload failed")

    # --- 3. TRIGGER RELOAD IF DOWNLOAD JUST FINISHED ---
    if state["download_result_pending"]:
        state["download_result_pending"] = False
        if state.get("selected_section") == "All RSS feeds":
            _refresh_feed_items(state, force=False)

    # --- 4. DRAW MODAL (if open) ---
    if state["show_modal"]:
        topbar.draw_topbar(
            screen, accent,
            f"{profile_name} — {section}",
            title_font, button_font,
            mouse_pos, clicked,
        )
        is_closed, modal_rect = modal.draw_modal(
            screen,
            state["modal_title"],
            state["modal_description"],
            state["modal_metadata"],
            mouse_pos,
            clicked,
            accent,
        )
        state["modal_rect"] = modal_rect
        if is_closed:
            state["show_modal"] = False
            state["modal_rect"] = None
        return  # Stop drawing anything else

    # --- 5. DRAW DOWNLOAD OVERLAY (if open) ---
    if state["downloading_feed"]:
        topbar.draw_topbar(
            screen, accent,
            f"{profile_name} — Download/Add RSS Feed",
            title_font, button_font,
            mouse_pos, clicked,
        )
        _draw_download_overlay(state, mouse_pos, clicked, events, accent)
        return  # Stop drawing anything else

    # --- 5b. SOURCE PICKER OVERLAY (if open) ---
    if state["choosing_source"]:
        topbar.draw_topbar(
            screen, accent,
            f"{profile_name} — {section}",
            title_font, button_font,
            mouse_pos, clicked,
        )
        _draw_source_overlay(state, mouse_pos, clicked, events, accent)
        return  # Stop drawing anything else

    # --- 6. NORMAL MODE (Feeds) ---
    # TOPBAR
    bar = topbar.draw_topbar(
        screen, accent,
        f"{profile_name} — {section}",
        title_font, button_font,
        mouse_pos, clicked,
        show_hamburger=True,
        show_back=True,
        action_buttons=[
            ("Download", "download"),
            ("Reload", "reload"),
        ],
    )

    input_locked = state["sidebar_open"] or state["block_background_input"]

    sidebar_opened_this_frame = False
    if bar["hamburger"] and not input_locked:
        state["sidebar_open"] = not state["sidebar_open"]
        # The click that opens the sidebar must not also select a menu item
        # underneath the cursor (the hamburger overlaps the first sidebar row).
        sidebar_opened_this_frame = state["sidebar_open"]

    if bar["back"] and not input_locked:
        logger.info("Returning to PROFILE_SELECT")
        state["current_screen"] = "PROFILE_SELECT"
        state["selected_profile"] = None
        from src.ui.screens import profile_select
        profile_select.init(state)
        return

    if bar["actions"].get("download") and not input_locked:
        state["downloading_feed"] = True
        state["download_text_buffer"][0] = ""

    if bar["actions"].get("reload") and not input_locked:
        state["reload_in_progress"] = True
        net_funcs.start_reload_async(state["selected_profile_path"], tmp_dir)

    # --- SCROLL INPUT ---
    if not input_locked:
        for event in events:
            if event.type == pygame.MOUSEWHEEL:
                state["scroll_offset"] -= event.y * 60

    # --- RESOLUTION-AWARE GRID ---
    cols, tile_size, tile_gap = feed_tile_res.get_tile_grid(
        screen.get_size(), items_per_page=ITEMS_PER_PAGE
    )

    # --- CLAMP SCROLL ---
    page_items, current_page, total_pages = _get_page_items(state)
    total_rows = (len(page_items) + cols - 1) // cols
    content_height = total_rows * (tile_size + tile_gap)
    viewport_height = screen.get_height() - CONTENT_TOP - PAGINATION_HEIGHT
    max_scroll = max(0, content_height - viewport_height)
    state["scroll_offset"] = max(0, min(state["scroll_offset"], max_scroll))

    # --- RECOMPUTE LAYOUT (every frame) ---
    # Center the grid horizontally when the screen is wider than the grid;
    # never let it move closer than CONTENT_X to the edges.
    grid_width = cols * tile_size + (cols - 1) * tile_gap
    content_x = max(CONTENT_X, (screen.get_width() - grid_width) // 2)
    content_y = CONTENT_TOP + 10
    _setup_item_layout(state, content_x, content_y, cols, tile_size, tile_gap)

    # --- VIEWPORT (above pagination bar) ---
    pag_visible = total_pages > 1
    pag_bar_height = PAGINATION_HEIGHT if pag_visible else 0
    viewport = pygame.Rect(
        0, CONTENT_TOP,
        screen.get_width(),
        screen.get_height() - CONTENT_TOP - pag_bar_height,
    )
    old_clip = screen.get_clip()
    screen.set_clip(viewport)

    # --- EFFECTIVE INPUT ---
    # Clicks/hover outside the viewport (e.g. on the pagination bar) must not
    # reach the tiles underneath it.
    if state["sidebar_open"] or state["block_hover"] or not viewport.collidepoint(mouse_pos):
        effective_mouse = (-1, -1)
        effective_clicked = False
    else:
        effective_mouse = mouse_pos
        effective_clicked = clicked

    # --- DRAW TILES ---
    clicked_item = None
    for i, tile_data in enumerate(state["feed_item_layout"]):
        x, y, _w, _h, item_title, item_desc, item_meta = tile_data
        if y + tile_size < CONTENT_TOP:
            continue
        if y > viewport.bottom:
            continue

        if item_tile.draw_item_tile(
            screen, x, y, item_title, item_desc,item_meta,
            effective_mouse, effective_clicked,
            state, accent, size=tile_size,
            item_id=i,
        ):
            clicked_item = (item_title, item_desc, item_meta)
    # Open modal on click
    if clicked_item and not state["block_background_input"] and not state["item_menu_open"]:
        state["show_modal"] = True
        state["modal_title"] = clicked_item[0]
        state["modal_description"] = clicked_item[1]
        state["modal_metadata"] = clicked_item[2]
        state["modal_title_scroll"] = 0
        clicked = False

    # --- SCROLLBAR ---
    if max_scroll > 0:
        track_top = CONTENT_TOP + 10
        track_bottom = screen.get_height() - PAGINATION_HEIGHT - 10
        track_height = track_bottom - track_top
        visible_fraction = viewport_height / content_height
        thumb_height = max(30, int(track_height * visible_fraction))
        scroll_fraction = state["scroll_offset"] / max_scroll
        thumb_y = track_top + int((track_height - thumb_height) * scroll_fraction)
        thumb_rect = pygame.Rect(screen.get_width() - 8, thumb_y, 5, thumb_height)
        pygame.draw.rect(screen, accent, thumb_rect)

    # --- RESTORE CLIP ---
    screen.set_clip(old_clip)

    # --- PAGINATION BAR ---
    if pag_visible:
        pag_y = screen.get_height() - PAGINATION_HEIGHT
        pag_rect = pygame.Rect(0, pag_y, screen.get_width(), PAGINATION_HEIGHT)
        pygame.draw.rect(screen, (45, 45, 45), pag_rect)
        pygame.draw.rect(screen, (51, 51, 51), pag_rect, 2)

        if input_locked:
            pag_mouse, pag_clicked = (-1, -1), False
        else:
            pag_mouse, pag_clicked = mouse_pos, clicked

        cy = pag_y + (PAGINATION_HEIGHT - 40) // 2
        center_x = screen.get_width() // 2

        # Page indicator
        page_surf = small_font.render(
            f"Page {current_page + 1} / {total_pages}", True, (255, 255, 255)
        )
        screen.blit(page_surf, page_surf.get_rect(center=(center_x, pag_y + PAGINATION_HEIGHT // 2)))

        # Prev button (left of indicator)
        prev_label = "Prev"
        prev_surf = button_font.render(prev_label, True, (255, 255, 255))
        prev_w = prev_surf.get_width() + 20
        prev_x = center_x - page_surf.get_width() // 2 - 30 - prev_w
        if current_page > 0:
            if button.draw_button(screen, prev_x, cy, prev_label, button_font,
                                  pag_mouse, pag_clicked, accent):
                state["feed_page"] = current_page - 1
                state["scroll_offset"] = 0
                state["item_menu_open"] = None
        else:
            _draw_disabled_button(screen, prev_x, cy, prev_label, prev_surf, accent)

        # Next button (right of indicator)
        next_label = "Next"
        next_surf = button_font.render(next_label, True, (255, 255, 255))
        next_x = center_x + page_surf.get_width() // 2 + 30
        if current_page < total_pages - 1:
            if button.draw_button(screen, next_x, cy, next_label, button_font,
                                  pag_mouse, pag_clicked, accent):
                state["feed_page"] = current_page + 1
                state["scroll_offset"] = 0
                state["item_menu_open"] = None
        else:
            _draw_disabled_button(screen, next_x, cy, next_label, next_surf, accent)

    # --- SIDEBAR ---
    if not state["block_background_input"]:
        sidebar_clicked = clicked and not sidebar_opened_this_frame
        sidebar_result = sidebar.draw_sidebar(
            screen, button_font, small_font,
            mouse_pos, sidebar_clicked, state["sidebar_open"], accent,
        )

        if sidebar_result == "CLOSE":
            state["sidebar_open"] = False
        elif sidebar_result == "Quit":
            sys.exit(0)
        elif sidebar_result:
            logger.info(f"Sidebar item clicked: {sidebar_result}")
            state["selected_section"] = sidebar_result
            if sidebar_result == "Saved items":
                _refresh_saved_items(state)
            elif sidebar_result == "All RSS feeds":
                _refresh_feed_items(state, force=False)
            elif sidebar_result == "Sources":
                state["sidebar_open"] = False
                _open_source_picker(state)
            elif sidebar_result == "Manage RSS":
                state["sidebar_open"] = False
                state["current_screen"] = "SOURCE_MANAGEMENT"
                from src.ui.screens import source_management
                source_management.init(state)
                return

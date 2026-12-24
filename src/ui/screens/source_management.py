import logging
import sys

import pygame

from src.ui.components import button, dropdown, sidebar, text_input, topbar
from src.user import config_crud

logger = logging.getLogger(__name__)

# --- Layout ---
TOPBAR_HEIGHT = 50
LEFT_RATIO = 0.30
ROW_HEIGHT = 48
ROW_GAP = 2
LIST_PADDING = 10
FIELD_PADDING = 30

# --- Metro palette ---
PANEL_BG = (34, 34, 34)            # #222
PANEL_BORDER = (51, 51, 51)        # #333
BORDER_WIDTH = 3
ROW_HOVER = (45, 45, 45)
ROW_SELECTED = (51, 51, 51)
TEXT_WHITE = (255, 255, 255)
TEXT_MUTED = (190, 190, 190)
STATUS_OK = (120, 220, 120)
STATUS_ERR = (255, 100, 100)

MARQUEE_SPEED = 60.0
MARQUEE_PAUSE = 0.5


def _draw_marquee(screen, surface, clip_rect, y, animate=True,
                  speed=MARQUEE_SPEED, pause=MARQUEE_PAUSE):
    """Draws surface clipped to clip_rect; scrolls if it overflows and animated."""
    text_width = surface.get_width()
    if animate and text_width > clip_rect.w:
        travel = text_width - clip_rect.w
        pause_pixels = int(pause * speed)
        cycle = travel + pause_pixels * 2
        if cycle > 0:
            elapsed = pygame.time.get_ticks() / 1000.0
            t = int((elapsed * speed) % cycle)
            if t < pause_pixels:
                offset = 0
            elif t < pause_pixels + travel:
                offset = t - pause_pixels
            else:
                offset = travel
        else:
            offset = 0
        draw_x = clip_rect.x - offset
    else:
        draw_x = clip_rect.x

    old_clip = screen.get_clip()
    screen.set_clip(clip_rect)
    screen.blit(surface, (draw_x, y))
    screen.set_clip(old_clip)


def _build_categories(state):
    """Build the category values list ('' first for uncategorized)."""
    values = [""]
    profile_data = state.get("selected_profile_data") or {}
    prefs = profile_data.get("preferences", {})
    for cat in prefs.get("categories", []):
        name = cat.get("name", "") if isinstance(cat, dict) else str(cat)
        if name and name not in values:
            values.append(name)
    state["source_manage_category_values"] = values


def _select_source(state, index):
    """Select a source by index and populate the edit fields."""
    feeds = state.get("source_manage_feeds", [])
    if index is None or not (0 <= index < len(feeds)):
        state["source_manage_selected"] = None
        state["source_manage_link_buffer"][0] = ""
        state["source_manage_language_buffer"][0] = ""
        state["source_manage_category_index"] = 0
        state["source_manage_status"] = ""
        return

    state["source_manage_selected"] = index
    feed = feeds[index]
    link = feed.get("link", "") if isinstance(feed, dict) else str(feed)
    language = feed.get("language", "") if isinstance(feed, dict) else ""
    category = feed.get("category", "") if isinstance(feed, dict) else ""

    state["source_manage_link_buffer"][0] = link
    state["source_manage_language_buffer"][0] = language

    values = state.get("source_manage_category_values", [""])
    if category not in values:
        values.append(category)
        state["source_manage_category_values"] = values
    state["source_manage_category_index"] = values.index(category)
    state["source_manage_status"] = ""


def _reload_feeds(state, select_index=None):
    """Reload feeds from disk and reselect a source."""
    feeds = config_crud.load_feed_sources(state.get("selected_profile_path"))
    state["source_manage_feeds"] = feeds
    state["source_manage_list_scroll"] = 0

    if not feeds:
        _select_source(state, None)
        return
    idx = select_index if select_index is not None else 0
    idx = max(0, min(idx, len(feeds) - 1))
    _select_source(state, idx)


def init(state):
    """Initialize the source management screen."""
    logger.info(f"Initializing source management for {state['selected_profile']}")
    state["source_manage_feeds"] = config_crud.load_feed_sources(state.get("selected_profile_path"))
    state["source_manage_selected"] = None
    state["source_manage_list_scroll"] = 0
    state["source_manage_link_buffer"] = [""]
    state["source_manage_language_buffer"] = [""]
    state["source_manage_category_index"] = 0
    state["source_manage_status"] = ""
    state["source_manage_status_ok"] = True
    state["sidebar_open"] = False

    _build_categories(state)
    _select_source(state, 0 if state["source_manage_feeds"] else None)


def _save_source(state):
    idx = state.get("source_manage_selected")
    feeds = state.get("source_manage_feeds", [])
    if idx is None or not (0 <= idx < len(feeds)):
        return

    old_feed = feeds[idx]
    old_link = old_feed.get("link", "") if isinstance(old_feed, dict) else str(old_feed)
    new_link = state["source_manage_link_buffer"][0].strip()

    if not new_link:
        state["source_manage_status"] = "Link cannot be empty."
        state["source_manage_status_ok"] = False
        return

    values = state.get("source_manage_category_values", [""])
    ci = state.get("source_manage_category_index", 0)
    category = values[ci] if 0 <= ci < len(values) else ""
    language = state["source_manage_language_buffer"][0].strip()

    if config_crud.update_feed_source(
        state.get("selected_profile_path"), old_link, new_link, category, language
    ):
        _reload_feeds(state, idx)
        state["source_manage_status"] = "Changes saved."
        state["source_manage_status_ok"] = True
    else:
        state["source_manage_status"] = "Could not save (duplicate link or missing source)."
        state["source_manage_status_ok"] = False


def _remove_source(state):
    idx = state.get("source_manage_selected")
    feeds = state.get("source_manage_feeds", [])
    if idx is None or not (0 <= idx < len(feeds)):
        return

    feed = feeds[idx]
    link = feed.get("link", "") if isinstance(feed, dict) else str(feed)

    if config_crud.remove_feed_source(state.get("selected_profile_path"), link):
        _reload_feeds(state, idx)
        state["source_manage_status"] = "Source removed."
        state["source_manage_status_ok"] = True
    else:
        state["source_manage_status"] = "Could not remove source."
        state["source_manage_status_ok"] = False


def _open_feeds_section(state, section):
    """Navigate to the FEEDS screen showing the requested section."""
    from src.ui.screens import feed_screen

    state["current_screen"] = "FEEDS"
    feed_screen.init(state)
    state["selected_section"] = section
    if section == "Saved items":
        feed_screen._refresh_saved_items(state)
    elif section == "Sources":
        feed_screen._open_source_picker(state)


def _draw_sidebar_overlay(state, screen, font, button_font, mouse_pos, clicked,
                          sidebar_open, sidebar_opened_this_frame, accent):
    """Draws the sidebar (when open) and handles the selected menu item."""
    if not sidebar_open:
        return

    sidebar_result = sidebar.draw_sidebar(
        screen, button_font, font,
        mouse_pos, clicked and not sidebar_opened_this_frame,
        sidebar_open, accent,
    )

    if sidebar_result == "CLOSE":
        state["sidebar_open"] = False
    elif sidebar_result == "Quit":
        sys.exit(0)
    elif sidebar_result:
        logger.info(f"Sidebar item clicked: {sidebar_result}")
        state["sidebar_open"] = False
        if sidebar_result == "Manage RSS":
            return
        state["selected_section"] = sidebar_result
        if sidebar_result in ("All RSS feeds", "Saved items", "Sources"):
            _open_feeds_section(state, sidebar_result)


def draw(state, mouse_pos, clicked, events):
    screen = state["screen"]
    font = state["font"]
    button_font = state["button_font"]
    title_font = pygame.font.SysFont(None, 48)
    accent = state.get("accent_color", state["button_color"])
    profile_name = state["selected_profile"]

    screen_w, screen_h = screen.get_size()

    # --- TOPBAR ---
    was_sidebar_open = state.get("sidebar_open", False)
    bar = topbar.draw_topbar(
        screen, accent,
        f"{profile_name} — Manage RSS",
        title_font, button_font,
        mouse_pos, clicked,
        show_hamburger=True,
        show_back=True,
    )

    sidebar_opened_this_frame = False
    if bar["hamburger"] and not was_sidebar_open:
        state["sidebar_open"] = True
        sidebar_opened_this_frame = True

    sidebar_open = state.get("sidebar_open", False)

    if bar["back"] and not sidebar_open:
        logger.info("Returning to FEEDS from source management")
        state["current_screen"] = "FEEDS"
        from src.ui.screens import feed_screen
        feed_screen.init(state)
        return

    # Background input is disabled while the sidebar overlay is open.
    if sidebar_open:
        eff_mouse = (-1, -1)
        eff_clicked = False
        bg_events = []
    else:
        eff_mouse = mouse_pos
        eff_clicked = clicked
        bg_events = events

    # --- PANELS ---
    content_y = TOPBAR_HEIGHT
    content_h = screen_h - content_y
    left_w = int(screen_w * LEFT_RATIO)

    left_rect = pygame.Rect(0, content_y, left_w, content_h)
    right_rect = pygame.Rect(left_w, content_y, screen_w - left_w, content_h)

    pygame.draw.rect(screen, PANEL_BG, left_rect)
    pygame.draw.rect(screen, PANEL_BG, right_rect)
    pygame.draw.rect(screen, PANEL_BORDER, left_rect, BORDER_WIDTH)
    pygame.draw.rect(screen, PANEL_BORDER, right_rect, BORDER_WIDTH)

    feeds = state.get("source_manage_feeds", [])

    # --- LEFT: SOURCE LIST ---
    list_top = content_y + LIST_PADDING
    list_h = max(1, content_h - LIST_PADDING * 2)
    list_bottom = list_top + list_h
    row_step = ROW_HEIGHT + ROW_GAP
    total_h = len(feeds) * row_step
    max_scroll = max(0, total_h - list_h)

    if left_rect.collidepoint(eff_mouse):
        for event in bg_events:
            if event.type == pygame.MOUSEWHEEL:
                state["source_manage_list_scroll"] = max(
                    0,
                    min(max_scroll, state.get("source_manage_list_scroll", 0) - event.y * 40),
                )

    scroll = state.get("source_manage_list_scroll", 0)
    selected = state.get("source_manage_selected")

    old_clip = screen.get_clip()
    screen.set_clip(pygame.Rect(0, list_top, left_w, list_h))

    for i, feed in enumerate(feeds):
        row_rect = pygame.Rect(
            3,
            list_top + i * row_step - scroll,
            max(1, left_w - 6),
            ROW_HEIGHT,
        )
        if row_rect.bottom < list_top or row_rect.top > list_bottom:
            continue

        row_hovered = row_rect.collidepoint(eff_mouse)
        if i == selected:
            pygame.draw.rect(screen, ROW_SELECTED, row_rect)
        elif row_hovered:
            pygame.draw.rect(screen, ROW_HOVER, row_rect)

        if row_hovered and eff_clicked:
            _select_source(state, i)
            selected = i
            state["source_manage_status"] = ""

        if i == selected:
            pygame.draw.rect(screen, accent, (row_rect.x, row_rect.y, 4, row_rect.h))

        link = feed.get("link", "") if isinstance(feed, dict) else str(feed)
        link_color = accent if i == selected else TEXT_WHITE
        link_surf = font.render(link, True, link_color)
        text_clip = pygame.Rect(
            13, row_rect.y,
            max(1, left_w - 26),
            ROW_HEIGHT,
        )
        link_y = row_rect.y + (ROW_HEIGHT - link_surf.get_height()) // 2
        _draw_marquee(
            screen, link_surf, text_clip, link_y,
            animate=(i == selected or row_hovered),
        )

    screen.set_clip(old_clip)

    # --- RIGHT: EDIT FORM ---
    selected = state.get("source_manage_selected")
    if selected is None or not (0 <= selected < len(feeds)):
        msg = font.render(
            "No sources to manage." if not feeds else "Select a source to edit.",
            True, TEXT_MUTED,
        )
        screen.blit(msg, msg.get_rect(center=right_rect.center))
        _draw_sidebar_overlay(
            state, screen, font, button_font, mouse_pos, clicked,
            sidebar_open, sidebar_opened_this_frame, accent,
        )
        return

    field_x = left_w + FIELD_PADDING
    avail_w = max(200, right_rect.w - FIELD_PADDING * 2)
    field_w = min(640, avail_w)
    y = content_y + FIELD_PADDING

    # Link
    label_surf = font.render("Link", True, TEXT_MUTED)
    screen.blit(label_surf, (field_x, y))
    link_y = y + label_surf.get_height() + 6
    link_result = text_input.draw_text_input(
        screen, field_x, link_y, field_w, font, eff_mouse, eff_clicked, bg_events,
        state["source_manage_link_buffer"],
        accent_color=accent, height=50,
        placeholder="https://example.com/feed.xml",
    )
    if link_result is not None:
        # Keep the value visible in the field even after Enter un-focuses it.
        state["source_manage_link_buffer"][0] = link_result
    y = link_y + 50 + 24

    # Category (dropdown drawn last so its open list is on top)
    cat_label_surf = font.render("Category", True, TEXT_MUTED)
    screen.blit(cat_label_surf, (field_x, y))
    cat_y = y + cat_label_surf.get_height() + 6
    y = cat_y + 50 + 24

    # Language
    lang_label_surf = font.render("Language", True, TEXT_MUTED)
    screen.blit(lang_label_surf, (field_x, y))
    lang_y = y + lang_label_surf.get_height() + 6
    lang_result = text_input.draw_text_input(
        screen, field_x, lang_y, field_w, font, eff_mouse, eff_clicked, bg_events,
        state["source_manage_language_buffer"],
        accent_color=accent, height=50,
        placeholder="e.g. en",
    )
    if lang_result is not None:
        state["source_manage_language_buffer"][0] = lang_result
    y = lang_y + 50 + 24

    # Buttons
    save_label = "Save"
    save_width = font.render(save_label, True, TEXT_WHITE).get_width() + 20
    save_clicked = button.draw_button(
        screen, field_x, y, save_label, font, eff_mouse, eff_clicked, accent,
    )
    remove_clicked = button.draw_button(
        screen, field_x + save_width + 12, y, "Remove", font,
        eff_mouse, eff_clicked, accent, defType="danger",
    )

    if save_clicked:
        _save_source(state)
    elif remove_clicked:
        _remove_source(state)

    y = y + 40 + 14

    # Status message
    status = state.get("source_manage_status")
    if status:
        status_color = STATUS_OK if state.get("source_manage_status_ok", True) else STATUS_ERR
        status_surf = font.render(status, True, status_color)
        screen.blit(status_surf, (field_x, y))

    # Category dropdown last (its option list overlays the widgets below it)
    values = state.get("source_manage_category_values", [""])
    labels = [value if value else "(Uncategorized)" for value in values]
    ci = state.get("source_manage_category_index", 0)
    if ci is None or not (0 <= ci < len(labels)):
        ci = 0

    new_ci = dropdown.draw_dropdown(
        screen, field_x, cat_y, field_w, labels, ci, font,
        eff_mouse, eff_clicked,
        accent_color=accent,
        height=50,
        placeholder="Select category",
        key=("source_manage_category",),
    )
    if new_ci is not None:
        state["source_manage_category_index"] = new_ci

    # --- SIDEBAR OVERLAY ---
    _draw_sidebar_overlay(
        state, screen, font, button_font, mouse_pos, clicked,
        sidebar_open, sidebar_opened_this_frame, accent,
    )

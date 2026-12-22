import logging

import pygame

import src.util.load_profiles
import src.util.make_profile

from src.ui.screens import feed_screen
from src.ui.components import text_input, tile, button
from src.ui.utils import profile_tile_res

logger = logging.getLogger(__name__)

# --- Constants ---
MAX_TILES_PER_PAGE = 8
TITLE_TOP = 50          # vertical center of the "SELECT PROFILE" title
TITLE_CLEARANCE = 40    # gap between the title and the grid
PAGINATION_BAND = 60    # reserved height at the bottom for page buttons

def _setup_profiles(state, screen_w, screen_h):
    """Calculates tile positions for the current page and stores them in state."""
    profile_dict = state["profiles"]
    profile_layout = []

    colors = list(profile_dict.values()) + ["#00FF00"]
    names = list(profile_dict.keys()) + ["Add Profile"]

    # Resolution-aware grid: 4 columns of 300px tiles on large screens, shrinking
    # columns/tile size on smaller ones. The grid is centered in the area below
    # the title.
    content_top = TITLE_TOP + TITLE_CLEARANCE
    grid_top = content_top
    # Reserve the bottom band for the pagination buttons.
    grid_h_avail = max(1, screen_h - grid_top - PAGINATION_BAND)

    cols, tiers, tile_w, tile_h, gap_x, gap_y = profile_tile_res.get_tile_grid(
        screen_w, grid_h_avail,
    )

    # On very small screens not all MAX_TILES_PER_PAGE tiles fit; shrink the
    # page size to the tiles that actually fit so none are silently dropped.
    page_size = min(MAX_TILES_PER_PAGE, cols * max(1, tiers))
    state["profile_page_size"] = page_size

    # Clamp the page in case the resize changed the number of pages.
    total_pages = max(1, (len(colors) + page_size - 1) // page_size)
    state["current_page"] = max(0, min(state["current_page"], total_pages - 1))

    start_index = state["current_page"] * page_size
    end_index = min(len(colors), start_index + page_size)
    page_count = max(1, end_index - start_index)

    row_count = (page_count + cols - 1) // cols
    row_count = max(1, min(row_count, max(1, tiers)))

    grid_w = (cols * tile_w) + ((cols - 1) * gap_x)
    grid_h = (row_count * tile_h) + ((row_count - 1) * gap_y)

    start_x = (screen_w - grid_w) // 2
    start_y = grid_top + max(0, (grid_h_avail - grid_h) // 2)

    for i in range(start_index, end_index):
        color = colors[i]
        label = names[i]

        col = (i - start_index) % cols
        row = (i - start_index) // cols

        x = start_x + (col * (tile_w + gap_x))
        y = start_y + (row * (tile_h + gap_y))

        is_add = (i == len(colors) - 1)
        profile_layout.append([x, y, tile_w, tile_h, color, label, is_add])

    state["profile_layout"] = profile_layout
    state["profile_grid"] = {"cols": cols, "rows": row_count, "tile_w": tile_w, "tile_h": tile_h, "gap_x": gap_x, "gap_y": gap_y}


def _refresh_profiles(state):
    """Reloads profiles from disk and rebuilds the layout."""
    profile_data = src.util.load_profiles.load_profiles_from_directory(state["profile_directory"])
    state["profile_data"] = profile_data
    state["profiles"] = {name: info["color_hex"] for name, info in profile_data.items()}
    _setup_profiles(state, state["screen"].get_width(), state["screen"].get_height())


def init(state):
    """Called once when this screen is entered. Resets per-screen state."""
    state["current_page"] = 0
    state["adding_profile"] = False
    state["text_buffer"] = [""]
    state["add_profile_error"] = None
    state["screen_dimmed"] = False
    _refresh_profiles(state)


def draw(state, mouse_pos, clicked, events):
    """Draws the profile screen and handles its interactions."""
    screen = state["screen"]
    font = state["font"]
    button_font = state["button_font"]
    user_icon = state["user_icon"]
    add_icon = state["add_icon"]

    title_font = pygame.font.SysFont(None, 48)
    title_surf = title_font.render("SELECT PROFILE", True, (255, 255, 255))
    title_rect = title_surf.get_rect(center=(screen.get_width() // 2, TITLE_TOP))
    screen.blit(title_surf, title_rect)

    selected_profile = None

    # While the add-profile overlay is open, the background (tiles + pagination)
    # must not respond to hover or clicks.
    overlay_active = state["adding_profile"] or state["screen_dimmed"]
    if overlay_active:
        bg_mouse = (-1, -1)
        bg_clicked = False
    else:
        bg_mouse = mouse_pos
        bg_clicked = clicked

    # --- RENDER TILES ---
    for tile_data in state["profile_layout"]:
        x, y, w, h, color_hex, label, is_add = tile_data

        if bg_mouse != (-1, -1) and x < bg_mouse[0] < x + w and y < bg_mouse[1] < y + h and bg_clicked:
            selected_profile = label

        icon_path = add_icon if is_add else user_icon
        tile.draw_tile(screen, x, y, (w, h), color_hex, label, bg_mouse, font, bg_clicked, icon_path)

    # --- PAGINATION ---
    # Place the page buttons on the bottom-center rail so they never overlap
    # the grid on small screens.
    screen_w, screen_h = screen.get_size()
    pag_y = screen_h - 55

    if state["current_page"] > 0:
        prev_label = "<Previous"
        prev_w = font.render(prev_label, True, (255, 255, 255)).get_width() + 20
        prev_x = screen_w // 2 - prev_w - 10
        prev_button = button.draw_button(screen, prev_x, pag_y, prev_label, font, bg_mouse, bg_clicked)
        if prev_button and state["screen_dimmed"] == False:
            state["current_page"] -= 1
            _setup_profiles(state, screen.get_width(), screen.get_height())

    total_tiles = len(state["profiles"]) + 1
    page_size = state.get("profile_page_size", MAX_TILES_PER_PAGE)
    total_pages = (total_tiles + page_size - 1) // page_size
    if state["current_page"] < total_pages - 1 :
        next_label = "Next>"
        next_x = screen_w // 2 + 10
        next_button = button.draw_button(screen, next_x, pag_y, next_label, font, bg_mouse, bg_clicked)

        if next_button and state["screen_dimmed"] == False:
            state["current_page"] += 1
            _setup_profiles(state, screen.get_width(), screen.get_height())

    # --- CLICK HANDLING ---
    if selected_profile and state["screen_dimmed"] == False:
        if selected_profile == "Add Profile":
            logger.info("Adding new profile")
            state["adding_profile"] = True
            state["text_buffer"][0] = ""
        else:
            logger.info(f"Switching to FEEDS screen for {selected_profile}")

            profile_info = state["profile_data"].get(selected_profile)
            if profile_info is None:
                logger.error(f"Profile '{selected_profile}' not found")
                return

            state["selected_profile"] = selected_profile
            state["selected_profile_data"] = profile_info["data"]
            state["selected_profile_path"] = profile_info["file_path"]#Save the file path

            color = profile_info["data"]["preferences"]["color_theme"]
            state["accent_color"] = (color["r"], color["g"], color["b"])

            state["current_screen"] = "FEEDS"
            feed_screen.init(state)

    # --- ADD PROFILE OVERLAY ---
    if state["adding_profile"]:
        # Escape cancels adding the profile and closes the overlay.
        # (Checked before the text input so its own Escape handling can't
        # consume the key.)
        for event in events:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                logger.info("Add-profile cancelled")
                state["adding_profile"] = False
                state["screen_dimmed"] = False
                state["text_buffer"][0] = ""
                state["add_profile_error"] = None
                return

        state["screen_dimmed"] = True
        dim = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 150))
        screen.blit(dim, (0, 0))

        screen_w, screen_h = screen.get_size()
        input_w = 320

        # Vertical layout (centered around screen_h middle):
        #   prompt -> input -> error, stacked with fixed gaps
        prompt_surf = button_font.render("Enter a name for your new profile:", True, (255, 255, 255))
        prompt_rect = prompt_surf.get_rect(center=(screen_w // 2, screen_h // 2 - 60))
        screen.blit(prompt_surf, prompt_rect)

        input_x = (screen_w - input_w) // 2
        input_y = screen_h // 2 - 10
        # The overlay owns input: the text box always sees the real mouse/click
        # so it can be focused and typed into.
        result = text_input.draw_text_input(
            screen, input_x, input_y, input_w, font, mouse_pos, clicked, events,
            state["text_buffer"], placeholder="Profile name..."
        )

        # --- ERROR MESSAGE (if one was set last frame) ---
        if state.get("add_profile_error"):
            error_surf = font.render(state["add_profile_error"], True, (255, 100, 100))
            error_rect = error_surf.get_rect(center=(screen_w // 2, input_y + 65))
            screen.blit(error_surf, error_rect)

        if result is not None and result.strip() != "":
            # --- DUPLICATE NAME CHECK ---
            cleaned_name = result.strip()

            if cleaned_name in state["profiles"]:
                # Name is taken! Show error, keep the input open.
                logger.warning(f"Profile name '{cleaned_name}' already exists!")
                state["add_profile_error"] = "That name is already taken. Try another."
                state["text_buffer"][0] = ""  # Clear input so they can retype
            else:
                # Name is unique - create the profile
                state["screen_dimmed"] = False
                logger.info(f"Creating profile: {cleaned_name}")
                src.util.make_profile.create_empty_profile(state["profile_directory"], cleaned_name)
                _refresh_profiles(state)
                state["adding_profile"] = False
                state["add_profile_error"] = None
                state["text_buffer"][0] = ""

import logging

import pygame

import src.util.load_profiles
import src.util.make_profile

from src.ui.screens import feed_screen
from src.ui.components import text_input, tile, button

logger = logging.getLogger(__name__)

# --- Constants ---
MAX_TILES_PER_PAGE = 8
TILE_W, TILE_H = 300, 300
GAP = 5
COLS = 4

def _setup_profiles(state, screen_w, screen_h):
    """Calculates tile positions for the current page and stores them in state."""
    profile_dict = state["profiles"]
    profile_layout = []

    colors = list(profile_dict.values()) + ["#00FF00"]
    names = list(profile_dict.keys()) + ["Add Profile"]

    visible_count = min(len(colors), MAX_TILES_PER_PAGE)
    row_count = (visible_count + COLS - 1) // COLS

    grid_w = (COLS * TILE_W) + ((COLS - 1) * GAP)
    grid_h = (row_count * TILE_H) + ((row_count - 1) * GAP)

    start_x = (screen_w - grid_w) // 2
    start_y = ((screen_h - grid_h) // 2) + 25

    start_index = state["current_page"] * MAX_TILES_PER_PAGE
    end_index = min(len(colors), start_index + MAX_TILES_PER_PAGE)

    for i in range(start_index, end_index):
        color = colors[i]
        label = names[i]

        col = (i % MAX_TILES_PER_PAGE) % COLS
        row = (i % MAX_TILES_PER_PAGE) // COLS

        x = start_x + (col * (TILE_W + GAP))
        y = start_y + (row * (TILE_H + GAP))

        is_add = (i == len(colors) - 1)
        profile_layout.append([x, y, TILE_W, TILE_H, color, label, is_add])

    state["profile_layout"] = profile_layout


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
    button_color = state["button_color"]
    user_icon = state["user_icon"]
    add_icon = state["add_icon"]

    title_font = pygame.font.SysFont(None, 48)
    title_surf = title_font.render("SELECT PROFILE", True, (255, 255, 255))
    title_rect = title_surf.get_rect(center=(screen.get_width() // 2, 50))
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
        tile.draw_tile(screen, x, y, "Large", color_hex, label, bg_mouse, font, bg_clicked, icon_path)

    # --- PAGINATION ---
    if state["current_page"] > 0:
        prev_button = button.draw_button(screen,100,100,"<Previous",font,bg_mouse,bg_clicked)
        if prev_button and state["screen_dimmed"] == False:
            state["current_page"] -= 1
            _setup_profiles(state, screen.get_width(), screen.get_height())

    total_tiles = len(state["profiles"]) + 1
    total_pages = (total_tiles + MAX_TILES_PER_PAGE - 1) // MAX_TILES_PER_PAGE
    if state["current_page"] < total_pages - 1 :
        next_button = button.draw_button(screen,300,100,"Next>",font,bg_mouse,bg_clicked)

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

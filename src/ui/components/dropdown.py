import pygame


# --- Metro palette ---
BG_COLOR = (34, 34, 34)            # #222
BORDER_COLOR = (51, 51, 51)        # #333
BORDER_WIDTH = 3
HOVER_BORDER_COLOR = (240, 240, 240)
OPTION_HOVER_COLOR = (60, 60, 60)
SELECTED_OPTION_COLOR = (51, 51, 51)
TEXT_COLOR = (255, 255, 255)
PLACEHOLDER_COLOR = (150, 150, 150)
ARROW_COLOR = (220, 220, 220)

MARQUEE_SPEED = 60.0
MARQUEE_PAUSE = 0.5

# Open/closed state per dropdown, keyed by an explicit key or (x, y, width).
_dropdown_state = {}


def _get_state(key):
    if key not in _dropdown_state:
        _dropdown_state[key] = {"open": False}
    return _dropdown_state[key]


def _draw_marquee_text(screen, surface, clip_rect, y, scroll_speed, pause_duration):
    """Draws `surface` clipped to `clip_rect`, scrolling it if it overflows."""
    text_width = surface.get_width()
    if text_width > clip_rect.w:
        travel = text_width - clip_rect.w
        pause_pixels = int(pause_duration * scroll_speed)
        cycle = travel + pause_pixels * 2
        if cycle > 0:
            elapsed = pygame.time.get_ticks() / 1000.0
            t = int((elapsed * scroll_speed) % cycle)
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


def draw_dropdown(screen, x, y, width, options, selected_index, font, mouse_pos,
                  clicked, accent_color=(100, 149, 237), height=40,
                  option_height=None, key=None, placeholder="",
                  marquee_speed=MARQUEE_SPEED, marquee_pause=MARQUEE_PAUSE):
    """
    Draws a Metro-style dropdown.

    Draw this component *after* other widgets on the screen so its open option
    list appears above them (the immediate-mode draw calls have no z-order).

    Args:
        screen: Pygame surface.
        x, y: Top-left position of the closed control.
        width: Width of the control (and option list).
        options: Sequence of display strings for the dropdown options.
        selected_index: Index of the currently selected option, or None.
        font: Font used for the option / selected text.
        mouse_pos, clicked: Current mouse state.
        accent_color: Theme accent used for the selected option text.
        height: Height of the closed control.
        option_height: Height of each open option row (defaults to `height`).
        key: Optional state key; defaults to (x, y, width) so each dropdown
            keeps its own open state.
        placeholder: Text shown when nothing is selected.
        marquee_speed: Scroll speed (px/s) for labels wider than their box.
        marquee_pause: Pause (s) at each end of the marquee cycle.

    Returns:
        int or None: The (possibly updated) selected index.
    """
    if option_height is None:
        option_height = height
    if key is None:
        key = ("dropdown", x, y, width)

    state = _get_state(key)
    options = list(options or [])
    if not options:
        state["open"] = False

    head_rect = pygame.Rect(x, y, width, height)
    head_hover = head_rect.collidepoint(mouse_pos)

    # --- Open option-list geometry (flip upward if there's no room below) ---
    list_height = option_height * len(options)
    space_below = screen.get_height() - (y + height)
    open_up = list_height > space_below and y >= list_height
    list_y = y - list_height if open_up else y + height
    option_rects = [
        pygame.Rect(x, list_y + i * option_height, width, option_height)
        for i in range(len(options))
    ]

    # --- INPUT ---
    if clicked:
        if state["open"]:
            if head_rect.collidepoint(mouse_pos):
                # Clicking the control again closes the list.
                state["open"] = False
            else:
                selected_here = None
                for i, rect in enumerate(option_rects):
                    if rect.collidepoint(mouse_pos):
                        selected_here = i
                        break
                if selected_here is not None:
                    selected_index = selected_here
                # Any click closes the open list.
                state["open"] = False
        elif head_hover and options:
            state["open"] = True

    is_open = state["open"] and bool(options)

    # --- CLOSED CONTROL (head) ---
    pygame.draw.rect(screen, BG_COLOR, head_rect)
    border = HOVER_BORDER_COLOR if (head_hover or is_open) else BORDER_COLOR
    pygame.draw.rect(screen, border, head_rect, BORDER_WIDTH)

    # Selected label, clipped to leave room for the arrow
    inner_clip = pygame.Rect(
        x + 10, y + 2,
        max(1, width - 38),
        max(1, height - 4),
    )
    if selected_index is not None and 0 <= selected_index < len(options):
        label = str(options[selected_index])
        label_color = TEXT_COLOR
    else:
        label = placeholder or (str(options[0]) if options else "")
        label_color = PLACEHOLDER_COLOR

    if label:
        label_surf = font.render(label, True, label_color)
        label_y = y + (height - label_surf.get_height()) // 2
        _draw_marquee_text(
            screen, label_surf, inner_clip, label_y,
            marquee_speed, marquee_pause,
        )

    # Arrow (points up when open, otherwise down)
    cx = x + width - 18
    cy = y + height // 2
    if is_open:
        arrow_points = [(cx - 7, cy + 4), (cx + 7, cy + 4), (cx, cy - 5)]
    else:
        arrow_points = [(cx - 7, cy - 4), (cx + 7, cy - 4), (cx, cy + 5)]
    pygame.draw.polygon(screen, ARROW_COLOR, arrow_points)

    # --- OPEN OPTION LIST ---
    if is_open:
        list_rect = pygame.Rect(x, list_y, width, list_height)
        pygame.draw.rect(screen, BG_COLOR, list_rect)

        for i, rect in enumerate(option_rects):
            row_hover = rect.collidepoint(mouse_pos)
            if row_hover:
                pygame.draw.rect(screen, OPTION_HOVER_COLOR, rect)
            elif i == selected_index:
                pygame.draw.rect(screen, SELECTED_OPTION_COLOR, rect)

            option_color = accent_color if i == selected_index else TEXT_COLOR
            option_surf = font.render(str(options[i]), True, option_color)
            option_y = rect.y + (option_height - option_surf.get_height()) // 2
            option_clip = pygame.Rect(
                x + 10, rect.y,
                max(1, width - 20),
                max(1, option_height),
            )
            _draw_marquee_text(
                screen, option_surf, option_clip, option_y,
                marquee_speed, marquee_pause,
            )

        # Border on top so it frames the whole list.
        pygame.draw.rect(screen, BORDER_COLOR, list_rect, BORDER_WIDTH)

    return selected_index

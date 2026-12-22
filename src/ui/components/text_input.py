import pygame


# Per-input state, keyed by (x, y) so each text box keeps its own focus/cursor.
input_focus_state = {}
input_cursor_pos = {}


def draw_text_input(screen, x, y, width, font, mouse_pos, clicked, events, text_buffer, accent_color=(100, 149, 237), height=50, placeholder=""):
    """
    Draws a Metro UI text input.

    Supports moving the cursor with the Left/Right arrow keys (Home/End jump to
    the start/end) so characters can be inserted or deleted at any position.

    Args:
        placeholder (str): Grey text shown when the input is empty.
    Returns:
        str or None: Returns the string when Enter is pressed, else None.
    """
    input_id = (x, y)

    if input_id not in input_focus_state:
        input_focus_state[input_id] = False
    if input_id not in input_cursor_pos:
        input_cursor_pos[input_id] = 0

    input_rect = pygame.Rect(x, y, width, height)
    is_hovered = input_rect.collidepoint(mouse_pos)

    # --- FOCUS HANDLING ---
    if clicked:
        if is_hovered:
            for key in input_focus_state:
                input_focus_state[key] = False
            input_focus_state[input_id] = True
            # Put the cursor at the end when (re)activating the input
            input_cursor_pos[input_id] = len(text_buffer[0])
        else:
            input_focus_state[input_id] = False

    active = input_focus_state[input_id]

    # Keep the cursor within the current text (buffer may be cleared externally)
    cursor = max(0, min(input_cursor_pos[input_id], len(text_buffer[0])))

    # --- INPUT HANDLING (Only if active) ---
    result = None
    if active:
        for event in events:
            if event.type == pygame.KEYDOWN:
                text = text_buffer[0]
                if event.key == pygame.K_BACKSPACE:
                    if cursor > 0:
                        text_buffer[0] = text[:cursor - 1] + text[cursor:]
                        cursor -= 1
                elif event.key == pygame.K_DELETE:
                    if cursor < len(text):
                        text_buffer[0] = text[:cursor] + text[cursor + 1:]
                elif event.key == pygame.K_LEFT:
                    cursor = max(0, cursor - 1)
                elif event.key == pygame.K_RIGHT:
                    cursor = min(len(text), cursor + 1)
                elif event.key == pygame.K_HOME:
                    cursor = 0
                elif event.key == pygame.K_END:
                    cursor = len(text)
                elif event.key == pygame.K_RETURN:
                    result = text
                    text_buffer[0] = ""
                    cursor = 0
                    input_focus_state[input_id] = False
                elif event.key == pygame.K_ESCAPE:
                    # Cancel the input - clear and unfocus
                    text_buffer[0] = ""
                    cursor = 0
                    input_focus_state[input_id] = False
                else:
                    # Only append printable characters (filters out control chars)
                    if event.unicode and event.unicode.isprintable():
                        text_buffer[0] = text[:cursor] + event.unicode + text[cursor:]
                        cursor += 1

    input_cursor_pos[input_id] = cursor

    # --- DRAWING ---
    pygame.draw.rect(screen, (255, 255, 255), input_rect)

    border_color = (200, 200, 200)
    if active:
        border_color = accent_color

    pygame.draw.rect(screen, border_color, input_rect, 3)

    # --- TEXT RENDERING WITH CLIPPING ---
    old_clip = screen.get_clip()
    screen.set_clip(input_rect.inflate(-6, -6))

    text = text_buffer[0]

    if text == "" and placeholder != "":
        # --- PLACEHOLDER TEXT ---
        placeholder_surface = font.render(placeholder, True, (170, 170, 170))  # Grey
        text_x = x + 10
        text_y = y + (height - placeholder_surface.get_height()) // 2
        screen.blit(placeholder_surface, (text_x, text_y))
        cursor_prefix_width = 0
    else:
        # --- ACTUAL TEXT ---
        text_surface = font.render(text, True, (0, 0, 0))
        max_visible_width = width - 20

        # Width of the text up to the cursor (used to scroll it into view)
        cursor_prefix_width = font.render(text[:cursor], True, (0, 0, 0)).get_width()

        if cursor_prefix_width + 2 > max_visible_width:
            # Keep the cursor visible: scroll so the cursor sits at the right edge
            # of the visible area. The text is clipped at the right edge above.
            overflow = cursor_prefix_width + 2 - max_visible_width
            cursor_prefix_width_visible = max_visible_width - 2
        else:
            overflow = 0
            cursor_prefix_width_visible = cursor_prefix_width
        text_x = x + 10 - overflow

        text_y = y + (height - text_surface.get_height()) // 2
        screen.blit(text_surface, (text_x, text_y))
        cursor_prefix_width = cursor_prefix_width_visible

    # --- BLINKING CURSOR (at the logical cursor position) ---
    if active and (pygame.time.get_ticks() // 500) % 2 == 0:
        cursor_x = text_x + cursor_prefix_width
        cursor_y = y + 10
        cursor_height = height - 20
        if x + 3 < cursor_x < x + width - 5:
            pygame.draw.rect(screen, (0, 0, 0), (cursor_x, cursor_y, 2, cursor_height))

    screen.set_clip(old_clip)

    return result

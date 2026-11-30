import pygame
import sys
import queue
import threading
from Engine.chess_engine import Engine, Move, Game_status
from Front_end.board import Board_visuals
from Engine.chess_bot import Bot
from resource_paths import resource_path

""" ----------------------------------  INITILIZATION  ---------------------------------- """
screen_eval_bar_width = (
    15  # Can be increased, but images resolution must be increased then as well
)
screen_height = 512
screen_width = screen_height + screen_eval_bar_width
dimensions = 8  # Board is 8x8 squares
square_size = screen_height // 8

pygame.init()  # Boots up all pygames modules
screen = pygame.display.set_mode((screen_width, screen_height))
pygame.display.set_caption("Tabiya")
try:
    # Load the image for the window icon (usually 32x32 or 64x64 pixels is best)
    icon = pygame.image.load(resource_path("Assets", "Logo.png"))
    pygame.display.set_icon(icon)
except FileNotFoundError:
    print("Warning: 'logo.png' not found. Cannot set window icon.")

# A clock to control framerate
clock = pygame.time.Clock()


""" ------------------------------------  GAME-LOOP  ------------------------------------ """


def main():
    app = App(screen, screen_width, screen_height, square_size, dimensions)
    app.display_menu()
    app.manager.game_UI.load_images()  # We load images just once
    running = True
    """                                                                                                     """
    while running:
        # I.    Event Handeling (Input)
        mx, my = pygame.mouse.get_pos()  # Get mouse input
        location = [mx, my]

        # "BOT_TO_MOVE"/"BOT_THINKING" |   Background search lifecycle.
        if app.manager.system_state == "BOT_TO_MOVE":
            app.manager.start_bot_search()
        elif app.manager.system_state == "BOT_THINKING":
            app.manager.poll_bot_search()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:  # If the user clicks the window's 'X'
                app.manager.cancel_bot_search()
                running = False

            # "PAUSED"  |   System-state.
            if app.manager.system_state == "PAUSED":
                if event.type == pygame.KEYDOWN:
                    if (
                        event.key == pygame.K_PAUSE
                        or event.key == pygame.K_ESCAPE
                        or event.key == pygame.K_p
                    ):
                        app.manager.manage_pause()
                continue

            # "CHECKMATE"/"STALEMATE"   |   System-state.
            if app.manager.system_state not in (
                "RUNNING",
                "PROMOTION",
                "FINISHED",
                "BOT_THINKING",
            ):
                continue

            """ ----------  mouse  ---------- """
            if (
                event.type == pygame.MOUSEBUTTONDOWN
                and app.manager.system_state in ("RUNNING", "PROMOTION")
            ):  # True when a button(mouse) is pressed
                if event.button == 1:  # Left-click
                    app.manager.manage_left_click(location)

                elif event.button == 3:  # Right-click
                    pass
                elif event.button == 2:  # Middle/Scroll-wheel
                    pass
            if event.type == pygame.MOUSEBUTTONUP:
                pass

            """ ----------  keyboard  ---------- """
            # To check for "pause", "escape", K_RIGHT, K_LEFT
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RIGHT:
                    app.manager.manage_right_arrow()
                elif event.key == pygame.K_LEFT:
                    app.manager.manage_left_arrow()
                elif (
                    event.key == pygame.K_PAUSE
                    or event.key == pygame.K_ESCAPE
                    or event.key == pygame.K_p
                ):
                    app.manager.manage_pause()

        # II.   Game Logic
        game_state = app.manager.engine.board_state.board

        # III.  Rendering (Output)
        # -------- BOARD/PIECES/EVAL_BAR ----------
        app.manager.game_UI.draw_game_state(
            game_state,
            app.manager.suggestions,
            white_perc=app.manager.eval_perc[0],
            black_perc=app.manager.eval_perc[1],
        )
        game_status = app.manager.engine.game_status  # The inner-status of the engine.

        # ------------- PAUSE OVERLAY -------------
        if app.manager.system_state == "PAUSED":
            app.manager.game_UI.draw_pause_menu()

        # ------------- PROMOTION OVERLAY ---------
        if app.manager.system_state == "PROMOTION":
            app.manager.game_UI.draw_promotion_pieces(
                app.manager.to_overlap, app.manager.pieces, location
            )

        # ------------- CHECKMATE OVERLAY ---------
        elif game_status == app.manager.engine.game_status.WHITE_WINS:
            king_sq = app.manager.engine.black_king
            app.manager.game_UI.draw_checkmate(
                king_sq, app.manager.engine.white_to_move
            )
        elif game_status == app.manager.engine.game_status.BLACK_WINS:
            king_sq = app.manager.engine.white_king
            app.manager.game_UI.draw_checkmate(
                king_sq, app.manager.engine.white_to_move
            )

        # ------------- STALEMATE OVERLAY ---------
        elif game_status == app.manager.engine.game_status.STALEMATE:
            app.manager.game_UI.draw_stalemate()

        # ------------- DRAWs OVERLAY -------------
        elif game_status == app.manager.engine.game_status.DRAW_INSUFFICIENT_MATERIAL:
            draw_option = 1
            app.manager.game_UI.draw_game_drawn(draw_option)
        elif game_status == app.manager.engine.game_status.DRAW_50_MOVE:
            draw_option = 2
            app.manager.game_UI.draw_game_drawn(draw_option)
        elif game_status == app.manager.engine.game_status.DRAW_BY_REPETITION:
            draw_option = 3
            app.manager.game_UI.draw_game_drawn(draw_option)

        pygame.display.flip()

        clock.tick(30)

    """ ------------------------------------  CLEAN-QUIT  ------------------------------------ """
    pygame.quit()
    sys.exit()


class Game_manager:
    def __init__(
        self,
        screen,
        square_size: int,
        dimension: int,
        mode: str | None = None,
        bot_depth: int = 5,
        bot_time_limit: float = 3.0,
    ):
        # Objects being used
        self.engine = Engine()
        self.game_UI = Board_visuals(screen, square_size, dimension)
        # Optional injected bot for tests/backwards compatibility. Normal
        # background searches create a fresh Bot instead of reusing one.
        self.bot = None
        self.bot_depth = bot_depth
        self.bot_time_limit = bot_time_limit

        # Background bot search (results are only applied on the main thread)
        self._bot_results: queue.Queue = queue.Queue()
        self._bot_search_id = 0
        self._bot_thread: threading.Thread | None = None
        self._bot_instance: Bot | None = None
        self._bot_stop_event: threading.Event | None = None
        self.last_bot_error: Exception | None = None
        self._state_before_pause = "RUNNING"

        # System-state  variables
        self.system_state = (
            "RUNNING"  # "PROMOTION", "FINISHED", "PAUSED", "BOT_TO_MOVE", "BOT_THINKING"
        )
        self.mode = mode  # "2_PLAYER", "BOT"

        # Input-flow    variables
        self.matches: list[Move] = []
        self.clicks_history = []  # To keep a temporary click log
        self.sq_selected = ()  # To save the square the user selected

        # Visual-effect variables
        self.suggestions = []
        self.to_overlap = []
        self.pieces = []
        self.eval_perc = (50, 50)

    def manage_left_click(self, location):
        # Get square selected
        selected_sq = self.game_UI.from_pixels_to_square(location)
        # Check-01  |   Clicks on eval-bar
        if not selected_sq or self.system_state == "PAUSED":
            return
        # Finish-02 |   Is this a pawn promotion completion ?
        if self.system_state == "PROMOTION":
            if selected_sq not in self.to_overlap:
                return
            index = self.to_overlap.index(selected_sq)
            piece_selected = self.pieces[index]
            for m in self.matches:
                if m.promoted_to == piece_selected:
                    move = m
                    break
            self._invalidate_bot_search()
            self.engine.confirm_move(move)
            self.eval_perc = self.engine.get_eval_percentages()
            self.engine.evaluate_game_status()
            self.clean_inputs()
            self.clean_promotion()
            if self.engine.game_status is not Game_status.ONGOING:
                self.system_state = "FINISHED"
            else:
                self.system_state = "RUNNING"
                if self.mode == "BOT":
                    self.system_state = "BOT_TO_MOVE"
            return
        # Check-01  |   Is a enemy piece being selected.
        if len(self.clicks_history) == 0 and self.engine.is_enemy_piece(selected_sq):
            return
        # Flow-01   |   Is it a deselect ?
        if self.is_a_deselect(selected_sq):
            self.clean_inputs()
            return
        #  Alt      |   Valid move, add it to input history
        self.add_move_to_input_history(selected_sq)
        # Flow-02   |   Is it a selection move ? CHECK if its a selection of empty square
        if (len(self.clicks_history)) == 1:
            if self.engine.is_empty_square(selected_sq):
                self.clean_inputs()
                return
            #   Alt     |   A valid piece is selected, so generate and draw suggestions
            else:
                # For castling suggestion
                if self.engine.white_to_move:
                    check_castling = (
                        self.engine.castling_right.white_king_side_rights
                        or self.engine.castling_right.white_queen_side_rights
                    )
                else:
                    check_castling = (
                        self.engine.castling_right.black_king_side_rights
                        or self.engine.castling_right.black_queen_side_rights
                    )
                self.suggestions = self.engine.get_move_suggestions(
                    self.sq_selected, False, check_castling
                )
                # print(self.clicks_history)
                # print(f"Legal: {self.suggestions}")

        # FLow-03   |   Its a action-move.  CHECK if selected_sq is part of suggestions i.e is a valid move ?
        if (len(self.clicks_history)) == 2:
            #   Alt     |   A valid move.   But, is it a pawn promotion ?
            self.matches = [m for m in self.suggestions if m.end_sq == selected_sq]
            if not self.matches:
                self.clean_inputs()
                return
            if len(self.matches) > 1:
                self.system_state = "PROMOTION"
                self.to_overlap, self.pieces = (
                    self.game_UI.get_pawn_promotion_visual_squares(
                        self.clicks_history[1], self.engine.white_to_move
                    )
                )
                self.game_UI.draw_promotion_pieces(
                    self.to_overlap, self.pieces, location
                )
                return
            #   Alt     |   A valid move.
            self._invalidate_bot_search()
            self.engine.confirm_move(self.matches[0])
            self.eval_perc = self.engine.get_eval_percentages()
            # print(f"DEBUG: White Score (A) = {self.eval_perc[0]}, Black Score (B) = {self.eval_perc[1]}")
            self.engine.evaluate_game_status()
            if self.engine.game_status is not Game_status.ONGOING:
                self.system_state = "FINISHED"
            elif self.mode == "BOT":
                self.system_state = "BOT_TO_MOVE"
            # print(self.clicks_history)
            # Finish-01 |   Clean the input history
            self.clean_inputs()

    def make_bot_move(self):
        """Synchronous fallback (kept for tests/backwards compatibility)."""
        # Never search from a position where the game has already ended.
        if self.engine.game_status is not Game_status.ONGOING:
            return
        bot = self.bot if self.bot is not None else Bot(
            depth=self.bot_depth, time_limit=self.bot_time_limit
        )
        move = bot.choose_move(self.engine.clone())
        if move:
            self.engine.confirm_move(move)
            self.eval_perc = self.engine.get_eval_percentages()
            self.engine.evaluate_game_status()

    def start_bot_search(self) -> bool:
        """
        @brief Starts the bot search on a daemon worker thread.
        @details The worker receives a private clone of the live position, so it can
                 never mutate the game engine. The chosen move is delivered through a
                 thread-safe queue and applied by poll_bot_search() on the main thread.
        @return True if a search was started.
        """
        if self.mode != "BOT":
            self.system_state = "RUNNING"
            return False
        if self.engine.game_status is not Game_status.ONGOING:
            self.system_state = "FINISHED"
            return False

        # Invalidate any earlier search and clear its queued result.
        self._invalidate_bot_search()
        self.last_bot_error = None
        token = self._bot_search_id
        position = self.engine.clone()
        stop_event = threading.Event()
        # A fresh instance keeps stop/deadline state local to this search. An
        # injected bot is retained for test/backwards-compatibility purposes.
        bot = self.bot if self.bot is not None else Bot(
            depth=self.bot_depth,
            time_limit=self.bot_time_limit,
            stop_event=stop_event,
        )
        self._bot_stop_event = stop_event
        self._bot_instance = bot

        self._bot_thread = threading.Thread(
            target=self._run_bot_search,
            args=(bot, position, token),
            name=f"tabiya-bot-{token}",
            daemon=True,
        )
        self._bot_thread.start()
        self.system_state = "BOT_THINKING"
        return True

    def _run_bot_search(self, bot, position, token: int) -> None:
        """Worker entry point: never touches the live engine or UI state."""
        try:
            move = bot.choose_move(position)
            self._bot_results.put((token, move, None))
        except Exception as error:  # keep worker failures away from the game loop
            self._bot_results.put((token, None, error))

    def poll_bot_search(self) -> bool:
        """
        @brief Applies a completed background search on the main thread.
        @return True if a bot move was applied to the live engine.
        """
        applied = False
        while True:
            try:
                token, move, error = self._bot_results.get_nowait()
            except queue.Empty:
                break

            # A stale result must never touch the live engine.
            if token != self._bot_search_id:
                continue

            self._bot_thread = None
            self._bot_instance = None
            self._bot_stop_event = None
            if error is not None:
                self.last_bot_error = error
                print(f"[BOT] search failed: {error!r}", file=sys.stderr)
                # Stop cleanly rather than retrying forever; the player can undo.
                if self.system_state == "BOT_THINKING":
                    self.system_state = "FINISHED"
                continue

            # State changed after the search started (undo/pause/finish).
            if self.system_state != "BOT_THINKING":
                continue

            if move is None:
                self.engine.evaluate_game_status()
                self.system_state = (
                    "FINISHED"
                    if self.engine.game_status is not Game_status.ONGOING
                    else "RUNNING"
                )
                continue

            self.engine.confirm_move(move)
            self.eval_perc = self.engine.get_eval_percentages()
            self.engine.evaluate_game_status()
            self.system_state = (
                "FINISHED"
                if self.engine.game_status is not Game_status.ONGOING
                else "RUNNING"
            )
            applied = True
        return applied

    def cancel_bot_search(self) -> None:
        """Discards any pending/running result (undo, restart, shutdown)."""
        self._invalidate_bot_search()

    def _invalidate_bot_search(self) -> None:
        # Signal the old worker before discarding its token so a running search
        # stops at its next safe point instead of competing with a new one.
        if self._bot_stop_event is not None:
            self._bot_stop_event.set()
        if self._bot_instance is not None:
            stop = getattr(self._bot_instance, "stop", None)
            if callable(stop):
                stop()

        self._bot_search_id += 1
        self._bot_thread = None
        self._bot_instance = None
        self._bot_stop_event = None
        while True:
            try:
                self._bot_results.get_nowait()
            except queue.Empty:
                break

    def manage_left_arrow(self):
        if self.system_state not in ["RUNNING", "FINISHED", "BOT_THINKING"]:
            return

        # Any in-flight search is now for a position we are leaving.
        self.cancel_bot_search()
        self.clean_inputs()

        # Undo the last move
        self.engine.undo_move()

        # In Bot mode, keep undoing until it is the human's turn again. When the
        # bot is still thinking the last move was the human's (one undo is
        # enough); when the bot has already replied, take back both plies.
        if self.mode == "BOT":
            while (
                not self.engine.white_to_move
                and len(self.engine.logs.undo_stack) > 0
            ):
                self.engine.undo_move()

        self.eval_perc = self.engine.get_eval_percentages()

        # Undo always returns control to the player.
        self.system_state = "RUNNING"

    def manage_right_arrow(self):
        # Apply the same safety checks to the Redo feature
        if self.system_state not in ["RUNNING", "FINISHED", "BOT_THINKING"]:
            return

        self.cancel_bot_search()
        self.clean_inputs()
        self.engine.redo_move()

        # Redo twice for Bot mode
        if self.mode == "BOT" and len(self.engine.logs.redo_stack) > 0:
            self.engine.redo_move()

        self.eval_perc = self.engine.get_eval_percentages()

        # Re-evaluate in case the redone move resulted in a checkmate
        self.engine.evaluate_game_status()
        if self.engine.game_status is not Game_status.ONGOING:
            self.system_state = "FINISHED"
        elif self.mode == "BOT" and not self.engine.white_to_move:
            self.system_state = "BOT_TO_MOVE"
        else:
            self.system_state = "RUNNING"

    def manage_pause(self):
        # First Check if the system-state is already pause, if it is, return to "RUNNING"
        print("SYSTEM IS PAUSED/UNPAUSED")
        if self.system_state == "PAUSED":
            self.system_state = self._state_before_pause
            return
        self._state_before_pause = self.system_state
        self.system_state = "PAUSED"

    #   ---- Helpers ----
    def is_a_deselect(self, sq_selected: tuple[int, int]) -> bool:
        return self.sq_selected == sq_selected  # sorry for the bad naming

    def clean_inputs(self):
        self.sq_selected = ()
        self.clicks_history.clear()
        self.suggestions.clear()
        self.matches.clear()

    def clean_promotion(self):
        self.to_overlap.clear()
        self.pieces.clear()

    def add_move_to_input_history(self, sq_selected: tuple[int, int]):
        self.sq_selected = sq_selected
        self.clicks_history.append(self.sq_selected)


class App:
    def __init__(
        self, screen, width: int, height: int, square_size: int, dimensions: int
    ):
        self.screen = screen
        self.width = width
        self.height = height
        # Map options to their respective functions
        self.menu_options = [
            ("2 Player Game", self.start_2_player),
            ("Player vs Engine", self.start_1_player),
            ("Quit Game", self.exit_game),
        ]
        self.selected_index = 0
        self.clock = pygame.time.Clock()
        # Managing-Role
        self.manager = Game_manager(screen, square_size, dimensions)

    # ---- Main-Functions ----
    def start_2_player(self):
        # Call transition screen for 3 seconds with "Starting"
        self.starting_screen("Starting", 3)
        print("Starting 2 Player Game...")
        self.manager.mode = "2_PLAYER"

    def start_1_player(self):
        # Call transition screen for 5 seconds with "Generating"
        self.starting_screen("Generating", 5)
        print("Starting Game against Engine...")
        self.manager.mode = "BOT"

    def exit_game(self):
        pygame.quit()
        sys.exit()

    # ---- Helpers ----
    def starting_screen(self, base_text: str, duration_sec: int):
        """
        Creates a blurred and dimmed transition screen with animated text.
        """
        # 1. Capture the exact current frame of the menu
        current_screen = self.screen.copy()

        # 2. Create a fast blur effect by scaling down and back up
        small_surface = pygame.transform.smoothscale(
            current_screen, (self.width // 4, self.height // 4)
        )
        blurred_bg = pygame.transform.smoothscale(
            small_surface, (self.width, self.height)
        )

        # 3. Dim the blurred background with a semi-transparent overlay[cite: 1]
        overlay = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        blurred_bg.blit(overlay, (0, 0))

        # 4. Setup fonts and colors
        font = pygame.font.SysFont("Arial", 48, bold=True)
        # Give distinct colors for each mode
        text_color = (
            pygame.Color("springgreen")
            if base_text == "Starting"
            else pygame.Color("cyan")
        )

        start_time = pygame.time.get_ticks()
        end_time = start_time + (duration_sec * 1000)

        # 5. Animation loop
        while pygame.time.get_ticks() < end_time:
            current_time = pygame.time.get_ticks()
            elapsed_ms = current_time - start_time

            # Allow the system to process events to prevent "Not Responding" freezes[cite: 2]
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.exit_game()

            # Calculate dot animation: cycles between 0 to 3 dots every 400 milliseconds
            dot_count = (elapsed_ms // 400) % 4
            # Add spaces between dots as requested: "Starting . . ."
            dots = " ." * dot_count
            display_text = f"{base_text}{dots}"

            # Draw the static blurred/dimmed background
            self.screen.blit(blurred_bg, (0, 0))

            # Render the animated text and center it
            text_surface = font.render(display_text, True, text_color)
            text_rect = text_surface.get_rect(
                center=(self.width // 2, self.height // 2)
            )
            self.screen.blit(text_surface, text_rect)

            # Output the frame to the screen[cite: 2]
            pygame.display.flip()
            self.clock.tick(30)

    #
    def display_menu(self):
        """
        Entry point for the game. Displays an interactive menu with keyboard
        and mouse support, utilizing highlighted boundaries for selection.
        Includes an interactive background board that highlights on mouse hover,
        unless the cursor is currently over a menu option or outside the window.
        Now dynamically loads a random background image from the bundled Assets folder.
        """
        import os
        import random

        # Set up fonts mimicking the Arial usage in the original UI
        title_font = pygame.font.SysFont("Arial", 56, bold=True)
        option_font = pygame.font.SysFont("Arial", 32, bold=True)

        running = True

        # Pre-selected color for the background square hover effect (Blue tint with alpha)
        hover_bg_color = (100, 150, 200, 120)

        # --- NEW: Random Background Image Logic ---
        bg_image = None
        assets_dir = resource_path("Assets", "BG")
        try:
            # Scan the directory and filter for standard image extensions
            valid_extensions = (".png", ".jpg", ".jpeg")
            images = [
                f
                for f in os.listdir(assets_dir)
                if f.lower().endswith(valid_extensions)
            ]

            if images:
                # Pick a random image from the folder
                chosen_image = random.choice(images)
                img_path = os.path.join(assets_dir, chosen_image)

                # Load and scale the image to perfectly fit the screen window dimensions
                loaded_img = pygame.image.load(img_path).convert()
                bg_image = pygame.transform.scale(loaded_img, (self.width, self.height))
        except (FileNotFoundError, pygame.error) as e:
            print(f"Warning: Could not load background image from Assets folder. {e}")
            # bg_image remains None; the game will fall back to the solid color
        # ------------------------------------------

        while running:
            # 1. State Updates
            mouse_pos = pygame.mouse.get_pos()  # Get mouse input
            mouse_in_window = (
                pygame.mouse.get_focused()
            )  # True if mouse is inside the window

            # Pre-calculate button rectangles to know if the mouse is hovering over them
            button_rects = []
            button_width, button_height = 280, 50
            start_y = self.height // 2 - 20

            for i in range(len(self.menu_options)):
                rect = pygame.Rect(
                    (self.width // 2) - (button_width // 2),
                    start_y + (i * 70),
                    button_width,
                    button_height,
                )
                button_rects.append(rect)

            # Flag to check if cursor is over any menu option (only valid if mouse is in window)
            is_hovering_option = mouse_in_window and any(
                rect.collidepoint(mouse_pos) for rect in button_rects
            )

            # 2. Input Handling
            for event in pygame.event.get():
                # Handle window close
                if event.type == pygame.QUIT:
                    self.exit_game()

                # Keyboard Navigation
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_UP:
                        # Move up, wrapping around to the bottom if necessary
                        self.selected_index = (self.selected_index - 1) % len(
                            self.menu_options
                        )
                    elif event.key == pygame.K_DOWN:
                        # Move down, wrapping around to the top
                        self.selected_index = (self.selected_index + 1) % len(
                            self.menu_options
                        )
                    elif event.key == pygame.K_RETURN:
                        # Execute the function tied to the selected option
                        self.menu_options[self.selected_index][1]()
                        return

                # Mouse Click
                if event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1 and mouse_in_window:  # Left-click
                        for i, rect in enumerate(button_rects):
                            if rect.collidepoint(mouse_pos):
                                self.menu_options[i][1]()
                                return

            # 3. Render Background
            if bg_image:
                # Blit the randomly chosen image to the background
                self.screen.blit(bg_image, (0, 0))
            else:
                # Fallback to dark slate base if image loading failed
                self.screen.fill((35, 35, 45))

            # Draw a subtle background pattern with the new mouse hover feature
            sq_size = (
                self.height // 8
            )  # Use height to calculate square size, as width includes eval bar

            for row in range(8):
                for col in range(8):
                    bg_rect = pygame.Rect(
                        col * sq_size, row * sq_size, sq_size, sq_size
                    )

                    # Check for hover using the mouse_pos snapshot, strictly when inside window and NOT over an option
                    if (
                        mouse_in_window
                        and not is_hovering_option
                        and bg_rect.collidepoint(mouse_pos)
                    ):
                        # Draw the pre-selected highlight color for the hovered square
                        hover_surface = pygame.Surface(
                            (sq_size, sq_size), pygame.SRCALPHA
                        )
                        hover_surface.fill(hover_bg_color)
                        self.screen.blit(hover_surface, bg_rect.topleft)

                    elif (row + col) % 2 == 0:
                        # Draw the standard subtle checkerboard overlay (darkens the background image nicely)
                        overlay = pygame.Surface((sq_size, sq_size), pygame.SRCALPHA)
                        overlay.fill((20, 20, 30, 80))
                        self.screen.blit(overlay, bg_rect.topleft)

            # 4. Render Title
            # Use a slight drop shadow for the title so it stands out against diverse image backgrounds
            title_text_shadow = title_font.render("CHESS", True, pygame.Color("black"))
            title_text = title_font.render("CHESS", True, pygame.Color("gold"))

            # Center the title nicely on the screen
            title_rect = title_text.get_rect(center=(self.width // 2, self.height // 4))
            shadow_rect = title_text_shadow.get_rect(
                center=(self.width // 2 + 3, self.height // 4 + 3)
            )

            self.screen.blit(title_text_shadow, shadow_rect)  # Draw shadow first
            self.screen.blit(title_text, title_rect)  # Draw main text over it

            # 5. Render Menu Options
            for i, (text, func) in enumerate(self.menu_options):
                rect = button_rects[i]  # Use the pre-calculated rect

                # Check for hover using the mouse_pos snapshot, strictly when inside window
                is_hovered = mouse_in_window and rect.collidepoint(mouse_pos)

                # Sync keyboard selection visually if the mouse is hovering
                if is_hovered:
                    self.selected_index = i

                is_selected = self.selected_index == i

                # Draw base button color (lighter if selected) - Added slight transparency to let image peek through
                btn_color = (70, 70, 90, 230) if is_selected else (45, 45, 60, 230)

                # Create a surface to support alpha/transparency on buttons
                btn_surface = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
                pygame.draw.rect(
                    btn_surface, btn_color, btn_surface.get_rect(), border_radius=8
                )
                self.screen.blit(btn_surface, rect.topleft)

                # Highlight boundaries for the selected/hovered option
                if is_selected:
                    # Gold border matching the pawn promotion hover highlight style
                    pygame.draw.rect(
                        self.screen, (255, 215, 0), rect, width=3, border_radius=8
                    )

                # Draw the button text
                text_color = pygame.Color("white") if not is_selected else (255, 215, 0)
                text_surface = option_font.render(text, True, text_color)
                text_rect = text_surface.get_rect(center=rect.center)
                self.screen.blit(text_surface, text_rect)

            # Update the full display surface to the screen
            pygame.display.flip()

            # Control framerate
            self.clock.tick(30)


if __name__ == "__main__":
    main()

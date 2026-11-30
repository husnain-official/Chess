import pygame
import sys
from Engine.chess_engine import Move
from resource_paths import resource_path

"""
Board_visuals:
1. Will draw everything, after game has started     ->  UI of the game
2. Will act as a translator for the mouse_input     ->  Conversion from pixels into square/(row,col)
3. Will do 'some' necessary calculations            ->  Figure out where and what to display 
NOTE:
- The co-ordinates for the pygame functions in this class use format: x-axis -> col, y-axis -> row |   eg: [2][0] means 1st row, 3rd column
"""


class Board_visuals:
    def __init__(self, screen, square_size: int, dimensions: int):
        self.screen = screen
        self.images = {}
        self.sq_size = square_size
        self.dimension = dimensions
        self.eval_bar_width = 15

    """  ---- UI-Role ----  """

    #   --- Helpers ---
    # Load the images in the from assets folder into the variable
    def load_images(self):
        pieces = {
            "wR",
            "wB",
            "wK",
            "wQ",
            "wN",
            "wp",
            "bR",
            "bB",
            "bK",
            "bQ",
            "bN",
            "bp",
        }
        for piece in pieces:
            self.images[piece] = pygame.transform.scale(
                pygame.image.load(resource_path("Front_end", "Assets", piece + ".png")),
                (self.sq_size, self.sq_size),
            )
            # Access images such as images["wR"]

    #   ---- Internal-Functions ----
    # Draws the board of specified dimenstions
    def draw_board(self):
        colors = [pygame.Color("white"), pygame.Color("coral")]
        for row in range(self.dimension):
            for col in range(self.dimension):
                color = colors[((col + row) % 2)]
                rect = pygame.Rect(
                    col * self.sq_size + self.eval_bar_width,
                    row * self.sq_size,
                    self.sq_size,
                    self.sq_size,
                )
                pygame.draw.rect(self.screen, color, rect)

    # Draws the pieces on the board matching the game-state
    def draw_pieces(self, game_state):
        for row in range(self.dimension):
            for col in range(self.dimension):
                piece = game_state[row][col]
                if piece != "..":
                    self.screen.blit(
                        self.images[piece],
                        pygame.Rect(
                            col * self.sq_size + self.eval_bar_width,
                            row * self.sq_size,
                            self.sq_size,
                            self.sq_size,
                        ),
                    )

    # Highlights the squares which are valid moves for the selected piece
    def draw_suggestions(self, suggestions: list[Move]):
        if not suggestions:
            return
        # Create a surface the size of one square with alpha capability
        highlight_surface = pygame.Surface(
            (self.sq_size, self.sq_size), pygame.SRCALPHA
        )
        # Define the color: (Red, Green, Blue, Alpha)
        # Alpha ranges from 0 (invisible) to 255 (completely solid)
        highlight_color = (0, 200, 0, 100)
        highlight_surface.fill(highlight_color)
        unique_squares = set(move.end_sq for move in suggestions)
        for y, x in unique_squares:
            # Draw the transparent surface onto the main screen
            self.screen.blit(
                highlight_surface,
                (x * self.sq_size + self.eval_bar_width, y * self.sq_size),
            )

    #
    def draw_eval_bar(self, white_perc: float, black_perc: float):
        # Full height of the board
        board_height = self.dimension * self.sq_size

        # Calculate pixel heights based on percentages
        black_height = int(board_height * (black_perc / 100.0))
        # Subtract from total to guarantee there is no 1-pixel gap due to rounding
        white_height = board_height - black_height

        # 1. Draw Black portion (Top-down)
        pygame.draw.rect(
            self.screen,
            pygame.Color("black"),
            pygame.Rect(0, 0, self.eval_bar_width, black_height),
        )

        # 2. Draw White portion (Bottom-up, starting exactly where black ends)
        pygame.draw.rect(
            self.screen,
            pygame.Color("white"),
            pygame.Rect(0, black_height, self.eval_bar_width, white_height),
        )

        # Optional: Draw a subtle border around the bar so it looks clean
        pygame.draw.rect(
            self.screen,
            pygame.Color("darkgray"),
            pygame.Rect(0, 0, self.eval_bar_width, board_height),
            2,
        )

    # ---- Called-By-Manager ----
    # General function, draws:  1. Board, 2. Pieces, 3. Suggestions 4. Evaluation bar,
    def draw_game_state(
        self,
        game_state,
        suggestion: list[Move],
        white_perc: float = 50,
        black_perc: float = 50,
    ):

        self.draw_board()
        self.draw_suggestions(suggestion)
        self.draw_pieces(game_state)
        self.draw_eval_bar(white_perc=white_perc, black_perc=black_perc)

    # General function, draws: all 3 possible draw states
    def draw_game_drawn(self, reason: int):
        """
        @use:    Draws a dimmed board, showing "Draw" in large text and
                 the explanation below it in smaller text.
        @param:  reason (int)
                 1 -> Insufficient Material
                 2 -> 50 Moves Rule
                 3 -> Repetition of moves
        """
        board_px = self.sq_size * self.dimension

        # 1. Dim the whole board first
        overlay = pygame.Surface((board_px, board_px), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        self.screen.blit(overlay, (self.eval_bar_width, 0))

        # 2. Map the integer parameter to the explanation string
        if reason == 1:
            explanation = "Insufficient Material"
        elif reason == 2:
            explanation = "50-Move Rule"
        elif reason == 3:
            explanation = "Repetition of Moves"
        else:
            explanation = "Unknown Reason"

        # 3. Create fonts (Large for "Draw", half-size for the explanation)
        main_font = pygame.font.SysFont("Arial", self.sq_size, bold=True)
        sub_font = pygame.font.SysFont("Arial", self.sq_size // 2, bold=False)

        # 4. Render the text surfaces
        main_text_surface = main_font.render("Draw", True, pygame.Color("lightgray"))
        sub_text_surface = sub_font.render(explanation, True, pygame.Color("lightgray"))

        # 5. Position the text dynamically
        # Shift the main text UP by half a square, and the sub text DOWN by a quarter square
        center_x = self.eval_bar_width + (board_px // 2)
        center_y = board_px // 2

        main_rect = main_text_surface.get_rect(
            center=(center_x, center_y - (self.sq_size // 2))
        )
        sub_rect = sub_text_surface.get_rect(
            center=(center_x, center_y + (self.sq_size // 4))
        )

        # 6. Blit both text surfaces to the screen
        self.screen.blit(main_text_surface, main_rect)
        self.screen.blit(sub_text_surface, sub_rect)

    #
    def draw_stalemate(self):
        """
        @use:    Draws a dimmed board and shows the stalemate announcement in the center.
        @param:  None
        """
        board_px = self.sq_size * self.dimension

        # 1. Dim the whole board first
        overlay = pygame.Surface((board_px, board_px), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        self.screen.blit(overlay, (self.eval_bar_width, 0))

        # 2. Render the text, centered on the board
        font = pygame.font.SysFont("Arial", self.sq_size, bold=True)
        text_surface = font.render("Stalemate!", True, pygame.Color("lightgray"))

        # text_surface.get_rect(center=(X, Y)) perfectly centers the bounding box
        text_rect = text_surface.get_rect(
            center=(self.eval_bar_width + (board_px // 2), board_px // 2)
        )
        self.screen.blit(text_surface, text_rect)

    #
    def draw_checkmate(self, king_sq: tuple[int, int], white_to_move: bool):
        """
        @use:     Draws a dimmed board with the king's square marked in red,
                  and shows which color won in the center of the screen.
        @param:   king_sq,        (row,col) of the king that is in checkmate
                   white_to_move,  whose turn it *was* when checkmate was detected
                                   -> the side NOT to move delivered the mate, so they win
        """
        if not king_sq:
            return
        row, col = king_sq
        board_px = self.sq_size * self.dimension

        # 1. Dim the whole board first, so the highlight/text pop on top of it
        overlay = pygame.Surface((board_px, board_px), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        self.screen.blit(overlay, (self.eval_bar_width, 0))

        # 2. Light red overlay on the king's square
        king_rect = pygame.Rect(
            col * self.sq_size + self.eval_bar_width,
            row * self.sq_size,
            self.sq_size,
            self.sq_size,
        )
        highlight_surface = pygame.Surface(
            (self.sq_size, self.sq_size), pygame.SRCALPHA
        )
        highlight_surface.fill((255, 0, 0, 100))
        self.screen.blit(
            highlight_surface,
            (col * self.sq_size + self.eval_bar_width, row * self.sq_size),
        )

        # 3. Solid red boundary around the king's square
        pygame.draw.rect(self.screen, pygame.Color("red"), king_rect, 5)

        # 4. Figure out and render the winner text, centered on the board
        winner = "Black" if white_to_move else "White"
        font = pygame.font.SysFont("Arial", self.sq_size, bold=True)
        text_surface = font.render(f"{winner} Wins!", True, pygame.Color("gold"))
        text_rect = text_surface.get_rect(
            center=(self.eval_bar_width + (board_px // 2), board_px // 2)
        )
        self.screen.blit(text_surface, text_rect)

    #
    def draw_promotion_pieces(
        self,
        squares_to_overlap: list[tuple[int, int]],
        promo_pieces: list[str],
        mouse_pos,
    ):
        # 1. Dim the entire board
        overlay = pygame.Surface((self.sq_size * 8, self.sq_size * 8), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        self.screen.blit(overlay, (self.eval_bar_width, 0))

        # 2. Draw the pieces using zip()
        # zip() matches the first square with the first piece, second with second, etc.
        for square, piece in zip(squares_to_overlap, promo_pieces):
            # Unpack clearly: square[0] is row, square[1] is col
            sq_row, sq_col = square

            # Pygame Rect expects (X, Y, Width, Height) -> X is Col, Y is Row
            rect = pygame.Rect(
                sq_col * self.sq_size + self.eval_bar_width,
                sq_row * self.sq_size,
                self.sq_size,
                self.sq_size,
            )

            # Draw solid background
            pygame.draw.rect(self.screen, (200, 200, 200), rect)

            # Check for hover using the mouse_pos snapshot passed from main()
            if rect.collidepoint(mouse_pos):
                pygame.draw.rect(self.screen, (255, 215, 0), rect, 5)

            # Draw the actual chess piece image
            self.screen.blit(self.images[piece], rect)

    #
    def draw_pause_menu(self):
        """
        @use:    Draws a dimmed overlay and shows a "PAUSED" message
                 with instructions on how to resume.
        @param:  None
        """
        board_px = self.sq_size * self.dimension

        # 1. Dim the whole board
        overlay = pygame.Surface((board_px, board_px), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))  # Slightly darker alpha for the pause menu
        self.screen.blit(overlay, (self.eval_bar_width, 0))

        # 2. Setup fonts (Main title and smaller subtitle)
        main_font = pygame.font.SysFont("Arial", self.sq_size, bold=True)
        sub_font = pygame.font.SysFont("Arial", self.sq_size // 2, bold=False)

        # 3. Render the text surfaces
        main_text_surface = main_font.render("PAUSED", True, pygame.Color("white"))
        sub_text_surface = sub_font.render(
            "Press 'P' or 'ESC' to resume", True, pygame.Color("lightgray")
        )

        # 4. Position the text dynamically
        center_x = self.eval_bar_width + (board_px // 2)
        center_y = board_px // 2

        # Shift main text UP slightly, and sub text DOWN slightly
        main_rect = main_text_surface.get_rect(
            center=(center_x, center_y - (self.sq_size // 3))
        )
        sub_rect = sub_text_surface.get_rect(
            center=(center_x, center_y + (self.sq_size // 3))
        )

        # 5. Blit both text surfaces to the screen
        self.screen.blit(main_text_surface, main_rect)
        self.screen.blit(sub_text_surface, sub_rect)

    """  ---- Translation-Role ----  """

    def from_pixels_to_square(
        self, location: tuple[int, int]
    ) -> tuple[int, int] | None:
        if location[0] <= self.eval_bar_width:
            return None
        adjusted_x = location[0] - self.eval_bar_width
        return (location[1] // self.sq_size, adjusted_x // self.sq_size)

    """ ---- Multi-purpose-functions ----  """

    def get_pawn_promotion_visual_squares(
        self, target_sq: tuple[int, int], white_to_move: bool
    ) -> tuple[list[tuple[int, int]], list[str]]:
        # 0. Variables Declaration
        row, col = target_sq
        direction = 0
        # 1. variables Initilization
        if white_to_move:
            promotion_moves = ["wQ", "wR", "wB", "wN"]
        else:
            promotion_moves = ["bQ", "bR", "bB", "bN"]
        if 0 <= col <= 4:
            direction = 1
        elif 5 <= col <= 7:
            direction = -1
        else:
            return
        # 2. Setup the return values
        to_overlap = []
        row, col = target_sq
        for piece in promotion_moves:
            square = (row, col)
            col += direction
            to_overlap.append(square)
        return (to_overlap, promotion_moves)

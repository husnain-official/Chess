import pygame 
import sys
from Engine.chess_engine import Engine
'''
Board_visuals:
1. Will draw everything.                            ->  UI of the game
2. Will act as a translator for the mouse_input     ->  Conversion from pixels into square/(row,col)
3. Will do 'some' necessary calculations            ->  Figure out where and what to display 
Notes:
- The co-ordinates for the pygame functions in this class use format: x-axis -> col, y-axis -> row |   eg: [2][0] means 1st row, 3rd column
'''
class Board_visuals:
    def __init__(self,screen,square_size:int,dimensions:int):
        self.screen = screen
        self.images = {}
        self.sq_size = square_size
        self.dimension = dimensions
    #   ---- UI-Role ----
    # Load the images in the from assets folder into the variable
    def load_images(self):
        pieces = {"wR","wB","wK","wQ","wN","wp","bR","bB","bK","bQ","bN","bp"}
        for piece in pieces:
            self.images[piece] = pygame.transform.scale(pygame.image.load("./Front_end/Assets/"+piece+".png"),(self.sq_size,self.sq_size))
            # Access images such as images["wR"]
    # Draws the board of specified dimenstions
    def draw_board(self):
        colors = [pygame.Color("white"),pygame.Color("coral")]
        for row in range(self.dimension):
            for col in range(self.dimension):
                color = colors[((col+row) % 2)]
                pygame.draw.rect(self.screen, color, pygame.Rect(col*self.sq_size, row*self.sq_size, self.sq_size,self.sq_size))
    # Draws the pieces on the board matching the game-state
    def draw_pieces(self,game_state):
        for row in range(self.dimension):
            for col in range(self.dimension):
                piece = game_state[row][col]
                if piece != "..":
                    self.screen.blit(self.images[piece],pygame.Rect(col*self.sq_size,row*self.sq_size,self.sq_size,self.sq_size))
    # Highlights the squares which are valid moves for the selected piece
    def draw_suggestions(self,suggestions: list[tuple[int,int]]):
        if not suggestions:
            return
        # Create a surface the size of one square with alpha capability
        highlight_surface = pygame.Surface((self.sq_size, self.sq_size), pygame.SRCALPHA)
        # Define the color: (Red, Green, Blue, Alpha)
        # Alpha ranges from 0 (invisible) to 255 (completely solid)
        highlight_color = (0, 200, 0, 100)  
        highlight_surface.fill(highlight_color)
        for y,x in suggestions:
            # Draw the transparent surface onto the main screen
            self.screen.blit(highlight_surface, (x*self.sq_size,y*self.sq_size ))
    #  Overlapps promotion choices and highlights the overlapping square
    def draw_promotion_pieces(self, squares_to_overlap: list[tuple[int,int]], promo_pieces: list[str], mouse_pos):        
        # 1. Dim the entire board
        overlay = pygame.Surface((self.sq_size * 8, self.sq_size * 8), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150)) 
        self.screen.blit(overlay, (0, 0))

        # 2. Draw the pieces using zip()
        # zip() matches the first square with the first piece, second with second, etc.
        for square, piece in zip(squares_to_overlap, promo_pieces):
            # Unpack clearly: square[0] is row, square[1] is col
            sq_row, sq_col = square 
            
            # Pygame Rect expects (X, Y, Width, Height) -> X is Col, Y is Row
            rect = pygame.Rect(sq_col * self.sq_size, sq_row * self.sq_size, self.sq_size, self.sq_size)
        
            # Draw solid background
            pygame.draw.rect(self.screen, (200, 200, 200), rect) 
        
            # Check for hover using the mouse_pos snapshot passed from main()
            if rect.collidepoint(mouse_pos):
                pygame.draw.rect(self.screen, (255, 215, 0), rect, 5) 

            # Draw the actual chess piece image
            self.screen.blit(self.images[piece], rect)

    # General function, draws:  1. Board, 2. Pieces, 3. Suggestions
    def draw_game_state(self,game_state,suggestion: list[tuple[int,int]]):
        self.draw_board()
        self.draw_suggestions(suggestion)
        self.draw_pieces(game_state)

    #   ---- Translation-Role ----
    def from_pixels_to_square(self,location:tuple[int,int]) -> tuple[int,int]:
        return (location[1]//self.sq_size, location[0]//self.sq_size)

    #   ---- Multi-purpose-functions
    def get_pawn_promotion_visual_squares(self, 
        target_sq:      tuple[int,int], 
        white_to_move:  bool) -> tuple[list[tuple[int,int]],list[str]]:
        # 0. Variables Declaration
        row, col  = target_sq  
        direction = 0
        # 1. variables Initilization
        if white_to_move:
            promotion_moves = ["wQ","wR","wB","wN"]
        else:
            promotion_moves = ["bQ","bR","bB","bN"]
        if  0 <= col <= 4:
            direction = 1
        elif 5 <= col <= 7:
            direction = -1
        else:
            return 
        # 2. Setup the return values 
        to_overlap = []
        row,col = target_sq
        for piece in promotion_moves:
            square = (row,col)
            col += direction
            to_overlap.append(square)
        return (to_overlap,promotion_moves)

class Mouse_input:
    def __init__(self,square_size): 
        pass
        
    # Note: 
    # 1. The co-ordinates recived are x-> col, y-> row but this function sets it back to the standard convention x -> row, y-> col
    #       
    def handle_left_click(self,location, engine) : 
            # 1. initilize variables used
            row = location[0]
            col = location[1]
            # 2. Check if its a deselect
            if(self.sq_selected == (row,col)):
                self.clean_inputs()
                return
            # 3. Else add it to history
            else:
                self.sq_selected = (row,col)
                self.clicks_history.append(self.sq_selected)
            # 4. 1st Click (Selection-move)
            print(f"White's turn ? {engine.white_turn}")
            if (len(self.clicks_history)) == 1:
                if(engine.move_system.is_empty_square(self.sq_selected)):       # if empty space is selected, clean memory
                    self.clean_inputs()
                    return
                else:                                                           # if a piece is selected
                    print(self.clicks_history)
                    self.suggestions = engine.move_system.get_move_suggestions(self.sq_selected,engine.white_turn)
                    print(f"Suggestions: {self.suggestions}")

            # 5. 2nd Click (Action-move)
            else:
            # *** Check-02, if 2nd move is not in the suggestion -> clean inputs and return
                if self.clicks_history[1] not in self.suggestions:
                    self.clean_inputs()
                    return
                # Pawn-Promotion, needs extra input, which piece to convert into ? 
                if engine.move_system.is_pawn_promotion(self.clicks_history,engine.white_turn):
                    print(f"hello!")

                # 
                success = engine.move_system.move_piece(self.sq_selected,self.clicks_history, engine.white_turn)
                # Success/Fail
                print(self.clicks_history)
                if success:
                    self.clean_inputs()
                    engine.white_turn = not(engine.white_turn)

    # --- Helpers --- 
    

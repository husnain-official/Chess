import pygame 
import sys
from Engine.chess_engine import Engine, Move
from Front_end.board import Board_visuals


# 1. Initillization
screen_eval_bar_wirdth = 15                 # Can be increased, but images resolution must be increased then as well 
screen_height = 512 
screen_wirdth = screen_height + screen_eval_bar_wirdth 
dimensions = 8                              # Board is 8x8 squares
square_size = screen_height // 8
images = {}                                 # To store the images of pieces

pygame.init()                               # Boots up all pygames modules
screen = pygame.display.set_mode((screen_wirdth,screen_height))
pygame.display.set_caption("Chess")
# Note to self: explore all the options of pygame.display.set/

# A clock to control framerate, whatever that means
clock = pygame.time.Clock()

# 2. Game Loop
def main():
    manager = Game_manager(screen,square_size,dimensions)
    manager.game_UI.load_images()   # We load images just once
    running = True
    '''                                                                                                     '''
    while(running):
        # I.    Event Handeling (Input)
        mx, my = pygame.mouse.get_pos()         # Get mouse input 
        location = [mx,my]
        for event in pygame.event.get():
            if event.type == pygame.QUIT:               # If the user clicks the window's 'X'
                running = False
            if manager.system_state != "RUNNING" and manager.system_state != "PROMOTION":
                continue
            ''' ----------  mouse  ---------- '''
            if event.type == pygame.MOUSEBUTTONDOWN:    # True when a button(mouse) is pressed
                if event.button == 1:        # Left-click
                   manager.manage_left_click(location)

                elif event.button == 3:       # Right-click
                    pass
                elif event.button == 2:       # Middle/Scroll-wheel
                    pass
            if event.type == pygame.MOUSEBUTTONUP:
                pass
            ''' ----------  keyboard  ---------- '''
            # To check for "pause", "escape", K_UP, K_LEFT
            if event.type == pygame.KEYDOWN:
                if  event.key == pygame.K_RIGHT:
                    manager.manage_right_arrow()
                elif event.key == pygame.K_LEFT:
                    manager.manage_left_arrow()

        # II.   Game Logic ()
        game_state = manager.engine.board_state.board

        # III.  Rendering (Output)
        manager.game_UI.draw_game_state(game_state,manager.suggestions, white_perc= manager.eval_perc[0], black_perc= manager.eval_perc[1])
        game_status = manager.engine.game_status
        if manager.system_state == "PROMOTION":
            manager.game_UI.draw_promotion_pieces(manager.to_overlap,manager.pieces,location)
        elif  game_status == manager.engine.game_status.WHITE_WINS:
            king_sq = manager.engine.black_king
            manager.game_UI.draw_checkmate(king_sq,manager.engine.white_to_move)
        elif game_status == manager.engine.game_status.BLACK_WINS:
            king_sq = manager.engine.white_king
            manager.game_UI.draw_checkmate(king_sq,manager.engine.white_to_move)
        elif game_status == manager.engine.game_status.STALEMATE:
            manager.game_UI.draw_stalemate()
        elif game_status == manager.engine.game_status.DRAW_INSUFFICIENT_MATERIAL:
            draw_option = 1
            manager.game_UI.draw_game_drawn(draw_option)
        elif game_status == manager.engine.game_status.DRAW_50_MOVE:
            draw_option = 2
            manager.game_UI.draw_game_drawn(draw_option)
        elif game_status == manager.engine.game_status.DRAW_BY_REPETITION:
            draw_option = 3
            manager.game_UI.draw_game_drawn(draw_option)
            
    
        pygame.display.flip() 

        clock.tick(30)

    # 3. Clean Quit
    pygame.quit()
    sys.exit()

class Game_manager:
    def __init__(self, screen, square_size:int, dimension: int):
        # Objects being used
        self.engine = Engine()
        self.game_UI = Board_visuals(screen, square_size, dimension)
        # System-state  variables
        self.system_state = "RUNNING" # "Promotion" for pawn-promotion, "Pause" for pause
        # Input-flow    variables 
        self.matches:list[Move] = []
        self.clicks_history = []     # To keep a temporary click log
        self.sq_selected = ()        # To save the square the user selected
        # Visual-effect variables
        self.suggestions = []
        self.to_overlap = []
        self.pieces = []
        self.eval_perc = (50,50)

    def manage_left_click(self, location):
        # Get square selected
        selected_sq = self.game_UI.from_pixels_to_square(location)
        # Check-01  |   Clicks on eval-bar
        if not selected_sq:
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
            self.engine.confirm_move(move)
            self.eval_perc = self.engine.get_eval_percentages()
            self.clean_inputs()
            self.clean_promotion()
            self.system_state  = "RUNNING"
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
            if(self.engine.is_empty_square(selected_sq)):
                self.clean_inputs()
                return
        #   Alt     |   A valid piece is selected, so generate and draw suggestions
            else:
                # For castling suggestion
                if self.engine.white_to_move:
                    check_castling = self.engine.castling_right.white_king_side_rights or self.engine.castling_right.white_queen_side_rights
                else:
                    check_castling = self.engine.castling_right.black_king_side_rights or self.engine.castling_right.black_queen_side_rights
                self.suggestions = self.engine.get_move_suggestions(self.sq_selected, False, check_castling)
                print(self.clicks_history)
                print(f"Legal: {self.suggestions}")
        
        # FLow-03   |   Its a action-move.  CHECK if selected_sq is part of suggestions i.e is a valid move ? 
        if (len(self.clicks_history)) == 2:
        #   Alt     |   A valid move.   But, is it a pawn promotion ? 
            self.matches = [m for m in self.suggestions if m.end_sq == selected_sq]
            if not self.matches:
                self.clean_inputs()
                return
            if len(self.matches) > 1:
                self.system_state = "PROMOTION"
                self.to_overlap,self.pieces = self.game_UI.get_pawn_promotion_visual_squares(self.clicks_history[1],self.engine.white_to_move)
                self.game_UI.draw_promotion_pieces(self.to_overlap,self.pieces,location)
                # Now next left_click should complete this promotion, and clean the input history, but calculating which piece was selected is difficult, no idea yet
                return
        #   Alt     |   A valid move.
            self.engine.confirm_move(self.matches[0])
            self.eval_perc = self.engine.get_eval_percentages()
            print(f"DEBUG: White Score (A) = {self.eval_perc[0]}, Black Score (B) = {self.eval_perc[1]}")
            self.engine.evaluate_game_status()
            print(self.clicks_history)
        # Finish-01 |   Clean the input history
            self.clean_inputs()
        
    def manage_left_arrow(self):
        self.engine.undo_move()
        self.eval_perc = self.engine.get_eval_percentages()

    def manage_right_arrow(self):
        self.engine.redo_move()
        self.eval_perc = self.engine.get_eval_percentages()

    #   ---- Helpers ----
    def is_a_deselect(self, sq_selected:tuple[int,int]) -> bool:
        return self.sq_selected == sq_selected  # sorry for the bad naming 
    def clean_inputs(self):
        self.sq_selected = ()
        self.clicks_history.clear()
        self.suggestions.clear()
        self.matches.clear()
    def clean_promotion(self):
        self.to_overlap.clear()
        self.pieces.clear()
    def add_move_to_input_history(self, sq_selected:tuple[int,int]):
        self.sq_selected = sq_selected
        self.clicks_history.append(self.sq_selected)
   

if __name__ == "__main__":
    main()
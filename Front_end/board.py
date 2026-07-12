import pygame 
import sys
from Engine.chess_engine import Engine

# 1. Initillization
screen_wirdth = screen_height = 512         # Can be increased, but images resolution must be increased then as well 
dimensions = 8                              # Board is 8x8 squares
square_size = screen_height // 8
print(f"Square-Size is {square_size}")
images = {}                                 # To store the images of pieces

pygame.init()                               # Boots up all pygames modules
screen = pygame.display.set_mode((screen_wirdth,screen_height))
pygame.display.set_caption("Chess")
# Note to self: explore all the options of pygame.display.set/

# A clock to control framerate, whatever that means
clock = pygame.time.Clock()

# 2. Game Loop
def main():
    running = True
    load_images()     # We load imgaes just once
    engine = Engine() # Create a instance of Engine
    _input = Input()  # Create a instance of Input
    # Variables used: 
    while(running):
        # I.    Event Handeling (Input)
        mx, my = pygame.mouse.get_pos()         # Get mouse input 
        location = [mx,my]
        for event in pygame.event.get():
            if event.type == pygame.QUIT:               # If the user clicks the window's 'X'
                running = False
            if event.type == pygame.MOUSEBUTTONDOWN:    # True when a button(mouse) is pressed
                if event.button == 1:        # Left-click
                    _input.handle_left_click(location,engine)
                    # print(f"Game State\n{engine.game_state}")

                elif event.button == 3:       # Right-click
                    pass
                elif event.button == 2:       # Middle/Scroll-wheel
                    pass
            
            if event.type == pygame.MOUSEBUTTONUP:
                pass


        # II.   Game Logic ()
        game_state = engine.game_state

        # III.  Rendering (Output)
        draw_game_state(screen,game_state,_input.suggestions)
    
        pygame.display.flip() 

        clock.tick(30)

    # 3. Clean Quit
    pygame.quit()
    sys.exit()

def load_images():
    pieces = {"wR","wB","wK","wQ","wN","wp","bR","bB","bK","bQ","bN","bp"}
    for piece in pieces:
        images[piece] = pygame.transform.scale(pygame.image.load("./Front_end/Assets/"+piece+".png"),(square_size,square_size))
    # Access images such as images["wR"]
    
def draw_board(screen):
    colors = [pygame.Color("white"),pygame.Color("coral")]
    for row in range(dimensions):
        for col in range(dimensions):
            color = colors[((col+row) % 2)]
            pygame.draw.rect(screen, color, pygame.Rect(col*square_size, row*square_size, square_size,square_size))
    
def draw_pieces(screen,game_state):
    for row in range(dimensions):
        for col in range(dimensions):
            piece = game_state[row][col]
            if piece != "..":
                screen.blit(images[piece],pygame.Rect(col*square_size,row*square_size,square_size,square_size))

def draw_suggestions(screen,suggestions: list[tuple[int,int]]):
    if not suggestions:
        return
    # Create a surface the size of one square with alpha capability
    highlight_surface = pygame.Surface((square_size, square_size), pygame.SRCALPHA)
    # Define the color: (Red, Green, Blue, Alpha)
    # Alpha ranges from 0 (invisible) to 255 (completely solid)
    highlight_color = (0, 200, 0, 100)  
    highlight_surface.fill(highlight_color)
    for y,x in suggestions:
        # Draw the transparent surface onto the main screen
        screen.blit(highlight_surface, (x*square_size,y*square_size ))

def draw_game_state(screen,game_state,suggestion: list[tuple[int,int]]):
    draw_board(screen)
    draw_suggestions(screen,suggestion)
    draw_pieces(screen,game_state)

class Input:
    def __init__(self): 
        self.clicks_history = []     # To keep a temporary click log
        self.sq_selected = ()        # To save the square the user selected
        # variables for visual effects
        self.suggestions = []

    # Note: 
    # 1. The co-ordinates recived are x-> col, y-> row but this function sets it back to the standard convention x -> row, y-> col
    #       
    def handle_left_click(self,location, engine) : 
            # 0. Clear the prev data
            # self.suggestions = []
            # 1. Calculate selected co-ordinates
            col = location[0]//square_size 
            row = location[1]//square_size
            # *** Check:01  if opposite colors piece is selected in selection-step, return immediately 
            if len(self.clicks_history) == 0 and engine.move_system.is_enemy_piece((row,col),engine.white_turn):
                return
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
                    print(f"1st:{self.clicks_history[1]}")
                    self.clean_inputs()
                    return
                success = engine.move_system.move_piece(self.sq_selected,self.clicks_history, engine.white_turn)
                print(f"hello!{success}")
                # Pawn-Promotion, needs extra input, which piece to convert into ? 
                # Success/Fail
                print(self.clicks_history)
                if success:
                    self.clean_inputs()
                    engine.white_turn = not(engine.white_turn)

    # --- Helpers --- 
    def clean_inputs(self):
        self.sq_selected = ()
        self.clicks_history = []
        self.suggestions = []





if __name__ == "__main__":
    main()
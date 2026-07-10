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
    prev_m_loc = [-1,-1] 
    while(running):
        # I.    Event Handeling (Input)
        mx, my = pygame.mouse.get_pos()         # Get mouse input 
        m_loc = [mx,my]
        for event in pygame.event.get():
            if event.type == pygame.QUIT:       # If the user clicks the window's 'X'
                running = False
            if event.type == pygame.MOUSEBUTTONDOWN:   # True when a button(mouse) is pressed
                if event.button == 1   :        # Left-click
                    m_loc = [int(m_loc[0]/square_size), int(m_loc[1]/square_size)]
                    print(prev_m_loc)
                    print(m_loc)
                    prev_m_loc[0] = m_loc[0]
                    prev_m_loc[1] = m_loc[1]
                    

                elif event.button == 3 :        # Right-click
                    pass
                elif event.button == 2:         # Middle/Scroll-wheel
                    pass
            
            if event.type == pygame.MOUSEBUTTONUP:
                pass


        # II.   Game Logic ()
        game_state = engine.game_state

        # III.  Rendering (Output)
        draw_game_state(screen,game_state)
    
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
            
def draw_game_state(screen,game_state):
    draw_board(screen)
    # Highlight possible moves/suggestion etc 
    draw_pieces(screen,game_state)

class Input:
    clicks_history = []     # To keep a temporary click log
    sq_selected = ()        # To save the square the user selected
    def __init__(self):
        pass
    def manage_mouse_inputs(location, engine):





if __name__ == "__main__":
    main()
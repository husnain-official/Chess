class Engine:
    def __init__(self):
        self.game_state = [
            ["bR","bN","bB","bQ","bK","bB","bN","bR"],
            ["bp","bp","bp","bp","bp","bp","bp","bp"],
            ["..","..","..","..","..","..","..",".."],
            ["..","..","..","..","..","..","..",".."],
            ["..","..","..","..","..","..","..",".."],
            ["..","..","..","..","..","..","..",".."],
            ["wp","wp","wp","wp","wp","wp","wp","wp"],
            ["wR","wN","wB","wQ","wK","wB","wN","wR"]
        ]
        self.white_turn = True
        self.move_log = []
        self.move_system = Move(self.game_state) # idk about this decision


# Responsibilites:
# For moving the pieces in the memory, checking if the move is valid or not, highlight the valid moves
class Move:
    def __init__(self, board_state: list[list[str]]):
        self.board_state = board_state
        self.valid_moves = []
        self.captures_possible = []

    def move_piece(
        self,
        location: tuple[int,int],
        location_history: list[tuple[int,int]]) -> bool:
        pass
        # To reach here, means a piece is selected and new click is here
        old_row = location_history[0][0]
        old_col = location_history[0][1]
        row = location[0]
        col = location[1]

        # Check if move is valid
       

        # Change the Memory Accordingly
        self.board_state[row][col] = self.board_state[old_row][old_col]
        self.board_state[old_row][old_col] = ".."




    # --- Helpers ---
    # To check if the selection of a square is valid or not.
    def is_empty_square(self,location: tuple[int,int]) -> bool:
        x = location[0]
        y = location[1]
        if self.board_state[x][y] == "..":
            return True
        return False
    # To get the piece at the selected square
    def get_selected_piece(self,location: tuple[int,int]) -> str:
        x = location[0]
        y = location[1]
        return self.board_state[x][y]
    # To verify if the piece at loc is of opposite color or not
    def is_enemy_piece(self, location: tuple[int, int], white_turn: bool) -> bool:
        piece = self.get_selected_piece(location)
        if not piece or piece == "..": 
            return False
        if white_turn:
            return 'b' in piece
        else:
            return 'w' in piece
    # To get a list of all the possible moves, for piece at loc
    def get_move_suggestions(self,location: tuple[int,int], white_turn:bool) -> list[tuple[int,int]]:
        print(location)
        if self.get_selected_piece(location) == "bR" or self.get_selected_piece(location) == "wR":
            self.generate_rook_valid_moves(location, white_turn)
        elif self.get_selected_piece(location) == "bB" or self.get_selected_piece(location) == "wB":
            self.generate_bishop_valid_moves(location,white_turn)
        elif self.get_selected_piece(location) == "bN" or self.get_selected_piece(location) == "wN":
            self.generate_knight_valid_moves(location,white_turn)
        
    # Valid moves generation - functions
    # Rook the TANK
    def generate_rook_valid_moves(self,location: tuple[int,int], white_turn:bool) -> list[tuple[int,int]]:
        directions = [(1,0),(-1,0),(0,1),(0,-1)]
        # Declare variables
        valid_moves = []
        captures_possible = []
        start_x, start_y = location
        # For all directions 
        for dx, dy in directions:
            curr_x = dx + start_x
            curr_y = dy + start_y
            # Stopping condition
            while 0 <= curr_x < 8 and 0 <= curr_y < 8:
                loc = (curr_x,curr_y) 
                if self.is_empty_square(loc):      # if empty Squares
                    valid_moves.append(loc)
                else:                               # if a piece(our/enemy)
                    if self.is_enemy_piece(loc,white_turn):      # if a piece(enemy)
                        valid_moves.append(loc)
                        captures_possible.append(loc)
                    break
                curr_x += dx
                curr_y += dy
        # Here if it is needed to update the self.valid_moves and self.captures_possible then do it, not needed rn
        # and unsure about it(as to how it will be used in the future), so left for now
        # print(f"Valid moves are: \n{valid_moves}" )
        # print(f"Captures are: \n{captures_possible}" )
        return valid_moves
    # Bishop the GOAT
    def generate_bishop_valid_moves(self,location: tuple[int,int],white_turn:bool) -> list[tuple[int,int]]:
        directions = [(1,1),(-1,-1),(1,-1),(-1,1)]
        # Declaring Variables 
        start_x, start_y = location
        valid_moves = []
        captures_possible = []
        for dx,dy in directions:
            curr_x = dx + start_x
            curr_y = dy + start_y
            while 0 <= curr_x < 8 and 0 <= curr_y < 8:
                loc = (curr_x,curr_y)
                if self.is_empty_square(loc):
                    valid_moves.append(loc)
                else:
                    if self.is_enemy_piece(loc,white_turn):
                        valid_moves.append(loc)
                        captures_possible.append(loc)
                    break
                curr_x += dx
                curr_y += dy
        # print(f"Valid moves are: \n{valid_moves}" )
        # print(f"Captures are: \n{captures_possible}" )
        return valid_moves
    # Knight the Trickster
    def generate_knight_valid_moves(self,location: tuple[int,int],white_turn:bool) -> list[tuple[int,int]]:
        moves = [(2,1),(2,-1),(-2,-1),(-2,1),(1,2),(1,-2),(-1,-2),(-1,2)]
        start_x, start_y = location
        valid_moves = []
        captures_possible = []
        for mx,my in moves:
            curr_x = start_x + mx
            curr_y = start_y + my
            if 0 <= curr_x < 8 and 0 <= curr_y < 8:
                loc = (curr_x,curr_y)
                if self.is_empty_square(loc):
                    valid_moves.append(loc)
                else:
                    if self.is_enemy_piece(loc,white_turn):
                        valid_moves.append(loc)
                        captures_possible.append(loc)
        print(f"Valid moves are: \n{valid_moves}" )
        print(f"Captures are: \n{captures_possible}" )
        return valid_moves
    #  
            

        

                
    
    
    
    
    
    
    
    
    ''' -----------------------------------------------------------------------------------------------------
    Libarary or trash Code :)
    or as i like to say it, the first thought and first attempt 
    '''  
'''  
    def generate_rook_valid_moves(self,location: tuple[int,int], white_turn) -> list[tuple[int,int]]:
        # Start from the location and move outwards in all 4 directions till we reach the end or another piece
        self.valid_moves.clear()
        self.captures_possible.clear()
        x = location[0]
        y = location[1]
        #  Check the valid moves in that singular 'row'    .. .. .. .. Rook .. .. .. ..        
        for _y in range(y+1,8):
            _loc = (x,_y)
            if(self.is_empty_square(_loc)):
                self.valid_moves.append(_loc)
            else:               
                if(self.is_enemy_piece(_loc,white_turn)):
                    self.valid_moves.append(_loc)
                    self.captures_possible.append(_loc)
                break
        for _y in range(y-1,-1,-1):
            _loc = (x,_y)
            if(self.is_empty_square(_loc)):
                self.valid_moves.append(_loc)
            else:
                if(self.is_enemy_piece(_loc,white_turn)):
                    self.valid_moves.append(_loc)
                    self.captures_possible.append(_loc)
                    break
                break
        #                                     
                                                                #  ..
                                                                #  ..
        # Check the valid moves in that singular 'column'         Rook
                                                                #  ..  
                                                                #  ..     
        #                                                     
        first_piece_in_path = True
        for _x in range(x+1,8):
            _loc = (_x,y)
            if(self.is_empty_square(_loc)):
                self.valid_moves.append(_loc)
            else:
                if(self.is_enemy_piece(_loc,white_turn)):
                    self.valid_moves.append(_loc)
                    self.captures_possible.append(_loc)
                    break
                break
        for _x in range(x-1,-1,-1):
            _loc = (_x,y)
            if(self.is_empty_square(_loc)):
                self.valid_moves.append(_loc)
            else:
                if(self.is_enemy_piece(_loc,white_turn)):
                    self.valid_moves.append(_loc)
                    self.captures_possible.append(_loc)
                    break
                break
        print(f"Valid moves are: \n{self.valid_moves}" )
        print(f"Captures are: \n{self.captures_possible}" )
        return self.valid_moves
    

'''
                

    
    

    
    
    

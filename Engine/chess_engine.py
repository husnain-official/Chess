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

    # 1. Moves pieces in memory, 2. Pawn Promotion
    def move_piece(
        self,
        location: tuple[int,int],
        location_history: list[tuple[int,int]],
        white_turn: bool) -> bool:
        pass
        # To reach here, means a piece is selected and new click is here
        old_row = location_history[0][0]
        old_col = location_history[0][1]
        row = location[0]
        col = location[1]
        piece_location = (old_row,old_col)
        to_move_to = (row,col) 
        piece_to_move = self.board_state[old_row][old_col]
        # Check if move is valid
        # Check:1   Check if its the white/blacks turn to move.
        if white_turn and piece_to_move[0] == 'b':
            return False
        if not white_turn and piece_to_move[0] == 'w':
            return False

        # Change the Memory Accordingly
        self.board_state[row][col] = self.board_state[old_row][old_col]
        self.board_state[old_row][old_col] = ".."

        return True




    # --- Helpers ---
    # To check if the selection of a square is valid or not.
    def is_empty_square(self,location: tuple[int,int]) -> bool:
        x = location[0]
        y = location[1]
        return self.board_state[x][y] == ".."
    # To get the piece at the selected square
    def get_selected_piece(self,location: tuple[int,int]) -> str:
        x = location[0]
        y = location[1]
        return self.board_state[x][y]
    # To verify if the piece at loc is of opposite color or not
    def is_enemy_piece(self, location: tuple[int, int], white_turn: bool) -> bool:
        if len(location) == 0:
            return False
        piece = self.get_selected_piece(location)
        if not piece or piece == "..": 
            return False
        if white_turn:
            return 'b' in piece
        else:
            return 'w' in piece
    # 
    def pawn_promotion(self,location:tuple[int,int],white_turn:bool):
        # Check
        x,y = location 
        if x == 7 or x == 0:
            if white_turn: 
                pass


    # To get the moves of sliding pieces
    def get_sliding_moves(self,location: tuple[int,int], directions: list[tuple[int,int]], white_turn:bool) -> list[tuple[int,int]]:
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
    
    
    # Imp-Functions/Function that will be called in main
    # To get a list of all the possible moves, for piece at loc
    def get_move_suggestions(self,location: tuple[int,int], white_turn:bool) -> list[tuple[int,int]]:
        moves = [] 
        piece = self.get_selected_piece(location) 
        if piece == "..":
            return []
        piece_type = piece[1] # Extracts 'R', 'B', 'N', 'Q', 'K', or 'p'
        if piece_type == "R":
            moves = self.generate_rook_valid_moves(location, white_turn)
        elif piece_type == "B":
            moves = self.generate_bishop_valid_moves(location,white_turn)
        elif piece_type == "N":
            moves = self.generate_knight_valid_moves(location,white_turn)
        elif piece_type == "Q":
            moves = self.generate_queen_valid_moves(location,white_turn)
        elif piece_type == "K":
            moves = self.generate_king_valid_moves(location,white_turn)
        elif piece_type == "p":
            moves = self.generate_pawn_valid_moves(location,white_turn)
        # print(f"moves: {moves}")
        return moves
        

    # Valid moves generation - functions
    # Rook the TANK
    def generate_rook_valid_moves(self,location: tuple[int,int], white_turn:bool) -> list[tuple[int,int]]:
        directions = [(1,0),(-1,0),(0,1),(0,-1)]
        valid_moves  = self.get_sliding_moves(location,directions,white_turn)
        # captures_possible = []
        return valid_moves
    # Bishop the GOAT
    def generate_bishop_valid_moves(self,location: tuple[int,int],white_turn:bool) -> list[tuple[int,int]]:
        directions = [(1,1),(-1,-1),(1,-1),(-1,1)]
        valid_moves  = self.get_sliding_moves(location,directions,white_turn)
        # captures_possible = []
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
        # print(f"Valid moves are: \n{valid_moves}" )
        # print(f"Captures are: \n{captures_possible}" )
        return valid_moves
    # Queen the MVP
    def generate_queen_valid_moves(self,location: tuple[int,int],white_turn:bool) -> list[tuple[int,int]]:
            # captures_possible = []  # if in future, both are to be returned as tuple then this will be used 
            rook_moves = self.generate_rook_valid_moves(location,white_turn)
            bishop_moves = self.generate_bishop_valid_moves(location,white_turn)
            return rook_moves + bishop_moves
    # King (idk, no opinion here)
    def generate_king_valid_moves(self,location: tuple[int,int],white_turn:bool) -> list[tuple[int,int]]:
        valid_moves = []
        captures_possible = []
        moves = [(-1,0),(1,0),(0,1),(0,-1),(-1,1),(1,-1),(-1,-1),(1,1)]
        start_x, start_y = location
        for mx,my in moves:
            curr_x = start_x + mx        
            curr_y = start_y + my
            if 0 <= curr_x < 8 and 0 <= curr_y < 8:
                loc = (curr_x,curr_y)
                # Create a function here that will check if 'loc' is in the path of any of the enemy's piece if yes
                # then skip that iteration
                if self.is_empty_square(loc):
                    valid_moves.append(loc)
                else:
                    if self.is_enemy_piece(loc,white_turn):
                        valid_moves.append(loc)
                        captures_possible.append(loc)
        # print(f"Valid moves are: \n{valid_moves}" )
        # print(f"Captures are: \n{captures_possible}" )
        return valid_moves
    # Pawn the actual 'King'
    def generate_pawn_valid_moves(self,location: tuple[int,int],white_turn:bool) -> list[tuple[int,int]]:
        valid_moves = []
        capture_moves = []
        start_x, start_y = location
        # Variables for white and black turns
        direction = -1 if white_turn else 1
        starting_point = 6 if white_turn else 1
        # 1. Take the pawn one up/down
        one_step = (start_x + direction, start_y)
        if 0 <= one_step[0] <= 7:
            if self.is_empty_square(one_step):
                valid_moves.append(one_step)
                # Now the Second step
                two_step = (start_x + direction*2, start_y)
                if start_x == starting_point and self.is_empty_square(two_step):
                    valid_moves.append(two_step)

        # 2. Now the diagonals
        capture_files = [start_y-1, start_y+1]
        target_x = start_x + direction
        if 0 <= target_x <= 7:
            for target_y in capture_files:
                if 0 <= target_y <= 7:
                    if self.is_enemy_piece((target_x,target_y),white_turn):
                        target_loc = (target_x, target_y)
                        valid_moves.append(target_loc)
                        capture_moves.append(target_loc)
                    
                    # Future spots for En Passant hooks can go right here!
        return valid_moves

        

    
    
    
    
    
    
    
    ''' -----------------------------------------------------------------------------------------------------
    Libarary of trash Code :)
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
    

    def generate_pawn_valid_moves(self,location: tuple[int,int],white_turn:bool) -> list[tuple[int,int]]:
        black_capture_dir = [(1,-1),(1,1)]
        white_capture_dir = [(-1,-1),(-1,1)]
        start_x, start_y = location
        if white_turn == False:
            if start_x == 1:
                moves = [(1,0),(2,0)]
                forward_moves = self.__get_pawn_forward_moves(location,moves,white_turn)
                capture_moves = self.__get_pawn_capture_moves(location,black_capture_dir,white_turn)
                return forward_moves + capture_moves
            # Here add the: 1. PROMOTION LOGIC later on 
            #               2. Em-passant, that rule  
            else:
                moves = [(1,0)]
                forward_moves = self.__get_pawn_forward_moves(location,moves,white_turn)
                capture_moves = self.__get_pawn_capture_moves(location,black_capture_dir,white_turn)
                return forward_moves + capture_moves
        else:
            if start_x == 6:
                moves = [(-1,0),(-2,0)]
                forward_moves = self.__get_pawn_forward_moves(location,moves,white_turn)
                capture_moves = self.__get_pawn_capture_moves(location,white_capture_dir,white_turn)
                return forward_moves + capture_moves
            # Here add the: 1. PROMOTION LOGIC later on 
            #               2. Em-passant, that rule
            else:
                moves = [(-1,0)]
                forward_moves = self.__get_pawn_forward_moves(location,moves,white_turn)
                capture_moves = self.__get_pawn_capture_moves(location,white_capture_dir,white_turn)
                return forward_moves + capture_moves
        return []

    # the function to return capture moves needs -> current location,  capture_moves, white_turn
    def __get_pawn_capture_moves(self,location: tuple[int,int], capture_dir: list[tuple[int,int]] ,white_turn:bool) -> list[tuple[int,int]]:
            capture_moves = []
            start_x, start_y = location
            for mx,my in capture_dir:
                curr_x = mx + start_x 
                curr_y = my + start_y
                loc = (curr_x,curr_y)
                if self.is_enemy_piece(loc,white_turn):
                    capture_moves.append(loc)
            return capture_moves
                 
    def __get_pawn_forward_moves(self,location: tuple[int,int], moves: list[tuple[int,int]] ,white_turn:bool) -> list[tuple[int,int]]:
            valid_moves = []
            start_x, start_y = location
            for mx, my in moves:
                curr_x = mx + start_x 
                curr_y = my + start_y
                loc = (curr_x,curr_y)
                if self.is_empty_square(loc):
                    valid_moves.append(loc)
            return valid_moves

'''
                

    
    

    
    
    

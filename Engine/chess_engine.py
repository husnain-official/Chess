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
        self.white_to_move = True
        self.move_log = []
        self.move_system = Move(self.game_state) # move_system is a part of Engine



'''
Responsibilities:
1. Move pieces in memory    
2. Check if move being made is valid or not     
3. Check for exceptions like pawn promo or en passant
Notes:
- The co-ordinates for the game_state uses format: x -> row, y -> col   |   eg: [2][0] means 3rd row, 1st column
'''
class Move:
    def __init__(self, board_state: list[list[str]]):
        self.board_state = board_state
        self.valid_moves = []
        self.captures_possible = []

    # --- Called by Game-manager ---
    # To move the piece in memory 
    def move_piece(
        self,
        start_sq : tuple[int,int],
        target_sq: tuple[int,int],
        white_to_move: bool) -> bool:
        # To reach here, means a piece is selected and new click is here
        start_row, start_col = start_sq
        target_row, target_col = target_sq
        piece_to_move = self.board_state[start_row][start_col]
        # Check:1   Check if its the white/blacks turn to move.
        if white_to_move and piece_to_move[0] == 'b':
            return False
        if not white_to_move and piece_to_move[0] == 'w':
            return False
        # Check:2   Check if move is valid      -> This assumes that get_move_suggestion is called when the piece is selected.
        # self.valid_moves = self.get_move_suggestions(start_sq,white_to_move)  -> uncomment this when making the chess bot 
        if target_sq not in self.valid_moves:
            return False
        # Change the Memory Accordingly
        self.board_state[target_row][target_col] = piece_to_move
        self.board_state[start_row][start_col] = ".."
        # Finally change the to_move_option
        print(white_to_move)
        return True
    # To get a list of all the possible moves, for piece at start_sq
    def get_move_suggestions(
        self,
        start_sq: tuple[int,int],
        white_to_move:bool) -> list[tuple[int,int]]:
        moves = [] 
        piece = self.get_selected_piece(start_sq) 
        if piece == "..":
            return []
        piece_type = piece[1] # Extracts 'R', 'B', 'N', 'Q', 'K', or 'p'
        if piece_type == "R":
            moves = self.generate_rook_valid_moves(start_sq, white_to_move)
        elif piece_type == "B":
            moves = self.generate_bishop_valid_moves(start_sq, white_to_move)
        elif piece_type == "N":
            moves = self.generate_knight_valid_moves(start_sq, white_to_move)
        elif piece_type == "Q":
            moves = self.generate_queen_valid_moves(start_sq, white_to_move)
        elif piece_type == "K":
            moves = self.generate_king_valid_moves(start_sq, white_to_move)
        elif piece_type == "p":
            moves = self.generate_pawn_valid_moves(start_sq, white_to_move)
        # print(f"moves: {moves}")
        self.valid_moves = moves
        return moves
    # To update game_state, following a pawn promotion
    def execute_promotion(self,start_sq:tuple[int,int],target_sq:tuple[int,int],piece:str,white_to_move:bool):
        if target_sq not in self.valid_moves:
            return False
        start_row,start_col = start_sq
        target_row,target_col = target_sq
        self.board_state[target_row][target_col] = piece
        self.board_state[start_row][start_col] = ".."

    # --- Helpers ---
    # To check if the selection of a square is valid or not.
    def is_empty_square(self, target_sq: tuple[int,int]) -> bool:
        assert target_sq, "Empty tuple passed to is_empty_square()"
        row,col = target_sq
        if not (0 <= row <= 7 and 0 <= col <= 7):
            raise ValueError(f"Coordinates {target_sq} are out of board bounds.")
        return self.board_state[row][col] == ".."
    # To get the piece at the selected square
    def get_selected_piece(self, target_sq: tuple[int,int]) -> str:
        assert target_sq, "Empty tuple passed to get_selected_piece()"
        row,col = target_sq
        if not (0 <= row <= 7 and 0 <= col <= 7):
            raise ValueError(f"Coordinates {target_sq} are out of board bounds.")
        return self.board_state[row][col]
    # To verify if the piece at loc is of opposite color or not
    def is_enemy_piece(self, target_sq: tuple[int, int], white_to_move: bool) -> bool:
        piece = self.get_selected_piece(target_sq)
        if not piece or piece == "..": 
            return False
        if white_to_move:
            return 'b' in piece
        else:
            return 'w' in piece
    # To verify if the move is allowed as a pawn promotion
    def is_pawn_promotion(self,
        start_sq:tuple[int,int], 
        target_sq:tuple[int,int], 
        white_to_move:bool) -> bool:
        # Check-01, is a pawn selected ? 
        if 'p' not in  self.get_selected_piece(start_sq):
            return False
        target_row ,target_col  = target_sq 
        return target_row == 7 or target_row == 0          
    # To change the move color
        
        

    # To get a list of valid moves of sliding pieces(Queen, Rook, Bishop)
    def get_sliding_moves(self, 
        start_sq:    tuple[int,int], 
        directions:  list[tuple[int,int]], 
        white_to_move:bool) -> list[tuple[int,int]]:
        # Declare variables
        valid_moves = []
        captures_possible = []
        start_x, start_y = start_sq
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
                    if self.is_enemy_piece(loc,white_to_move):      # if a piece(enemy)
                        valid_moves.append(loc)
                        captures_possible.append(loc)
                    break
                curr_x += dx
                curr_y += dy
        # print(f"Valid moves are: \n{valid_moves}" )
        # print(f"Captures are: \n{captures_possible}" )
        return valid_moves
    
    

    # --- Valid moves generation ---
    # Rook the TANK
    def generate_rook_valid_moves(self, start_sq: tuple[int,int], white_to_move:bool) -> list[tuple[int,int]]:
        directions = [(1,0),(-1,0),(0,1),(0,-1)]
        valid_moves  = self.get_sliding_moves(start_sq, directions,white_to_move)
        # captures_possible = []
        return valid_moves
    # Bishop the GOAT
    def generate_bishop_valid_moves(self, start_sq: tuple[int,int],white_to_move:bool) -> list[tuple[int,int]]:
        directions = [(1,1),(-1,-1),(1,-1),(-1,1)]
        valid_moves  = self.get_sliding_moves(start_sq, directions,white_to_move)
        # captures_possible = []
        return valid_moves
    # Knight the Trickster
    def generate_knight_valid_moves(self, start_sq: tuple[int,int],white_to_move:bool) -> list[tuple[int,int]]:
        moves = [(2,1),(2,-1),(-2,-1),(-2,1),(1,2),(1,-2),(-1,-2),(-1,2)]
        start_x, start_y = start_sq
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
                    if self.is_enemy_piece(loc,white_to_move):
                        valid_moves.append(loc)
                        captures_possible.append(loc)
        # print(f"Valid moves are: \n{valid_moves}" )
        # print(f"Captures are: \n{captures_possible}" )
        return valid_moves
    # Queen the MVP
    def generate_queen_valid_moves(self, start_sq: tuple[int,int],white_to_move:bool) -> list[tuple[int,int]]:
            # captures_possible = []  # if in future, both are to be returned as tuple then this will be used 
            rook_moves = self.generate_rook_valid_moves(start_sq, white_to_move)
            bishop_moves = self.generate_bishop_valid_moves(start_sq, white_to_move)
            return rook_moves + bishop_moves
    # King (idk, no opinion here)
    def generate_king_valid_moves(self, start_sq: tuple[int,int],white_to_move:bool) -> list[tuple[int,int]]:
        valid_moves = []
        captures_possible = []
        moves = [(-1,0),(1,0),(0,1),(0,-1),(-1,1),(1,-1),(-1,-1),(1,1)]
        start_x, start_y = start_sq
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
                    if self.is_enemy_piece(loc,white_to_move):
                        valid_moves.append(loc)
                        captures_possible.append(loc)
        # print(f"Valid moves are: \n{valid_moves}" )
        # print(f"Captures are: \n{captures_possible}" )
        return valid_moves
    # Pawn the actual 'King'
    def generate_pawn_valid_moves(self, start_sq: tuple[int,int],white_to_move:bool) -> list[tuple[int,int]]:
        valid_moves = []
        capture_moves = []
        start_x, start_y = start_sq
        # Variables for white and black turns
        direction = -1 if white_to_move else 1
        starting_point = 6 if white_to_move else 1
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
                    if self.is_enemy_piece((target_x,target_y),white_to_move):
                        target_loc = (target_x, target_y)
                        valid_moves.append(target_loc)
                        capture_moves.append(target_loc)
                    
                    # Future spots for En Passant hooks can go right here!
        return valid_moves

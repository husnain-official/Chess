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
3. Check for exceptions like pawn promo or en passant or King's safety
4. NOTE: maintaing move_log_system is strictly this class's responsibility.
Notes:
- The co-ordinates for the game_state uses format: x -> row, y -> col   |   eg: [2][0] means 3rd row, 1st column
'''
class Move:
    def __init__(self, board_state: list[list[str]]):
        self.board_state = board_state
        self.valid_moves = []               # pseudo legal, may ignore king's safety.
        self.strictly_legal_moves = []
        self.captures_possible = []
        self.move_log = Move_log_system()
        #
        self.in_check_from = []

    # --- Called by Game-manager ---
    # To move the piece in memory 
    def confirm_move(
        self,
        start_sq : tuple[int,int],
        target_sq: tuple[int,int],
        white_to_move: bool) -> bool:
        # 0. Initilize variables
        start_row, start_col = start_sq
        target_row, target_col = target_sq
        piece_to_move = self.board_state[start_row][start_col]

        # *** Check:01 ***   Check if its the white/blacks turn to move.
        if white_to_move and piece_to_move[0] == 'b':
            return False
        if not white_to_move and piece_to_move[0] == 'w':
            return False

        # print(f"Legal: {self.strictly_legal_moves}")
        #  *** Check:02 ***   Check if move is valid      
        # self.valid_moves = self.get_move_suggestions(start_sq,white_to_move)    # NOTE: The get_move_suggestions is being called twice for each move right now, once when the piece is selected and second for internal
        if target_sq not in self.strictly_legal_moves:
            return False

        # 1. Move the pices in the game_state
        piece_captured =  self.board_state[target_row][target_col] 
        self.board_state[target_row][target_col] = piece_to_move
        self.board_state[start_row][start_col] = ".."

        # 2. update the move_log
        self.move_log.update_kings_position(target_sq,piece_to_move)
        self.move_log.add_entry(start_sq,target_sq,piece_to_move,piece_captured,"")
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
        legal_moves = self.pseudo_to_strict_legal(start_sq,white_to_move)
        return legal_moves
    # To update game_state, following a pawn promotion
    def execute_promotion(self,start_sq:tuple[int,int],target_sq:tuple[int,int],piece:str,white_to_move:bool):
        if target_sq not in self.valid_moves:
            return False
        start_row,start_col = start_sq
        target_row,target_col = target_sq
        piece_moved = self.board_state[start_row][start_col]
        piece_captured =  self.board_state[target_row][target_col]
        self.board_state[target_row][target_col] = piece
        self.board_state[start_row][start_col] = ".."
        # Finally update the move_log
        self.move_log.add_entry(start_sq,target_sq,piece_moved,piece_captured,piece)
    # To undo the move :)
    def undo_move(self) -> bool:
        output = self.move_log.process_undo()
        if not output:
            return False
        start_sq, end_sq, piece_moved, piece_captured, promoted_to =  output
        start_row, start_col = start_sq
        end_row, end_col = end_sq
        # Step:1 Move the piece at 'end' back to 'start'
        self.board_state[start_row][start_col] = piece_moved
        self.board_state[end_row][end_col] = ".."
        # Step:2 If it was a capture, then re-spawn the captured piece
        if piece_captured != ".." :
            self.board_state[end_row][end_col] = piece_captured
        # Step:3 Update the kings position if changed
        if "K" in piece_moved:
            if "w" in piece_moved:
                self.move_log.white_king = end_sq
            else:
                self.move_log.black_king = end_sq
        # Step:4 Its the manager's responsibility to update the 'white_to_move' bool now.abs
        return True
    # To redo the move :)
    def redo_move(self) -> bool:
        output = self.move_log.process_redo()
        if not output:
            return False
        start_sq, end_sq, piece_moved, piece_captured, promoted_to = output
        start_row, start_col = start_sq
        end_row, end_col = end_sq
        # Step:1 Move the piece 
        self.board_state[end_row][end_col] = promoted_to if promoted_to else piece_moved
        self.board_state[start_row][start_col] = ".."
        # Step:2 Update the kings position if changed
        if "K" in piece_moved:
            if "w" in piece_moved:
                self.move_log.white_king = end_sq
            else:
                self.move_log.black_king = end_sq
        # Step:3 Its the manager's responsibility to update the 'white_to_move' bool now.abs
        return True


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
    
    # --- Internal-Functions ---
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
    #  Takes a list of pseduo legal moves and edits the self.legal_moves into strictly legal moves from it
    def pseudo_to_strict_legal(self, start_sq:tuple[int,int], white_to_move:bool):
        strictly_legal_moves = []
        for target_sq in self.valid_moves:
            #  Make the move 
            captured = self.move(start_sq,target_sq)
            # Now check if the king is still is in check ? 
            if self.king_in_check(white_to_move):
                # Undo the move:
                self.unmove(start_sq,target_sq, captured)
            else:
                strictly_legal_moves.append(target_sq)
                self.unmove(start_sq,target_sq, captured)
        self.strictly_legal_moves = strictly_legal_moves
        return strictly_legal_moves
    '''
    1. Moves a piece and updates log.king 
    2. Will be used by 'psuedo_to_legal' in trying all pseudo moves and only keeping the legal ones
    3. NOTE: Different from self.confirm_move() as it also updates the log.undo_stack
    4. Will return the captured piece which will be used by 'unmove()', right afterwards
    '''
    def move(self,start_sq: tuple[int,int], target_sq:tuple[int,int]) -> str:
        # 0. Make variables
        start_row, start_col = start_sq
        target_row,target_col = target_sq
        piece_to_move = self.board_state[start_row][start_col]
        piece_captured = self.board_state[target_row][target_col]
        # 1. Make move in game-state
        self.board_state[target_row][target_col] = piece_to_move
        self.board_state[start_row][start_col] = ".."
        # 2. Update the respective kings position in the game-log
        self.move_log.update_kings_position(target_sq, piece_to_move)
        return piece_captured
    '''
    1. Removes a move from game-state and also updates log.king 
    2. Will be used by 'psuedo_to_legal' in returning the board_state to original state
    3. NOTE: Different from self.undo() as it also updates the log.undo_stack
    4. NOTE: EXCEPTION: start_sq -> the original square to which we want to return to, target_sq -> square where the piece to be moved is 
    '''
    def unmove(self, start_sq:tuple[int,int], target_sq:tuple[int,int], piece_captured:str = ".."):
        # 0. Make variables
        start_row, start_col = start_sq
        target_row,target_col = target_sq
        piece_to_move = self.board_state[target_row][target_col]
        # 1. Make move in game-state
        self.board_state[start_row][start_col] = piece_to_move
        self.board_state[target_row][target_col] = piece_captured
        # 2. Update the respective kings position in the game-log
        self.move_log.update_kings_position(start_sq, piece_to_move)
    # Verifies if the king is in check or not
    def king_in_check(self, white_to_move: bool):
        prefix = "b" if white_to_move else "w"
        kings_sq = self.move_log.white_king if white_to_move else self.move_log.black_king
        # Check-01
        if not kings_sq:
            return 
        # Step-0
        row,col = kings_sq
        self.in_check_from.clear()
        #  Step-01   -> Knights
        check = prefix + "N"
        kinght_squares = self.generate_knight_valid_moves(kings_sq, white_to_move)
        self.get_creating_check_squares(kinght_squares,check)
        #  Step-02  ->  Bishop
        check = prefix + "B"
        bishop_pieces = self.generate_bishop_valid_moves(kings_sq, white_to_move)
        self.get_creating_check_squares(bishop_pieces,check)
        # Step-03   ->  Rook
        check = prefix + "R"
        rook_pieces = self.generate_rook_valid_moves(kings_sq, white_to_move)
        self.get_creating_check_squares(rook_pieces,check)
        # Step-04   ->  Queen
        check = prefix + "Q"
        queen_pieces = self.generate_queen_valid_moves(kings_sq, white_to_move)
        self.get_creating_check_squares(queen_pieces,check)
        # Step-05   ->  King
        check = prefix + "K"
        king_pieces = self.generate_king_valid_moves(kings_sq, white_to_move)
        self.get_creating_check_squares(king_pieces,check)
        # Step-06   ->  Pawn
        check = prefix + "p"
        pawn_pieces = self.generate_pawn_valid_moves(kings_sq, white_to_move)
        self.get_creating_check_squares(pawn_pieces,check)
        return len(self.in_check_from) > 0
    # To get a list of squares from where the king is in attack from, 'used by king_in_check()'
    def get_creating_check_squares(self, squares_to_check:list[tuple[int,int]], piece_being_searched: str):
        if not squares_to_check:
            return
        else:
            for _row,_col in squares_to_check:
                if piece_being_searched == self.board_state[_row][_col]:
                    self.in_check_from.append((_row,_col))

    # --- Pseudo-valid moves generation ---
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
        

'''
Responsibilities:
1. At each move: store that moves details in a list/log
2. Undo-Moves/Redo-Moves
3. NOTE: updating white_to_move is the responsibility of the manager, this class will not be touching it.
4. NOTE: move_log_system should just maintain the logs, the actual moving will be done by the move_system
5. NOTE: A move_system contains a move_log_system. 
6. NOTE: Move_log is a internal class -> meaning it is completely hidden to outside and only to be used by move_system
'''
from dataclasses import  dataclass
import copy
@dataclass
class Move_log_entry:
    start_sq   :tuple[int,int]     # Square form where piece moved
    end_sq     :tuple[int,int]     # Square to the piece moved to 
    piece_moved:str                # The piece that moved from start to end
    captured   :str                # The piece previously at end_sq
    promoted_to:str = ""           # The piece the piece_moved got promoted into
class Move_log_system:
    def __init__(self):
        self.undo_stack = []       # Everytime a move is made, it is stored in this 
        self.redo_stack = []       # After every undo the popped entry is pushed into here  
        self.white_king = (7,4)    # For the king's safety function, we need to know the kings position at all time
        self.black_king = (0,4)    # I want to remove this hard-coded values, but how can i do  that ? 

    # To add the latest move to the log
    def add_entry(self, start:tuple[int,int], end:tuple[int,int], moved:str, captured:str, promoted_to:str):
        # Add the new entry in undo_stack
        entry = Move_log_entry(start,end,moved,captured,promoted_to)
        self.undo_stack.append(entry)
        # All new moves clear the redo_stack. [ Branching-Rule ]
        self.redo_stack.clear()

    # ---- Function to provide information for move_system(to update game_state) ----
    # Processes the undo request.
    # Returns: (start_sq, end_sq,piece_moved, captured, promoted_to) OR None if stack is empty
    def process_undo(self) -> tuple[tuple[int, int], tuple[int, int], str, str, str] | None:
        # Check-01
        if not self.undo_stack:
            return None
        # 1. Extract the data to use
        entry = self.undo_stack.pop()
        # 2. Save it for future use
        self.redo_stack.append(entry)
        # 3. Return data
        return (entry.start_sq, entry.end_sq, entry.piece_moved, entry.captured, entry.promoted_to)
    # Process the redo request.
    # Returns: (start_sq, end_sq,piece_moved, captured, promoted_to) OR None if stack is empty
    def process_redo(self) -> tuple[tuple[int, int], tuple[int, int], str, str, str] | None:
        if not self.redo_stack:
            return None
        # Extract info
        entry = self.redo_stack.pop()
        # Push it back into the active history i.e self.undo_stack
        self.undo_stack.append(entry)
        # Return the data to update game-state
        return (entry.start_sq, entry.end_sq, entry.piece_moved,entry.captured, entry.promoted_to)
    # Stores the updated king's position
    def update_kings_position(self, location:tuple[int,int],piece:str):
        row,col = location
        if "K" in piece:
            if 'b' in piece:
                self.black_king = location
            elif 'w' in piece:
                self.white_king = location

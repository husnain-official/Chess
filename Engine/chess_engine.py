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
        self.board_state = board_state      # pieces in memory
        self.valid_moves = []               # pseudo legal, may ignore king's safety.
        self.strictly_legal_moves = []      # legal-moves, all rules followed
        self.captures_possible = []         # Enemy's piece under attack
        self.move_log = Move_log_system()   # The log-management-system's instance
        self.in_check_from = []             # Pieces from which king is in direct attack

    # --- Called by Game-manager ---
    '''
        FLOW:   |   Called by Manager 
        Use:    |   Recives a move, checks if it follows all rules, and accepts/rejects it.
        Calls:  |   1. get_move_suggestions(),  2. move_log.update_kings_position(),    3. move_log.add_entry()
        Returns |   bool -> True if move made successfully, False if move failed.
        '''
    def confirm_move(self,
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

        #  *** Check:02 ***   Check if move is valid      
        self.valid_moves = self.get_move_suggestions(start_sq,white_to_move)    # NOTE: The get_move_suggestions is being called twice for each move right now, once when the piece is selected and second for internal
        if target_sq not in self.strictly_legal_moves:
            return False

        # 1. Move the pieces in the game_state
        piece_captured =  self.board_state[target_row][target_col] 
        self.board_state[target_row][target_col] = piece_to_move
        self.board_state[start_row][start_col] = ".."

        # 2. update the move_log
        self.move_log.update_kings_position(target_sq,piece_to_move)
        self.move_log.add_entry(start_sq,target_sq,piece_to_move,piece_captured,"")
        return True

    '''
        FLOW:   |   Called by: 1. Manager,  2. confirm_move()
        Use:    |   Receives start_sq, identifies piece, generates pseudo valid moves, narrows down and returns fully legal moves 
        Calls:  |   1. generate_piece_valid_moves(),  2. pseudo_to_strict_legal()
        Returns |   bool -> True if move made successfully, False if move failed.
        '''
    def get_move_suggestions(self,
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
        self.valid_moves = moves
        legal_moves = self.pseudo_to_strict_legal(start_sq,white_to_move)
        return legal_moves

    '''
        FLOW:01 |   Called by Manager 
        Use:    |   Recives a promotion move, checks if it follows all rules, and accepts/rejects it.
        Calls:  |   1. move_log.add_entry()
        Returns |   bool -> True if promotion made successfully, False if promotion failed.
        '''
    def execute_promotion(self,
        start_sq:tuple[int,int],
        target_sq:tuple[int,int],
        piece:str,
        white_to_move:bool) -> bool:
        # *** Check-01 ***
        if target_sq not in self.strictly_legal_moves:
            return False
        # 1. Update board_state.
        start_row,start_col = start_sq
        target_row,target_col = target_sq
        piece_moved = self.board_state[start_row][start_col]
        piece_captured =  self.board_state[target_row][target_col]
        self.board_state[target_row][target_col] = piece
        self.board_state[start_row][start_col] = ".."
        # 2. Update the move_log 
        self.move_log.add_entry(start_sq,target_sq,piece_moved,piece_captured,piece)

    '''
        FLOW    |   Called by Manager 
        Use:    |   Un-do's the latest move from the board_state
        Calls:  |   1. move_log.process_undo()
        Returns |   bool -> True if undo successful , False if undo fails(when no prior moves exist)
        '''
    def undo_move(self) -> bool:
        # 1. Receive Relevent Info
        output = self.move_log.process_undo()
        # *** Check-01 ***
        if not output:
            return False
        # 2. Initilize into variables
        start_sq, end_sq, piece_moved, piece_captured, promoted_to =  output
        start_row, start_col = start_sq
        end_row, end_col = end_sq
        # 3. Move the piece at 'end' back to 'start'
        self.board_state[start_row][start_col] = piece_moved
        self.board_state[end_row][end_col] = ".."
        # 4. If it was a capture, then re-spawn the captured piece
        if piece_captured != ".." :
            self.board_state[end_row][end_col] = piece_captured
        # 5. Update the kings position if changed
        if "K" in piece_moved:
            if "w" in piece_moved:
                self.move_log.white_king = end_sq
            else:
                self.move_log.black_king = end_sq
        # 6. NOTE: This is matter under thought. Its the manager's responsibility to update the 'white_to_move' bool now.abs
        return True
    
    '''
        FLOW    |   Called by Manager 
        Use:    |   If a move was previously undone, then this re-do's it. 
        Calls:  |   1. move_log.process_undo()
        Returns |   bool -> True if redo successful , False if redo fails(when current board_state is the latest one)
        '''
    def redo_move(self) -> bool:
        # 1. Receive Relevent Info
        output = self.move_log.process_redo()
        # *** Check-01 ***
        if not output:
            return False
        # 2. Initilize into variables
        start_sq, end_sq, piece_moved, piece_captured, promoted_to = output
        start_row, start_col = start_sq
        end_row, end_col = end_sq
        # 3. Move the piece 
        self.board_state[end_row][end_col] = promoted_to if promoted_to else piece_moved
        self.board_state[start_row][start_col] = ".."
        # 4. Update the kings position if changed
        if "K" in piece_moved:
            if "w" in piece_moved:
                self.move_log.white_king = end_sq
            else:
                self.move_log.black_king = end_sq
        # 5. NOTE: This is matter under thought. Its the manager's responsibility to update the 'white_to_move' bool now.abs
        return True


    # --- Helpers ---
    def is_empty_square(self, target_sq: tuple[int,int]) -> bool:
        '''
        @param:  target_sq, The square on the board you want to check is empty or occupied by a piece.
        @return: True if the square is empty, else False
        @error:  ValueError, if target_sq has values outside of [0,7]
        '''
        assert target_sq, "Empty tuple passed to is_empty_square()"
        row,col = target_sq
        if not (0 <= row <= 7 and 0 <= col <= 7):
            raise ValueError(f"Coordinates {target_sq} are out of board bounds.")
        return self.board_state[row][col] == ".."
    #
    def get_selected_piece(self, target_sq: tuple[int,int]) -> str:
        '''
        @param:  target_sq, The square on the board you want to identify by which piece it is occupied by.
        @return: Any valid piece or ".." if it is empty
        @error:  ValueError, if target_sq has values outside of [0,7]
        '''
        assert target_sq, "Empty tuple passed to get_selected_piece()"
        row,col = target_sq
        if not (0 <= row <= 7 and 0 <= col <= 7):
            raise ValueError(f"Coordinates {target_sq} are out of board bounds.")
        return self.board_state[row][col]
    #
    def is_enemy_piece(self, target_sq: tuple[int, int], white_to_move: bool) -> bool:
        '''
        @param:     target_sq,     The square on the board you want to check has an enemy piece of not.
                    white_to_move, A boolean representing if it is white's turn to move or not
        @return:    True   if target_sq has an enemy piece
                    False  if target_sq is empty or is invalid 
        '''
        piece = self.get_selected_piece(target_sq)
        if not piece or piece == "..": 
            return False
        if white_to_move:
            return 'b' in piece
        else:
            return 'w' in piece
    #
    def is_pawn_promotion(self,
        start_sq:tuple[int,int], 
        target_sq:tuple[int,int], 
        white_to_move:bool) -> bool:
        '''
        @param:     start_sq:   the square from where the piece is to be moved
                    target_sq:  the square where the piece moves to 
                    white_to_move: a boolean representing if it is white's turn to move or not
        @return: True if is a pawn promotion, else False
        '''
        # Check-01, is a pawn selected ? 
        if 'p' not in  self.get_selected_piece(start_sq):
            return False
        target_row ,target_col  = target_sq 
        return target_row == 7 or target_row == 0          
    
    # --- Internal-Functions ---
    def get_sliding_moves(self, 
        start_sq:    tuple[int,int], 
        directions:  list[tuple[int,int]], 
        white_to_move:bool) -> list[tuple[int,int]]:
        '''
        @use:       To get a list of pseudo valid moves of sliding pieces(Queen, Rook, Bishop)
        @param:     start_sq,       square where the piece to be moved is
                    directions,     direction-vectors according to which the selected piece moves
                    white_to_move,  A boolean representing if it is white's turn to move or not
        @return:    A list of pseudo-valid moves which that piece can take, king's safety is not confirmed
        '''
        # NOTE: comment captures_possible until it is decided to create their seperate visual on the board from legal_moves
        # Declare variables
        valid_moves = []
        # captures_possible = []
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
                        # captures_possible.append(loc)
                    break
                curr_x += dx
                curr_y += dy
        return valid_moves
    #  
    def pseudo_to_strict_legal(self, start_sq:tuple[int,int], white_to_move:bool) -> list[tuple[int,int]]:
        '''
        @use:           takes a list of pseduo legal moves and edits the self.legal_moves into strictly legal moves from it
        @param:         start_sq:       square with the piece for which the legal moves are being search for 
                        white_to_move:  A boolean representing if it is white's turn to move or not
        @flow:          called by get_move_suggestions()
        @calls:         1. move()   2. unmove()   3. king_in_check()
        @return         a list of valid_squares, which are fully legal
        '''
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
    #
    def move(self,start_sq: tuple[int,int], target_sq:tuple[int,int]) -> str:
        '''
        @use:       used to move a piece in game-state, and update king's pos in game_log, but does not make a enty in move_log.
        @param:     start_sq:   square form where the is piece to be moved
                    target_sq:  square where the piece will be moved to 
        @note:      1. it is expected that after this function call its clean-up function un_move() is also called
                    2. to be noted that, this function does not update the move_log.
        @flow:      called by pseudo_to_strict_legal()
        @calls:     1. move_log.update_kings_position()
        @returns:   piece_captured -> str.  The piece which was captured which is used by the cleanup(un-move) to put it back in board_state
        '''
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
    #
    def unmove(self, start_sq:tuple[int,int], target_sq:tuple[int,int], piece_captured:str = ".."):
        '''
        @use:       Removes a move from game-state and also updates log.king
        @param:     start_sq:   square where the piece will move to
                    target_sq:  the square from where the piece moves from 
        @note:      1. it is expected that after this function call its clean-up function un_move() is also called
                    2. to be noted that, this function does not update the move_log and therby is different form undo_move()
        @flow:      called by pseudo_to_strict_legal()
        @calls:     1. move_log.update_kings_position()
        '''
        # 0. Make variables
        start_row, start_col = start_sq
        target_row,target_col = target_sq
        piece_to_move = self.board_state[target_row][target_col]
        # 1. Make move in game-state
        self.board_state[start_row][start_col] = piece_to_move
        self.board_state[target_row][target_col] = piece_captured
        # 2. Update the respective kings position in the game-log
        self.move_log.update_kings_position(start_sq, piece_to_move)
    #
    def king_in_check(self, white_to_move: bool) -> None | bool:
        '''
        @use:           verifies if the king is in check or not
        @param:         white_to_move:  A boolean representing if it is white's turn to move or not
        @flow:          called by:  pseudo_to_strict_legal()
        @calls:         1. generate_piece_valid_moves(),    2. get_creating_check_squares()
        @returns:       None,   if the king's position in the move_log_system class in uninitillized
                        True,   if king is in check, else   False
        '''
        prefix = "b" if white_to_move else "w"
        kings_sq = self.move_log.white_king if white_to_move else self.move_log.black_king
        # *** Check-01 ***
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
    #
    def get_creating_check_squares(self, squares_to_check:list[tuple[int,int]], piece_being_searched: str):
        '''
        @use:       to get a list of squares from where the king is in attack from 
        @param:     squares_to_check:       list of pseudo-legal-moves
                    piece_being_searched:   piece which found at these squares will give a check.
        @flow:      called by:     used by king_in_check()
        @returns:   None:   if square_to_check is empty, which is not possible
        '''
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
3. NOTE: updating white_to_move is the responsibility of the manager or move_system, this class will not be touching it.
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
        self.black_king = (0,4)    # Remove this hard-codded values later on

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

    # ---- Helpers ----
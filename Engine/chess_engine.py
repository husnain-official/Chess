from enum import Enum, auto
class Game_status(Enum):
    ONGOING = auto()
    WHITE_WINS = auto()
    BLACK_WINS = auto()
    STALEMATE = auto()
    DRAW_BY_REPETITION = auto() 
    DRAW_50_MOVE = auto()
    DRAW_INSUFFICIENT_MATERIAL = auto()

from dataclasses import  dataclass
@dataclass
class Move:
    """
    @class Move
    @brief Represents a single chess move and its associated metadata.
    """
    # Required Fi2lds 
    start_sq:       tuple[int,int]
    piece_moved:    str
    # Optional positional fields
    end_sq:         tuple[int,int] | None = None
    piece_captured: str = ".."
    # Flags and defaults
    is_enpassant:   bool = False      
    promoted_to:    str = ".."        
    castle_side:    str | None = None

# ----------------------------------------  Data-Tables  ----------------------------------------
CASTLE_ROOK_SQUARES = {
    "wK": ((7,7),(7,5)), "wQ": ((7,0),(7,3)),
    "bK": ((0,7),(0,5)), "bQ": ((0,0),(0,3)),
    }
PIECE_WEIGHTS = {
    "Q": 900, "R": 500, "B": 300,
    "N": 300, "p": 100
}

# ----------------------------------------  Logic  ----------------------------------------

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
        self.game_status = Game_status.ONGOING
        self.white_to_move = True
        # for Move_validator usage:
        self.white_king = (7,4)     # For the king's safety function, we need to know the kings position at all time
        self.black_king = (0,4)     # Remove this hard-codded values later on
        self.white_king_side_rights = True
        self.white_queen_side_rights = True
        self.black_king_side_rights = True
        self.black_queen_side_rights = True
        # evaluation
        self.starting_material = 3900
        self.white_material = 3900
        self.black_material = 3900
        # sub-systems
        self.logs = Move_log_system()
        self.rules = Move_validator(self.game_state, self.logs) # move_system is a part of Engine

    # ---- Updating-The-Board-State ----
    '''
        FLOW:   |   Called by Manager 
        Use:    |   Recives a move, checks if it follows all rules, and accepts/rejects it.
        Calls:  |   1. rules.get_move_suggestions(),  2. logs.update_kings_position(),    3. logs.add_entry()
        Returns |   bool -> True if move made successfully, False if move failed.
        '''
    def confirm_move(self,
        start_sq : tuple[int,int],
        target_sq: tuple[int,int]) -> bool:
        # 0. Initilize variables
        start_row, start_col = start_sq
        target_row, target_col = target_sq
        piece_to_move = self.game_state[start_row][start_col]
        piece_captured =  self.game_state[target_row][target_col] 
        en_passant = False

        # *** Check:01 ***   Check if its the white/blacks turn to move.
        if self.white_to_move and piece_to_move[0] == 'b':
            return False
        if not self.white_to_move and piece_to_move[0] == 'w':
            return False

        #  *** Check:02 ***     Is the current move an en-pasant ? 
        is_pawn = "p" in piece_to_move
        is_diagonal = start_col != target_col
        if is_pawn and is_diagonal and self.game_state[target_row][target_col] == "..":
            en_passant = True

        #  *** Check:03 ***     Is castling rights avaliable ? 
        if self.white_to_move:
            check_castling = self.white_king_side_rights or self.white_queen_side_rights
        else:
            check_castling = self.black_king_side_rights or self.black_queen_side_rights
        
        #  *** Check:04 ***   Check if move is legal     
        current_king = self.current_kings_position() 
        valid_moves =  self.rules.get_move_suggestions(start_sq,current_king,self.white_to_move, check_castling=check_castling)
        # NOTE: The get_move_suggestions is being called twice for each move right now, once when the piece is selected and second for internal
        if target_sq not in valid_moves:
            return False


        # 1. Move the pieces in the game_state
        piece_captured =  self.game_state[target_row][target_col] 
        self.game_state[target_row][target_col] = piece_to_move
        self.game_state[start_row][start_col] = ".."

        #  *** Check:05 ***    Clean-up if it was an en-passant
        if en_passant:
            piece_captured = self.game_state[start_row][target_col]   
            self.game_state[start_row][target_col] = ".."   # Remove the "captured" pawn
        
        #  *** Check-06 ***     Clean-up if it was a castling
        castled = ""
        if "K" in piece_to_move and abs(start_col - target_col) == 2:
            rook_start_col, rook_end_col = None, None
            if target_col > start_col:      # king-side
                rook_start_col, rook_end_col = start_col + 3, start_col + 1
            else:                            # queen-side
                rook_start_col, rook_end_col = start_col - 4, start_col - 1
            rook = self.game_state[start_row][rook_start_col]
            self.game_state[start_row][rook_end_col] = rook
            self.game_state[start_row][rook_start_col] = ".."
            castled = piece_to_move[0] + ("K" if target_col > start_col else "Q")


        # 2. update the move_log
        revoked = self.rights_revoked_by(start_sq,piece_to_move,target_sq,piece_captured)
        for right in revoked:
            setattr(self, right + "_rights", False)
        self.update_kings_position(target_sq,piece_to_move)
        self.logs.add_entry(start_sq,target_sq,piece_to_move,piece_captured,"", en_passant, revoked,castled)

        # 3. update the material score
        self.update_material(piece_captured)
        # NOTE: Updating white_to_move is solely the Engine's responsibility
        self.white_to_move = not(self.white_to_move)  # will change only at the end
        return True
    
    '''
        FLOW:01 |   Called by Manager 
        Use:    |   Recives a promotion move, checks if it follows all rules, and accepts/rejects it.
        Calls:  |   1. logs.add_entry()
        Returns |   bool -> True if promotion made successfully, False if promotion failed.
        '''
    def execute_promotion(self,
        start_sq:tuple[int,int],
        target_sq:tuple[int,int],
        piece:str) -> bool:
        # *** Check-01 ***
        if target_sq not in self.rules.strictly_legal_moves:
            return False
        # 1. Update game_state.
        start_row,start_col = start_sq
        target_row,target_col = target_sq
        piece_moved = self.game_state[start_row][start_col]
        piece_captured =  self.game_state[target_row][target_col]
        self.game_state[target_row][target_col] = piece
        self.game_state[start_row][start_col] = ".."
        # 2. Update the move_log 
        self.logs.add_entry(start_sq,target_sq,piece_moved,piece_captured,piece)
        # 3. update the material score
        self.update_material(piece,True)
        # 4. NOTE: Updating white_to_move is solely the Engine's responsibility
        self.white_to_move = not(self.white_to_move)  # will change only at the end

    '''
        FLOW    |   Called by Manager 
        Use:    |   Un-do's the latest move from the board_state
        Calls:  |   1. logs.process_undo()
        Returns |   bool -> True if undo successful , False if undo fails(when no prior moves exist)
        '''
    def undo_move(self) -> bool:
        # 1. Receive Relevent Info
        output = self.logs.process_undo()
        # *** Check-01 ***
        if not output:
            return False
        # 2. Initilize into variables
        start_sq, end_sq, piece_moved, piece_captured, promoted_to,en_passant, revoked_rights, castled =  output
        start_row, start_col = start_sq
        end_row, end_col = end_sq
        # 3. Restore what this move took away
        for right in revoked_rights:
            setattr(self, right + "_rights", True)
        # 4. Move the piece at 'end' back to 'start'
        self.game_state[start_row][start_col] = piece_moved
        self.game_state[end_row][end_col] = ".."
        # 5. If it was a capture, then re-spawn the captured piece
        if piece_captured != ".." :
            if en_passant:
                self.game_state[start_row][end_col] = piece_captured
            else:
                self.game_state[end_row][end_col] = piece_captured
        # 6. If it was a castling
        if castled:
            r_start, r_end = CASTLE_ROOK_SQUARES[castled]
            self.game_state[r_start[0]][r_start[1]] = self.game_state[r_end[0]][r_end[1]]
            self.game_state[r_end[0]][r_end[1]] = ".." 
        # 7. Update the kings position if changed
        if "K" in piece_moved:
            if "w" in piece_moved:
                self.white_king = end_sq
            else:
                self.black_king = end_sq
        # 8. update the material score
        self.update_material(piece_captured,True)
        # 9. NOTE: Updating white_to_move is solely the Engine's responsibility
        self.white_to_move = not(self.white_to_move)  # will change only at the end
        return True

    '''
        FLOW    |   Called by Manager 
        Use:    |   If a move was previously undone, then this re-do's it. 
        Calls:  |   1. logs.process_undo()
        Returns |   bool -> True if redo successful , False if redo fails(when current board_state is the latest one)
        '''
    def redo_move(self) -> bool:
        # 1. Receive Relevent Info
        output = self.logs.process_redo()
        # *** Check-01 ***
        if not output:
            return False
        # 2. Initilize into variables
        start_sq, end_sq, piece_moved, piece_captured, promoted_to, en_passant, revoked_rights,castled = output
        start_row, start_col = start_sq
        end_row, end_col = end_sq
        # 3. reapply what this move took away
        for right in revoked_rights:
            setattr(self, right + "_rights", False)
        # 4. Move the piece 
        self.game_state[end_row][end_col] = promoted_to if promoted_to else piece_moved
        self.game_state[start_row][start_col] = ".."
        if en_passant:
            self.game_state[start_row][end_col] = ".."
        # 5. Redo the castling:
        if castled:
            r_start, r_end = CASTLE_ROOK_SQUARES[castled]
            self.game_state[r_end[0]][r_end[1]] =  self.game_state[r_start[0]][r_start[1]]
            self.game_state[r_start[0]][r_start[1]] = ".."
        # 6. Update the kings position if changed
        if "K" in piece_moved:
            if "w" in piece_moved:
                self.white_king = end_sq
            else:
                self.black_king = end_sq
        # 7. update the material score
        self.update_material(piece_captured)
        # 8. NOTE: Updating white_to_move is solely the Engine's responsibility
        self.white_to_move = not(self.white_to_move)  # will change only at the end
        return True

    # ---- Helpers ----
    # Stores the updated king's position
    def update_kings_position(self, location:tuple[int,int],piece:str):
        if "K" in piece:
            if 'b' in piece:
                self.black_king = location
            elif 'w' in piece:
                self.white_king = location
    # To get the kings position which can move in this turn
    def current_kings_position(self) -> tuple[int,int]:
        if self.white_to_move:
            return self.white_king
        else:
            return self.black_king
    # To predict if the color has a valid move to play or not
    def has_any_legal_moves(self) -> bool:
        own_color = "w" if self.white_to_move else "b"
        kings_pos = self.current_kings_position()
        for row in range(8):
            for col in range(8):
                piece = self.game_state[row][col]
                if piece == ".." or piece[0] != own_color:
                    continue
                start_sq = (row, col)
                legal_moves = self.rules.get_move_suggestions(start_sq, kings_pos, self.white_to_move, True)
                if legal_moves:
                    return True
        return False
    # To update the game_status
    def evaluate_game_status(self):
        # Checkmate/Stalemate
        if not self.has_any_legal_moves():
            king_sq = self.current_kings_position()
            in_check = self.rules.king_in_check(self.white_to_move, king_sq)
            if in_check:
                self.game_status =  Game_status.BLACK_WINS if self.white_to_move else Game_status.WHITE_WINS
                return self.game_status
            # Here other states will come later on, like Stale-Mate, Draw by insufficient/50
            self.game_status = Game_status.STALEMATE
            return self.game_status
        # Draw by 50 moves
        count = self.logs.moves_since_last_capture 
        if count >= 100:
            self.game_status = Game_status.DRAW_50_MOVE
            return self.game_status
        self.game_status =  Game_status.ONGOING
        return self.game_status
    # To update the pieces which have moved i.e update the castling rights
    def rights_revoked_by(self, start_sq:tuple[int,int], piece_to_move:str, target_sq:tuple[int,int], piece_captured:str):
        revoked = []
        # White-pieces
        if piece_to_move == "wK" and start_sq == (7,4):
            revoked += ["white_king_side", "white_queen_side"]
        elif piece_to_move == "wR" and start_sq == (7,7):
            revoked.append("white_king_side")
        elif piece_to_move == "wR" and start_sq == (7,0):
            revoked.append("white_queen_side")
        # Black-pieces
        if piece_to_move == "bK" and start_sq == (0,4):
            revoked += ["black_king_side", "black_queen_side"]
        elif piece_to_move == "bR" and start_sq == (0,7):
            revoked.append("black_king_side")
        elif piece_to_move == "bR" and start_sq == (0,0):
            revoked.append("black_queen_side")
        # Captures:
        if piece_captured == "wR" and target_sq == (7,7): revoked.append("white_king_side")
        if piece_captured == "wR" and target_sq == (7,0): revoked.append("white_queen_side")
        if piece_captured == "bR" and target_sq == (0,7): revoked.append("black_king_side")
        if piece_captured == "bR" and target_sq == (0,0): revoked.append("black_queen_side")
        # Return
        return tuple(r for r in revoked if getattr(self, r + "_rights"))  # only ones still True
    # To update the material/score as game continues
    def update_material(self,piece:str, promotion_or_undo:bool=False):
        '''
        @param:         piece:      piece_captured for normal captures
                                    piece_promoted_to for promotions
                        promotion:  True, if this move is a promotion or a undo, else False
        '''
        if piece == "..":
            return
        piece = piece[1]
        material_value = PIECE_WEIGHTS[piece]
        #   1. If its a promotion or a undo
        if promotion_or_undo:
            if self.white_to_move:
                self.white_material += material_value
            else:
                self.black_material += material_value
            color = "white" if self.white_to_move else "Black"
            print(f"Gained by {color}: {piece}:{material_value}")
            return
        
        #   2. If its a normal capture
        if self.white_to_move:
            self.black_material -= material_value
        else:
            self.white_material -= material_value
        color = "Black" if self.white_to_move else "White"
        print(f"Lost by {color}: {piece}:{material_value}")

'''
Responsibilities:
1. Move pieces in memory    
2. Check if move being made is valid or not     
3. Check for exceptions like pawn promo or en passant or King's safety
4. NOTE: maintaing move_log_system is strictly this class's responsibility.
Notes:
- The co-ordinates for the game_state uses format: x -> row, y -> col   |   eg: [2][0] means 3rd row, 1st column
'''
class Move_validator:
    def __init__(self, board_state: list[list[str]], move_log):
        self.board_state = board_state      # pieces in memory
        self.valid_moves = []               # pseudo legal, may ignore king's safety.
        self.strictly_legal_moves = []      # legal-moves, all rules followed
        self.captures_possible = []         # Enemy's piece under attack
        self.move_log = move_log            # The log-management-system's instance
        self.in_check_from = []             # Pieces from which king is in direct attack        
    # ---- Called by Game-manager ----
    '''
        FLOW:   |   Called by: 1. Manager,  2. confirm_move()
        Use:    |   Receives start_sq, identifies piece, generates pseudo valid moves, narrows down and returns fully legal moves 
        Calls:  |   1. generate_piece_valid_moves(),  2. pseudo_to_strict_legal()
        Returns |   bool -> True if move made successfully, False if move failed.
        '''
    def get_move_suggestions(self,
        start_sq: tuple[int,int],
        kings_positon:tuple[int,int],
        white_to_move:bool,
        stop_early: bool = False,
        check_castling=False,
        end_sq:tuple[int,int]=()) -> list[Move]:

        moves:list[Move] = []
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
            moves = self.generate_king_valid_moves(start_sq, white_to_move,check_castling)
        elif piece_type == "p":
            # For-En-passant logic first we call the last move's data here and pass it to generate_pawn_moves()
            last_move = self.move_log.get_last_move_for_enpassant(start_sq[0])
            moves = self.generate_pawn_valid_moves(start_sq, white_to_move, last_move)
        self.valid_moves = moves
        legal_moves = self.pseudo_to_strict_legal(start_sq,kings_positon,white_to_move,stop_early)

        return legal_moves

    # ---- Helpers ----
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
    # 
    def is_check_mate(self) -> bool:
        return len(self.strictly_legal_moves) == 0

    # --- Internal-Functions ---
    def get_sliding_moves(self, 
        start_sq:    tuple[int,int], 
        directions:  list[tuple[int,int]], 
        white_to_move:bool) -> list[Move]:
        """
        @brief Generates pseudo-legal moves for sliding pieces (Queen, Rook, Bishop) along given vectors.
        
        @param start_sq       The (x, y) coordinates of the moving piece.
        @param directions     A list of (dx, dy) directional vectors the piece can travel along.
        @param white_to_move  True if it is White's turn, False otherwise.
        
        @return A list of Move objects representing pseudo-legal moves (king safety ignored).

        @calls 
        - self.get_selected_piece()
        - self.is_empty_square()
        - self.is_enemy_piece()
        """
        # Declare variables
        valid_moves: list[Move] = []
        start_x, start_y = start_sq
        piece_moving = self.get_selected_piece(start_sq)
        # For all directions 
        for dx, dy in directions:
            curr_x = dx + start_x
            curr_y = dy + start_y
            # Slide in the current direction until hitting the edge of the board
            while 0 <= curr_x < 8 and 0 <= curr_y < 8:
                loc = (curr_x,curr_y) 
                if self.is_empty_square(loc):       
                    # Square is empty: Add move and continue sliding
                    valid_moves.append(Move(start_sq=start_sq, end_sq=loc, piece_moved=piece_moving))
                else:                               
                    # Square is occupied: Check if it's an enemy piece
                    if self.is_enemy_piece(loc,white_to_move):      # if a piece(enemy)
                        captured_piece = self.get_selected_piece(loc)
                        valid_moves.append(Move(start_sq=start_sq, end_sq=loc, piece_moved=piece_moving, piece_captured=captured_piece))
                    # Break the while loop; a piece blocks further sliding in this direction
                    break
                # Move to the next square in this vector
                curr_x += dx
                curr_y += dy
        return valid_moves
    #  
    def pseudo_to_strict_legal(self,
        start_sq:tuple[int,int],
        kings_positon:tuple[int,int],
        white_to_move:bool,
        pseudo_valid_moves:list[Move] =[],
        stop_early: bool = False) -> list[tuple[int,int]]:
        '''
        @use:           takes a list of pseduo legal moves and edits the self.legal_moves into strictly legal moves from it
        @param:         start_sq:       square with the piece for which the legal moves are being search for 
                        kings_positon:  If white_to_move is true then the white king's position, else the black's.
                        white_to_move:  A boolean representing if it is white's turn to move or not
        @flow:          called by get_move_suggestions()
        @calls:         1. move()   2. unmove()   3. king_in_check()
        @return         a list of valid_squares, which are fully legal
        '''
        strictly_legal_moves:list[Move] = []
        for target_sq in self.valid_moves:
            #  Make the move 
            captured = self.move(start_sq,target_sq)

            # Determine the king's location for this simulation
            piece_moved = self.board_state[target_sq[0]][target_sq[1]]
            current_king_sq = target_sq if "K" in piece_moved else kings_positon
            
            # Now check if the king is still is in check ? 
            if self.king_in_check(white_to_move,current_king_sq): 
                self.unmove(start_sq,target_sq, captured)
            else:
                strictly_legal_moves.append(target_sq)
                self.unmove(start_sq,target_sq, captured)
                # *** Check-01 ***  Is this for the min-max algorithm ?
                if stop_early:
                    self.strictly_legal_moves = strictly_legal_moves
                    return strictly_legal_moves
            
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
        # 2. For En-pasant simulation
        if piece_to_move[1] == "p" and start_col != target_col and piece_captured == "..":
            piece_captured = self.board_state[start_row][target_col]
            self.board_state[start_row][target_col] = ".."
            return piece_captured + "_enpassant"
        # 3. For Castling simulation
        elif piece_to_move[1] == "K" and abs(start_col - target_col) == 2:
            side = piece_to_move[0] + ("K" if target_col > start_col else "Q")
            r_start, r_end = CASTLE_ROOK_SQUARES[side]
            self.board_state[r_end[0]][r_end[1]] = self.board_state[r_start[0]][r_start[1]]
            self.board_state[r_start[0]][r_start[1]] = ".." 
            return piece_captured + "_castled:" + side 
        # 4. 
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
        '''
        # 0. Make variables
        start_row, start_col = start_sq
        target_row,target_col = target_sq
        piece_to_move = self.board_state[target_row][target_col]
        # 1. Check if the last move was an enpassant or not 
        if "_enpassant" in piece_captured:
            real_piece_captured = piece_captured.replace("_enpassant","")
            self.board_state[start_row][target_col] = real_piece_captured
            self.board_state[target_row][target_col] = ".." 
        # 2. Check for castling:
        elif "_castled:" in piece_captured:
            side = piece_captured.split(":")[1]
            r_start,r_end = CASTLE_ROOK_SQUARES[side]
            self.board_state[r_start[0]][r_start[1]] = self.board_state[r_end[0]][r_end[1]]
            self.board_state[r_end[0]][r_end[1]] = ".."
            self.board_state[target_row][target_col] = ".." 
            piece_captured = piece_captured.split("_castled:")[0]
        # 3. If simple move
        else:
            self.board_state[target_row][target_col] = piece_captured
        self.board_state[start_row][start_col] = piece_to_move
    #
    def king_in_check(self, white_to_move: bool, kings_positon: tuple[int,int], last_move: tuple[int,int] | None = None) -> None | bool:
        '''
        @use:           verifies if the king is in check or not
        @param:         white_to_move:  A boolean representing if it is white's turn to move or not
                        kings_positon:  If white_to_move is true then the white king's position, else the black's.
                        last_move:      The last move's start and end tuple from the logs, for en-passant checking
        @flow:          called by:  pseudo_to_strict_legal()
        @calls:         1. generate_piece_valid_moves(),    2. get_creating_check_squares()
        @returns:       None,   if the king's position in the move_log_system class in uninitillized
                        True,   if king is in check, else   False
        '''
        # Step-0
        prefix = "b" if white_to_move else "w"
        kings_sq = kings_positon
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
        king_pieces = self.generate_king_valid_moves(kings_sq, white_to_move,False)
        self.get_creating_check_squares(king_pieces,check)
        # Step-06   ->  Pawn
        check = prefix + "p"
        pawn_pieces = self.generate_pawn_valid_moves(kings_sq, white_to_move,last_move)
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
    def generate_rook_valid_moves(self, start_sq: tuple[int,int], white_to_move:bool) -> list[Move]:
        """
        @brief Calculates all pseudo-legal orthogonal moves for a rook.
    
        @details Rooks can slide any number of unobstructed squares horizontally or vertically. 
                 This method sets the 4 orthogonal directional vectors (up, down, left, right) 
                 and delegates the ray-casting logic to a shared sliding helper.
             
        @param start_sq Tuple (x, y) representing the rook's current square.
        @param white_to_move True if it is White's turn, False for Black.
    
        @return A list of Move objects for all valid rook slides and captures.
    
        @calls self.get_sliding_moves
        """
        directions = [(1,0),(-1,0),(0,1),(0,-1)]
        valid_moves  = self.get_sliding_moves(start_sq, directions,white_to_move)
        return valid_moves
    # Bishop the GOAT
    def generate_bishop_valid_moves(self, start_sq: tuple[int,int],white_to_move:bool) -> list[Move]:
        """
        @brief Calculates all pseudo-legal diagonal moves for a bishop.
    
        @details Bishops can slide any number of unobstructed squares diagonally. 
                 This method defines the 4 diagonal vectors and delegates the 
                 ray-casting and collision detection to the sliding piece helper.
             
        @param start_sq Tuple (x, y) representing the bishop's current square.
        @param white_to_move True if it is White's turn, False for Black.
    
        @return A list of Move objects for all valid bishop slides and captures.
    
        @calls self.get_sliding_moves
        """
        directions = [(1,1),(-1,-1),(1,-1),(-1,1)]
        valid_moves  = self.get_sliding_moves(start_sq, directions,white_to_move)
        return valid_moves
    # Knight the Trickster
    def generate_knight_valid_moves(self, start_sq: tuple[int,int],white_to_move:bool) -> list[Move]:
        """
        @brief Calculates all pseudo-legal moves for a knight at a given square.
    
        @details Checks all 8 possible "L-shaped" jump directions. A move is added 
                to the valid list if the destination falls within board limits (0-7) 
                and the target square is either empty or occupied by an enemy piece.
             
        @param start_sq Tuple (x, y) representing the knight's current square.
        @param white_to_move True if it is White's turn, False for Black.
    
        @return A list of Move objects containing metadata for all valid knight jumps (king safety ignored).
    
        @calls self.get_selected_piece
        @calls self.is_empty_square
        @calls self.is_enemy_piece
        @calls Move.__init__ (DataClass constructor)
        """
        moves = [(2,1),(2,-1),(-2,-1),(-2,1),(1,2),(1,-2),(-1,-2),(-1,2)]
        start_x, start_y = start_sq
        valid_moves:list[Move]= []
        piece_moving = self.get_selected_piece(start_sq)
        for mx,my in moves:
            curr_x = start_x + mx
            curr_y = start_y + my
            if 0 <= curr_x < 8 and 0 <= curr_y < 8:
                loc = (curr_x,curr_y)
                if self.is_empty_square(loc):
                    valid_moves.append(Move(start_sq=start_sq, end_sq=loc, piece_moved=piece_moving))
                else:
                    if self.is_enemy_piece(loc,white_to_move):
                        captured_piece = self.get_selected_piece(loc)
                        valid_moves.append(Move(start_sq=start_sq, end_sq=loc, piece_moved=piece_moving, piece_captured=captured_piece))
        return valid_moves
    # Queen the MVP
    def generate_queen_valid_moves(self, start_sq: tuple[int,int],white_to_move:bool) -> list[Move]:
        """
        @brief Calculates all pseudo-legal moves for a queen.
    
        @details The queen's movement is a union of a rook's orthogonal moves and 
                 a bishop's diagonal moves. This method leverages those existing 
                 generators and concatenates their results.
             
        @param start_sq Tuple (x, y) representing the queen's current square.
        @param white_to_move True if it is White's turn, False for Black.
    
        @return A list of Move objects containing all valid orthogonal and diagonal moves.
    
        @calls self.generate_rook_valid_moves
        @calls self.generate_bishop_valid_moves
        """
        rook_moves = self.generate_rook_valid_moves(start_sq, white_to_move)
        bishop_moves = self.generate_bishop_valid_moves(start_sq, white_to_move)
        return rook_moves + bishop_moves
    # King (idk, no opinion here)
    def generate_king_valid_moves(self, start_sq: tuple[int,int],white_to_move:bool,check_castling=False) -> list[Move]:
        """
        @brief Calculates all pseudo-legal moves for the King, including castling.
    
        @details Evaluates the 8 adjacent squares for standard movement and captures. 
                 If check_castling is True, it also verifies castling rights. 
                 (Note: check_castling defaults to False to prevent infinite recursion 
                 when checking if enemy pieces attack castling squares).
             
        @param start_sq Tuple (x, y) representing the king's current square.
        @param white_to_move True if it is White's turn, False for Black.
        @param check_castling Boolean flag allowing the generation of castling moves.
    
        @return A list of Move objects containing all valid king steps and castling moves.
    
        @calls self.get_selected_piece
        @calls self.is_empty_square
        @calls self.is_enemy_piece
        @calls self.is_castling_allowed
        @calls Move.__init__ (DataClass constructor)
        """
        valid_moves:list[Move] = []
        # 8 directional offsets (orthogonal + diagonal)
        moves = [(-1,0),(1,0),(0,1),(0,-1),(-1,1),(1,-1),(-1,-1),(1,1)]
        start_x, start_y = start_sq
        piece_moving = self.get_selected_piece(start_sq)
        # 1. Standard King Moves
        for mx,my in moves:
            curr_x = start_x + mx        
            curr_y = start_y + my
            # Ensure the evaluated square is within board bounds
            if 0 <= curr_x < 8 and 0 <= curr_y < 8:
                loc = (curr_x,curr_y)
                if self.is_empty_square(loc):
                    valid_moves.append(Move(start_sq=start_sq, end_sq=loc, piece_moved=piece_moving))
                else:
                    if self.is_enemy_piece(loc,white_to_move):
                        captured_piece = self.get_selected_piece(loc)
                        valid_moves.append(Move(start_sq=start_sq, end_sq=loc, piece_moved=piece_moving, piece_captured=captured_piece))
        # 2. Castling-Logic
        if check_castling:
            rights = self.is_castling_allowed(start_sq,white_to_move)
            if rights:
                king_side, queen_side = rights
                if king_side:
                    # king_side is always (row, col+2)
                    castle_side = piece_moving[0] + "K"
                    valid_moves.append(Move(start_sq=start_sq, end_sq=(start_x,start_y+2), piece_moved=piece_moving, castle_side=castle_side))
                if queen_side:
                    # queen_side is always (row, col-2)
                    castle_side = piece_moving[0] + "Q"
                    valid_moves.append(Move(start_sq=start_sq, end_sq=(start_x,start_y-2), piece_moved=piece_moving, castle_side=castle_side)) 
        return valid_moves
    # Pawn the actual 'King'
    def generate_pawn_valid_moves(self, start_sq: tuple[int,int],white_to_move:bool, last_move: Move | None = None) -> list[Move]:
        """
        @brief Calculates all pseudo-legal moves for a pawn, including promotions.
    
        @details Handles single square advances, initial double square advances, 
                 standard diagonal captures, en-passant captures, and handles 
                 under-promotions (Queen, Rook, Bishop, Knight) upon reaching 
                 the 0th or 7th rank.
             
        @param start_sq Tuple (x, y) representing the pawn's current square.
        @param white_to_move True if it is White's turn, False for Black.
        @param last_move The previous Move object played in the game, required for en-passant evaluation.
    
        @return A list of Move objects containing all valid pawn moves.
    
        @calls self.get_selected_piece
        @calls self.is_empty_square
        @calls self.is_enemy_piece
        @calls Move.__init__ (DataClass constructor)
        """
        valid_moves:list[Move] = []
        start_x, start_y = start_sq
        # Variables for white and black promotion options
        piece_moving = self.get_selected_piece(start_sq)
        if white_to_move:
            promotion_pieces = ["wQ","wR","wB","wN"]
        else:
            promotion_pieces = ["bQ","bR","bB","bN"]
        # Variables for white and black directional routing
        direction = -1 if white_to_move else 1
        starting_point = 6 if white_to_move else 1
        # 1. Standard Forward Pushes
        one_step = (start_x + direction, start_y)
        if 0 <= one_step[0] <= 7:
            if self.is_empty_square(one_step):
                # 1.1 Promotion-Logic (Forward Push)
                if one_step[0] == 7 or one_step[0] == 0:
                    for piece in promotion_pieces:
                        valid_moves.append(Move(start_sq=start_sq, end_sq=one_step, piece_moved=piece_moving, promoted_to=piece))
                else:
                    valid_moves.append(Move(start_sq=start_sq, end_sq=one_step, piece_moved=piece_moving))
                # 1.2. Double Step Forward (Only valid if the single step is also empty)
                two_step = (start_x + direction*2, start_y)
                if start_x == starting_point and self.is_empty_square(two_step):
                    valid_moves.append(Move(start_sq=start_sq, end_sq=two_step, piece_moved=piece_moving))

        # 2. Diagonal Captures
        capture_files = [start_y-1, start_y+1]
        target_x = start_x + direction
        if 0 <= target_x <= 7:
            for target_y in capture_files:
                if 0 <= target_y <= 7:
                    if self.is_enemy_piece((target_x,target_y),white_to_move):
                        target_loc = (target_x, target_y)
                        captured_piece = self.get_selected_piece(target_loc)

                        # 2.1 Promotion-Logic (Diagonal Capture)
                        if target_x == 7 or target_x == 0:
                            for piece in promotion_pieces:
                                valid_moves.append(Move(start_sq=start_sq, end_sq=target_loc, piece_moved=piece_moving, piece_captured=captured_piece,promoted_to=piece))
                        else:
                            valid_moves.append(Move(start_sq=start_sq, end_sq=target_loc, piece_moved=piece_moving, piece_captured=captured_piece))

        # 3. En-passant Logic 
        if not last_move:   # if a last move is not passed i.e 1st move of the game
            return valid_moves
        last_start_x , last_start_y = last_move.start_sq
        last_end_x, last_end_y = last_move.end_sq
        last_direction = - direction
        # Check-01  Did the last move advance two squares?
        double_step = last_end_x == (last_start_x + 2*last_direction)
        # Check-02  Was the last piece moved a pawn?
        was_pawn = last_move.piece_moved[1] == "p"
        # Check-03  Is that pawn currently sitting immediately adjacent to our pawn?
        is_adjacent = (abs(last_start_y - start_y) == 1 ) and (last_end_x == start_x)
        # 4.2. 
        if was_pawn and double_step and is_adjacent:
            allowed_end = (start_x + direction, last_end_y)
            valid_moves.append(Move(start_sq=start_sq, end_sq=allowed_end, piece_moved=piece_moving, piece_captured=last_move.piece_moved, is_enpassant=True))
        return valid_moves
   
    '''
    @return:    None,                                       If the king is currently in check.
                [king_side_rights,queen_side_rights],       A tuple representing castling rights of both sides
        '''
    def is_castling_allowed(self, start_sq: tuple[int,int], white_to_move:bool) -> tuple[bool,bool] | None:
        # *** Check-01 ***
        home_sq = (7,4) if white_to_move else (0,4)
        if start_sq != home_sq:
            return None
        piece = self.board_state[start_sq[0]][start_sq[1]]
        king_side_rights = True
        queen_side_rights = True
        # Flow-00   |       Is the king in check ? 
        if self.king_in_check(white_to_move, start_sq):
            return None
        # Flow-01   |       If king has moved, both king and queen side castling rights are stripped
        if self.move_log.has_piece_moved_from_original_square(start_sq):
            return (False,False)
        # Alt       |       If king has'nt moved
        # Flow-02 |       Check if squares are empty
        row,col = start_sq
        col += 1
        while(col < 7): # king side: 
            if self.board_state[row][col] != "..":
                king_side_rights = False
                break
            col += 1
        row,col = start_sq
        col -= 1
        while(col > 0): # queen side
            if self.board_state[row][col] != "..":
                queen_side_rights = False
                break
            col -= 1
        # Flow-03   |       If any of the rooks have moved, strip them of their rights
        ''' Since 'white_king' is at (7,4). King side rook will be at (7,4+3), queen side rook will be at (7, 4-4) 
            Similarly, for 'black_king' at (0,4). It will be (0,4+3), and (0, 4-4).                                 '''
        rook = "wR" if ("w" in piece) else "bR"
        king_side_rook = (start_sq[0],start_sq[1]+3)
        queen_side_rook = (start_sq[0],start_sq[1]-4)
        # Alt       |
        if self.board_state[king_side_rook[0]][king_side_rook[1]] == rook:
            if self.move_log.has_piece_moved_from_original_square(king_side_rook):
                king_side_rights = False
        else:
            king_side_rights = False
        #
        if self.board_state[queen_side_rook[0]][queen_side_rook[1]] == rook:
            if self.move_log.has_piece_moved_from_original_square(queen_side_rook):
                queen_side_rights = False
        else:
            queen_side_rights = False
        # Alt       |       Both rooks have moved, i.e castling not allowed on either side
        if king_side_rights == queen_side_rights and king_side_rights == False:
            return (False,False)
        # Flow-04   |       Check if the respective sides: Passing squares are in check or not -> squares that the king will jump over
        ''' The passing squares are obtained such as: white: (7,4) then for king_side (7,4+1) and queen_side (7,4-1) same for black king '''
            # King_side -> Check if conditions might fail now
        if king_side_rights:
            king_passing_square = (start_sq[0],start_sq[1]+1)
            if self.king_in_check(white_to_move, king_passing_square):
                king_side_rights = False
             # Queen_side -> Check if conditions might fail now
        if queen_side_rights: 
            queen_passing_square = (start_sq[0],start_sq[1]-1)
            if self.king_in_check(white_to_move, queen_passing_square):
                queen_side_rights = False
        # Alt       |      Both passing squares are in check
        if king_side_rights == queen_side_rights and king_side_rights == False:
            return (False,False) 
        # Flow-05   |       Check if the landing_squares are in check or not -> squares where the king will land
        ''' The passing squares are obtained such as: white: (7,4) then for king_side (7,4+2) and queen_side (7,4-2) same for black king '''
        # King_side -> Check if conditions might fail now
        if king_side_rights:
            king_side_landing = (start_sq[0],start_sq[1]+2)
            if self.king_in_check(white_to_move, king_side_landing):
                king_side_rights = False
             # Queen_side -> Check if conditions might fail now
        if queen_side_rights: 
            queen_side_landing = (start_sq[0],start_sq[1]-2)
            if self.king_in_check(white_to_move, queen_side_landing):
                queen_side_rights = False
        # Alt       |      Both passing squares are in check
        if king_side_rights == queen_side_rights and king_side_rights == False:
            return (False,False)
        # End-01    |   Return the rights
        return (king_side_rights, queen_side_rights)
    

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
    start_sq   :tuple[int,int]          # Square form where piece moved
    end_sq     :tuple[int,int]          # Square to the piece moved to 
    piece_moved:str                     # The piece that moved from start to end
    captured   :str                     # The piece previously at end_sq
    promoted_to:str = ""                # The piece the piece_moved got promoted into
    en_passant:bool = False             # Was the last move an en-passant ? 
    revoked_rights: tuple[str, ...] = ()# For undo/redo to easily return/revoke rights of the pieces which castled last move
    castled: str = ""                   # "" | "wK" | "wQ" | "bK" | "bQ"  — which side, which color
class Move_log_system:
    def __init__(self):
        self.undo_stack = []       # Everytime a move is made, it is stored in this 
        self.redo_stack = []       # After every undo the popped entry is pushed into here   
        #
        self.moves_since_last_capture = 0           # Used for the 50 move rule
        self.moves_since_last_capture_cache = 0     # Once above has been set to 0 and we undo, there is no history of its last value, this is its last value
    # To add the latest move to the log
    def add_entry(self, 
        start:tuple[int,int], 
        end:tuple[int,int], 
        moved:str, 
        captured:str, 
        promoted_to:str, 
        was_en_passant:bool = False,
        revoked:tuple[str,str] = (),
        castled:str = ""):
        # Add the new entry in undo_stack
        entry = Move_log_entry(start,end,moved,captured,promoted_to,was_en_passant,revoked,castled)
        self.undo_stack.append(entry)
        # All new moves clear the redo_stack. [ Branching-Rule ]
        self.redo_stack.clear()
        # Check if a capture has been made or not
        if moved[1] != "p":
            if captured == "..":
                self.moves_since_last_capture += 1 
            else:
                self.moves_since_last_capture_cache = self.moves_since_last_capture
                self.moves_since_last_capture = 0 

    # ---- Function to provide information for move_system(to update game_state) ----
    # Processes the undo request.
    # Returns: (start_sq, end_sq,piece_moved, captured, promoted_to, was_en_passant) OR None if stack is empty
    def process_undo(self) -> tuple[tuple[int, int], tuple[int, int], str, str, str, bool, tuple[str, ...], str] | None:
        # Check-01
        if not self.undo_stack:
            return None
        # 1. Extract the data to use
        entry = self.undo_stack.pop()
        # 2. Save it for future use
        self.redo_stack.append(entry)
        # 3. Update the since_last_capture for if a capture was undone
        if entry.piece_moved[1] != "p":
            if entry.captured == "..":
                self.moves_since_last_capture -= 1 
            else:
                self.moves_since_last_capture = self.moves_since_last_capture_cache
        # 4. Return data
        return (entry.start_sq, entry.end_sq, entry.piece_moved, entry.captured, entry.promoted_to, entry.en_passant,entry.revoked_rights,entry.castled)
    # Process the redo request.
    # Returns: (start_sq, end_sq,piece_moved, captured, promoted_to) OR None if stack is empty
    def process_redo(self) -> tuple[tuple[int, int], tuple[int, int], str, str, str, bool, tuple[str, ...], str] | None:
        if not self.redo_stack:
            return None
        # Extract info
        entry = self.redo_stack.pop()
        # Push it back into the active history i.e self.undo_stack
        self.undo_stack.append(entry)
        #
        if entry.piece_moved[1] != "p":
            if entry.captured == "..":
                self.moves_since_last_capture += 1
            else:
                self.moves_since_last_capture_cache = self.moves_since_last_capture
                self.moves_since_last_capture = 0 
        # Return the data to update game-state
        return (entry.start_sq, entry.end_sq, entry.piece_moved,entry.captured, entry.promoted_to, entry.en_passant, entry.revoked_rights,entry.castled)
    # Returns the data of the move at a specific index in logs
    # Returns:  (start_sq, end_sq) OR None if stack is empty
    def move_at_index(self,index):
        if index >= len(self.undo_stack):
            return None
        move = self.undo_stack[index]
        start = move.start_sq
        end = move.end_sq
        return (start,end)
    # Processes if its on a en-passant possible row, and then returns last move if it is
    # Returns:  (start_sq, end_sq) OR None if the piece is not at rows 4 or 5
    def get_last_move_for_enpassant(self, start_row):
        if start_row not in (3, 4):
            return None
        last_index = len(self.undo_stack) - 1
        return self.move_at_index(last_index)
    # Checks if the last move was an en-passant or not and returns a bool
    def was_last_move_en_passant(self) -> bool:
        if not self.undo_stack:
            return False
        return self.undo_stack[-1].en_passant
    # Checks if a piece has moved from its starting square or not returns a bool
    def has_piece_moved_from_original_square(self, starting_sq:tuple[int,int]) -> bool: 
        if not self.undo_stack:
            return False
        for entry in self.undo_stack:
            if starting_sq == entry.start_sq:
                return True
        return False
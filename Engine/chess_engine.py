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
    # Required Fields 
    start_sq:       tuple[int,int]
    piece_moved:    str
    # Optional positional fields
    end_sq:         tuple[int,int] | None = None
    piece_captured: str | None = None 
    # Flags and defaults
    is_enpassant:   bool = False      
    promoted_to:    str | None = None      
    castle_side:    str | None = None
@dataclass
class Castling_rights:
    """
    @class Castling_rights
    @brief Data container tracking global castling availability.
    @details Updated by the main engine when Kings or Rooks move.
    """
    white_king_side_rights:bool =  True
    white_queen_side_rights:bool = True
    black_king_side_rights:bool = True
    black_queen_side_rights:bool = True

# ----------------------------------------  Data-Tables  ----------------------------------------
CASTLE_ROOK_SQUARES = {
    "wK": ((7,7),(7,5)), "wQ": ((7,0),(7,3)),
    "bK": ((0,7),(0,5)), "bQ": ((0,0),(0,3)),
    }
PIECE_WEIGHTS = {
    "Q": 900, "R": 500, "B": 300,
    "N": 300, "p": 100
    }
HOME_SQUARES = {
    "wK": (7,4), "bK": (0,4)
    }

# ----------------------------------------  Logic  ----------------------------------------

class Engine:
    def __init__(self):
        self.game_status = Game_status.ONGOING
        self.white_to_move = True
        # for Move_validator usage:
        self.white_king = (7,4)     # For the king's safety function, we need to know the kings position at all time
        self.black_king = (0,4)     # Remove this hard-codded values later on
        self.castling_right = Castling_rights
        # evaluation
        self.starting_material = 3900
        self.white_material = 3900
        self.black_material = 3900
        # sub-systems
        self.board_state = Game_board()
        self.logs = Move_log_system()
        self.rules = Move_validator(self.board_state, self.logs)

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
    def __init__(self, board_state:'Game_board', move_log):
        self.board_state = board_state      # The board-mutation-system's instance.
        self.move_log = move_log            # The log-management-system's instance.
        
    # ---- Called by Game-manager ----
    def get_move_suggestions(self,
        start_sq: tuple[int,int],
        kings_position:tuple[int,int],
        white_to_move:bool,
        stop_early: bool = False,
        check_castling:bool=False,
        rights:Castling_rights|None=None) -> list[Move]:
        """
        @brief Master routing function to generate all strictly legal moves for a selected piece.
    
        @details Identifies the piece at the starting square, delegates pseudo-legal 
                 move generation to the appropriate piece-specific method, handles 
                 special external state requirements (like fetching the last move for 
                 en-passant), and finally filters the results to ensure King safety.
             
        @param start_sq Tuple (x, y) representing the square of the piece to move.
        @param kings_position Tuple (x, y) representing the current player's King.
        @param white_to_move True if evaluating White's moves, False for Black.
        @param stop_early Boolean to short-circuit validation (useful for checkmate detection).
        @param check_castling Boolean flag to enable castling verification for the King.
    
        @return A list of strictly legal Move objects.
    
        @calls self.board_state.get_selected_piece
        @calls self.generate_rook_valid_moves
        @calls self.generate_bishop_valid_moves
        @calls self.generate_knight_valid_moves
        @calls self.generate_queen_valid_moves
        @calls self.generate_king_valid_moves
        @calls self.move_log.get_last_move_for_enpassant
        @calls self.generate_pawn_valid_moves
        @calls self.pseudo_to_strict_legal
    """
        moves:list[Move] = []
        piece = self.board_state.get_selected_piece(start_sq) 
        if piece == "..":
            return []
        piece_type = piece[1] # Extracts 'R', 'B', 'N', 'Q', 'K', or 'p'
        # 1. Generate Pseudo-Legal Moves based on Piece Type
        if piece_type == "R":
            moves = self.generate_rook_valid_moves(start_sq, white_to_move)
        elif piece_type == "B":
            moves = self.generate_bishop_valid_moves(start_sq, white_to_move)
        elif piece_type == "N":
            moves = self.generate_knight_valid_moves(start_sq, white_to_move)
        elif piece_type == "Q":
            moves = self.generate_queen_valid_moves(start_sq, white_to_move)
        elif piece_type == "K":
            moves = self.generate_king_valid_moves(start_sq, white_to_move,check_castling,rights)
        elif piece_type == "p":
            # For En-passant logic, fetch the last move's data and pass it to generate_pawn_moves
            last_move = self.move_log.get_last_move_for_enpassant(start_sq[0])
            moves = self.generate_pawn_valid_moves(start_sq, white_to_move, last_move)
        # 2. Filter out moves that leave the King in check
        legal_moves = self.pseudo_to_strict_legal(kings_position,white_to_move,moves,stop_early)

        return legal_moves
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
        if 'p' not in  self.board_state.get_selected_piece(start_sq):
            return False
        target_row ,target_col  = target_sq 
        return target_row == 7 or target_row == 0          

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
        - self.board_state.get_selected_piece()
        - self.board_state.is_empty_square()
        - self.board_state.is_enemy_piece()
        """
        # Declare variables
        valid_moves: list[Move] = []
        start_x, start_y = start_sq
        piece_moving = self.board_state.get_selected_piece(start_sq)
        # For all directions 
        for dx, dy in directions:
            curr_x = dx + start_x
            curr_y = dy + start_y
            # Slide in the current direction until hitting the edge of the board
            while 0 <= curr_x < 8 and 0 <= curr_y < 8:
                loc = (curr_x,curr_y) 
                if self.board_state.is_empty_square(loc):       
                    # Square is empty: Add move and continue sliding
                    valid_moves.append(Move(start_sq=start_sq, end_sq=loc, piece_moved=piece_moving))
                else:                               
                    # Square is occupied: Check if it's an enemy piece
                    if self.board_state.is_enemy_piece(loc,white_to_move):      # if a piece(enemy)
                        captured_piece = self.board_state.get_selected_piece(loc)
                        valid_moves.append(Move(start_sq=start_sq, end_sq=loc, piece_moved=piece_moving, piece_captured=captured_piece))
                    # Break the while loop; a piece blocks further sliding in this direction
                    break
                # Move to the next square in this vector
                curr_x += dx
                curr_y += dy
        return valid_moves
    #  
    """
    @note Architecture of Castling Validation & Infinite Recursion Prevention
    
    1. Pre-Validated Castling Moves: 
       In the main generation flow, generate_king_valid_moves() is called with 
       check_castling=True. This triggers is_castling_allowed(), which strictly 
       verifies that the King is not currently in check, and that neither the 
       passing square nor the destination square are under attack. Therefore, any 
       castling move added to the pseudo-legal list is ALREADY strictly legal.
       
    2. The Infinite Recursion Trap: 
       During the pseudo_to_strict_legal filtering phase, the engine verifies 
       moves by calling king_in_check(). To do this via reverse ray-casting, 
       king_in_check() calls generate_king_valid_moves(). If check_castling 
       were allowed to be True here, it would call is_castling_allowed(), which 
       calls king_in_check() again, creating a fatal infinite recursion loop.
       
    3. The Solution: 
       We explicitly pass check_castling=False when generating King moves from 
       within king_in_check(). This safely breaks the recursion loop. Because 
       castling moves were already fully validated during step 1, they do not 
       require re-validation during the pseudo-to-strict filtering phase.
    """
    def pseudo_to_strict_legal(self,
        kings_position:tuple[int,int],
        white_to_move:bool,
        pseudo_valid_moves:list[Move] | None = None,
        stop_early: bool = False) -> list[Move]:
        """
        @brief Filters a list of pseudo-legal moves into strictly legal moves.
    
        @details Temporarily applies each move to the board and evaluates if the 
                 player's own king is left in check. If so, the move is illegal 
                 and discarded. Uses a stop_early flag to short-circuit the loop, 
                 which is highly optimized for checkmate/stalemate verification.
             
        @param kings_position Tuple (x,y) of the active player's King.
        @param white_to_move True if it is White's turn, False for Black.
        @param pseudo_valid_moves List of pseudo-legal Move objects to filter.
        @param stop_early If True, returns immediately upon finding the first valid move.
    
        @return A list of completely legal Move objects.
    
        @calls self.board_state.apply_move
        @calls self.board_state.revert_move
        @calls self.king_in_check
        """
        # *** Check-01 ***
        if pseudo_valid_moves is None:
            pseudo_valid_moves = []
        
        strictly_legal_moves:list[Move] = []

        for move in pseudo_valid_moves:
            # 1. Temporarily make the move
            self.board_state.apply_move(move)

            # 2. Determine the king's location for this simulation
            current_king_sq = move.end_sq if "K" in move.piece_moved else kings_position
            
            # 3. Verify if the king is attacked
            if self.king_in_check(white_to_move,current_king_sq): 
                self.board_state.revert_move(move)
            else:
                strictly_legal_moves.append(move)
                self.board_state.revert_move(move)
                # *** Check-02 ***  |   Short-circuit for Min-Max or Checkmate/Stalemate evaluation
                if stop_early:
                    return strictly_legal_moves
            
        return strictly_legal_moves
    #
    def king_in_check(self, 
        white_to_move: bool, 
        kings_position: tuple[int,int], 
        last_move: Move | None = None) -> bool:
        """
        @brief Evaluates if a given king is currently under attack (in check).
    
        @details Utilizes highly optimized "Reverse Ray-Casting" with short-circuiting. 
                 Instead of generating all enemy moves, it imagines the King as various 
                 pieces and looks outward. If it "captures" an enemy piece capable of 
                 that movement, the King is in check. Queen checks are efficiently 
                 merged into the Bishop and Rook directional checks.
             
        @param white_to_move True if evaluating the White King, False for Black.
        @param kings_position Tuple (x, y) representing the King's location to check.
        @param last_move The last executed Move object. (Not used here, but kept in 
                         signature if required by parent interface).
    
        @return True if the King is attacked, False otherwise.
    
        @calls self.generate_knight_valid_moves
        @calls self.generate_bishop_valid_moves
        @calls self.generate_rook_valid_moves
        @calls self.generate_pawn_valid_moves
        @calls self.generate_king_valid_moves
        @calls self._is_attacked_by
        """
        # Step-0    |   Setup prefixes for reverse ray-casting
        prefix = "b" if white_to_move else "w"
        kings_sq = kings_position

        # 1. Check Knights
        if self._is_attacked_by(self.generate_knight_valid_moves(kings_sq, white_to_move), [prefix + "N"]):
            return True
    
        # 2. Check Diagonals (Bishops AND Queens)
        if self._is_attacked_by(self.generate_bishop_valid_moves(kings_sq, white_to_move), [prefix + "B", prefix + "Q"]):
            return True

        # 3. Check Straights (Rooks AND Queens)
        if self._is_attacked_by(self.generate_rook_valid_moves(kings_sq, white_to_move), [prefix + "R", prefix + "Q"]):
            return True

        # 4. Check Pawns
        if self._is_attacked_by(self.generate_pawn_valid_moves(kings_sq, white_to_move), [prefix + "p"]):
            return True

        # 5. Check Kings (Prevents Kings from stepping adjacent to each other)
        if self._is_attacked_by(self.generate_king_valid_moves(kings_sq, white_to_move, False), [prefix + "K"]):
            return True
        
        return False
    #
    def _is_attacked_by(self, moves_to_check: list[Move], target_pieces: list[str]) -> bool:
        """
        @brief Helper function to identify if generated pseudo-moves hit specific enemy pieces.
    
        @details Iterates over the provided list of pseudo-legal moves. If any of 
                 those moves result in the capture of a piece listed in target_pieces, 
                 an attack is confirmed.
             
        @param moves_to_check A list of pseudo-legal Move objects radiating from the King.
        @param target_pieces A list of string identifiers for the enemy pieces (e.g., ['bB', 'bQ']).
    
        @return True if a target piece is found at the end of a move, False otherwise.
    
        @calls None
        """
        for move in moves_to_check:
            if move.piece_captured in target_pieces:
                return True
        return False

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
    
        @calls self.board_state.get_selected_piece
        @calls self.board_state.is_empty_square
        @calls self.board_state.is_enemy_piece
        @calls Move.__init__ (DataClass constructor)
        """
        moves = [(2,1),(2,-1),(-2,-1),(-2,1),(1,2),(1,-2),(-1,-2),(-1,2)]
        start_x, start_y = start_sq
        valid_moves:list[Move]= []
        piece_moving = self.board_state.get_selected_piece(start_sq)
        for mx,my in moves:
            curr_x = start_x + mx
            curr_y = start_y + my
            if 0 <= curr_x < 8 and 0 <= curr_y < 8:
                loc = (curr_x,curr_y)
                if self.board_state.is_empty_square(loc):
                    valid_moves.append(Move(start_sq=start_sq, end_sq=loc, piece_moved=piece_moving))
                else:
                    if self.board_state.is_enemy_piece(loc,white_to_move):
                        captured_piece = self.board_state.get_selected_piece(loc)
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
    def generate_king_valid_moves(self, start_sq: tuple[int,int],white_to_move:bool,check_castling=False,rights:Castling_rights|None=None) -> list[Move]:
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
    
        @calls self.board_state.get_selected_piece
        @calls self.board_state.is_empty_square
        @calls self.board_state.is_enemy_piece
        @calls self.is_castling_allowed
        @calls Move.__init__ (DataClass constructor)
        """
        valid_moves:list[Move] = []
        # 8 directional offsets (orthogonal + diagonal)
        moves = [(-1,0),(1,0),(0,1),(0,-1),(-1,1),(1,-1),(-1,-1),(1,1)]
        start_x, start_y = start_sq
        piece_moving = self.board_state.get_selected_piece(start_sq)
        # 1. Standard King Moves
        for mx,my in moves:
            curr_x = start_x + mx        
            curr_y = start_y + my
            # Ensure the evaluated square is within board bounds
            if 0 <= curr_x < 8 and 0 <= curr_y < 8:
                loc = (curr_x,curr_y)
                if self.board_state.is_empty_square(loc):
                    valid_moves.append(Move(start_sq=start_sq, end_sq=loc, piece_moved=piece_moving))
                else:
                    if self.board_state.is_enemy_piece(loc,white_to_move):
                        captured_piece = self.board_state.get_selected_piece(loc)
                        valid_moves.append(Move(start_sq=start_sq, end_sq=loc, piece_moved=piece_moving, piece_captured=captured_piece))
        # 2. Castling-Logic
        if check_castling:
            rights = self.is_castling_allowed(start_sq,white_to_move,rights)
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
    
        @calls self.board_state.get_selected_piece
        @calls self.board_state.is_empty_square
        @calls self.board_state.is_enemy_piece
        @calls Move.__init__ (DataClass constructor)
        """
        valid_moves:list[Move] = []
        start_x, start_y = start_sq
        # Variables for white and black promotion options
        piece_moving = self.board_state.get_selected_piece(start_sq)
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
            if self.board_state.is_empty_square(one_step):
                # 1.1 Promotion-Logic (Forward Push)
                if one_step[0] == 7 or one_step[0] == 0:
                    for piece in promotion_pieces:
                        valid_moves.append(Move(start_sq=start_sq, end_sq=one_step, piece_moved=piece_moving, promoted_to=piece))
                else:
                    valid_moves.append(Move(start_sq=start_sq, end_sq=one_step, piece_moved=piece_moving))
                # 1.2. Double Step Forward (Only valid if the single step is also empty)
                two_step = (start_x + direction*2, start_y)
                if start_x == starting_point and self.board_state.is_empty_square(two_step):
                    valid_moves.append(Move(start_sq=start_sq, end_sq=two_step, piece_moved=piece_moving))

        # 2. Diagonal Captures
        capture_files = [start_y-1, start_y+1]
        target_x = start_x + direction
        if 0 <= target_x <= 7:
            for target_y in capture_files:
                if 0 <= target_y <= 7:
                    if self.board_state.is_enemy_piece((target_x,target_y),white_to_move):
                        target_loc = (target_x, target_y)
                        captured_piece = self.board_state.get_selected_piece(target_loc)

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
    #
    def is_castling_allowed(self, start_sq: tuple[int,int], white_to_move:bool,rights:Castling_rights|None=None) -> tuple[bool,bool] | None:
        """
        @brief Evaluates if castling is completely legal for the current board state.
    
        @details Executes a rigorous 4-step validation: 
                 1. Verifies the King hasn't lost global castling rights.
                 2. Confirms the King is not currently in check.
                 3. Scans to ensure all spaces between the King and Rook are empty.
                 4. Verifies the King will not pass through or land on an attacked square.
             
        @param start_sq Tuple (x, y) representing the King's current square.
        @param white_to_move True if evaluating White's castling, False for Black.
        @param rights The Castling_rights dataclass tracking global moved-piece rules.
    
        @return A tuple of (king_side_allowed, queen_side_allowed) booleans. 
                Returns None if the King is not on its home square or in check.
            
        @calls self.king_in_check
        @calls self.board_state.get_selected_piece
        """
        # *** Check-01 *** | Guard against missing rights object and wrong squares
        if not rights:
            return None

        home_sq = HOME_SQUARES["wK"] if white_to_move else HOME_SQUARES["bK"]
        if start_sq != home_sq:
            return None

        # Extract global castling rights based on turn
        king_side_rights = rights.white_king_side_rights if white_to_move else rights.black_king_side_rights
        queen_side_rights = rights.white_queen_side_rights if white_to_move else rights.black_queen_side_rights

        # *** Check-02 *** | Initial check: Did we already lose all rights?
        if not king_side_rights and not queen_side_rights:
            return (False, False)
        
        # Flow-01 | Is the king currently in check? (Cannot castle out of check)
        if self.king_in_check(white_to_move, start_sq):
            return None
        
        # Flow-02 | Check if squares between King and Rook are empty
        if king_side_rights:
            row,col = start_sq
            col += 1
            while(col < 7): # King side spaces
                if self.board_state.get_selected_piece((row,col)) != "..":
                    king_side_rights = False
                    break
                col += 1
        if queen_side_rights:
            row,col = start_sq
            col -= 1
            while(col > 0): # Queen side spaces
                if self.board_state.get_selected_piece((row,col)) != "..":
                    queen_side_rights = False
                    break
                col -= 1

        # Flow-04 | Check if the passing squares (squares the king will jump over) are attacked   
        # The passing squares are (x, y+1) for King-side and (x, y-1) for Queen-side.  
        if king_side_rights:
            king_passing_square = (start_sq[0],start_sq[1]+1)
            if self.king_in_check(white_to_move, king_passing_square):
                king_side_rights = False

        if queen_side_rights: 
            queen_passing_square = (start_sq[0],start_sq[1]-1)
            if self.king_in_check(white_to_move, queen_passing_square):
                queen_side_rights = False

        # Alt-01    |      Both passing squares are in check
        if not king_side_rights and not queen_side_rights:
            return (False, False) 
        
        # Flow-05 | Check if the landing squares (where the King halts) are attacked
        # The landing squares are (x, y+2) for King-side and (x, y-2) for Queen-side.
        if king_side_rights:
            king_side_landing = (start_sq[0],start_sq[1]+2)
            if self.king_in_check(white_to_move, king_side_landing):
                king_side_rights = False

        if queen_side_rights: 
            queen_side_landing = (start_sq[0],start_sq[1]-2)
            if self.king_in_check(white_to_move, queen_side_landing):
                queen_side_rights = False

        # Alt-02    | Both landing squares are in check
        if not king_side_rights and not queen_side_rights:
            return (False, False)
        
        # End-01    |   Return the final validated rights
        return (king_side_rights, queen_side_rights)


class Game_board:
    """
    @class game_board
    @brief Manages the 8x8 grid representing the current physical state of the game.
    
    @details Exists solely to execute and revert validated moves. It does not 
             handle rule validation, turn tracking, or move generation.
    """
    def __init__(self):
        self.board = [
                    ["bR","bN","bB","bQ","bK","bB","bN","bR"],
                    ["bp","bp","bp","bp","bp","bp","bp","bp"],
                    ["..","..","..","..","..","..","..",".."],
                    ["..","..","..","..","..","..","..",".."],
                    ["..","..","..","..","..","..","..",".."],
                    ["..","..","..","..","..","..","..",".."],
                    ["wp","wp","wp","wp","wp","wp","wp","wp"],
                    ["wR","wN","wB","wQ","wK","wB","wN","wR"]
                ]

    def apply_move(self,move:Move): 
        """
        @brief Mutates the board state by executing a given move.
        
        @details Moves the piece to the target square, handles promotions, 
                 removes captured pieces (including en-passant), and moves 
                 the rook for castling. Assumes the move is already fully legal.
                 
        @param move The Move object containing all metadata needed to update the board.
        
        @calls None (Direct 2D array manipulation)
        """
        # *** Check-01 ***
        if not move or not move.end_sq:
            return
        # *** Check-02 *** 
        # All 'moves' are selected from strictly_legal list and they are all, checked while generation so, no need for bound checking.
        start_row, start_col = move.start_sq
        end_row, end_col = move.end_sq

        # 1.    Move the piece 'selected' and convert it if its a promotion
        self.board[end_row][end_col] =  move.promoted_to if  move.promoted_to else  move.piece_moved
        self.board[start_row][start_col] = ".."

        # 2.    Update the secondary effects of the move
        # 2.1   En-passant
        if move.is_enpassant:  
            self.board[start_row][end_col] = ".."   # Remove the "captured" pawn

        # 2.2   Castling
        if move.castle_side:
            r_start, r_end = CASTLE_ROOK_SQUARES[move.castle_side]
            self.board[r_end[0]][r_end[1]] = self.board[r_start[0]][r_start[1]]
            self.board[r_start[0]][r_start[1]] = ".." 

    def revert_move(self,move:Move):   
        """
        @brief Restores the board state to exactly how it was before the move.
        
        @details Un-moves the primary piece, un-promotes it, restores captured 
                 pieces to their correct squares, and returns the rook to its 
                 original square if the move was a castle.
                 
        @param move The Move object containing the metadata of the move to undo.
        
        @calls None (Direct 2D array manipulation)
        """
        # *** Check-01 ***
        if not move or not move.end_sq:
            return
        # *** Check-02 *** 
        # All 'moves' are selected from strictly_legal list and they are all, checked while generation so, no need for bound checking.
        start_row, start_col = move.start_sq
        end_row, end_col = move.end_sq

        # 1. Move the primary piece back (implicitly un-promotes if it was a promotion)
        self.board[start_row][start_col] = move.piece_moved
        self.board[end_row][end_col] = ".."

        # 2. Handle captures and clearing the destination square
        if move.piece_captured:
            if move.is_enpassant:
                self.board[start_row][end_col] = move.piece_captured
            else:
                self.board[end_row][end_col] = move.piece_captured
        # 3. If it was castling, revert the rook
        if move.castle_side:
            r_start, r_end = CASTLE_ROOK_SQUARES[move.castle_side]
            self.board[r_start[0]][r_start[1]] = self.board[r_end[0]][r_end[1]]
            self.board[r_end[0]][r_end[1]] = ".." 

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
        return self.board[row][col] == ".."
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
        return self.board[row][col]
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
@dataclass
class Move_log_entry:
    start_sq   :tuple[int,int]          # Square form where piece moved
    end_sq     :tuple[int,int]          # Square to the piece moved to 
    piece_moved:str                     # The piece that moved from start to end
    captured   :str                     # The piece previously at end_sq
    promoted_to:str = ""                # The piece the piece_moved got promoted into
    en_passant:bool = False             # Was the last move an en-passant ? 
    # All above are a "Move" object and will be replaced by 1 Move object later on.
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
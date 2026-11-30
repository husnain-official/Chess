from enum import Enum, auto
class Game_status(Enum):
    ONGOING = auto()
    WHITE_WINS = auto()
    BLACK_WINS = auto()
    STALEMATE = auto()
    DRAW_BY_REPETITION = auto() 
    DRAW_50_MOVE = auto()
    DRAW_INSUFFICIENT_MATERIAL = auto()

from dataclasses import  dataclass, field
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

@dataclass
class Move_log_entry:
    move:Move
    revoked_rights: list[str] = field(default_factory=list)
    moves_since_last_capture:int = 0
    # For undo/redo to easily return/revoke rights of the pieces which castled last move

# ----------------------------------------  Data-Tables  ----------------------------------------
CASTLE_ROOK_SQUARES = {
    "wK": ((7,7),(7,5)), "wQ": ((7,0),(7,3)),
    "bK": ((0,7),(0,5)), "bQ": ((0,0),(0,3)),
    }
MG_PIECE_VALUES = {
    "p": 82, "N": 337, "B": 365,
    "R": 477, "Q": 1025, "K": 0 
    }
EG_PIECE_VALUES = {
    "p": 94, "N": 281, "B": 297, 
    "R": 512, "Q": 936, "K": 0  
    }
HOME_SQUARES = {
    "wK": (7,4),    "bK": (0,4),
    "wKR": (7,7),   "bKR": (0,7),
    "wQR": (7,0),   "bQR": (0,0)
    }
PHASE_WEIGHTS = {
    "p": 0, "K": 0,
    "N": 1, "B": 1,
    "R": 2, "Q": 4,
    "start": 24, "..": 0
}

# ----------------------------------------  PSQ-Tables  ----------------------------------------
# NOTE: Will be populated at modeule level, will use standard tables from resourses.py and format it to match the current format of the board and store here.
MG_PSQT = {
    "p": [],
    "R": [],
    "B": [],
    "N": [],
    "K": [],
    "Q": [],
}
EG_PSQT = {
    "p": [],
    "R": [],
    "B": [],
    "N": [],
    "K": [],
    "Q": [],
}
def _populate_psqt():
    """
    Fills MG_PSQT / EG_PSQT with the raw tables from resources.py, exactly as printed —
    no reordering needed at load time, since the row-flip happens per-lookup in
    Engine.psqt_index(), not here. Runs once, at module import.
    """
    import Engine.resources as res
    raw_mg = {"p": res.MG_PAWN, "N": res.MG_KNIGHT, "B": res.MG_BISHOP,
              "R": res.MG_ROOK, "Q": res.MG_QUEEN,  "K": res.MG_KING}
    raw_eg = {"p": res.EG_PAWN, "N": res.EG_KNIGHT, "B": res.EG_BISHOP,
              "R": res.EG_ROOK, "Q": res.EG_QUEEN,  "K": res.EG_KING}
    for ptype, table in raw_mg.items():
        MG_PSQT[ptype] = table
    for ptype, table in raw_eg.items():
        EG_PSQT[ptype] = table
_populate_psqt()

# ----------------------------------------  Logic  ----------------------------------------
'''                     Most-Recent-Changes
    1.  Rewrote king_in_check() function, currently it was calling other pseudo generation functions and creating dozens of unnecessary move objects
        when a simple bool was required

'''
import math
class Engine:
    def __init__(self):
        self.game_status = Game_status.ONGOING
        self.white_to_move = True
        # for Move_validator usage:
        self.white_king = HOME_SQUARES["wK"]       # For the king's safety function, we need to know the kings position at all time
        self.black_king = HOME_SQUARES["bK"]     
        self.castling_right = Castling_rights()
        # evaluation
        self.white_material = 0
        self.black_material = 0
        # sub-systems
        self.board_state = Game_board()             # Instance for board-mutation
        self.logs = Move_log_system()               # Instance for log-managment
        self.rules = Move_validator(self.board_state, self.logs)     # Instance for move-validation/generation
        # Derive the phase from the actual material so custom starting boards stay accurate.
        self.phase_value = self.calculate_phase_value()
        # Repetition history always contains the position currently on the board.
        self.logs.reset_position_history(self.position_key())
        # Search clones use the same board rules but skip game-history bookkeeping.
        self.search_mode = False
        self._search_stack: list[tuple[Move, list[str], int, Move | None]] = []

    def set_search_mode(self, enabled: bool) -> None:
        """
        @brief Enables or disables lightweight move application for search.

        @details Search mode is only safe between matched make/unmake pairs.
        Toggling it while a lightweight move is active would lose the data needed
        to restore that move, so the caller must unwind the search first.
        """
        if enabled == self.search_mode:
            return
        if self._search_stack:
            raise RuntimeError("cannot change search mode with an active search move")
        self.search_mode = enabled

    def _apply_move_state(
        self,
        move: Move,
        revoked: list[str] | None = None,
    ) -> list[str]:
        """Apply all non-log state changes for a move and return revoked rights."""
        self.board_state.apply_move(move)
        if revoked is None:
            revoked = self.revoke_castling_rights(move)
        else:
            for right in revoked:
                self._set_castling_right(right, False)
        self.update_kings_position(move.end_sq, move.piece_moved)
        self.update_phase_value(
            piece=move.piece_captured, promoted_to=move.promoted_to
        )
        self.white_to_move = not self.white_to_move
        return revoked

    def _undo_move_state(self, move: Move, revoked: list[str]) -> None:
        """Undo all non-log state changes for a previously applied move."""
        for right in revoked:
            self._set_castling_right(right, True)
        self.board_state.revert_move(move)
        self.update_kings_position(move.start_sq, move.piece_moved)
        self.update_phase_value(
            piece=move.piece_captured,
            is_undo=True,
            promoted_to=move.promoted_to,
        )
        self.white_to_move = not self.white_to_move

    def _set_castling_right(self, right: str, enabled: bool) -> None:
        """Set one castling right by its compact ``wK``/``bQ`` identifier."""
        if right == "wK":
            self.castling_right.white_king_side_rights = enabled
        elif right == "wQ":
            self.castling_right.white_queen_side_rights = enabled
        elif right == "bK":
            self.castling_right.black_king_side_rights = enabled
        elif right == "bQ":
            self.castling_right.black_queen_side_rights = enabled

    def _confirm_search_move(self, move: Move) -> None:
        """Make a move at a search node without creating game-history records."""
        previous_clock = self.logs.moves_since_last_capture
        previous_last_move = self.logs.last_move
        revoked = self._apply_move_state(move)
        self.logs.advance_halfmove_clock(move)
        self.logs.last_move = move
        self._search_stack.append(
            (move, revoked, previous_clock, previous_last_move)
        )

    def _undo_search_move(self) -> None:
        """Unmake the most recent lightweight search move."""
        if not self._search_stack:
            return
        move, revoked, previous_clock, previous_last_move = self._search_stack.pop()
        self._undo_move_state(move, revoked)
        self.logs.moves_since_last_capture = previous_clock
        self.logs.last_move = previous_last_move

    # ---- Main-Flow ----
    def confirm_move(self,
        move:Move):
        """
        @brief Executes a move on the board, updating all related game states and logs.
    
        @details 
        This is the main entry point for move execution called by the Manager. It assumes the 
        move is already validated. It performs the physical board mutation, tracks castling rights 
        lost during this turn, updates the internal King position trackers, logs the move for 
        potential undo operations, updates material scores (handling both standard captures and 
        pawn promotions), and finally toggles the active player turn.
    
        @param move The Move object containing start/end coordinates, piece data, and flags.
        @return None
        """
        if self.search_mode:
            self._confirm_search_move(move)
            return

        revoked = self._apply_move_state(move)
        self.logs.add_entry(move, revoked)
        # Build the identity once and let the log update both the list and the
        # incremental counts.
        self.logs.append_position(self.position_key())
        return
    # 
    def undo_move(self):
        """
        @brief Reverts the most recently played move, restoring the game to its prior state.
    
        @details 
        Pops the latest move from the history log's undo stack. It perfectly mirrors `confirm_move` 
        in reverse: restoring lost castling rights, reverting the physical board matrix, returning 
        the King to its starting square, restoring captured material (and reversing promotion 
        material changes), and passing the turn back to the previous player.
    
        @return None 
        """
        if self.search_mode:
            self._undo_search_move()
            return

        entry: Move_log_entry = self.logs.process_undo()
        if not entry:
            return

        self._undo_move_state(entry.move, entry.revoked_rights)
        self.logs.pop_position()

        # A move can only be undone from a position that was playable, so a
        # terminal status left over from the move just undone must be cleared.
        if self.game_status is not Game_status.ONGOING:
            self.evaluate_game_status()
        return
    # 
    def redo_move(self):
        """
        @brief Re-applies a previously undone move, stepping forward in the game history.
    
        @details 
        Pops a move from the redo stack. Because the move is guaranteed to be fully legal, 
        it bypasses standard move validation. It re-applies all state changes exactly as 
        `confirm_move` would: physically moving the piece, re-revoking castling rights, 
        updating the King's destination, updating material scores, and toggling the turn.
    
        @return None (Exits early returning None if the redo stack is empty).
        """
        entry: Move_log_entry = self.logs.process_redo()
        if not entry:
            return

        self._apply_move_state(entry.move, entry.revoked_rights)
        self.logs.append_position(self.position_key())

        # The redone move may end the game (mate, stalemate, or a draw).
        self.evaluate_game_status()
        return
    #
     # ---- Cloning (for search/bot use, must never share mutable state with the original) ----
    def clone(self) -> 'Engine':
        """
        @brief Creates a fully independent copy of the engine's current state.

        @details Intended for a search-based bot: it can run apply_move/revert_move on the
                 clone's board as many times as it wants, mutate the clone's rights/log, etc.,
                 with zero risk of corrupting the live game the manager is displaying.

                 Board array and castling rights are copied by value (both are mutated in place
                 elsewhere in the engine, so the clone needs its own independent copies).
                 The move log's stacks are shallow-copied at the list level only: individual
                 Move_log_entry/Move objects are never mutated in place anywhere in this codebase
                 (only appended or popped), so it's safe for the clone and the original to share
                 the same entry objects - only the two list containers need to be distinct.

        @return A new Engine instance at the exact same position, fully decoupled from self.
        """
        new_engine = Engine()

        # 1. Scalar state - plain values, safe to copy directly
        new_engine.game_status = self.game_status
        new_engine.white_to_move = self.white_to_move
        new_engine.white_king = self.white_king
        new_engine.black_king = self.black_king
        new_engine.phase_value = self.phase_value

        # 2. Castling rights - a new instance, so flipping a right on the clone can never
        #    leak back and flip it on the original.
        new_engine.castling_right = Castling_rights(
            white_king_side_rights=self.castling_right.white_king_side_rights,
            white_queen_side_rights=self.castling_right.white_queen_side_rights,
            black_king_side_rights=self.castling_right.black_king_side_rights,
            black_queen_side_rights=self.castling_right.black_queen_side_rights,
        )

        # 3. Board - each row must be its own list, or Game_board.apply_move on the clone
        #    would mutate the exact same rows the original's board_state points at.
        new_engine.board_state.board = [row.copy() for row in self.board_state.board]

        # 4. Move log - copy the stacks themselves, not their contents (see docstring).
        new_engine.logs.undo_stack = self.logs.undo_stack.copy()
        new_engine.logs.redo_stack = self.logs.redo_stack.copy()
        new_engine.logs.moves_since_last_capture = self.logs.moves_since_last_capture
        # Position keys are immutable strings, so shallow copies are enough.
        new_engine.logs.position_history = self.logs.position_history.copy()
        new_engine.logs.position_counts = self.logs.position_counts.copy()
        new_engine.logs.last_move = self.logs.last_move

        # 5. new_engine.rules was already built inside Engine() above, pointing at
        #    new_engine's own board_state/logs - nothing left to rewire.

        return new_engine

    # ---- Position identity / draw rules ----
    def position_key(self) -> str:
        """
        @brief Builds the FIDE identity of the current position.

        @details Two positions repeat only when all of the following match:
                 the piece placement, the side to move, both players' castling
                 rights, and a *legal* en-passant capture being available.
                 The en-passant square is deliberately excluded when no legal
                 en-passant capture exists, as required by the standard rules.

        @return A compact, hashable string used by the repetition history.
        """
        board = "".join(map("".join, self.board_state.board))
        rights = "".join(
            (
                "K" if self.castling_right.white_king_side_rights else "",
                "Q" if self.castling_right.white_queen_side_rights else "",
                "k" if self.castling_right.black_king_side_rights else "",
                "q" if self.castling_right.black_queen_side_rights else "",
            )
        ) or "-"
        ep_target = self._legal_en_passant_target()
        ep = f"{ep_target[0]}{ep_target[1]}" if ep_target else "-"
        side = "w" if self.white_to_move else "b"
        return f"{board}|{side}|{rights}|{ep}"

    def _legal_en_passant_target(self) -> tuple[int, int] | None:
        """
        @brief Returns the en-passant target square only when a legal capture exists.

        @details The last move must be an enemy pawn's double step and the side
                 to move must have an adjacent pawn whose en-passant capture does
                 not leave its own king in check. This mirrors the rule that an
                 en-passant square only distinguishes positions when the capture
                 is actually playable.
        """
        last_move = self.logs.last_move
        if last_move is None and self.logs.undo_stack:
            last_move = self.logs.undo_stack[-1].move
        if last_move is None:
            return None

        if (
            not last_move.piece_moved
            or last_move.piece_moved[1] != "p"
            or last_move.end_sq is None
        ):
            return None

        start_row, start_col = last_move.start_sq
        end_row, end_col = last_move.end_sq
        if not (
            0 <= start_row < 8
            and 0 <= start_col < 8
            and 0 <= end_row < 8
            and 0 <= end_col < 8
        ):
            return None
        if start_col != end_col or abs(end_row - start_row) != 2:
            return None

        side_to_move = "w" if self.white_to_move else "b"
        # The pawn that just moved belongs to the opponent of the side to move.
        if last_move.piece_moved[0] == side_to_move:
            return None

        target = ((start_row + end_row) // 2, end_col)
        own_pawn = side_to_move + "p"
        for col in (end_col - 1, end_col + 1):
            if not (0 <= col < 8):
                continue
            if self.board_state.board[end_row][col] != own_pawn:
                continue
            # Reuse the generator's full validation so the simulated candidate
            # always has a real captured pawn and an empty target square.
            candidates = self.rules.generate_pawn_valid_moves(
                (end_row, col), self.white_to_move, last_move
            )
            for candidate in candidates:
                if candidate.is_enpassant and candidate.end_sq == target:
                    if self._is_legal_without_state_change(candidate):
                        return target
        return None

    def _is_legal_without_state_change(self, move: Move) -> bool:
        """Checks a single move's legality while leaving the board untouched."""
        legal = self.rules.pseudo_to_strict_legal(
            self.current_kings_position(),
            self.white_to_move,
            [move],
            stop_early=True,
        )
        return bool(legal)

    def _repetition_count(self) -> int:
        """
        @brief Number of times the current position has occurred in this game.

        @details The history always ends with the current position, so a normal
                 game returns at least 1. The current key is read from the end of
                 the history and counted from the incremental map maintained by
                 ``Move_log_system``; no full position rebuild or list scan is
                 needed during ordinary play.
        """
        history = self.logs.position_history
        if not history:
            current = self.position_key()
            self.logs.reset_position_history(current)
        else:
            current = history[-1]
        return max(1, self.logs.position_counts.get(current, 0))

    def is_insufficient_material(self) -> bool:
        """
        @brief Detects positions where checkmate is impossible (dead positions).

        @details Covered cases:
                 - king vs king;
                 - king + one minor piece vs king;
                 - king + bishop vs king + bishop with both bishops on the same
                   colour complex.
                 King + two knights vs king is intentionally *not* treated as a
                 dead position: checkmate can still occur, even if it cannot be
                 forced.
        """
        non_kings: list[tuple[str, tuple[int, int]]] = []
        for row in range(8):
            for col in range(8):
                piece = self.board_state.board[row][col]
                if piece == ".." or piece[1] == "K":
                    continue
                non_kings.append((piece, (row, col)))

        # Any pawn, rook, or queen keeps mate possible.
        if any(piece[1] in ("p", "R", "Q") for piece, _ in non_kings):
            return False

        # King vs king.
        if not non_kings:
            return True

        # A single bishop or knight cannot mate a lone king.
        if len(non_kings) == 1:
            return True

        # King + bishop vs king + bishop, same colour complex, is dead.
        if len(non_kings) == 2:
            (piece_a, square_a), (piece_b, square_b) = non_kings
            if (
                piece_a[1] == "B"
                and piece_b[1] == "B"
                and piece_a[0] != piece_b[0]
                and (square_a[0] + square_a[1]) % 2
                == (square_b[0] + square_b[1]) % 2
            ):
                return True

        return False

    # ---- Helpers ----
    def update_kings_position(self, location:tuple[int,int],piece:str):
        """
        @brief Updates the engine's internal trackers for the kings' locations.
    
        @details 
        Filters out non-king pieces automatically. If the piece is a King, it updates the 
        respective tracking variable (`self.white_king` or `self.black_king`) to the new location. 
        Crucial for efficiently calculating checks and pins without scanning the board for the king.
    
        @param location The (row, col) tuple representing the king's new square.
        @param piece The string representation of the piece (e.g., "wK", "bK").
        @return None
        """
        if not piece: return
        if "K" in piece:
            if 'b' in piece:
                self.black_king = location
            elif 'w' in piece:
                self.white_king = location
    # 
    def current_kings_position(self) -> tuple[int,int]:
        """
        @brief Retrieves the board coordinates of the current player's King.
    
        @details 
        Relies on `self.white_to_move` to determine which king's position to return. 
        Used heavily during move generation to pass the active king's location to ray-casting 
        and check-validation algorithms.
    
        @return tuple[int, int] The (row, col) coordinates of the active player's king.
        """
        if self.white_to_move:
            return self.white_king
        else:
            return self.black_king
    # 
    def all_legal_moves(self, stop_early: bool = False) -> list[Move]:
        """
        @brief Enumerates strictly legal moves for the side to move.

        @details
        Centralises the board scan used by checkmate detection, the bot, and the
        test helpers. Only pieces belonging to the active colour are considered;
        the per-piece validator also enforces that contract. When ``stop_early``
        is True the scan returns as soon as one legal move is found, which is
        sufficient for checkmate/stalemate detection.

        @param stop_early Return after the first legal move instead of collecting all.
        @return A list of strictly legal Move objects for the active colour.
        """
        own_color = "w" if self.white_to_move else "b"
        kings_pos = self.current_kings_position()
        legal_moves: list[Move] = []
        for row in range(8):
            for col in range(8):
                piece = self.board_state.get_selected_piece((row, col))
                if piece == ".." or piece[0] != own_color:
                    continue
                piece_moves = self.rules.get_move_suggestions(
                    (row, col),
                    kings_pos,
                    self.white_to_move,
                    stop_early=stop_early,
                    check_castling=True,
                    rights=self.castling_right,
                )
                legal_moves.extend(piece_moves)
                if stop_early and legal_moves:
                    return legal_moves
        return legal_moves

    def has_any_legal_moves(self) -> bool:
        """
        @brief Determines if the current player has any valid moves available.
    
        @details 
        Scans the board for pieces matching the current player's color and generates 
        their strict-legal moves (moves that do not leave/put the king in check). 
        Implements an early exit: the moment one legal move is found, it halts and returns True. 
        If this returns False, the game state is either Checkmate or Stalemate.
    
        @calls all_legal_moves()
        @return bool True if at least one strictly legal move exists, False otherwise.
        """
        return bool(self.all_legal_moves(stop_early=True))
    # 
    def evaluate_game_status(self):
        """
        @brief Evaluates the current state of the board to determine if the game has ended.
    
        @details 
        Checks for terminal game conditions in the correct priority order:
        1. Checkmate: The active player has no legal moves and their king is in check.
        2. Stalemate: The active player has no legal moves but their king is safe.
        3. Insufficient material: neither side can possibly deliver checkmate.
        4. Threefold repetition: the same position has occurred three times.
        5. 50-Move Rule: 100 half-moves (plies) have occurred without a capture (or pawn push).
        If none of these conditions are met, the game is flagged as ongoing.
    
        @calls has_any_legal_moves()
        @calls rules.king_in_check()
        @calls is_insufficient_material()
        @calls _repetition_count()
        @return Game_status The current status of the game (e.g., ONGOING, WHITE_WINS, STALEMATE).
        """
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
        # Draw by insufficient material (dead position)
        if self.is_insufficient_material():
            self.game_status = Game_status.DRAW_INSUFFICIENT_MATERIAL
            return self.game_status
        # Draw by threefold repetition
        if self._repetition_count() >= 3:
            self.game_status = Game_status.DRAW_BY_REPETITION
            return self.game_status
        # Draw by 50 moves
        count = self.logs.moves_since_last_capture 
        if count >= 100:
            self.game_status = Game_status.DRAW_50_MOVE
            return self.game_status
        self.game_status =  Game_status.ONGOING
        return self.game_status
    # 
    def revoke_castling_rights(self, move: Move) -> list[str]:
        """
        @brief Identifies and revokes castling rights based on piece movement or captures.
    
        @details 
        Analyzes a given move to see if it permanently disables castling. It checks:
        - King moves from their starting squares (revokes both side rights).
        - Rook moves from their starting squares (revokes that specific side's right).
        - Captures occurring on a rook's starting square (revokes that specific side's right).
        It strictly ensures that a right is only recorded as revoked if it was currently active, 
        preventing duplicate revocations or flawed undo state restorations.
    
        @param move The Move object being analyzed.
        @return list[str] A list of strings (e.g., "wK", "bQ") representing the exact rights revoked by this move.
        """
        revoked: list[str] = []
        p_move = move.piece_moved
        p_cap = move.piece_captured
        start_sq = move.start_sq
        end_sq = move.end_sq
        
        # White-pieces
        if p_move == "wK" and start_sq == HOME_SQUARES["wK"]:
            # FIXED: Only revoke and record if the right actually existed!
            if self.castling_right.white_king_side_rights:
                self.castling_right.white_king_side_rights = False
                revoked.append("wK")
            if self.castling_right.white_queen_side_rights:
                self.castling_right.white_queen_side_rights = False
                revoked.append("wQ")

        elif p_move == "wR" and start_sq == HOME_SQUARES["wKR"]:
            if self.castling_right.white_king_side_rights:
                self.castling_right.white_king_side_rights = False
                revoked.append("wK")

        elif p_move == "wR" and start_sq == HOME_SQUARES["wQR"]:
            if self.castling_right.white_queen_side_rights:
                self.castling_right.white_queen_side_rights = False
                revoked.append("wQ")
    
        # Black-pieces
        if p_move == "bK" and start_sq == HOME_SQUARES["bK"]:
            if self.castling_right.black_king_side_rights:
                self.castling_right.black_king_side_rights = False
                revoked.append("bK")
            if self.castling_right.black_queen_side_rights:
                self.castling_right.black_queen_side_rights = False
                revoked.append("bQ")

        elif p_move == "bR" and start_sq == HOME_SQUARES["bKR"]:
            if self.castling_right.black_king_side_rights:
                self.castling_right.black_king_side_rights = False
                revoked.append("bK")

        elif p_move == "bR" and start_sq == HOME_SQUARES["bQR"]:
            if self.castling_right.black_queen_side_rights:
                self.castling_right.black_queen_side_rights = False
                revoked.append("bQ")

        # Captures: Safely guarded against p_cap being None
        if p_cap == "wR" and end_sq == HOME_SQUARES["wKR"] and self.castling_right.white_king_side_rights:
            self.castling_right.white_king_side_rights = False
            revoked.append("wK") 
        if p_cap == "wR" and end_sq == HOME_SQUARES["wQR"] and self.castling_right.white_queen_side_rights:
            self.castling_right.white_queen_side_rights = False
            revoked.append("wQ")
        if p_cap == "bR" and end_sq == HOME_SQUARES["bKR"] and self.castling_right.black_king_side_rights:
            self.castling_right.black_king_side_rights = False
            revoked.append("bK")
        if p_cap == "bR" and end_sq == HOME_SQUARES["bQR"] and self.castling_right.black_queen_side_rights:
            self.castling_right.black_queen_side_rights = False
            revoked.append("bQ")
            
        return revoked
    # 
    def get_eval_percentages(self):
        """
        @brief Converts evaluate()'s raw centipawn score into a White/Black win-percentage
               split, for the UI eval bar only — never used in search/decision-making.
        @details Uses the same logistic curve Lichess uses to turn a centipawn advantage
                 into a win probability, rather than linear scaling. Linear makes small
                 advantages look more decisive than they are and never actually saturates.
        """
        cp = self.evaluate()  # positive = White ahead, matches evaluate()'s own convention
        cp = max(-1000, min(1000, cp))   # clamp
        white_pct = 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)
        black_pct = 100 - white_pct
        return (white_pct, black_pct)
    #
    def calculate_phase_value(self) -> int:
        """
        @brief Sums the PeSTO phase weights of every piece currently on the board.
        @details Promotions can legitimately push the total above the initial value of
                 24, so the stored value is deliberately left unclamped. `evaluate()`
                 clamps it only where it is used for midgame/endgame interpolation.
        """
        return sum(
            PHASE_WEIGHTS[piece[1]]
            for row in self.board_state.board
            for piece in row
            if piece != ".."
        )
    #
    def update_phase_value(self, piece: str, is_undo:bool=False, promoted_to:str| None=None):
        '''
        piece:str   for confirm_move(), and redo_move(),undo_move()    piece will be the captured_piece, But
                    increment for undo while decrement for others, opposite for promoted_to
        '''
        #   For captures:
        if piece:
            piece_captured = piece[1]
            if is_undo:
                self.phase_value += PHASE_WEIGHTS[piece_captured]
            else:
                self.phase_value -= PHASE_WEIGHTS[piece_captured]
        #   For promotions:
        if promoted_to:
            promotion_piece = promoted_to[1]
            if is_undo:
                self.phase_value -= PHASE_WEIGHTS[promotion_piece] 
            else:
                self.phase_value += PHASE_WEIGHTS[promotion_piece] 
    #
    def evaluate(self) -> int:
        mg = {"w": 0, "b": 0}
        eg = {"w": 0, "b": 0}
        # 
        for row in range(8):
            for col in range(8):
                piece = self.board_state.board[row][col]
                if piece == "..":
                    continue
                color, ptype = piece[0], piece[1]
                sq = self.psqt_index(row, col, color)

                mg[color] += MG_PIECE_VALUES[ptype] + MG_PSQT[ptype][sq]
                eg[color] += EG_PIECE_VALUES[ptype] + EG_PSQT[ptype][sq]

        mg_score = mg["w"] - mg["b"]
        eg_score = eg["w"] - eg["b"]
        #
        # Clamp only for interpolation: the stored phase may exceed 24 after promotions.
        phase = max(0, min(24, self.phase_value))
        return (mg_score * phase + eg_score * (24 - phase)) // 24
    #
    def psqt_index(self, row: int, col: int, color: str) -> int:
        """
        @brief Converts a board square + color into the flat index into MG_PSQT/EG_PSQT.
        @details The stored tables are Black's native orientation (chunk c = rank c+1,
                 ascending). White reads the same table with the row un-mirrored;
                 Black reads it with the row mirrored. See _populate_psqt() docstring.
        """
        if color == 'w':
            return row * 8 + col
        return (7 - row) * 8 + col

    # ---- For Manager's Access ----
    def is_enemy_piece(self,target_sq:tuple[int,int]) -> bool:
        return self.board_state.is_enemy_piece(target_sq, self.white_to_move)

    def is_empty_square(self,target_sq:tuple[int,int]) -> bool:
        return self.board_state.is_empty_square(target_sq)

    def get_move_suggestions(self, start_sq:tuple[int,int], stop_early:bool, check_castling:bool):
        kings_pos = self.current_kings_position()
        return self.rules.get_move_suggestions(start_sq, kings_pos, self.white_to_move, stop_early, check_castling, self.castling_right)

    def get_selected_piece(self, target_sq: tuple[int,int]) -> str:
        return self.board_state.get_selected_piece(target_sq)
    
class Move_validator:
    """
    @class Move_validator
    @brief The core rules engine responsible for chess move generation and validation.

    @details 
    This class acts as a decoupled validation layer. It evaluates the physical board 
    state and historical move log to determine legal piece movements, answering the 
    question of "what is allowed" without permanently altering the game state itself.

    @responsibilities
    1. Move Generation: Calculates pseudo-legal moves for all piece types based on board geometry.
    2. Rule Enforcement: Validates complex edge cases (Castling rights, En Passant, Promotions).
    3. King Safety: Filters pseudo-legal moves into strictly legal moves via temporary board simulations.

    @architecture_notes
    - State Mutation: Permanent piece movement is delegated to the `Game_board` system. 
    This class only triggers temporary apply/revert cycles for check validation.
    - History Tracking: Managing and storing move history is strictly delegated to the `Move_log` system.
    - Coordinate System: Uses 2D matrix indexing (x, y) where:
    `x` = Row (0-7, top-to-bottom)
    `y` = Col (0-7, left-to-right)
  Example: (2, 0) represents the 3rd row down, 1st column across.
"""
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
        # The public generator must never produce moves for the side that is not
        # to move, even when a caller passes a square directly (custom positions
        # and future FEN loading are the main reasons this guard matters).
        expected_color = "w" if white_to_move else "b"
        if piece[0] != expected_color:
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
            # A king can never be captured. Such positions are already illegal,
            # but filtering here keeps the public generator safe for hand-built
            # boards and future position loaders.
            if move.piece_captured and move.piece_captured[1] == "K":
                continue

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
        kings_position: tuple[int,int]) -> bool:
        """
        @brief Evaluates if a given king is currently under attack (in check).
    
        @details Utilizes highly optimized "Reverse Ray-Casting" with short-circuiting. 
                 Instead of generating all enemy moves, it imagines the King as various 
                 pieces and looks outward. If it "captures" an enemy piece capable of 
                 that movement, the King is in check. Queen checks are efficiently 
                 merged into the Bishop and Rook directional checks.
             
        @param white_to_move True if evaluating the White King, False for Black.
        @param kings_position Tuple (x, y) representing the King's location to check.
    
        @return True if the King is attacked, False otherwise.   
        """
        # 0.    |   Setup prefixes for reverse ray-casting
        row, col = kings_position
        enemy = "b" if white_to_move else "w"
        board = self.board_state.board

       # 1. Knights — check the 8 landing squares directly
        for dr, dc in [(2,1),(2,-1),(-2,-1),(-2,1),(1,2),(1,-2),(-1,-2),(-1,2)]:
            r, c = row+dr, col+dc
            if 0 <= r < 8 and 0 <= c < 8 and board[r][c] == enemy + "N":
                return True

        # 2. Diagonals — bishop/queen
        for dr, dc in [(1,1),(1,-1),(-1,1),(-1,-1)]:
            r, c = row+dr, col+dc
            while 0 <= r < 8 and 0 <= c < 8:
                piece = board[r][c]
                if piece != "..":
                    if piece == enemy+"B" or piece == enemy+"Q":
                        return True
                    break
                r += dr; c += dc

        # 3. Straights — rook/queen
        for dr, dc in [(1,0),(-1,0),(0,1),(0,-1)]:
            r, c = row+dr, col+dc
            while 0 <= r < 8 and 0 <= c < 8:
                piece = board[r][c]
                if piece != "..":
                    if piece == enemy+"R" or piece == enemy+"Q":
                        return True
                    break
                r += dr; c += dc

        # 4. Pawns — the two squares that would attack this square
        pawn_row = row - 1 if white_to_move else row + 1
        if 0 <= pawn_row < 8:
            for c in (col-1, col+1):
                if 0 <= c < 8 and board[pawn_row][c] == enemy + "p":
                    return True

        # 5. Enemy king adjacency
        for dr in (-1,0,1):
            for dc in (-1,0,1):
                if dr == 0 and dc == 0:
                    continue
                r, c = row+dr, col+dc
                if 0 <= r < 8 and 0 <= c < 8 and board[r][c] == enemy + "K":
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
        if not last_move or last_move.end_sq is None:
            return valid_moves
        if not last_move.piece_moved or last_move.piece_moved[1] != "p":
            return valid_moves

        last_start_x, last_start_y = last_move.start_sq
        last_end_x, last_end_y = last_move.end_sq

        # Check-01  The previous move must belong to the opponent.
        opponent_color = "b" if white_to_move else "w"
        if last_move.piece_moved[0] != opponent_color:
            return valid_moves

        # Check-02  It must be a straight two-square pawn advance.
        if last_start_y != last_end_y or abs(last_end_x - last_start_x) != 2:
            return valid_moves

        # Check-03  Our pawn must be immediately beside the advanced pawn.
        if last_end_x != start_x or abs(last_end_y - start_y) != 1:
            return valid_moves

        # Check-04  Defensive checks for custom boards: the captured pawn must
        # still be on its destination, and the en-passant target must be empty.
        if not (0 <= last_end_x < 8 and 0 <= last_end_y < 8):
            return valid_moves
        if (
            self.board_state.get_selected_piece((last_end_x, last_end_y))
            != last_move.piece_moved
        ):
            return valid_moves

        target = (start_x + direction, last_end_y)
        if not (0 <= target[0] < 8):
            return valid_moves
        if not self.board_state.is_empty_square(target):
            return valid_moves

        valid_moves.append(
            Move(
                start_sq=start_sq,
                end_sq=target,
                piece_moved=piece_moving,
                piece_captured=last_move.piece_moved,
                is_enpassant=True,
            )
        )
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

        # *** Check-03 *** | A right is only usable while its rook is still on
        # the home square. This matters for hand-built positions and future FEN
        # loading, where a stale rights flag could otherwise invent a castle.
        rook_type = "wR" if white_to_move else "bR"
        side_prefix = "w" if white_to_move else "b"
        king_side_rook_sq = CASTLE_ROOK_SQUARES[side_prefix + "K"][0]
        queen_side_rook_sq = CASTLE_ROOK_SQUARES[side_prefix + "Q"][0]
        if (
            king_side_rights
            and self.board_state.get_selected_piece(king_side_rook_sq) != rook_type
        ):
            king_side_rights = False
        if (
            queen_side_rights
            and self.board_state.get_selected_piece(queen_side_rook_sq) != rook_type
        ):
            queen_side_rights = False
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


class Move_log_system:
    """
    @class Move_log_system
    @brief Manages the sequential history of moves, enabling undo/redo functionality and tracking draw conditions.
    
    @details 
    This class acts as the historical record keeper for the chess engine. It strictly handles 
    history state management and separates it from physical board manipulation. By maintaining 
    an active stack and a reverted stack, it allows for timeline navigation. It enforces 
    the standard timeline branching rule (making a new move permanently clears the redo history). 
    Additionally, it tracks state-dependent chess mechanics, such as the 50-move rule 
    counter and immediate en-passant vulnerabilities.
    
    @note The 50-move counter is restored from the most recent remaining entry
          on undo, and from the entry being replayed on redo.

    @ivar undo_stack: list[Move_log_entry] The active timeline of moves played.
    @ivar redo_stack: list[Move_log_entry] The timeline of reverted moves available to be redone.
    @ivar position_history: list[str] Every position reached, ending with the current one.
    @ivar position_counts: dict[str, int] Occurrence counts for position_history, so
                          repetition checks are O(1) during ordinary play.
    @ivar last_move: Move | None The most recent move, including unlogged search
                     moves, so en-passant generation works in both modes.
    @ivar moves_since_last_capture: int Counter tracking half-moves for the 50-move draw rule.
    """
    def __init__(self):
        self.undo_stack:list[Move_log_entry] = []       # Everytime a move is made, it is stored in this 
        self.redo_stack:list[Move_log_entry] = []       # After every undo the popped entry is pushed into here   
        self.position_history: list[str] = []           # Every position reached, for threefold repetition
        self.position_counts: dict[str, int] = {}       # Incremental counts for the history above
        #
        self.last_move: Move | None = None
        self.moves_since_last_capture = 0           # Used for the 50-move rule (Draw condition)
    # 
    def reset_position_history(self, position_key: str) -> None:
        """Replace the repetition history with a single current position."""
        self.position_history = [position_key]
        self.position_counts = {position_key: 1}

    def append_position(self, position_key: str) -> None:
        """Append a position and increment its occurrence count."""
        self.position_history.append(position_key)
        self.position_counts[position_key] = (
            self.position_counts.get(position_key, 0) + 1
        )

    def pop_position(self) -> str | None:
        """Remove the current position and decrement its occurrence count."""
        if len(self.position_history) <= 1:
            return None
        position_key = self.position_history.pop()
        remaining = self.position_counts.get(position_key, 1) - 1
        if remaining > 0:
            self.position_counts[position_key] = remaining
        else:
            self.position_counts.pop(position_key, None)
        return position_key

    def advance_halfmove_clock(self, move: Move) -> None:
        """Update the 50-move counter without creating a history entry."""
        if move.piece_moved[1] == "p" or move.piece_captured:
            self.moves_since_last_capture = 0
        else:
            self.moves_since_last_capture += 1
    #
    def add_entry(self, 
        move:Move,
        revoked:list[str] | None = None):
        """
        @brief Logs a new move to the history and handles the 50-move rule state.
        
        @param move The executed Move object.
        @param revoked List of castling rights revoked by this move.
        """
        if revoked is None:
            revoked = []

        self.advance_halfmove_clock(move)

        # Add the new entry in undo_stack
        entry = Move_log_entry(move,revoked, self.moves_since_last_capture)
        self.undo_stack.append(entry)
        self.last_move = move

        # All new moves clear the redo_stack. [ Branching-Rule ]
        self.redo_stack.clear()
    # 
    def process_undo(self) -> Move_log_entry | None:
        """
        @brief Pops the most recent move to revert the game state.
        @return The Move_log_entry to undo, or None if the stack is empty.
        """
        # Check-01
        if not self.undo_stack:
            return None

        # 2. Extract the data to use
        entry:Move_log_entry = self.undo_stack.pop()

        # 3. Update the since_last_capture for if a capture was undone
        self.moves_since_last_capture = 0
        if self.undo_stack:
            self.moves_since_last_capture = self.undo_stack[-1].moves_since_last_capture

        # 4. Save it for future use
        self.redo_stack.append(entry)
        self.last_move = (
            self.undo_stack[-1].move if self.undo_stack else None
        )

        # 5. Return data
        return (entry)
    # 
    def process_redo(self) -> Move_log_entry | None:
        """
        @brief Restores a previously undone move.
        @return The Move_log_entry to redo, or None if the stack is empty.
        """
        if not self.redo_stack:
            return None
        
        # Extract info
        entry:Move_log_entry = self.redo_stack.pop()

        #
        self.moves_since_last_capture = entry.moves_since_last_capture

        # Push it back into the active history i.e self.undo_stack
        self.undo_stack.append(entry)
        self.last_move = entry.move

        # Return the data to update game-state
        return (entry)
    # 
    def move_at_index(self, index: int) -> Move | None:
        """
        @brief Retrieves a specific Move object from the undo stack.
        @return The Move object at the given index, or None if out of bounds.
        """
        if index < 0 or index >= len(self.undo_stack):
            return None
        
        return self.undo_stack[index].move
    # 
    def get_last_move_for_enpassant(self, start_row: int) -> Move | None:
        """
        @brief Fetches the immediate previous move, but only if the evaluating 
               pawn is situated on a valid en-passant attack row (rank 4 or 5).
               
        @param start_row The row index (0-7) of the attacking pawn.
        @return The last Move object if criteria are met, otherwise None.
        """
        if start_row not in (3, 4):
            return None
        if self.last_move is not None:
            return self.last_move
        last_index = len(self.undo_stack) - 1
        return self.move_at_index(last_index)
    # 
    def was_last_move_en_passant(self) -> bool:
        """
        @brief Checks if the most recent move in history was an en-passant capture.
        """
        if not self.undo_stack:
            return False
        return self.undo_stack[-1].move.is_enpassant
# 
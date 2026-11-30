from Engine.chess_engine import Engine,Move, MG_PIECE_VALUES
import math,random,threading,time
class Bot:
    def __init__(
        self,
        depth:int = 3,
        time_limit: float | None = None,
        stop_event: threading.Event | None = None,
    ):
        self.engine = Engine()
        self.depth:int = depth
        self.time_limit = time_limit          # None = search every requested depth
        self._deadline: float | None = None
        self._aborted = False
        self._stop_event = (
            stop_event if stop_event is not None else threading.Event()
        )

    def choose_move(
        self,
        engine:Engine,
        stop_event: threading.Event | None = None,
    ) -> Move | None:
        """
        @brief The entry point for the manager to get the bot's move.
        @details Iterative deepening from depth 1 up to ``self.depth``. When a time
                 limit or stop event fires, the current depth is abandoned and the
                 best move from the last completed depth is returned. ``engine`` is
                 expected to be a private clone owned by the caller; search moves
                 use the engine's lightweight mode and leave it exactly as found.
        """
        if stop_event is not None:
            self._stop_event = stop_event
        self.engine = engine
        self._aborted = False
        self._deadline = (
            time.monotonic() + self.time_limit
            if self.time_limit is not None
            else None
        )

        self.engine.set_search_mode(True)
        try:
            # A legal fallback guarantees a move even if cancellation is immediate.
            valid_moves = self._get_all_legal_moves()
            if not valid_moves:
                return None
            fallback = random.choice(valid_moves)

            # Never replace a completed result with a partial one.
            best_move = None
            for depth in range(1, self.depth + 1):
                if self._should_abort():
                    break
                move = self._search_root(depth)
                if self._aborted or move is None:
                    break
                best_move = move
                if self._should_abort():
                    break

            return best_move if best_move is not None else fallback
        finally:
            self.engine.set_search_mode(False)

    def stop(self) -> None:
        """Cancel the active search at the next safe point."""
        self._aborted = True
        self._stop_event.set()

    def _search_root(self, depth: int) -> Move | None:
        """
        @brief Runs one full-width alpha-beta search at the given depth.
        @return The best root move, or None when the position has no legal moves.
        """
        valid_moves = self._get_all_legal_moves()
        if not valid_moves:
            return None
        random.shuffle(valid_moves)     # Shuffle moves so, moves wont be repeated in same states of diff games.

        maximizing = self.engine.white_to_move
        best_move = None
        best_score = -math.inf if maximizing else math.inf
        alpha = -math.inf
        beta = math.inf

        for move in valid_moves:
            if self._should_abort():
                break
            # The engine makes its move.
            self.engine.confirm_move(move)
            # 1 move already made, -> depth - 1
            score = self._minimax(depth - 1, alpha, beta)
            # Return board to starting position
            self.engine.undo_move()
            if self._aborted:
                break
            # Update the best_score
            if maximizing:
                if score > best_score:  # Maximizer
                    best_score = score
                    best_move = move
                alpha = max(alpha, best_score)
            else:
                if score < best_score:  # Minimizer
                    best_score = score
                    best_move = move
                beta = min(beta, best_score)

        return best_move

    def _time_up(self) -> bool:
        expired = self._deadline is not None and time.monotonic() >= self._deadline
        if expired:
            self._aborted = True
        return expired

    def _should_abort(self) -> bool:
        """True when either the time budget or an explicit stop event fired."""
        if self._stop_event.is_set():
            self._aborted = True
            return True
        return self._time_up()

    # ---- Helpers ----
    def _get_all_legal_moves(self) -> list[Move]:
        """
        @brief Helper function to fetch all legal moves for the active colour.
        """
        return self.engine.all_legal_moves()

    def _order_moves(self, moves: list[Move]) -> list[Move]:
        def score(move):
            if move.piece_captured:
                victim = MG_PIECE_VALUES[move.piece_captured[1]]
                attacker = MG_PIECE_VALUES[move.piece_moved[1]]
                return victim - attacker   # capturing a queen with a pawn ranks highest
            return 0
        return sorted(moves, key=score, reverse=True)
    
    def _evaluate_board(self) -> float:
        """
        @brief Static evaluation. Positive scores favor White, negative favor Black.
        """
        return self.engine.evaluate()

    def _minimax(self, depth:int, alpha:int, beta:int):
        """
        @brief The recursive brain of the bot.
        """
        # Base_Case-00  |   Time or cancellation expired; unwind without using this branch.
        if self._should_abort():
            return self._evaluate_board()

        # Base_Case-01  |   We reached the bottom of our search tree
        if depth == 0:
            return self._evaluate_board()
        
        valid_moves = self._get_all_legal_moves()
        valid_moves = self._order_moves(valid_moves)

        # Base_Case-02  |   Is the game over ? 
        if not valid_moves:
            kings_position = self.engine.current_kings_position()
            if self.engine.rules.king_in_check(self.engine.white_to_move, kings_position):
                # Checkmate: Return a massive score favoring the winning side
                score  = -99999 if self.engine.white_to_move else 99999
                return score
            # Stalemate
            return 0 

        # Recursive_Case|   Get the hightest rated move, with depth - 1
        if self.engine.white_to_move:
            max_eval = - math.inf
            for move in valid_moves:
                self.engine.confirm_move(move)
                evaluation = self._minimax(depth-1, alpha,beta)
                self.engine.undo_move()
                if self._aborted:
                    return max_eval
                max_eval = max(max_eval, evaluation)
                alpha = max (alpha,evaluation)
                # print(f"[BOT]:  |   Move:({move.start_sq},{move.end_sq})    |   Score:  {evaluation}")
                # Pruning condition: Beta Cutoff
                if beta <= alpha:
                    # print("---------[BOT]: |   Pruning Condition Met    |   Beta-Cutoff     |   Ending Tree.")
                    break
            return max_eval
        else:
            min_eval = math.inf
            for move in valid_moves:
                self.engine.confirm_move(move)
                evaluation = self._minimax(depth-1, alpha,beta)
                self.engine.undo_move()
                if self._aborted:
                    return min_eval
                min_eval = min(min_eval,evaluation)
                beta = min(beta, evaluation)
                # Pruning condition: Alpha Cutoff   
                if beta <= alpha:
                    # print("---------[BOT]: |   Pruning Condition Met    |   Alpha-Cutoff     |   Ending Tree.")
                    break
                # print(f"[BOT]:  |   Move:({move.start_sq},{move.end_sq})    |   Score:  {evaluation}")
            return min_eval 
       
        
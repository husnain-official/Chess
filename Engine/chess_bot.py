from Engine.chess_engine import Engine,Move, MG_PIECE_VALUES
import math,random
class Bot:
    def __init__(self, depth:int = 3):
        self.engine = Engine()
        self.depth:int = depth

    def choose_move(self, engine:Engine) -> Move:
        """
        @brief The entry point for the manager to get the bot's move.
        """
        # 1. Update the internal engine.
        self.engine = engine
        # 2. Initilize variables
        best_move = None
        if self.engine.white_to_move:
            best_score = - math.inf     # White will maximise the score
        else:
            best_score = math.inf       # Black will minimize the score
        alpha = -math.inf
        beta = +math.inf

        valid_moves = self._get_all_legal_moves()
        random.shuffle(valid_moves)     # Shuffle moves so, moves wont be repeated in same states of diff games.
        # 3.
        for move in valid_moves:
            # The engine makes its move.
            self.engine.confirm_move(move)  
            # 1 move already made, -> depth - 1
            score = self._minimax(self.depth-1, alpha, beta)
            # Return borad to starting position
            self.engine.undo_move()  
            # Update the best_score
            if self.engine.white_to_move:   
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

    # ---- Helpers ----
    def _get_all_legal_moves(self) -> list[Move]:
        """
        @brief Helper function to loop the board and fetch all valid moves for the active color.
        """
        legal = []
        color = "w" if self.engine.white_to_move else "b"
        for row in range(8):
            for col in range(8):
                piece = self.engine.board_state.get_selected_piece((row,col))
                if piece != ".." and piece[0] == color:
                    piece_moves = self.engine.get_move_suggestions(
                        start_sq= (row,col),
                        stop_early= False,
                        check_castling= True
                    )
                    legal.extend(piece_moves)
        return legal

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
                min_eval = min(min_eval,evaluation)
                beta = min(beta, evaluation)
                # Pruning condition: Alpha Cutoff   
                if beta <= alpha:
                    # print("---------[BOT]: |   Pruning Condition Met    |   Alpha-Cutoff     |   Ending Tree.")
                    break
                # print(f"[BOT]:  |   Move:({move.start_sq},{move.end_sq})    |   Score:  {evaluation}")
            return min_eval 
       
        
from Engine.chess_engine import Engine,Move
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

        valid_moves = self._get_all_legal_moves()
        random.shuffle(valid_moves)     # Shuffle moves so, moves wont be repeated in same states of diff games.
        # 3.
        for move in valid_moves:
            # The engine makes its move.
            self.engine.confirm_move(move)  
            # 1 move already made, -> depth - 1
            score = self._minimax(self.depth-1)
            # Return borad to starting position
            self.engine.undo_move()  
            # Update the best_score
            if self.engine.white_to_move:   
                if score > best_score:  # Maximizer
                    best_score = score
                    best_move = move
            else:
                if score < best_score:  # Minimizer
                    best_score = score
                    best_move = move
        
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
    
    def _evaluate_board(self) -> float:
        """
        @brief Static evaluation. Positive scores favor White, negative favor Black.
        """
        return self.engine.evaluate()

    def _minimax(self, depth:int):
        """
        @brief The recursive brain of the bot.
        """
        valid_moves = self._get_all_legal_moves()
        # Base_Case-01  |   Is the game over ? 
        if not valid_moves:
            kings_position = self.engine.current_kings_position()
            if self.engine.rules.king_in_check(self.engine.white_to_move, kings_position):
                # Checkmate: Return a massive score favoring the winning side
                score  = -99999 if self.engine.white_to_move else 99999
            # Stalemate
            return 0 

        # Base_Case-02  |   We reached the bottom of our search tree
        if depth == 0:
            return self._evaluate_board()

        # Recursive_Case|   Get the hightest rated move, with depth - 1
        if self.engine.white_to_move:
            max_eval = - math.inf
            for move in valid_moves:
                self.engine.confirm_move(move)
                evaluation = self._minimax(depth-1)
                self.engine.undo_move()
                max_eval = max(max_eval, evaluation)
                print(f"[BOT]:  |   Move:({move.start_sq},{move.end_sq})    |   Score:  {evaluation}")
            return max_eval
        else:
            min_eval = math.inf
            for move in valid_moves:
                self.engine.confirm_move(move)
                evaluation = self._minimax(depth-1)
                self.engine.undo_move()
                min_eval = min(min_eval,evaluation)
                print(f"[BOT]:  |   Move:({move.start_sq},{move.end_sq})    |   Score:  {evaluation}")
            return min_eval 
       
        
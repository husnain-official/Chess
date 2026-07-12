# Chess Project Status

## 🟢 Fully Implemented Features

**1. Board and Rendering (`board.py`)**
* **Game Window:** Pygame initialization, clock/framerate control, and the main game loop.
* **Board Graphics:** Drawing an 8x8 checkerboard pattern using customizable colors ("white" and "coral").
* **Piece Graphics:** Loading piece `.png` images and scaling them correctly to fit the dynamically calculated `square_size`. Rendering them on the correct squares based on the internal game state.
* **Visual Aids:** Drawing semi-transparent green highlight squares on valid target destination squares (`draw_suggestions`).

**2. Input Handling (`board.py`)**
* **Click Logic:** Mapping physical pixel coordinates to `(row, col)` board coordinates.
* **State Machine:** A functioning two-click system:
    * **First Click:** Selects a piece, verifies it belongs to the current player, and generates valid move suggestions.
    * **Second Click:** Verifies the clicked square is within the suggested valid moves, executes the move, and toggles the player's turn.
* **Deselection:** Clicking the same piece twice cleanly aborts the move and clears the memory.
* **Turn Enforcement:** Hard blocks preventing a player from selecting the opponent's pieces on their turn.

**3. Internal Engine & Game State (`chess_engine.py`)**
* **Memory Structure:** 2D array representation of the 8x8 board and pieces.
* **Turn Tracking:** Boolean `white_turn` variable that properly toggles after a successful move.
* **Memory Updates:** The `move_piece` function correctly swaps the old square to `..` and assigns the piece string to the new square.

**4. Basic Piece Move Generation (`chess_engine.py`)**
* **Collision Detection:** The `get_sliding_moves` function properly stops a sliding piece if it hits an edge, a friendly piece, or an enemy piece.
* **Captures:** Automatically appending enemy piece locations to the valid moves array if they block a path.
* **Rooks:** Horizontal and vertical sliding moves.
* **Bishops:** Diagonal sliding moves.
* **Queens:** A combination of Rook and Bishop move sets.
* **Knights:** "L" shaped jumps that ignore collision along the path.
* **Pawns:** * 1-square forward push.
    * 2-square forward push if on their starting rank.
    * Diagonal captures of enemy pieces.
* **Kings:** Basic 1-square movement in all 8 directions.

---

## 🔴 Missing / Left to Implement

**1. Advanced Rules & Mechanics**
* **Check and Checkmate Validation:** There is currently no logic ensuring a player's move doesn't leave their King in check, nor logic restricting moves *to* only those that resolve an active check.
* **Pins:** Pieces protecting the King can currently move away, exposing the King.
* **Castling:** Kings cannot currently castle with Rooks (missing move generation logic, memory shifting for two pieces at once, and checking castling rights/path safety).
* **En Passant:** Pawns do not track the opponent's previous move to execute the special diagonal capture rule (you have left a comment hook for this).
* **Pawn Promotion Execution:** * The engine stub `pawn_promotion` exists but only contains a `pass`.
    * The `board.py` notes the need for UI input to pick the promotion piece, but it is not built.

**2. Engine Enhancements**
* **Move Logging:** `self.move_log = []` is initialized in the Engine but is never populated. It needs to store a history of moves (likely useful for Undos and En Passant logic).
* **Capture Tracking:** While captures happen visually and in memory (the piece is overwritten), the game does not keep track of "captured pieces" to display an advantage score or graveyard.
* **Endgame Conditions:** Stalemate, 50-move rule, and 3-fold repetition are not implemented. 

**3. UI / Polish**
* **Right-Click / Middle-Click:** Placeholders exist in `board.py` but do nothing. (Often used in chess apps to draw arrows or highlight squares manually).
* **Game Over Screen:** When a checkmate or stalemate occurs, there is no system to freeze the board and display a victory/draw message.
* **Board Orientation:** The board is currently locked in white's perspective. It does not flip if playing local multiplayer.
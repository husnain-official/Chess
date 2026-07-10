class Engine:
    def __init__(self):
       # for now i am creating a temporary game state until i have actually created one in the cpp engine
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
        self.white_turn = True
        self.move_log = []
        self.move_system = Move(self.game_state) # idk about this decision


# Responsibilites:
# For moving the pieces in the memory, checking if the move is valid or not, highlight the valid moves
class Move:
    def __init__(self, board_state: list[list[str]]):
        pass

    def move_piece(location: tuple[int,int], board_state:[list[list[str]]]):
        if (not(is_a_piece(location, board_state))):
            return
        # To reach here, means a piece is selected




    # --- Helpers ---
    def is_a_piece(location: tuple[int,int], board_state:[list[list[str]]]) -> bool:
        x = location[0]
        y = location[1]
        if board_state[x,y] != "..":
            return True
        return False

    
    
    

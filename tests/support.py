"""Test-only helpers for the Tabiya engine.

Nothing in this module is imported by production code. It exists because the
engine has no FEN loader, so tests need a small, explicit way to build arbitrary
positions without changing ``Engine/``.

The engine's ``Engine.__init__`` derives ``phase_value`` from the initial board,
but ``load_position`` assigns a custom board directly, so it recomputes the phase
from the supplied material using the engine's own ``calculate_phase_value``
helper. That keeps evaluation tests honest for arbitrary positions.
"""

from __future__ import annotations

import copy

from Engine.chess_engine import Castling_rights, Engine, Move, PHASE_WEIGHTS

START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


def _parse_fen(fen: str) -> tuple[list[list[str]], str, str]:
    parts = fen.split()
    placement, turn, castling = parts[0], parts[1], parts[2]

    board: list[list[str]] = []
    for row in placement.split("/"):
        rank: list[str] = []
        for char in row:
            if char.isdigit():
                rank.extend([".."] * int(char))
            else:
                color = "w" if char.isupper() else "b"
                piece_type = "p" if char.lower() == "p" else char.upper()
                rank.append(color + piece_type)
        if len(rank) != 8:
            raise ValueError(f"Bad FEN rank {row!r} in {fen!r}")
        board.append(rank)
    if len(board) != 8:
        raise ValueError(f"Bad FEN placement in {fen!r}")
    return board, turn, castling


def true_phase(engine: Engine) -> int:
    """Phase implied by the pieces currently on the board (PeSTO weights)."""
    return sum(
        PHASE_WEIGHTS[piece[1]]
        for row in engine.board_state.board
        for piece in row
        if piece != ".."
    )


def load_position(fen: str = START_FEN, last_move: Move | None = None) -> Engine:
    """Build an ``Engine`` at the given FEN.

    ``last_move`` is only needed for positions whose legal moves depend on the
    previous move (en passant). It is appended to the log exactly as the engine
    would have logged it.
    """
    board, turn, castling = _parse_fen(fen)

    engine = Engine()
    engine.board_state.board = board
    engine.white_to_move = turn == "w"
    engine.castling_right = Castling_rights(
        white_king_side_rights="K" in castling,
        white_queen_side_rights="Q" in castling,
        black_king_side_rights="k" in castling,
        black_queen_side_rights="q" in castling,
    )

    for row in range(8):
        for col in range(8):
            if board[row][col] == "wK":
                engine.white_king = (row, col)
            elif board[row][col] == "bK":
                engine.black_king = (row, col)

    engine.phase_value = engine.calculate_phase_value()

    if last_move is not None:
        engine.logs.add_entry(last_move)

    # The engine was constructed at the standard start position; replace its
    # repetition baseline with the position actually loaded.
    engine.logs.position_history = [engine.position_key()]

    return engine


def all_legal_moves(engine: Engine) -> list[Move]:
    moves: list[Move] = []
    color = "w" if engine.white_to_move else "b"
    for row in range(8):
        for col in range(8):
            piece = engine.board_state.board[row][col]
            if piece != ".." and piece[0] == color:
                moves.extend(
                    engine.get_move_suggestions((row, col), False, True)
                )
    return moves


def perft(engine: Engine, depth: int) -> int:
    """Count leaf nodes of the legal move tree (standard perft)."""
    if depth == 0:
        return 1

    nodes = 0
    for move in all_legal_moves(engine):
        engine.confirm_move(move)
        nodes += perft(engine, depth - 1)
        engine.undo_move()
    return nodes


def find_move(
    engine: Engine,
    start: tuple[int, int],
    end: tuple[int, int],
    **attributes: object,
) -> Move:
    """Return the first legal move matching start/end and optional Move fields."""
    candidates = [
        move
        for move in engine.get_move_suggestions(start, False, True)
        if move.end_sq == end
    ]
    for name, value in attributes.items():
        candidates = [m for m in candidates if getattr(m, name) == value]
    if not candidates:
        raise AssertionError(
            f"No legal move {start}->{end} matching {attributes!r}"
        )
    return candidates[0]


def play(
    engine: Engine,
    moves: list[tuple[tuple[int, int], tuple[int, int]] | tuple[tuple[int, int], tuple[int, int], dict]],
) -> None:
    """Apply a scripted list of moves.

    Each item is ``(start, end)`` or ``(start, end, {"promoted_to": "wQ"})``.
    """
    for spec in moves:
        start, end = spec[0], spec[1]
        attributes = spec[2] if len(spec) > 2 else {}
        engine.confirm_move(find_move(engine, start, end, **attributes))


def snapshot(engine: Engine) -> dict:
    """Copy the state that undo/redo must restore exactly."""
    return {
        "board": copy.deepcopy(engine.board_state.board),
        "castling": copy.deepcopy(engine.castling_right),
        "white_to_move": engine.white_to_move,
        "moves_since_last_capture": engine.logs.moves_since_last_capture,
        "phase": engine.phase_value,
    }


def assert_same_state(
    engine: Engine,
    expected: dict,
    *,
    include_phase: bool = True,
) -> None:
    assert engine.board_state.board == expected["board"]
    assert engine.castling_right == expected["castling"]
    assert engine.white_to_move == expected["white_to_move"]
    assert (
        engine.logs.moves_since_last_capture
        == expected["moves_since_last_capture"]
    )
    if include_phase:
        assert engine.phase_value == expected["phase"]


def mirror(engine: Engine) -> Engine:
    """Return the same position with colors swapped and the board flipped."""
    flipped = [
        [
            ".." if piece == ".." else ("b" if piece[0] == "w" else "w") + piece[1]
            for piece in row
        ]
        for row in reversed(engine.board_state.board)
    ]

    mirrored = Engine()
    mirrored.board_state.board = flipped
    mirrored.white_to_move = not engine.white_to_move
    mirrored.castling_right = Castling_rights(
        white_king_side_rights=engine.castling_right.black_king_side_rights,
        white_queen_side_rights=engine.castling_right.black_queen_side_rights,
        black_king_side_rights=engine.castling_right.white_king_side_rights,
        black_queen_side_rights=engine.castling_right.white_queen_side_rights,
    )

    for row in range(8):
        for col in range(8):
            if flipped[row][col] == "wK":
                mirrored.white_king = (row, col)
            elif flipped[row][col] == "bK":
                mirrored.black_king = (row, col)

    mirrored.phase_value = engine.phase_value
    mirrored.logs.position_history = [mirrored.position_key()]
    return mirrored

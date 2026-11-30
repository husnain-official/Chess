"""Move-generation contract: ownership, enumeration, and king safety."""

from tests.support import load_position


def test_wrong_side_piece_is_not_generated():
    # Black is to move; the white rook on h1 must not be selectable.
    engine = load_position("4k3/8/8/8/8/8/8/4K2R b - - 0 1")

    assert engine.get_move_suggestions((7, 7), False, True) == []
    assert all(move.piece_moved[0] == "b" for move in engine.all_legal_moves())


def test_all_legal_moves_matches_manual_piece_scan():
    engine = load_position()

    moves = engine.all_legal_moves()

    assert len(moves) == 20
    assert all(move.piece_moved[0] == "w" for move in moves)


def test_all_legal_moves_stop_early_returns_one_move():
    engine = load_position()

    moves = engine.all_legal_moves(stop_early=True)

    assert len(moves) == 1
    assert moves[0].piece_moved[0] == "w"


def test_king_capture_is_never_generated():
    # The white rook on e1 can geometrically reach the black king on e2.
    # A legal move generator must never expose a king capture, even for a
    # hand-built position where the side to move is otherwise inconsistent.
    engine = load_position("8/8/8/8/8/K7/4k3/4R3 w - - 0 1")

    moves = engine.get_move_suggestions((7, 4), False, True)

    assert all(
        not (move.piece_captured and move.piece_captured[1] == "K")
        for move in moves
    )
    assert (6, 4) not in {move.end_sq for move in moves}

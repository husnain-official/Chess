"""Castling generation must require the correct rook on its home square."""

from tests.support import load_position


def _castles(engine, start_sq):
    return [
        move
        for move in engine.get_move_suggestions(start_sq, False, True)
        if move.castle_side
    ]


def test_white_castling_requires_rooks():
    engine = load_position("4k3/8/8/8/8/8/8/4K3 w KQ - 0 1")

    assert _castles(engine, (7, 4)) == []


def test_black_castling_requires_rooks():
    engine = load_position("4k3/8/8/8/8/8/8/4K3 b kq - 0 1")

    assert _castles(engine, (0, 4)) == []


def test_white_king_side_castling_with_rook():
    engine = load_position("4k3/8/8/8/8/8/8/4K2R w K - 0 1")

    assert [move.castle_side for move in _castles(engine, (7, 4))] == ["wK"]


def test_white_queen_side_castling_with_rook():
    engine = load_position("4k3/8/8/8/8/8/8/R3K3 w Q - 0 1")

    assert [move.castle_side for move in _castles(engine, (7, 4))] == ["wQ"]


def test_missing_rook_disables_only_that_white_side():
    engine = load_position("4k3/8/8/8/8/8/8/R3K3 w KQ - 0 1")

    assert [move.castle_side for move in _castles(engine, (7, 4))] == ["wQ"]


def test_missing_rook_disables_only_that_black_side():
    engine = load_position("4k2r/8/8/8/8/8/8/4K3 b kq - 0 1")

    assert [move.castle_side for move in _castles(engine, (0, 4))] == ["bK"]

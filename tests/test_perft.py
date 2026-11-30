"""Move-generation correctness: perft plus targeted rule checks."""

import pytest

from Engine.chess_engine import Move
from tests.support import START_FEN, load_position, perft, play

FAST_PERFT_CASES = [
    ("start-d1", START_FEN, 1, 20),
    ("start-d2", START_FEN, 2, 400),
    ("start-d3", START_FEN, 3, 8902),
    (
        "kiwipete-d1",
        "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        1,
        48,
    ),
    (
        "kiwipete-d2",
        "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        2,
        2039,
    ),
    ("pos3-d1", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 1, 14),
    ("pos3-d2", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 2, 191),
    ("pos3-d3", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 3, 2812),
    (
        "pos4-d1",
        "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
        1,
        6,
    ),
    (
        "pos4-d2",
        "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
        2,
        264,
    ),
    (
        "pos4-d3",
        "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
        3,
        9467,
    ),
    (
        "pos5-d1",
        "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
        1,
        44,
    ),
    (
        "pos5-d2",
        "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
        2,
        1486,
    ),
    (
        "pos6-d1",
        "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
        1,
        46,
    ),
    (
        "pos6-d2",
        "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
        2,
        2079,
    ),
]

SLOW_PERFT_CASES = [
    ("start-d4", START_FEN, 4, 197281),
    (
        "pos3-d4",
        "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
        4,
        43238,
    ),
    (
        "kiwipete-d3",
        "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        3,
        97862,
    ),
    (
        "pos5-d3",
        "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
        3,
        62379,
    ),
    (
        "pos6-d3",
        "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
        3,
        89890,
    ),
]


@pytest.mark.parametrize(
    "name,fen,depth,expected",
    FAST_PERFT_CASES,
    ids=[case[0] for case in FAST_PERFT_CASES],
)
def test_perft(name, fen, depth, expected):
    assert perft(load_position(fen), depth) == expected


@pytest.mark.slow
@pytest.mark.parametrize(
    "name,fen,depth,expected",
    SLOW_PERFT_CASES,
    ids=[case[0] for case in SLOW_PERFT_CASES],
)
def test_perft_slow(name, fen, depth, expected):
    assert perft(load_position(fen), depth) == expected


def test_en_passant_is_generated():
    last_move = Move(start_sq=(1, 3), piece_moved="bp", end_sq=(3, 3))
    engine = load_position("4k3/8/8/3pP3/8/8/8/4K3 w - - 0 1", last_move)

    en_passant = [
        move
        for move in engine.get_move_suggestions((3, 4), False, True)
        if move.is_enpassant
    ]

    assert len(en_passant) == 1
    assert en_passant[0].end_sq == (2, 3)
    assert en_passant[0].piece_captured == "bp"


def test_en_passant_that_exposes_own_king_is_illegal():
    # White Ka5, pawn e5; black rook h5, pawn d5 has just double-stepped.
    # Capturing d6 would remove both pawns from rank 5 and expose the king.
    last_move = Move(start_sq=(1, 3), piece_moved="bp", end_sq=(3, 3))
    engine = load_position("8/8/8/K2pP2r/8/8/8/7k w - - 0 1", last_move)

    moves = engine.get_move_suggestions((3, 4), False, True)

    assert not any(move.is_enpassant for move in moves)
    assert any(move.end_sq == (2, 4) for move in moves)


def test_en_passant_requires_an_immediate_double_step():
    # The pawn on d5 is adjacent, but the last move was a knight move, so
    # there is no en-passant right.
    last_move = Move(start_sq=(0, 1), piece_moved="bN", end_sq=(2, 2))
    engine = load_position("4k3/8/2n5/3pP3/8/8/8/4K3 w - - 0 1", last_move)

    moves = engine.get_move_suggestions((3, 4), False, True)

    assert not any(move.is_enpassant for move in moves)


def test_en_passant_requires_the_captured_pawn_to_be_present():
    # The log claims a double step, but the black pawn is missing from d5.
    last_move = Move(start_sq=(1, 3), piece_moved="bp", end_sq=(3, 3))
    engine = load_position("4k3/8/8/4P3/8/8/8/4K3 w - - 0 1", last_move)

    moves = engine.get_move_suggestions((3, 4), False, True)

    assert not any(move.is_enpassant for move in moves)


def test_en_passant_requires_an_empty_target_square():
    # A black knight occupies d6, the square the en-passant capture would use.
    last_move = Move(start_sq=(1, 3), piece_moved="bp", end_sq=(3, 3))
    engine = load_position("4k3/8/3n4/3pP3/8/8/8/4K3 w - - 0 1", last_move)

    moves = engine.get_move_suggestions((3, 4), False, True)

    assert not any(move.is_enpassant for move in moves)


def test_position_key_does_not_mutate_the_board_for_invalid_en_passant():
    # Regression: position_key() used to simulate an en-passant candidate and
    # then re-inject the claimed captured pawn during revert, corrupting the
    # board even though the pawn was absent.
    last_move = Move(start_sq=(1, 3), piece_moved="bp", end_sq=(3, 3))
    engine = load_position("4k3/8/8/4P3/8/8/8/4K3 w - - 0 1")
    engine.logs.add_entry(last_move)
    before = [row[:] for row in engine.board_state.board]

    engine.position_key()

    assert engine.board_state.board == before


def test_castling_is_generated():
    engine = load_position()
    play(
        engine,
        [
            ((6, 4), (4, 4)),  # e4
            ((1, 4), (3, 4)),  # e5
            ((7, 6), (5, 5)),  # Nf3
            ((0, 1), (2, 2)),  # Nc6
            ((7, 5), (4, 2)),  # Bc4
            ((0, 5), (3, 2)),  # Bc5
        ],
    )

    castles = [
        move
        for move in engine.get_move_suggestions((7, 4), False, True)
        if move.castle_side
    ]

    assert [move.castle_side for move in castles] == ["wK"]


def test_castling_through_attacked_square_is_illegal():
    # Black rook f8 attacks f1 along the open f-file; the king is not in check
    # on e1, but O-O must still be rejected because the king crosses f1.
    engine = load_position("4kr2/8/8/8/8/8/8/4K2R w K - 0 1")

    castles = [
        move
        for move in engine.get_move_suggestions((7, 4), False, True)
        if move.castle_side
    ]

    assert castles == []
    assert engine.rules.king_in_check(True, (7, 4)) is False


def test_pinned_rook_cannot_leave_file():
    # White Re2 is pinned to Ke1 by the black rook on e8.
    engine = load_position("4r1k1/8/8/8/8/8/4R3/4K3 w - - 0 1")

    moves = engine.get_move_suggestions((6, 4), False, True)

    assert moves
    assert all(move.end_sq[1] == 4 for move in moves)


def test_king_cannot_step_into_check():
    # Black rook a2 controls the whole second rank, including e2.
    engine = load_position("4k3/8/8/8/8/8/r7/4K3 w - - 0 1")

    moves = engine.get_move_suggestions((7, 4), False, True)
    ends = {move.end_sq for move in moves}

    assert (6, 4) not in ends
    assert ends

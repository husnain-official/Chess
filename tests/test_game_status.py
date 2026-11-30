"""Checkmate, stalemate, the 50-move rule, repetition, and insufficient material."""

import pytest

from Engine.chess_engine import Game_status, Move
from tests.support import find_move, load_position, play

KNIGHT_SHUFFLE = [
    ((7, 6), (5, 5)),  # Nf3
    ((0, 6), (2, 5)),  # Nf6
    ((5, 5), (7, 6)),  # Ng1
    ((2, 5), (0, 6)),  # Ng8
]


def test_fools_mate_is_black_win():
    engine = load_position()
    play(
        engine,
        [
            ((6, 5), (5, 5)),  # f3
            ((1, 4), (3, 4)),  # e5
            ((6, 6), (4, 6)),  # g4
            ((0, 3), (4, 7)),  # Qh4#
        ],
    )

    assert engine.evaluate_game_status() is Game_status.BLACK_WINS
    assert engine.has_any_legal_moves() is False
    assert engine.rules.king_in_check(
        engine.white_to_move, engine.current_kings_position()
    )


def test_back_rank_mate_is_white_win():
    engine = load_position("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
    engine.confirm_move(find_move(engine, (7, 0), (0, 0)))  # Ra8#

    assert engine.evaluate_game_status() is Game_status.WHITE_WINS
    assert engine.has_any_legal_moves() is False


def test_stalemate_is_detected_and_is_not_check():
    engine = load_position("k7/8/1QK5/8/8/8/8/8 b - - 0 1")

    assert engine.evaluate_game_status() is Game_status.STALEMATE
    assert engine.has_any_legal_moves() is False
    assert engine.rules.king_in_check(False, engine.black_king) is False


def test_start_position_is_ongoing():
    assert load_position().evaluate_game_status() is Game_status.ONGOING


def test_50_move_rule_at_100_plies():
    engine = load_position("4k3/8/8/8/8/8/8/4K2R w - - 0 1")
    engine.logs.moves_since_last_capture = 100

    assert engine.evaluate_game_status() is Game_status.DRAW_50_MOVE


def test_pawn_moves_reset_the_50_move_counter():
    engine = load_position()
    play(engine, [((6, 4), (4, 4))])  # e4
    assert engine.logs.moves_since_last_capture == 0

    play(engine, [((1, 4), (3, 4))])  # e5
    assert engine.logs.moves_since_last_capture == 0

    play(engine, [((7, 6), (5, 5))])  # Nf3
    assert engine.logs.moves_since_last_capture == 1

    play(engine, [((1, 0), (2, 0))])  # a6
    assert engine.logs.moves_since_last_capture == 0


def test_captures_reset_the_50_move_counter():
    engine = load_position()
    play(
        engine,
        [
            ((6, 4), (4, 4)),  # e4
            ((1, 4), (3, 4)),  # e5
            ((7, 6), (5, 5)),  # Nf3
            ((0, 1), (2, 2)),  # Nc6
            ((7, 5), (3, 1)),  # Bb5
            ((0, 6), (2, 5)),  # Nf6
        ],
    )
    assert engine.logs.moves_since_last_capture == 4

    engine.confirm_move(find_move(engine, (3, 1), (2, 2)))  # Bxc6
    assert engine.logs.moves_since_last_capture == 0


# ----------------------------------  Threefold repetition  ----------------------------------


def test_two_occurrences_are_not_a_draw():
    engine = load_position()
    play(engine, KNIGHT_SHUFFLE)

    assert engine._repetition_count() == 2
    assert engine.evaluate_game_status() is Game_status.ONGOING


def test_three_occurrences_are_a_draw():
    engine = load_position()
    play(engine, KNIGHT_SHUFFLE * 2)

    assert engine._repetition_count() == 3
    assert engine.evaluate_game_status() is Game_status.DRAW_BY_REPETITION


def test_position_key_includes_side_to_move():
    white = load_position("4k3/8/8/8/8/8/8/4K3 w - - 0 1")
    black = load_position("4k3/8/8/8/8/8/8/4K3 b - - 0 1")

    assert white.position_key() != black.position_key()


def test_position_key_includes_castling_rights():
    with_rights = load_position("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    without_rights = load_position("r3k2r/8/8/8/8/8/8/R3K2R w - - 0 1")

    assert with_rights.position_key() != without_rights.position_key()


def test_rook_shuffle_does_not_repeat_the_original_position_after_losing_rights():
    engine = load_position("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    original_key = engine.position_key()
    shuffle = [
        ((7, 7), (7, 6)),  # Rh1-g1, loses white king-side rights
        ((0, 7), (0, 6)),  # Rh8-g8, loses black king-side rights
        ((7, 6), (7, 7)),  # Rg1-h1
        ((0, 6), (0, 7)),  # Rg8-h8
    ]

    play(engine, shuffle)

    # Same board and side to move, but castling rights are permanently gone.
    assert engine.board_state.board == load_position(
        "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"
    ).board_state.board
    assert engine.position_key() != original_key
    assert engine.evaluate_game_status() is Game_status.ONGOING

    play(engine, shuffle)
    assert engine.evaluate_game_status() is Game_status.ONGOING  # second time

    play(engine, shuffle)
    assert engine.evaluate_game_status() is Game_status.DRAW_BY_REPETITION


def test_position_key_includes_legal_en_passant_availability():
    last_move = Move(start_sq=(6, 4), end_sq=(4, 4), piece_moved="wp")
    fen = "4k3/8/8/8/3pP3/8/8/4K3 b - - 0 1"

    with_ep = load_position(fen, last_move=last_move)
    without_ep = load_position(fen)

    assert with_ep._legal_en_passant_target() == (5, 4)
    assert with_ep.position_key() != without_ep.position_key()


def test_illegal_en_passant_does_not_change_position_identity():
    # bxc3 e.p. would expose the black king on a4 to the rook on h4.
    last_move = Move(start_sq=(6, 2), end_sq=(4, 2), piece_moved="wp")
    fen = "8/8/8/8/kpP4R/8/8/K7 b - - 0 1"

    with_last_move = load_position(fen, last_move=last_move)
    without_last_move = load_position(fen)

    assert with_last_move._legal_en_passant_target() is None
    assert with_last_move.position_key() == without_last_move.position_key()


# ----------------------------------  Incremental repetition counts  --------------------------


def test_incremental_position_counts_follow_undo_and_redo():
    engine = load_position()
    original_key = engine.position_key()

    assert engine.logs.position_counts == {original_key: 1}

    play(engine, KNIGHT_SHUFFLE * 2)

    assert engine.logs.position_counts[original_key] == 3
    assert engine._repetition_count() == 3

    engine.undo_move()
    assert engine.logs.position_counts[original_key] == 2

    engine.redo_move()
    assert engine.logs.position_counts[original_key] == 3


def test_repetition_count_does_not_rebuild_the_position_key(monkeypatch):
    engine = load_position()

    def forbidden_rebuild():
        raise AssertionError("_repetition_count must use the incremental history")

    monkeypatch.setattr(engine, "position_key", forbidden_rebuild)

    assert engine._repetition_count() == 1


def test_clone_copies_position_counts_independently():
    engine = load_position()
    original_key = engine.position_key()
    play(engine, KNIGHT_SHUFFLE)

    clone = engine.clone()
    assert clone.logs.position_counts == engine.logs.position_counts

    play(clone, KNIGHT_SHUFFLE)  # reach the original identity a third time

    assert clone.logs.position_counts[original_key] == 3
    assert engine.logs.position_counts[original_key] == 2


# ----------------------------------  Insufficient material  ----------------------------------


@pytest.mark.parametrize(
    "fen",
    [
        "4k3/8/8/8/8/8/8/4K3 w - - 0 1",  # king vs king
        "4k3/8/8/8/8/8/8/2B1K3 w - - 0 1",  # king + bishop vs king
        "4k3/8/8/8/8/8/8/1N2K3 w - - 0 1",  # king + knight vs king
        "4kb2/8/8/8/8/8/8/2B1K3 w - - 0 1",  # bishops on the same colour
    ],
)
def test_insufficient_material_is_a_draw(fen):
    engine = load_position(fen)

    assert engine.is_insufficient_material() is True
    assert (
        engine.evaluate_game_status()
        is Game_status.DRAW_INSUFFICIENT_MATERIAL
    )


@pytest.mark.parametrize(
    "fen",
    [
        "4k3/8/8/8/8/8/8/R3K3 w - - 0 1",  # rook
        "4k3/8/8/8/8/8/4P3/4K3 w - - 0 1",  # pawn
        "2b1k3/8/8/8/8/8/8/2B1K3 w - - 0 1",  # opposite-colour bishops
        "k3n3/8/8/8/8/8/8/2B1K3 w - - 0 1",  # bishop vs knight
        "4k3/8/8/8/8/8/8/1N2KN2 w - - 0 1",  # two knights vs king
        "4k3/8/8/8/8/8/8/2B1KB2 w - - 0 1",  # two bishops vs king
    ],
)
def test_sufficient_material_is_not_a_draw(fen):
    engine = load_position(fen)

    assert engine.is_insufficient_material() is False
    assert engine.evaluate_game_status() is Game_status.ONGOING


def test_promotion_to_a_queen_is_not_insufficient_material():
    engine = load_position("4k3/1P6/8/8/8/8/8/4K3 w - - 0 1")

    engine.confirm_move(find_move(engine, (1, 1), (0, 1), promoted_to="wQ"))

    assert engine.is_insufficient_material() is False

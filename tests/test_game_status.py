"""Checkmate, stalemate, and the 50-move rule."""

from Engine.chess_engine import Game_status
from tests.support import find_move, load_position, play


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

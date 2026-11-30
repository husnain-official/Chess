"""Promotion generation, execution, and undo behavior."""

import pytest

from Engine.chess_engine import Game_status
from tests.support import assert_same_state, find_move, load_position, snapshot

FORWARD_FEN = "4k3/1P6/8/8/8/8/8/4K3 w - - 0 1"
CAPTURE_FEN = "2b1k3/1P6/8/8/8/8/8/4K3 w - - 0 1"


def test_forward_promotion_has_four_options():
    engine = load_position(FORWARD_FEN)

    promotions = [
        move
        for move in engine.get_move_suggestions((1, 1), False, True)
        if move.promoted_to
    ]

    assert len(promotions) == 4
    assert {move.promoted_to for move in promotions} == {
        "wQ",
        "wR",
        "wB",
        "wN",
    }


def test_capture_promotion_has_four_options():
    engine = load_position(CAPTURE_FEN)

    promotions = [
        move
        for move in engine.get_move_suggestions((1, 1), False, True)
        if move.promoted_to and move.end_sq == (0, 2)
    ]

    assert len(promotions) == 4
    assert {move.promoted_to for move in promotions} == {
        "wQ",
        "wR",
        "wB",
        "wN",
    }


@pytest.mark.parametrize("piece", ["wQ", "wR", "wB", "wN"])
def test_promotion_executes_for_each_piece(piece):
    engine = load_position(FORWARD_FEN)

    engine.confirm_move(
        find_move(engine, (1, 1), (0, 1), promoted_to=piece)
    )

    assert engine.board_state.board[0][1] == piece
    assert engine.board_state.board[1][1] == ".."
    assert engine.white_to_move is False


def test_capture_promotion_undo_restores_pawn_and_victim():
    engine = load_position(CAPTURE_FEN)
    before = snapshot(engine)

    engine.confirm_move(
        find_move(engine, (1, 1), (0, 2), promoted_to="wQ")
    )
    assert engine.board_state.board[0][2] == "wQ"
    assert engine.board_state.board[1][1] == ".."

    engine.undo_move()

    # Phase is excluded here; the clamping bug is covered in test_evaluation.
    assert_same_state(engine, before, include_phase=False)
    assert engine.board_state.board[0][2] == "bB"
    assert engine.board_state.board[1][1] == "wp"


def test_promotion_can_deliver_checkmate():
    engine = load_position("7k/1P6/6K1/8/8/8/8/8 w - - 0 1")

    engine.confirm_move(
        find_move(engine, (1, 1), (0, 1), promoted_to="wQ")
    )

    assert engine.evaluate_game_status() is Game_status.WHITE_WINS
    assert engine.has_any_legal_moves() is False


def test_no_promotion_from_sixth_rank():
    engine = load_position("4k3/8/1P6/8/8/8/8/4K3 w - - 0 1")

    promotions = [
        move
        for move in engine.get_move_suggestions((2, 1), False, True)
        if move.promoted_to
    ]

    assert promotions == []

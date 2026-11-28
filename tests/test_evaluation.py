"""Evaluation invariants: phase tracking, undo restoration, and symmetry."""

import pytest

from Engine.chess_engine import Engine
from tests.support import (
    START_FEN,
    find_move,
    load_position,
    mirror,
    play,
    true_phase,
)

PROMOTION_FEN = "r1bqkbnr/1Ppppppp/8/8/8/8/P1PPPPPP/RNBQKBNR w KQkq - 0 1"
MIDGAME_FEN = (
    "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 0 1"
)


def test_initial_phase_and_eval():
    engine = Engine()

    assert engine.phase_value == 24
    assert engine.evaluate() == 0


def test_capture_reduces_phase_and_undo_restores_it():
    # White Rg1 captures the knight on g2 (which is giving check).
    engine = load_position("4k3/8/8/8/8/8/6n1/4K1R1 w - - 0 1")
    assert engine.phase_value == 3
    before_eval = engine.evaluate()

    engine.confirm_move(find_move(engine, (7, 6), (6, 6)))

    assert engine.phase_value == 2
    assert engine.board_state.board[6][6] == "wR"

    engine.undo_move()

    assert engine.phase_value == 3
    assert engine.evaluate() == before_eval


def test_phase_matches_material_after_capture():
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

    engine.confirm_move(find_move(engine, (3, 1), (2, 2)))  # Bxc6

    assert engine.phase_value == true_phase(engine) == 23


@pytest.mark.parametrize("fen", [START_FEN, MIDGAME_FEN])
def test_eval_is_color_symmetric(fen):
    engine = load_position(fen)
    mirrored = mirror(engine)

    assert engine.evaluate() + mirrored.evaluate() == 0


def test_promotion_with_capture_phase_restored():
    engine = load_position(PROMOTION_FEN)
    before_eval = engine.evaluate()

    engine.confirm_move(find_move(engine, (1, 1), (0, 2), promoted_to="wQ"))
    engine.undo_move()

    assert engine.phase_value == true_phase(engine)
    assert engine.evaluate() == before_eval


def test_stored_phase_can_exceed_initial_material_value():
    engine = load_position(PROMOTION_FEN)
    assert engine.phase_value == 23

    engine.confirm_move(find_move(engine, (1, 1), (0, 2), promoted_to="wQ"))

    assert engine.phase_value == true_phase(engine)
    assert engine.phase_value == 26
    assert isinstance(engine.evaluate(), int)

    engine.undo_move()

    assert engine.phase_value == 23

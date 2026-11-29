"""Bot search behaviour: iterative deepening, time limits, and position safety."""

import time

from Engine.chess_bot import Bot
from tests.support import all_legal_moves, load_position

MIDGAME_FEN = (
    "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 0 1"
)
MATE_IN_ONE_FEN = "6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1"
STALEMATE_FEN = "k7/8/1QK5/8/8/8/8/8 b - - 0 1"


def test_bot_returns_legal_move_and_restores_position():
    engine = load_position(MIDGAME_FEN)
    clone = engine.clone()
    board_before = [row[:] for row in clone.board_state.board]
    turn_before = clone.white_to_move
    rights_before = clone.castling_right
    phase_before = clone.phase_value

    move = Bot(depth=4, time_limit=0.05).choose_move(clone)

    assert move in all_legal_moves(engine)
    assert clone.board_state.board == board_before
    assert clone.white_to_move is turn_before
    assert clone.castling_right == rights_before
    assert clone.phase_value == phase_before
    assert clone.logs.undo_stack == []
    # The live engine is never touched.
    assert engine.board_state.board == board_before


def test_bot_without_time_limit_finds_mate_in_one():
    engine = load_position(MATE_IN_ONE_FEN)
    board_before = [row[:] for row in engine.board_state.board]

    move = Bot(depth=2).choose_move(engine.clone())

    assert (move.start_sq, move.end_sq) == ((7, 0), (0, 0))  # Ra8#
    assert engine.board_state.board == board_before


def test_bot_returns_none_when_there_are_no_legal_moves():
    engine = load_position(STALEMATE_FEN)

    assert Bot(depth=2).choose_move(engine.clone()) is None


def test_time_limit_is_respected():
    engine = load_position(MIDGAME_FEN)
    board_before = [row[:] for row in engine.board_state.board]

    start = time.monotonic()
    move = Bot(depth=8, time_limit=0.2).choose_move(engine.clone())
    elapsed = time.monotonic() - start

    assert move in all_legal_moves(engine)
    assert elapsed < 3.0
    assert engine.board_state.board == board_before


def test_bot_returns_a_legal_move_when_the_deadline_is_already_gone():
    engine = load_position()
    move = Bot(depth=5, time_limit=0).choose_move(engine.clone())

    assert move in all_legal_moves(engine)

"""Undo/redo must restore the full game state, not just the board."""

import random

from Engine.chess_engine import Game_status
from tests.support import (
    all_legal_moves,
    assert_same_state,
    find_move,
    load_position,
    play,
    snapshot,
    true_phase,
)

OPENING = [
    ((6, 4), (4, 4)),  # e4
    ((1, 4), (3, 4)),  # e5
    ((7, 6), (5, 5)),  # Nf3
    ((0, 1), (2, 2)),  # Nc6
    ((7, 5), (4, 2)),  # Bc4
    ((0, 5), (3, 2)),  # Bc5
    ((7, 1), (5, 2)),  # Nc3
    ((0, 6), (2, 5)),  # Nf6
]

KNIGHT_SHUFFLE = [
    ((7, 6), (5, 5)),  # Nf3
    ((0, 6), (2, 5)),  # Nf6
    ((5, 5), (7, 6)),  # Ng1
    ((2, 5), (0, 6)),  # Ng8
]

PROMOTION_FEN = "r1bqkbnr/1Ppppppp/8/8/8/8/P1PPPPPP/RNBQKBNR w KQkq - 0 1"


def test_undo_all_restores_initial_position():
    engine = load_position()
    play(engine, OPENING)

    for _ in OPENING:
        engine.undo_move()

    assert_same_state(engine, snapshot(load_position()))


def test_redo_replays_every_ply_exactly():
    engine = load_position()
    snapshots = []
    for start, end in OPENING:
        engine.confirm_move(find_move(engine, start, end))
        snapshots.append(snapshot(engine))

    for _ in OPENING:
        engine.undo_move()
    assert_same_state(engine, snapshot(load_position()))

    for expected in snapshots:
        engine.redo_move()
        assert_same_state(engine, expected)


def test_castling_undo_and_redo():
    engine = load_position()
    play(engine, OPENING[:6])

    before = snapshot(engine)
    castle = find_move(engine, (7, 4), (7, 6), castle_side="wK")
    engine.confirm_move(castle)
    after = snapshot(engine)

    assert engine.board_state.board[7][6] == "wK"
    assert engine.board_state.board[7][5] == "wR"
    assert engine.castling_right.white_king_side_rights is False
    assert engine.castling_right.white_queen_side_rights is False

    engine.undo_move()
    assert_same_state(engine, before)
    assert engine.board_state.board[7][4] == "wK"
    assert engine.board_state.board[7][7] == "wR"

    engine.redo_move()
    assert_same_state(engine, after)


def test_en_passant_undo_and_redo():
    engine = load_position()
    play(
        engine,
        [
            ((6, 4), (4, 4)),  # e4
            ((1, 0), (2, 0)),  # a6
            ((4, 4), (3, 4)),  # e5
            ((1, 3), (3, 3)),  # d5
        ],
    )

    before = snapshot(engine)
    en_passant = find_move(engine, (3, 4), (2, 3), is_enpassant=True)
    engine.confirm_move(en_passant)

    assert engine.board_state.board[3][3] == ".."
    assert engine.board_state.board[2][3] == "wp"

    engine.undo_move()
    assert_same_state(engine, before)
    assert engine.board_state.board[3][3] == "bp"
    assert engine.board_state.board[3][4] == "wp"

    engine.redo_move()
    assert engine.board_state.board[3][3] == ".."
    assert engine.board_state.board[2][3] == "wp"


def test_promotion_undo_and_redo():
    engine = load_position(PROMOTION_FEN)
    before = snapshot(engine)

    promotion = find_move(engine, (1, 1), (0, 2), promoted_to="wQ")
    engine.confirm_move(promotion)
    after = snapshot(engine)

    assert engine.board_state.board[0][2] == "wQ"
    assert engine.board_state.board[1][1] == ".."

    engine.undo_move()
    # Phase is excluded here: the clamping bug is covered separately in
    # test_evaluation.py::test_promotion_with_capture_phase_restored.
    assert_same_state(engine, before, include_phase=False)
    assert engine.board_state.board[0][2] == "bB"
    assert engine.board_state.board[1][1] == "wp"

    engine.redo_move()
    assert_same_state(engine, after, include_phase=False)


def test_50_move_counter_restored_on_undo():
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

    engine.undo_move()
    assert engine.logs.moves_since_last_capture == 4


def test_new_move_clears_redo_stack():
    engine = load_position()
    play(engine, [((6, 4), (4, 4)), ((1, 4), (3, 4))])
    engine.undo_move()
    assert len(engine.logs.redo_stack) == 1

    # Black is to move after undoing ...e5.
    engine.confirm_move(find_move(engine, (0, 1), (2, 2)))  # Nc6
    assert engine.logs.redo_stack == []

    before = snapshot(engine)
    engine.redo_move()
    assert_same_state(engine, before)


def test_undo_and_redo_on_empty_stacks_are_noops():
    engine = load_position()
    before = snapshot(engine)

    engine.undo_move()
    engine.redo_move()

    assert_same_state(engine, before)


def test_random_game_roundtrip():
    rng = random.Random(7)
    engine = load_position()
    snapshots = []

    for _ in range(60):
        moves = all_legal_moves(engine)
        if not moves:
            break
        engine.confirm_move(rng.choice(moves))
        snapshots.append(snapshot(engine))

    assert snapshots

    for _ in snapshots:
        engine.undo_move()
    assert_same_state(engine, snapshot(load_position()), include_phase=False)

    for expected in snapshots:
        engine.redo_move()
        assert_same_state(engine, expected, include_phase=False)


def test_undo_after_checkmate_clears_terminal_status():
    engine = load_position("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
    engine.confirm_move(find_move(engine, (7, 0), (0, 0)))  # Ra8#

    assert engine.evaluate_game_status() is Game_status.WHITE_WINS

    engine.undo_move()

    assert engine.game_status is Game_status.ONGOING
    assert engine.has_any_legal_moves() is True


def test_phase_restored_after_promotion_capture():
    engine = load_position(PROMOTION_FEN)
    before_eval = engine.evaluate()

    engine.confirm_move(find_move(engine, (1, 1), (0, 2), promoted_to="wQ"))
    engine.undo_move()

    assert engine.phase_value == true_phase(engine)
    assert engine.evaluate() == before_eval


def test_position_history_tracks_every_ply():
    engine = load_position()
    play(engine, KNIGHT_SHUFFLE)

    assert len(engine.logs.position_history) == len(engine.logs.undo_stack) + 1

    engine.undo_move()
    assert len(engine.logs.position_history) == len(engine.logs.undo_stack) + 1
    assert engine.logs.position_history[-1] == engine.position_key()


def test_undo_and_redo_restore_repetition_history_and_status():
    engine = load_position()
    play(engine, KNIGHT_SHUFFLE * 2)

    assert engine.evaluate_game_status() is Game_status.DRAW_BY_REPETITION
    history_at_draw = list(engine.logs.position_history)

    engine.undo_move()

    assert engine.game_status is Game_status.ONGOING
    assert len(engine.logs.position_history) == len(history_at_draw) - 1
    assert engine.logs.position_history[-1] == engine.position_key()

    engine.redo_move()

    assert engine.game_status is Game_status.DRAW_BY_REPETITION
    assert engine.logs.position_history == history_at_draw


def test_undo_from_insufficient_material_clears_the_draw():
    # White bishop c5 captures the black knight on d6, leaving K+B vs K.
    engine = load_position("6k1/8/3n4/2B5/8/8/8/6K1 w - - 0 1")

    assert engine.evaluate_game_status() is Game_status.ONGOING

    engine.confirm_move(find_move(engine, (3, 2), (2, 3)))  # Bxd6

    assert (
        engine.evaluate_game_status()
        is Game_status.DRAW_INSUFFICIENT_MATERIAL
    )

    engine.undo_move()

    assert engine.game_status is Game_status.ONGOING
    assert engine.board_state.board[2][3] == "bN"

    engine.redo_move()

    assert (
        engine.game_status
        is Game_status.DRAW_INSUFFICIENT_MATERIAL
    )


def test_random_games_round_trip_through_undo_and_redo():
    rng = random.Random(20261130)

    for _ in range(3):
        engine = load_position()
        snapshots = [snapshot(engine)]

        for _ in range(rng.randint(16, 28)):
            moves = all_legal_moves(engine)
            if not moves:
                break
            engine.confirm_move(rng.choice(moves))
            snapshots.append(snapshot(engine))

        for expected in reversed(snapshots[:-1]):
            engine.undo_move()
            assert_same_state(engine, expected)

        for expected in snapshots[1:]:
            engine.redo_move()
            assert_same_state(engine, expected)

        assert len(engine.logs.position_history) == len(engine.logs.undo_stack) + 1
        assert engine.logs.position_history[-1] == engine.position_key()


def test_new_move_after_undo_clears_redo_and_truncates_history():
    engine = load_position()
    play(engine, OPENING[:4])
    engine.undo_move()

    history_after_undo = list(engine.logs.position_history)
    assert engine.logs.redo_stack

    engine.confirm_move(all_legal_moves(engine)[0])

    assert engine.logs.redo_stack == []
    assert len(engine.logs.position_history) == len(history_after_undo) + 1
    assert engine.logs.position_history[:-1] == history_after_undo
    assert engine.logs.position_history[-1] == engine.position_key()

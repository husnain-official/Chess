"""Manager-level regressions for the bugs fixed in Stages 2 and 3.

The manager lives in ``Game_loop.main``, which imports pygame and initialises a
display at import time. These tests install a tiny pygame stub so the pure
state-machine logic can be exercised headlessly (pygame is not a test
dependency and is not installed in this environment).
"""

import sys
import threading
import time
import types
from unittest.mock import MagicMock

from Engine.chess_engine import Game_status
from tests.support import all_legal_moves, find_move, load_position, play


def _install_pygame_stub() -> None:
    if "pygame" in sys.modules:
        return

    pygame = types.ModuleType("pygame")
    pygame.init = lambda: None
    pygame.display = types.SimpleNamespace(
        set_mode=lambda size: MagicMock(name="screen"),
        set_caption=lambda *args, **kwargs: None,
        set_icon=lambda *args, **kwargs: None,
        flip=lambda: None,
    )
    pygame.image = types.SimpleNamespace(load=lambda path: MagicMock())
    pygame.time = types.SimpleNamespace(Clock=lambda: MagicMock())
    pygame.error = Exception
    sys.modules["pygame"] = pygame


_install_pygame_stub()

import Game_loop.main as game_loop_main  # noqa: E402  (import after the stub)
from Front_end.board import Board_visuals  # noqa: E402  (import after the stub)
from Game_loop.main import Game_manager  # noqa: E402  (import after the stub)


SQUARE = 64
EVAL_BAR = 15

KNIGHT_SHUFFLE = [
    ((7, 6), (5, 5)),  # Nf3
    ((0, 6), (2, 5)),  # Nf6
    ((5, 5), (7, 6)),  # Ng1
    ((2, 5), (0, 6)),  # Ng8
]


def _manager(mode: str = "2_PLAYER") -> Game_manager:
    return Game_manager(MagicMock(), SQUARE, 8, mode)


def _pixel(row: int, col: int) -> tuple[int, int]:
    return (
        EVAL_BAR + col * SQUARE + SQUARE // 2,
        row * SQUARE + SQUARE // 2,
    )


def _wait_for_bot(manager: Game_manager, timeout: float = 3.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if manager.poll_bot_search():
            return True
        time.sleep(0.005)
    return False


class _FixedBot:
    def __init__(self, move):
        self.move = move

    def choose_move(self, engine):
        return self.move


class _ExplodingBot:
    def choose_move(self, engine):
        raise AssertionError("the bot must not search a finished game")


def test_promotion_checkmate_ends_game_instead_of_bot_turn():
    manager = _manager(mode="BOT")
    manager.engine = load_position("7k/1P6/6K1/8/8/8/8/8 w - - 0 1")
    promotion = find_move(manager.engine, (1, 1), (0, 1), promoted_to="wQ")

    manager.system_state = "PROMOTION"
    manager.to_overlap = [(0, 1)]
    manager.pieces = ["wQ"]
    manager.matches = [promotion]

    manager.manage_left_click(_pixel(0, 1))

    assert manager.engine.game_status is Game_status.WHITE_WINS
    assert manager.system_state == "FINISHED"
    assert manager.eval_perc == manager.engine.get_eval_percentages()


def test_mating_move_does_not_hand_the_turn_to_the_bot():
    manager = _manager(mode="BOT")
    manager.engine = load_position("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")

    manager.manage_left_click(_pixel(7, 0))  # select Ra1
    manager.manage_left_click(_pixel(0, 0))  # Ra8#

    assert manager.engine.game_status is Game_status.WHITE_WINS
    assert manager.system_state == "FINISHED"


def test_undo_after_checkmate_restores_a_playable_game():
    manager = _manager()
    manager.engine = load_position("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")

    manager.manage_left_click(_pixel(7, 0))
    manager.manage_left_click(_pixel(0, 0))
    assert manager.engine.game_status is Game_status.WHITE_WINS
    assert manager.system_state == "FINISHED"

    manager.manage_left_arrow()

    assert manager.engine.game_status is Game_status.ONGOING
    assert manager.system_state == "RUNNING"
    assert manager.engine.has_any_legal_moves() is True


def test_bot_move_refreshes_the_evaluation_bar():
    manager = _manager(mode="BOT")
    manager.engine = load_position()
    manager.eval_perc = (50.0, 50.0)
    manager.bot = _FixedBot(find_move(manager.engine, (6, 4), (4, 4)))  # e4

    manager.make_bot_move()

    assert manager.engine.board_state.board[4][4] == "wp"
    assert manager.eval_perc == manager.engine.get_eval_percentages()
    assert manager.eval_perc != (50.0, 50.0)


def test_bot_never_searches_a_finished_game():
    manager = _manager(mode="BOT")
    manager.engine = load_position()
    manager.engine.game_status = Game_status.WHITE_WINS
    manager.bot = _ExplodingBot()
    before = [row[:] for row in manager.engine.board_state.board]

    manager.make_bot_move()

    assert manager.engine.board_state.board == before


class _ImmediateBot:
    def __init__(self, move):
        self.move = move
        self.thread_id = None

    def choose_move(self, engine):
        self.thread_id = threading.get_ident()
        return self.move


class _BlockingBot:
    def __init__(self):
        self.started = threading.Event()
        self.release = threading.Event()
        self.received_engine = None

    def choose_move(self, engine):
        self.received_engine = engine
        self.started.set()
        self.release.wait(timeout=5)
        return find_move(engine, (7, 6), (5, 5))  # Nf3


def test_async_bot_search_runs_off_main_thread_and_applies_move():
    manager = _manager(mode="BOT")
    manager.engine = load_position()
    bot = _ImmediateBot(find_move(manager.engine, (6, 4), (4, 4)))  # e4
    manager.bot = bot
    manager.system_state = "BOT_TO_MOVE"

    assert manager.start_bot_search() is True
    assert manager.system_state == "BOT_THINKING"
    assert _wait_for_bot(manager) is True

    assert manager.engine.board_state.board[4][4] == "wp"
    assert manager.system_state == "RUNNING"
    assert manager.eval_perc == manager.engine.get_eval_percentages()
    assert bot.thread_id is not None
    assert bot.thread_id != threading.get_ident()


def test_start_bot_search_refuses_a_finished_game():
    manager = _manager(mode="BOT")
    manager.engine = load_position()
    manager.engine.game_status = Game_status.WHITE_WINS
    manager.system_state = "BOT_TO_MOVE"

    assert manager.start_bot_search() is False
    assert manager.system_state == "FINISHED"


def test_stale_result_is_discarded():
    manager = _manager(mode="BOT")
    manager.engine = load_position()
    manager.system_state = "BOT_THINKING"
    manager._bot_search_id = 7
    stale = find_move(manager.engine, (6, 4), (4, 4))  # e4

    manager._bot_results.put((6, stale, None))

    assert manager.poll_bot_search() is False
    assert manager.engine.board_state.board[6][4] == "wp"
    assert manager.engine.board_state.board[4][4] == ".."


def test_result_is_discarded_if_the_state_left_thinking():
    manager = _manager(mode="BOT")
    manager.engine = load_position()
    manager.system_state = "RUNNING"
    manager._bot_search_id = 3
    move = find_move(manager.engine, (6, 4), (4, 4))

    manager._bot_results.put((3, move, None))

    assert manager.poll_bot_search() is False
    assert manager.engine.board_state.board[6][4] == "wp"


def test_worker_exception_is_handled_safely():
    manager = _manager(mode="BOT")
    manager.engine = load_position()
    manager.system_state = "BOT_THINKING"
    manager._bot_search_id = 1
    error = RuntimeError("search exploded")

    manager._bot_results.put((1, None, error))

    assert manager.poll_bot_search() is False
    assert manager.last_bot_error is error
    assert manager.system_state == "FINISHED"
    assert manager.engine.board_state.board == load_position().board_state.board


def test_stale_result_after_undo_is_not_applied():
    manager = _manager(mode="BOT")
    manager.engine = load_position()
    play(manager.engine, [((6, 4), (4, 4)), ((1, 4), (3, 4))])  # 1.e4 e5
    bot = _BlockingBot()
    manager.bot = bot
    manager.system_state = "BOT_TO_MOVE"

    assert manager.start_bot_search() is True
    assert bot.started.wait(timeout=2) is True

    # Undo while the worker is still thinking: its result must be discarded.
    manager.manage_left_arrow()
    bot.release.set()

    deadline = time.monotonic() + 3
    while manager._bot_results.empty() and time.monotonic() < deadline:
        time.sleep(0.005)

    assert manager.poll_bot_search() is False
    assert manager.engine.board_state.board == load_position().board_state.board


def test_pause_during_thinking_resumes_the_same_state():
    manager = _manager(mode="BOT")
    manager.engine = load_position()
    manager.system_state = "BOT_THINKING"

    manager.manage_pause()
    assert manager.system_state == "PAUSED"

    manager.manage_pause()
    assert manager.system_state == "BOT_THINKING"


def test_undo_during_bot_thinking_returns_to_the_human_turn():
    manager = _manager(mode="BOT")
    manager.engine = load_position()

    manager.manage_left_click(_pixel(6, 4))  # select e2 pawn
    manager.manage_left_click(_pixel(4, 4))  # e4
    assert manager.system_state == "BOT_TO_MOVE"

    bot = _BlockingBot()
    manager.bot = bot
    started_at = time.monotonic()
    assert manager.start_bot_search() is True
    assert time.monotonic() - started_at < 0.5  # search is not blocking the caller
    assert bot.started.wait(timeout=2) is True
    assert manager.system_state == "BOT_THINKING"

    # The worker searches a private clone, never the live engine.
    assert bot.received_engine is not manager.engine
    assert bot.received_engine.board_state.board == manager.engine.board_state.board

    manager.manage_left_arrow()
    bot.release.set()

    assert manager.engine.board_state.board == load_position().board_state.board
    assert manager.engine.white_to_move is True
    assert manager.system_state == "RUNNING"


def test_undo_after_bot_reply_takes_back_both_plies():
    manager = _manager(mode="BOT")
    manager.engine = load_position()

    manager.manage_left_click(_pixel(6, 4))  # select e2 pawn
    manager.manage_left_click(_pixel(4, 4))  # e4
    manager.bot = _FixedBot(find_move(manager.engine, (1, 4), (3, 4)))  # e5
    manager.make_bot_move()
    manager.system_state = "RUNNING"

    manager.manage_left_arrow()

    assert manager.engine.board_state.board == load_position().board_state.board
    assert manager.engine.white_to_move is True
    assert manager.system_state == "RUNNING"


def test_human_capture_leaving_insufficient_material_finishes_the_game():
    manager = _manager()
    manager.engine = load_position("6k1/8/3n4/2B5/8/8/8/6K1 w - - 0 1")

    manager.manage_left_click(_pixel(3, 2))  # select Bc5
    manager.manage_left_click(_pixel(2, 3))  # Bxd6, leaving K+B vs K

    assert (
        manager.engine.game_status
        is Game_status.DRAW_INSUFFICIENT_MATERIAL
    )
    assert manager.system_state == "FINISHED"


def test_bot_capture_leaving_insufficient_material_finishes_the_game():
    manager = _manager(mode="BOT")
    manager.engine = load_position("6k1/8/3b4/4B3/8/8/8/6K1 b - - 0 1")
    manager.bot = _ImmediateBot(
        find_move(manager.engine, (2, 3), (3, 4))  # Bxe5, leaving K+B vs K
    )
    manager.system_state = "BOT_TO_MOVE"

    assert manager.start_bot_search() is True
    assert _wait_for_bot(manager) is True

    assert (
        manager.engine.game_status
        is Game_status.DRAW_INSUFFICIENT_MATERIAL
    )
    assert manager.system_state == "FINISHED"


def test_manager_undo_and_redo_after_repetition_draw():
    manager = _manager()
    manager.engine = load_position()
    play(manager.engine, KNIGHT_SHUFFLE * 2)

    assert (
        manager.engine.evaluate_game_status()
        is Game_status.DRAW_BY_REPETITION
    )
    manager.system_state = "FINISHED"

    manager.manage_left_arrow()
    assert manager.engine.game_status is Game_status.ONGOING
    assert manager.system_state == "RUNNING"

    manager.manage_right_arrow()
    assert (
        manager.engine.game_status
        is Game_status.DRAW_BY_REPETITION
    )
    assert manager.system_state == "FINISHED"


def test_background_searches_create_fresh_bot_instances(monkeypatch):
    created = []

    class _FreshBot:
        def __init__(self, *args, **kwargs):
            self.stop_event = kwargs.get("stop_event")
            created.append(self)

        def choose_move(self, engine):
            return all_legal_moves(engine)[0]

    monkeypatch.setattr(game_loop_main, "Bot", _FreshBot)
    manager = _manager(mode="BOT")
    manager.engine = load_position()

    manager.system_state = "BOT_TO_MOVE"
    assert manager.start_bot_search() is True
    assert _wait_for_bot(manager) is True

    manager.system_state = "BOT_TO_MOVE"
    assert manager.start_bot_search() is True
    assert _wait_for_bot(manager) is True

    assert len(created) == 2
    assert created[0] is not created[1]
    assert created[0].stop_event is not created[1].stop_event


def test_cancelled_search_cannot_interfere_with_a_new_search(monkeypatch):
    created = []

    class _FreshBlockingBot:
        def __init__(self, *args, **kwargs):
            self.stop_event = kwargs.get("stop_event")
            self.started = threading.Event()
            self.release = threading.Event()
            self.stopped = False
            created.append(self)

        def choose_move(self, engine):
            self.started.set()
            if self is created[0]:
                self.release.wait(timeout=5)
            return all_legal_moves(engine)[0]

        def stop(self):
            self.stopped = True
            self.release.set()

    monkeypatch.setattr(game_loop_main, "Bot", _FreshBlockingBot)
    manager = _manager(mode="BOT")
    manager.engine = load_position()

    manager.system_state = "BOT_TO_MOVE"
    assert manager.start_bot_search() is True
    first = created[0]
    assert first.started.wait(timeout=2) is True

    manager.cancel_bot_search()
    assert first.stopped is True
    assert first.stop_event.is_set() is True

    manager.system_state = "BOT_TO_MOVE"
    assert manager.start_bot_search() is True
    second = created[1]
    assert _wait_for_bot(manager) is True

    assert second.stop_event is not first.stop_event
    assert second.stop_event.is_set() is False
    # The cancelled worker's result was discarded; only the new search applied.
    assert len(manager.engine.logs.undo_stack) == 1
    assert manager.engine.white_to_move is False


def test_manage_pause_does_not_emit_debug_output(capsys):
    manager = _manager()

    manager.manage_pause()

    assert manager.system_state == "PAUSED"
    assert capsys.readouterr().out == ""


def test_eval_bar_click_does_not_map_to_a_square():
    visuals = Board_visuals(MagicMock(), SQUARE, 8)

    assert visuals.from_pixels_to_square((EVAL_BAR, 100)) is None
    assert visuals.from_pixels_to_square((EVAL_BAR + 1, SQUARE + 1)) == (1, 0)

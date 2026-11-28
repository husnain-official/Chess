"""Manager-level regressions for the bugs fixed in Stage 2.

The manager lives in ``Game_loop.main``, which imports pygame and initialises a
display at import time. These tests install a tiny pygame stub so the pure
state-machine logic can be exercised headlessly (pygame is not a test
dependency and is not installed in this environment).
"""

import sys
import types
from unittest.mock import MagicMock

from Engine.chess_engine import Game_status
from tests.support import find_move, load_position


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

from Game_loop.main import Game_manager  # noqa: E402  (import after the stub)


SQUARE = 64
EVAL_BAR = 15


def _manager(mode: str = "2_PLAYER") -> Game_manager:
    return Game_manager(MagicMock(), SQUARE, 8, mode)


def _pixel(row: int, col: int) -> tuple[int, int]:
    return (
        EVAL_BAR + col * SQUARE + SQUARE // 2,
        row * SQUARE + SQUARE // 2,
    )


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

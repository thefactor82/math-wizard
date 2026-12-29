"""Opzione 'Riduzione timeout' nella modalità Storia."""
import importlib.util
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parents[1] / "math-wizard.py"
SPEC = importlib.util.spec_from_file_location("mathwizard_timeout_reduction", MODULE_PATH)
MW = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MW)

TOOLTIP_TEXT = (
    "Se le risposte di un livello sono sufficientemente rapide, "
    "riduci di un secondo il timeout per il livello successivo"
)


def _story_game(reduction=True, timeout=15, times=None):
    game = MW.Game.__new__(MW.Game)
    game.tutorial_active = False
    game.is_last_story_level = lambda: False
    game.timeout_limit = timeout
    game.monster_times = list(times if times is not None else [1.0] * 6)
    game.story_timeout_reduction = reduction
    game.level = 0
    game.initial_level = 0
    game.num_story_levels = 10
    game.story_progress = {}
    game.story_completed = {}
    game.config_story_operation = "moltiplicazione"
    game.set_initial_level = lambda level: None
    game.save_profile_config = lambda: None
    game.return_to_game = False
    game.player_exit_start = 0
    game.player_exit_x = 0
    game.state = MW.GAME_STATE_GAME
    return game


@pytest.fixture(scope="module", autouse=True)
def _fonts():
    MW.pygame.font.init()


def test_tooltip_text():
    assert MW.OPTION_TOOLTIPS["riduzione_timeout"] == TOOLTIP_TEXT


def test_default_is_on_and_fast_answers_drop_timeout():
    game = _story_game()
    assert game.story_timeout_reduction is True
    assert game._story_timeout_would_drop() is True

    game._advance_level_complete()

    assert game.timeout_limit == 14
    assert game.level == 1


def test_off_does_not_drop_timeout_on_fast_answers():
    game = _story_game(reduction=False)

    assert game._story_timeout_would_drop() is False

    game._advance_level_complete()

    assert game.timeout_limit == 15
    assert game.level == 1


def test_missing_config_flag_defaults_to_enabled():
    game = _story_game()
    del game.story_timeout_reduction

    assert game._story_timeout_would_drop() is True


def test_slow_answers_never_drop_timeout_even_when_on():
    game = _story_game(reduction=True, times=[9.0] * 6)

    assert game._story_timeout_would_drop() is False


def test_auto_options_draws_toggle_and_tooltip():
    game = _story_game()
    game.screen = MW.pygame.Surface((MW.CANVAS_WIDTH, MW.CANVAS_HEIGHT))
    game._overlay = MW.pygame.Surface((MW.CANVAS_WIDTH, MW.CANVAS_HEIGHT))
    game._text_cache = {}
    game.tooltip_items = []
    game.tooltip_state = None
    game.tooltip_key = None
    game.tooltip_since = 0
    game.font_large = MW.pygame.font.Font(MW.resource_path(MW.FONT_PATH), 72)
    game.font_small = MW.pygame.font.Font(MW.resource_path(MW.FONT_PATH), 36)
    game.font_tiny = MW.pygame.font.Font(MW.resource_path(MW.FONT_PATH), 26)
    game.options_cursor = 0
    game.auto_timeout = 15
    game.difficulty_position = 0
    game.min_difficulty_position = lambda: 0
    game.max_difficulty_position = lambda: 40
    game.initial_level = 0
    game.max_initial_level = lambda: 10
    game._mouse_pos = lambda: (0, 0)
    game._tooltip_end = lambda mx, my: None
    tooltips = []
    game._tooltip_add = lambda key, title, rect: tooltips.append(key)
    rendered = []
    orig_render = game._render_cached

    def render(font, text, color):
        rendered.append(text)
        return orig_render(font, text, color)

    game._render_cached = render

    game.draw_auto_options()

    assert "Riduzione timeout" in rendered
    assert "ON" in rendered
    assert tooltips.count("riduzione_timeout") == 2
    assert isinstance(game.story_timeout_reduction_rect, MW.pygame.Rect)
    assert game.auto_confirm_rect.top > game.story_timeout_reduction_rect.bottom

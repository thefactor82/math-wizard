"""Schermata 'Log Sessioni' accessibile dalle Opzioni."""
import importlib.util
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parents[1] / "math-wizard.py"
SPEC = importlib.util.spec_from_file_location("mathwizard_session_log", MODULE_PATH)
MW = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MW)


def _make_font(size):
    return MW.pygame.font.Font(MW.resource_path(MW.FONT_PATH), size)


@pytest.fixture(scope="module", autouse=True)
def _fonts():
    MW.pygame.font.init()


def _screen_game(tmp_path, sessions, plus=False):
    drawn = []
    game = MW.Game.__new__(MW.Game)
    game.screen = MW.pygame.Surface((MW.CANVAS_WIDTH, MW.CANVAS_HEIGHT))
    game._overlay = MW.pygame.Surface((MW.CANVAS_WIDTH, MW.CANVAS_HEIGHT))
    game._text_cache = {}
    game._session_log_fonts = {}
    game.font_large = _make_font(80)
    game.font_medium = _make_font(48)
    game.font_small = _make_font(36)
    game.font_tiny = _make_font(20)
    game.font_log = _make_font(MW.SESSION_LOG_FONT_SIZE)
    game.current_profile = "Giulia"
    game.plus_unlocked = plus
    game.fullscreen = True
    game.window_mode = "medium"
    game.music_volume = 50
    game.sfx_volume = 50
    game.version = "1.5.14"
    game._mouse_pos = lambda: (0, 0)
    game.draw_text_shadow = lambda font, text, color, **kwargs: drawn.append((font, text))
    game.sessions_path = lambda: str(tmp_path / "sessions.txt")
    if sessions:
        (tmp_path / "sessions.txt").write_text("\n".join(sessions) + "\n", encoding="utf-8")
    return game, drawn


def test_options_layout_has_session_log_button():
    game = MW.Game.__new__(MW.Game)
    game.fullscreen = True
    game.window_mode = "medium"
    for plus in (False, True):
        game.plus_unlocked = plus
        voci, voci_y, idx = game._options_layout()
        assert "Log Sessioni" in voci
        assert idx["session_log"] == voci.index("Log Sessioni")
        assert len(voci) == len(voci_y)


def test_load_sessions_limit_none_returns_all_newest_first(tmp_path):
    lines = [f"2026-12-28 1{i}:00 | Allenamento | cor{i}" for i in range(10)]
    game, _drawn = _screen_game(tmp_path, lines)

    assert game.load_sessions() == list(reversed(lines[-6:]))
    assert game.load_sessions(limit=None) == list(reversed(lines))


def test_draw_session_log_shows_sessions_without_truncation(tmp_path):
    sessions_path = MODULE_PATH.parent / "profiles" / "Giulia" / "sessions.txt"
    recent = [line.strip() for line in sessions_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    recent = recent[:8]
    game, drawn = _screen_game(tmp_path, recent)

    game.draw_session_log()

    texts = [text for _font, text in drawn]
    for s in recent:
        assert s in texts


def test_draw_session_log_empty_and_scroll(tmp_path):
    game, drawn = _screen_game(tmp_path, [])
    game.draw_session_log()
    assert "Nessuna sessione registrata" in [text for _font, text in drawn]

    lines = [f"2026-12-28 1{i}:00 | Allenamento | prova {i}" for i in range(30)]
    (tmp_path / "sessions.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    game._session_log_offset = 5
    drawn.clear()
    game.draw_session_log()
    texts = [text for _font, text in drawn]
    assert lines[24] in texts
    assert lines[-1] not in texts
    assert game._session_log_offset == 5


def test_open_session_log_resets_scroll():
    game = MW.Game.__new__(MW.Game)
    game._session_log_offset = 12
    game.state = MW.GAME_STATE_OPTIONS

    game._open_session_log()

    assert game.state == MW.GAME_STATE_SESSION_LOG
    assert game._session_log_offset == 0

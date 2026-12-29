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
    game.font_large = _make_font(72)
    game.font_medium = _make_font(48)
    game.font_small = _make_font(36)
    game.font_tiny = _make_font(26)
    game.font_log = _make_font(MW.SESSION_LOG_FONT_SIZE)
    game.current_profile = "Giulia"
    game.plus_unlocked = plus
    game.fullscreen = True
    game.window_mode = "medium"
    game.music_volume = 50
    game.sfx_volume = 50
    game.version = "1.5.15"
    game._mouse_pos = lambda: (0, 0)
    game.draw_text_shadow = lambda font, text, color, **kwargs: drawn.append((font, text))
    game.sessions_path = lambda: str(tmp_path / "sessions.txt")
    if sessions:
        (tmp_path / "sessions.txt").write_text("\n".join(sessions) + "\n", encoding="utf-8")
    return game, drawn


def _capture_blits(game):
    rendered = {}
    orig_render = game._render_cached
    blits = []

    def render(font, text, color):
        surf = orig_render(font, text, color)
        rendered[id(surf)] = text
        return surf

    class CapturingSurface(MW.pygame.Surface):
        def blit(self, source, dest, *args, **kwargs):
            blits.append((rendered.get(id(source)), dest))
            return super().blit(source, dest, *args, **kwargs)

    game._render_cached = render
    capture = CapturingSurface(game.screen.get_size(), 0, game.screen.get_bitsize(), game.screen.get_masks())
    capture.blit(game.screen, (0, 0))
    game.screen = capture
    return blits


def test_options_layout_has_session_log_button():
    game = MW.Game.__new__(MW.Game)
    game.fullscreen = True
    game.window_mode = "medium"
    for plus in (False, True):
        game.plus_unlocked = plus
        voci, voci_y, idx = game._options_layout()
        assert "Log Sessioni" in voci
        assert idx["session_log"] == voci.index("Log Sessioni")
        assert idx["delete"] == voci.index("Elimina profilo attuale")
        assert idx["session_log"] + 1 == idx["delete"] == len(voci) - 1
        assert len(voci) == len(voci_y)


def test_load_sessions_limit_none_returns_all_newest_first(tmp_path):
    lines = [f"2026-12-28 1{i}:00 | Allenamento | cor{i}" for i in range(10)]
    game, _drawn = _screen_game(tmp_path, lines)

    assert game.load_sessions() == list(reversed(lines[-6:]))
    assert game.load_sessions(limit=None) == list(reversed(lines))


@pytest.mark.parametrize(
    "line,expected",
    [
        (
            "2026-12-29 16:49 | Allenamento | Addizione | Corrette: 19 | Sbagliate: 1 "
            "| Pool A: [0-39] | Pool B: [0-29] | Domande: 20/20 | Tempo medio: 6.7s "
            "| Tempo totale: 2m 13s | Errori: 24+38=721",
            {
                "Data/Ora": "2026-12-29 16:49",
                "Modalità": "Allenamento",
                "Operazione": "Addizione",
                "C/S": "19/1",
                "Dom./Liv.": "20/20",
                "T. medio": "6.7s",
                "T. tot.": "2m 13s",
                "Dettagli": "Pool A: [0-39] | Pool B: [0-29]",
                "Errori": "24+38=721",
            },
        ),
        (
            "2026-12-29 16:49 | Storia | Sottrazione | Corrette: 8 | Sbagliate: 2 "
            "| Livello: 3/10 | Tempo medio: 5.0s | Tempo totale: 50s",
            {"Modalità": "Storia", "Dom./Liv.": "3/10", "C/S": "8/2", "T. tot.": "50s"},
        ),
        (
            "2026-12-29 16:49 | Sfida | Moltiplicazione | Corrette: 10 | Sbagliate: 2 "
            "| Domande: 12/50 | Livello: 2/10 | Tempo medio: 4.1s | Tempo totale: 1m 2s",
            {"Modalità": "Sfida", "Dom./Liv.": "12/50", "Dettagli": "Liv: 2/10"},
        ),
    ],
)
def test_parse_session_line_tabs_all_formats(line, expected):
    fields = MW.parse_session_line(line)
    for key, value in expected.items():
        assert fields[key] == value


def test_draw_session_log_tabular_columns_and_labels(tmp_path):
    sessions_path = MODULE_PATH.parent / "profiles" / "Giulia" / "sessions.txt"
    recent = [line.strip() for line in sessions_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    game, drawn = _screen_game(tmp_path, recent)
    game._session_log_offset = 2
    blits = _capture_blits(game)

    game.draw_session_log()

    dest_by_text = {}
    for text, dest in blits:
        if text is not None:
            dest_by_text.setdefault(text, dest)
    for header in MW.SESSION_LOG_HEADERS:
        assert header in dest_by_text
    xs = [dest_by_text[h][0] for h in MW.SESSION_LOG_HEADERS]
    assert xs == sorted(xs) and len(set(xs)) == len(xs)

    assert "Su / rotella: più recenti" in dest_by_text
    assert dest_by_text["Su / rotella: più recenti"][1] < 180
    assert "Giù / rotella: meno recenti" in dest_by_text

    for field in ("19/1", "Allenamento", "Addizione", "24+38=721", "20/20", "2m 13s"):
        assert field in dest_by_text


def test_draw_session_log_empty_and_scroll(tmp_path):
    game, drawn = _screen_game(tmp_path, [])
    game.draw_session_log()
    assert "Nessuna sessione registrata" in [text for _font, text in drawn]

    lines = [f"2026-12-28 1{i}:00 | Allenamento | prova {i} | Corrette: {i} | Sbagliate: 0" for i in range(30)]
    (tmp_path / "sessions.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    game._session_log_offset = 5
    blits = _capture_blits(game)
    game.draw_session_log()
    texts = {text for text, _dest in blits if text is not None}
    assert "Corrette: 24" not in texts
    assert "24/0" in texts
    assert "29/0" not in texts
    assert game._session_log_offset == 5


def test_open_session_log_resets_scroll():
    game = MW.Game.__new__(MW.Game)
    game._session_log_offset = 12
    game.state = MW.GAME_STATE_OPTIONS

    game._open_session_log()

    assert game.state == MW.GAME_STATE_SESSION_LOG
    assert game._session_log_offset == 0

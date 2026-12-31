from conftest import load_app, sample_session_lines

MODULE = load_app()

MAX_W = MODULE.CANVAS_WIDTH - 100


def _make_font(size):
    return MODULE.pygame.font.Font(MODULE.resource_path(MODULE.FONT_PATH), size)


def test_giulia_recent_sessions_fit_without_truncation():
    MODULE.pygame.font.init()
    cache = {}

    def make_font(size):
        if size not in cache:
            cache[size] = _make_font(size)
        return cache[size]

    recent = sample_session_lines()[-6:]

    assert any(make_font(MODULE.SESSION_LOG_FONT_SIZE).size(s)[0] > MAX_W for s in recent)

    for s in recent:
        font, disp = MODULE.fit_session_line(
            s, MAX_W, make_font, MODULE.SESSION_LOG_FONT_SIZE, MODULE.SESSION_LOG_MIN_FONT_SIZE
        )
        assert disp == s
        assert font.size(disp)[0] <= MAX_W


def test_fit_session_line_truncates_only_the_tail_when_impossible_to_fit():
    MODULE.pygame.font.init()
    cache = {}

    def make_font(size):
        if size not in cache:
            cache[size] = _make_font(size)
        return cache[size]

    long_line = "2026-12-28 18:53 | Allenamento | Addizione | Errori: " + ("12+34=46, " * 80)
    font, disp = MODULE.fit_session_line(long_line, MAX_W, make_font, 20, 12)

    assert disp.startswith("2026-12-28 18:53 | Allenamento | Addizione")
    assert disp.endswith("...")
    assert font.size(disp)[0] <= MAX_W
    assert len(disp) < len(long_line)


def test_draw_gameover_fixed_does_not_chop_long_session_lines():
    MODULE.pygame.font.init()
    game = MODULE.Game.__new__(MODULE.Game)
    game.screen = MODULE.pygame.Surface((MODULE.CANVAS_WIDTH, MODULE.CANVAS_HEIGHT))
    game.lives = 3
    game.tutorial_active = False
    game.stats = {}
    game.answer_times = [1.0, 2.0]
    game.font_title = _make_font(120)
    game.font_medium = _make_font(48)
    game.font_small = _make_font(36)
    game.font_log = _make_font(MODULE.SESSION_LOG_FONT_SIZE)
    game._mouse_pos = lambda: (0, 0)

    recent = sample_session_lines()[-6:]
    game.load_sessions = lambda: list(recent)

    drawn = []
    game.draw_text_shadow = lambda font, text, color, **kwargs: drawn.append((font, text))

    game.draw_gameover_fixed()

    for s in recent:
        assert s in [text for _font, text in drawn]

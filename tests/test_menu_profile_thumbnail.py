"""Miniatura del profilo attivo nella schermata principale, a fianco dell'ingranaggio."""
import importlib.util
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parents[1] / "math-wizard.py"
SPEC = importlib.util.spec_from_file_location("mathwizard_menu_profile", MODULE_PATH)
MW = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MW)


@pytest.fixture(scope="module", autouse=True)
def _fonts():
    MW.pygame.font.init()


def _menu_game(mouse_pos):
    game = MW.Game.__new__(MW.Game)
    game.screen = MW.pygame.Surface((MW.CANVAS_WIDTH, MW.CANVAS_HEIGHT))
    game._overlay = MW.pygame.Surface((MW.CANVAS_WIDTH, MW.CANVAS_HEIGHT))
    game._text_cache = {}
    game.font_title = MW.pygame.font.Font(MW.resource_path(MW.FONT_PATH), 120)
    game.font_medium = MW.pygame.font.Font(MW.resource_path(MW.FONT_PATH), 48)
    game.font_small = MW.pygame.font.Font(MW.resource_path(MW.FONT_PATH), 36)
    game.font_tiny = MW.pygame.font.Font(MW.resource_path(MW.FONT_PATH), 26)
    f_sprite = MW.pygame.Surface((410, 440), MW.pygame.SRCALPHA)
    f_sprite.fill((200, 100, 100, 255))
    m_sprite = MW.pygame.Surface((410, 440), MW.pygame.SRCALPHA)
    m_sprite.fill((100, 100, 200, 255))
    game.char_data = {
        "F": {"profile": f_sprite, "idle": [f_sprite]},
        "M": {"profile": m_sprite, "idle": [m_sprite]},
    }
    game.config_gender = "F"
    game.current_profile = "Giulia"
    game.gear_img = MW.pygame.Surface((66, 66), MW.pygame.SRCALPHA)
    game.gear_img.fill((90, 90, 90, 255))
    game.kofi_icon = MW.pygame.Surface((45, 45), MW.pygame.SRCALPHA)
    game.blit_link_icon = MW.Game.blit_link_icon.__get__(game)
    game._draw_menu_profile_tooltip = MW.Game._draw_menu_profile_tooltip.__get__(game)
    game._draw_menu_tooltip = MW.Game._draw_menu_tooltip.__get__(game)
    game._tooltip_panel_base = MW.Game._tooltip_panel_base.__get__(game)
    game.challenge_available = lambda: True
    game.update_available = False
    game.version = "1.5.18"
    game.menu_cursor = 0
    game._mouse_pos = lambda: mouse_pos
    return game


def _capture(game):
    rendered = {}
    blits = []
    texts = []

    orig_render = game._render_cached

    def render(font, text, color):
        surf = orig_render(font, text, color)
        rendered[id(surf)] = text
        texts.append(text)
        return surf

    class CapturingSurface(MW.pygame.Surface):
        def blit(self, source, dest, *args, **kwargs):
            blits.append((source, rendered.get(id(source)), dest))
            return super().blit(source, dest, *args, **kwargs)

    game._render_cached = render
    capture = CapturingSurface(game.screen.get_size(), 0, game.screen.get_bitsize(), game.screen.get_masks())
    capture.blit(game.screen, (0, 0))
    game.screen = capture
    return blits, texts


def test_thumbnail_size_position_and_tooltip_on_hover():
    cx = MW.CANVAS_WIDTH - 67
    thumb_cx = cx - 66 - 30
    game = _menu_game((thumb_cx, 67))
    blits, texts = _capture(game)
    tooltip_calls = []
    orig_tooltip = game._draw_menu_profile_tooltip

    def tooltip(anchor):
        tooltip_calls.append(anchor)
        return orig_tooltip(anchor)

    game._draw_menu_profile_tooltip = tooltip

    game.draw_menu()

    gear_rect = game.gear_img.get_rect(center=(cx, 67))
    thumb_blits = [
        b for b in blits
        if b[0].get_size() == game.gear_img.get_size()
        and b[0].get_at((0, 0))[0] > b[0].get_at((0, 0))[2]
    ]
    assert len(thumb_blits) == 1
    thumb_rect = thumb_blits[0][2]
    assert isinstance(thumb_rect, MW.pygame.Rect)
    assert thumb_rect.center == (thumb_cx, 67)
    assert thumb_rect.right < gear_rect.left
    assert thumb_rect.size == game.gear_img.get_size()
    assert game.menu_profile_rect.collidepoint(thumb_cx, 67)
    assert not game.menu_profile_rect.collidepoint(gear_rect.center)

    assert not any(t.startswith("Profilo:") for t in texts)
    assert len(tooltip_calls) == 1
    assert "Giulia" in texts


def test_gear_hover_shows_impostazioni_tooltip():
    cx = MW.CANVAS_WIDTH - 67
    game = _menu_game((cx, 67))
    _blits, texts = _capture(game)
    tooltip_calls = []
    orig_tooltip = game._draw_menu_tooltip

    def tooltip(anchor, label):
        tooltip_calls.append((anchor, label))
        return orig_tooltip(anchor, label)

    game._draw_menu_tooltip = tooltip

    game.draw_menu()

    assert len(tooltip_calls) == 1
    assert tooltip_calls[0][1] == "Impostazioni"
    assert "Impostazioni" in texts
    assert "Giulia" not in texts


def test_no_gear_tooltip_when_not_hovering():
    game = _menu_game((0, 0))
    _blits, texts = _capture(game)
    tooltip_calls = []
    orig_tooltip = game._draw_menu_tooltip

    def tooltip(anchor, label):
        tooltip_calls.append((anchor, label))
        return orig_tooltip(anchor, label)

    game._draw_menu_tooltip = tooltip

    game.draw_menu()

    assert not tooltip_calls
    assert "Impostazioni" not in texts


def test_gear_and_profile_tooltips_are_aligned():
    cx = MW.CANVAS_WIDTH - 67
    thumb_cx = cx - 66 - 30
    positions = []
    for pos in ((cx, 67), (thumb_cx, 67)):
        game = _menu_game(pos)
        panels = []
        orig_base = game._tooltip_panel_base

        def base(w, h, _orig=orig_base, _panels=panels):
            panel = _orig(w, h)
            _panels.append(panel)
            return panel

        game._tooltip_panel_base = base
        blits, _ = _capture(game)
        game.draw_menu()

        assert len(panels) == 1
        panel_blits = [b for b in blits if b[0] is panels[0]]
        assert len(panel_blits) == 1
        x, y = panel_blits[0][2]
        positions.append((x, y, panels[0].get_width()))

    assert positions[0][1] == positions[1][1]
    assert positions[0][0] + positions[0][2] == positions[1][0] + positions[1][2]


def test_tooltip_matches_options_style_with_transparent_rounded_corners():
    game = _menu_game((0, 0))
    panels = []
    orig_base = game._tooltip_panel_base

    def base(w, h):
        panel = orig_base(w, h)
        panels.append(panel)
        return panel

    game._tooltip_panel_base = base
    game._draw_menu_profile_tooltip(MW.pygame.Rect(1700, 26, 86, 82))

    assert len(panels) == 1
    panel = panels[0]
    assert panel.get_at((0, 0))[3] == 0
    assert panel.get_at((panel.get_width() - 1, 0))[3] == 0
    assert panel.get_at((4, panel.get_height() // 2))[3] == 242
    assert panel.get_at((panel.get_width() // 2, 0))[:3] == MW.GOLD[:3]


def test_no_tooltip_when_not_hovering_thumbnail():
    thumb_cx = MW.CANVAS_WIDTH - 67 - 66 - 30
    game = _menu_game((0, 0))
    _blits, texts = _capture(game)
    tooltip_calls = []
    orig_tooltip = game._draw_menu_profile_tooltip

    def tooltip(anchor):
        tooltip_calls.append(anchor)
        return orig_tooltip(anchor)

    game._draw_menu_profile_tooltip = tooltip

    game.draw_menu()

    assert not tooltip_calls
    assert "Giulia" not in texts


def test_thumbnail_uses_selected_gender():
    thumb_cx = MW.CANVAS_WIDTH - 67 - 66 - 30
    game = _menu_game((0, 0))
    game.config_gender = "M"
    blits, _ = _capture(game)

    game.draw_menu()

    thumb = [
        b for b in blits
        if b[0].get_size() == (66, 66) and b[0].get_at((0, 0))[2] > b[0].get_at((0, 0))[0]
    ]
    assert len(thumb) == 1
    assert game.menu_profile_rect.collidepoint(thumb_cx, 67)

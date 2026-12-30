"""Miniature del personaggio accanto ai nomi nella selezione profilo."""
import importlib.util
import json
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parents[1] / "math-wizard.py"
SPEC = importlib.util.spec_from_file_location("mathwizard_profile_thumbs", MODULE_PATH)
MW = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MW)


@pytest.fixture(scope="module", autouse=True)
def _fonts():
    MW.pygame.font.init()


def _make_game(mouse_pos=(0, 0)):
    game = MW.Game.__new__(MW.Game)
    game.screen = MW.pygame.Surface((MW.CANVAS_WIDTH, MW.CANVAS_HEIGHT))
    game._overlay = MW.pygame.Surface((MW.CANVAS_WIDTH, MW.CANVAS_HEIGHT))
    game._text_cache = {}
    game.font_large = MW.pygame.font.Font(MW.resource_path(MW.FONT_PATH), 72)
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
    game.profiles = ["Giulia", "Marco"]
    game.current_profile = "Giulia"
    game.profile_cursor = 0
    game.profile_input_mode = False
    game.profile_gender_mode = False
    game._mouse_pos = lambda: mouse_pos
    game._scale_to_canvas = lambda x, y: (x, y)
    game.load_profile_config = lambda nome: None
    game.update_char_image = lambda: None
    game._apply_display_mode = lambda: None
    game.setup_cursor = lambda: None
    game.save_profiles = lambda: None
    game._go_to_menu = lambda: setattr(game, "went_to_menu", True)
    game.went_to_menu = False
    game.state = MW.GAME_STATE_PROFILE_SELECT
    return game


def _prepare_profiles(tmp_path, monkeypatch):
    monkeypatch.setattr(MW, "PROFILES_DIR", str(tmp_path))
    for name, key in (("Giulia", "gender"), ("Marco", "genere")):
        cfg = tmp_path / name / "config.json"
        cfg.parent.mkdir(parents=True, exist_ok=True)
        cfg.write_text(json.dumps({key: "F" if name == "Giulia" else "M"}), encoding="utf-8")


def _capture(game):
    blits = []
    orig_blit = MW.pygame.Surface.blit

    class CapturingSurface(MW.pygame.Surface):
        def blit(self, source, dest, *args, **kwargs):
            blits.append((source, dest))
            return orig_blit(self, source, dest, *args, **kwargs)

    capture = CapturingSurface(game.screen.get_size(), 0, game.screen.get_bitsize(), game.screen.get_masks())
    orig_blit(capture, game.screen, (0, 0))
    game.screen = capture
    return blits


def test_profile_gender_reads_current_and_legacy_keys(tmp_path, monkeypatch):
    _prepare_profiles(tmp_path, monkeypatch)
    game = _make_game()

    assert game._profile_gender("Giulia") == "F"
    assert game._profile_gender("Marco") == "M"
    assert game._profile_gender("Sconosciuto") == "F"


def test_thumbnails_appear_left_of_names_with_matching_gender(tmp_path, monkeypatch):
    _prepare_profiles(tmp_path, monkeypatch)
    game = _make_game()
    blits = _capture(game)

    game.draw_profile()

    thumbs = [
        (src, dest) for src, dest in blits
        if src.get_size() == (66, 66) and isinstance(dest, MW.pygame.Rect)
    ]
    assert len(thumbs) == 2
    f_thumb = [t for t in thumbs if t[0].get_at((0, 0))[0] > t[0].get_at((0, 0))[2]]
    m_thumb = [t for t in thumbs if t[0].get_at((0, 0))[2] > t[0].get_at((0, 0))[0]]
    assert len(f_thumb) == 1
    assert len(m_thumb) == 1
    assert f_thumb[0][1].centery == 255
    assert m_thumb[0][1].centery == 345
    name_x = MW.CANVAS_WIDTH // 2 - 300
    assert f_thumb[0][1].right < name_x
    assert m_thumb[0][1].right < name_x
    assert f_thumb[0][1].right == m_thumb[0][1].right == name_x - 30


def test_hover_and_click_on_thumbnail_select_profile(tmp_path, monkeypatch):
    _prepare_profiles(tmp_path, monkeypatch)
    thumb_center = (MW.CANVAS_WIDTH // 2 - 330 - 33, 345)
    game = _make_game(thumb_center)
    _capture(game)

    game.draw_profile()
    assert game.profile_cursor == 1

    event = MW.pygame.event.Event(MW.pygame.MOUSEBUTTONDOWN, {"pos": thumb_center, "button": 1})
    game.handle_input(event)
    assert game.current_profile == "Marco"
    assert game.went_to_menu


def test_hover_thumbnail_has_no_gold_rectangle(tmp_path, monkeypatch):
    _prepare_profiles(tmp_path, monkeypatch)
    thumb_center = (MW.CANVAS_WIDTH // 2 - 330 - 33, 345)
    game = _make_game(thumb_center)
    _capture(game)
    rect_calls = []
    orig_rect = MW.pygame.draw.rect

    def record_rect(surface, color, rect, *args, **kwargs):
        rect_calls.append((color, rect))
        return orig_rect(surface, color, rect, *args, **kwargs)

    monkeypatch.setattr(MW.pygame.draw, "rect", record_rect)

    game.draw_profile()

    assert game.profile_cursor == 1
    assert not any(color == MW.GOLD for color, _rect in rect_calls)

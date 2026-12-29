"""Regressione: canvas 24bpp su macOS con display 32bpp (crash al primo frame)."""
import importlib.util
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parents[1] / "math-wizard.py"
SPEC = importlib.util.spec_from_file_location("mathwizard_scale", MODULE_PATH)
MW = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MW)


@pytest.fixture(scope="module", autouse=True)
def _pygame_display():
    MW.pygame.init()
    MW.pygame.display.set_mode((1280, 960))
    yield
    MW.pygame.quit()


def test_ensure_scaled_surface_matches_24bit_canvas_on_32bit_display():
    game = MW.Game.__new__(MW.Game)
    game.screen = MW.pygame.Surface((MW.CANVAS_WIDTH, MW.CANVAS_HEIGHT), 0, 24)
    game._scaled = None
    display = MW.pygame.display.get_surface()
    assert game.screen.get_bitsize() == 24
    assert display.get_bitsize() == 32

    size = (1000, 562)
    scaled = game._ensure_scaled_surface(size)

    assert scaled.get_size() == size
    assert scaled.get_masks() == game.screen.get_masks()
    MW.pygame.transform.scale(game.screen, size, scaled)
    display.blit(scaled, (0, 0))
    assert game._ensure_scaled_surface(size) is scaled

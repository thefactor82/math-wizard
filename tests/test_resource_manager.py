"""Test del Resource Manager: risorse in chiaro, .wwpak e confronto col comportamento precedente."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pygame
import pytest

from conftest import REPO_ROOT, load_app
from resource_manager import (
    ResourceManager,
    ResourceNotFoundError,
    development_key_provider,
    env_key_provider,
)
from wwpak import (
    WWPakAuthenticationError,
    WWPakIntegrityError,
    WWPakUnsupportedVersionError,
    WWPakWriter,
)
from wwpak.crypto import generate_key


def _png_bytes(color=(200, 40, 60, 255), size=(12, 8)):
    surf = pygame.Surface(size, pygame.SRCALPHA)
    surf.fill(color)
    return pygame.image.tobytes(surf, "RGBA"), size


def _make_png_file(path: Path, color=(200, 40, 60, 255), size=(12, 8)):
    raw, size = _png_bytes(color, size)
    surf = pygame.image.frombytes(raw, size, "RGBA")
    path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(surf, str(path))


def _make_asset_tree(tmp_path: Path) -> Path:
    root = tmp_path / "assets"
    for folder in ("graphics", "data", "fonts", "music"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    _make_png_file(root / "graphics" / "misc" / "logo.png")
    (root / "data" / "config.json").write_text('{"name":"Math Wizard","livelli":3}', encoding="utf-8")
    (root / "fonts" / "DynaPuff.ttf").write_bytes((REPO_ROOT / "fonts" / "DynaPuff.ttf").read_bytes())
    (root / "music" / "hit.mp3").write_bytes((REPO_ROOT / "music" / "hit.mp3").read_bytes())
    return root


def _make_archive(source: Path, dest: Path, *, key=None, compression="zlib") -> Path:
    writer = WWPakWriter(key=key, compression=compression)
    writer.add_directory(source)
    writer.write(dest)
    return dest


@pytest.fixture
def pygame_headless():
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((1, 1))
    yield
    pygame.quit()


def test_plain_fallback_loads_all_kinds(tmp_path, pygame_headless):
    root = _make_asset_tree(tmp_path)
    logs = []
    rm = ResourceManager(base_dir=root, logger=logs.append)
    try:
        assert rm.exists("graphics/misc/logo.png")
        assert not rm.exists("graphics/misc/assente.png")

        img = rm.image("graphics/misc/logo.png", scale=(6, 4), convert_alpha=False)
        assert img.get_size() == (6, 4)
        font = rm.font("fonts/DynaPuff.ttf", 22)
        assert font.size("abc")[0] > 0
        snd = rm.sound("music/hit.mp3")
        assert snd is not None and snd.get_length() > 0
        assert rm.music("music/hit.mp3", loops=0) is True
        pygame.mixer.music.stop()
        cfg = rm.json("data/config.json")
        assert cfg == {"name": "Math Wizard", "livelli": 3}
        assert set(rm.list_names()) == {
            "data/config.json",
            "fonts/DynaPuff.ttf",
            "graphics/misc/logo.png",
            "music/hit.mp3",
        }
        assert rm.list_names("graphics") == ["graphics/misc/logo.png"]
    finally:
        rm.close()


def test_cache_avoids_repeated_loads_and_release(tmp_path, pygame_headless):
    root = _make_asset_tree(tmp_path)
    rm = ResourceManager(base_dir=root)
    try:
        first = rm.image("graphics/misc/logo.png", scale=(6, 4))
        reads = rm.stats["file_reads"]
        second = rm.image("graphics/misc/logo.png", scale=(6, 4))
        assert second is first
        assert rm.stats["file_reads"] == reads
        assert rm.stats["cache_hits"] >= 1

        cfg1 = rm.json("data/config.json")
        cfg1["mutato"] = True
        cfg2 = rm.json("data/config.json")
        assert cfg2 == {"name": "Math Wizard", "livelli": 3}  # copia, niente aliasing

        before_reload = rm.stats["file_reads"]
        assert rm.release("graphics/misc/logo.png") == 1
        rm.image("graphics/misc/logo.png", scale=(6, 4))
        assert rm.stats["file_reads"] == before_reload + 1

        assert rm.release_prefix("data") >= 1
        assert rm.release("graphics/misc/logo.png") == 1
        rm.clear_cache()
        assert rm.stats["cache_hits"] == 0 or rm.stats["file_reads"] >= reads
    finally:
        rm.close()


def test_shared_and_world_archives_with_namespace(tmp_path, pygame_headless):
    key = generate_key()
    shared_root = tmp_path / "shared"
    world_root = tmp_path / "world"
    shared_root.joinpath("data").mkdir(parents=True)
    world_root.joinpath("data").mkdir(parents=True)
    (shared_root / "data" / "world.txt").write_text("shared", encoding="utf-8")
    (world_root / "data" / "world.txt").write_text("math", encoding="utf-8")
    (world_root / "data" / "extra.txt").write_text("extra", encoding="utf-8")

    shared_pak = _make_archive(shared_root, tmp_path / "shared.wwpak", key=key)
    world_pak = _make_archive(world_root, tmp_path / "math.wwpak", key=key)

    rm = ResourceManager(base_dir=tmp_path / "vuoto", allow_plain_fallback=False)
    try:
        rm.add_shared_archive(shared_pak, key=key)
        rm.add_world_archive("math", world_pak, key=key, namespace="worlds/math")
        assert rm.archives[0]["world"] is None
        assert rm.archives[1]["world"] == "math"

        assert rm.bytes("data/world.txt") == b"shared"
        assert not rm.exists("worlds/math/data/world.txt")
        rm.set_world("math")
        assert rm.world == "math"
        assert rm.bytes("data/world.txt") == b"math"
        assert rm.bytes("worlds/math/data/world.txt") == b"math"
        assert rm.bytes("worlds/math/data/extra.txt") == b"extra"
        assert rm.list_names("data") == ["data/world.txt"]
        assert rm.list_names("worlds/math/data") == [
            "worlds/math/data/extra.txt",
            "worlds/math/data/world.txt",
        ]
        assert rm.stats["archive_reads"] > 0

        assert rm.release_world("math") == 1
        assert len(rm.archives) == 1
        assert rm.bytes("data/world.txt") == b"shared"
    finally:
        rm.close()


def test_missing_resource_logs_and_degrades(tmp_path, pygame_headless):
    logs = []
    rm = ResourceManager(base_dir=tmp_path, logger=logs.append, allow_plain_fallback=False)
    try:
        placeholder = rm.image("graphics/mancante.png", scale=(30, 20))
        assert placeholder.get_size() == (30, 20)
        assert rm.json("data/assente.json") is None
        assert rm.sound("music/assente.mp3") is None
        assert rm.music("music/assente.mp3") is False
        assert rm.font("fonts/assente.ttf", 20) is not None
        assert any("risorsa mancante" in line for line in logs)
        with pytest.raises(ResourceNotFoundError):
            rm.bytes("data/assente.json")
    finally:
        rm.close()


def test_wrong_key_tamper_and_unsupported_version(tmp_path, pygame_headless):
    root = _make_asset_tree(tmp_path)
    key = generate_key()
    pak = _make_archive(root, tmp_path / "a.wwpak", key=key)
    logs = []
    rm = ResourceManager(base_dir=tmp_path / "vuoto", logger=logs.append, allow_plain_fallback=False)
    try:
        with pytest.raises(WWPakAuthenticationError):
            rm.add_archive(pak, key=generate_key())
        rm.add_archive(pak, key=key)

        # Alterazione del primo byte della data section -> errore in lettura
        raw = bytearray(pak.read_bytes())
        header_len = int.from_bytes(raw[10:14], "big")
        index_len = int.from_bytes(raw[14:22], "big")
        data_offset = 48 + header_len + index_len
        raw[data_offset] ^= 0xFF
        tampered = tmp_path / "tampered.wwpak"
        tampered.write_bytes(raw)
        rm.add_archive(tampered, key=key)
        with pytest.raises((WWPakAuthenticationError, WWPakIntegrityError)):
            rm.bytes("data/config.json")
        assert any("ERROR" in line for line in logs)

        # Versione non supportata
        bad_ver = bytearray(pak.read_bytes())
        bad_ver[6:8] = (99).to_bytes(2, "big")
        bad_ver_path = tmp_path / "badver.wwpak"
        bad_ver_path.write_bytes(bad_ver)
        with pytest.raises(WWPakUnsupportedVersionError):
            rm.add_archive(bad_ver_path, key=key)
    finally:
        rm.close()


def test_dev_key_provider_roundtrip(tmp_path):
    root = _make_asset_tree(tmp_path)
    pak = tmp_path / "dev.wwpak"
    provider = development_key_provider()
    writer = WWPakWriter(key=provider.resolve())
    writer.add_directory(root)
    writer.write(pak)
    assert os.environ.get("WWPAK_KEY_HEX") is None or env_key_provider().resolve() == bytes.fromhex(
        os.environ["WWPAK_KEY_HEX"]
    )
    rm = ResourceManager(base_dir=tmp_path / "vuoto", allow_plain_fallback=False)
    try:
        rm.add_archive(pak, key_provider=development_key_provider())
        assert json.loads(rm.bytes("data/config.json").decode("utf-8"))["name"] == "Math Wizard"
    finally:
        rm.close()


@pytest.mark.parametrize("mode", ["plain", "wwpak"])
def test_game_assets_equivalent_to_physical_files(tmp_path, pygame_headless, monkeypatch, mode):
    """Confronto diretto con il caricamento fisico precedente (pixel/audio/JSON)."""
    MW = load_app()
    rm = ResourceManager(base_dir=REPO_ROOT, allow_plain_fallback=(mode == "plain"))
    if mode == "wwpak":
        pak = tmp_path / "math_wizard_test.wwpak"
        writer = WWPakWriter(key=development_key_provider().resolve())
        for folder in ("graphics", "data", "fonts", "music"):
            writer.add_directory(REPO_ROOT / folder, prefix=folder)
        writer.write(pak)
        rm.add_archive(pak, key_provider=development_key_provider())
    monkeypatch.setattr(MW, "resources", rm)
    try:
        # Immagine: confronto pixel con pygame.image.load(path)
        logical = "graphics/backgrounds/arena.png"
        got = MW.safe_load_image(logical, (128, 72), convert_alpha=False)
        expected = pygame.image.load(str(REPO_ROOT / logical)).convert()
        expected = pygame.transform.scale(expected, (128, 72))
        assert got.get_size() == expected.get_size()
        assert pygame.image.tobytes(got, "RGB") == pygame.image.tobytes(expected, "RGB")

        # Font: stessa metrica
        f_got = rm.font(MW.FONT_PATH, 24)
        f_exp = pygame.font.Font(MW.resource_path(MW.FONT_PATH), 24)
        assert f_got.size("Math Wizard 123") == f_exp.size("Math Wizard 123")

        # Sprite sheet: stessi pixel dei frame
        game = MW.Game.__new__(MW.Game)
        frames = game.load_spritesheet(
            "graphics/players/playerf.png", 160, 1, row=1, rows=2, cols=4,
            frame_offset=0, flip_x=False, scale=False, out_size=(100, 100),
        )
        raw_sheet = pygame.image.load(str(REPO_ROOT / "graphics/players/playerf.png")).convert_alpha()
        fw = raw_sheet.get_width() // 4
        fh = raw_sheet.get_height() // 2
        expected_frame = pygame.transform.scale(raw_sheet.subsurface((0, fh, fw, fh)), (100, 100))
        assert pygame.image.tobytes(frames[0], "RGBA") == pygame.image.tobytes(expected_frame, "RGBA")

        # Effetto sonoro: stessa durata
        snd_got = rm.sound("music/hit.mp3")
        snd_exp = pygame.mixer.Sound(str(REPO_ROOT / "music/hit.mp3"))
        assert snd_got is not None and abs(snd_got.get_length() - snd_exp.get_length()) < 0.01

        # Musica: caricamento da memoria senza file estratti
        assert rm.music("music/background.mp3", loops=0) is True
        pygame.mixer.music.stop()
        assert rm.stats["archive_reads" if mode == "wwpak" else "file_reads"] > 0

        # Dati JSON: identici ai file originali
        for name in ("data/levels.json", "data/story.json", "data/challenge.json", "data/tutorial.json"):
            expected_json = json.loads((REPO_ROOT / name).read_text(encoding="utf-8"))
            assert rm.json(name) == expected_json
        assert MW.LEVELS  # caricato all'import dal manager in chiaro
        assert rm.list_names("graphics/backgrounds")
    finally:
        rm.close()

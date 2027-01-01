import io
import json
import os
from pathlib import Path

import pytest

from wwpak import (
    WWPakAuthenticationError,
    WWPakCorruptError,
    WWPakFormatError,
    WWPakIntegrityError,
    WWPakNotFoundError,
    WWPakReader,
    WWPakUnsupportedVersionError,
    WWPakWriter,
    build_archive,
)
from wwpak.crypto import KEY_SIZE, KeyProvider, deobfuscate_key, generate_key, obfuscate_key
from wwpak.format import FIXED_HEADER, MAGIC
from wwpak.packer import normalize_resource_name


def _sample_tree(tmp_path: Path) -> Path:
    root = tmp_path / "assets"
    (root / "graphics").mkdir(parents=True)
    (root / "data").mkdir(parents=True)
    (root / "fonts").mkdir(parents=True)
    (root / "music").mkdir(parents=True)
    (root / "graphics" / "logo.bin").write_bytes(b"\x89PNG fake-image-payload")
    (root / "data" / "config.json").write_text('{"name":"Math Wizard","ver":1}', encoding="utf-8")
    (root / "fonts" / "font.bin").write_bytes(b"FONTDATA" * 20)
    (root / "music" / "theme.bin").write_bytes(b"ID3" + bytes(range(256)) * 4)
    return root


def test_normalize_resource_name_rules():
    assert normalize_resource_name("a/b/c.png") == "a/b/c.png"
    assert normalize_resource_name(r"a\b\c.png") == "a/b/c.png"
    assert normalize_resource_name(" ./a//b/./c.png ") == "a/b/c.png"
    for bad in ("", "   ", "/abs.png", "../x.png", "a/../b.png", "a/./../b.png", "C:/x.png", "a:b.png"):
        with pytest.raises(WWPakFormatError):
            normalize_resource_name(bad)


def test_roundtrip_create_read_single_resource(tmp_path):
    key = generate_key()
    src = _sample_tree(tmp_path)
    archive = tmp_path / "assets.wwpak"

    writer = WWPakWriter(key=key)
    added = writer.add_directory(src)
    writer.write(archive)

    assert archive.exists()
    # Nessuna estrazione su disco: solo l'archivio deve esistere oltre alla sorgente.
    extracted = list(tmp_path.rglob("*.extracted"))
    assert extracted == []

    with WWPakReader(archive, key=key) as reader:
        assert reader.version == 1
        assert reader.entry_count == len(added)
        assert reader.list_names() == sorted(
            ["data/config.json", "fonts/font.bin", "graphics/logo.bin", "music/theme.bin"]
        )
        # lettura selettiva
        assert reader.read_bytes("graphics/logo.bin") == b"\x89PNG fake-image-payload"
        cfg = json.loads(reader.read_bytes("data/config.json").decode("utf-8"))
        assert cfg["name"] == "Math Wizard"
        # BytesIO in memoria
        bio = reader.open_bytes_io("music/theme.bin")
        assert bio.read().startswith(b"ID3")
        assert reader.exists("fonts/font.bin") is True
        assert reader.exists("missing.bin") is False
        with pytest.raises(WWPakNotFoundError):
            reader.read_bytes("missing.bin")


def test_build_archive_helper_and_info(tmp_path):
    key = generate_key()
    src = _sample_tree(tmp_path)
    archive = tmp_path / "out.wwpak"
    build_archive(src, archive, key=key, prefix="res")
    with WWPakReader(archive, key=key) as reader:
        names = reader.list_names()
        assert all(name.startswith("res/") for name in names)
        info = reader.info("res/data/config.json")
        assert info.kind == "json"
        assert info.size_plain > 0
        assert info.size_stored > 0
        assert len(info.sha256) == 64


def test_wrong_key_fails_authentication(tmp_path):
    src = _sample_tree(tmp_path)
    archive = tmp_path / "a.wwpak"
    WWPakWriter(key=generate_key()).add_directory(src) or None
    writer = WWPakWriter(key=generate_key())
    writer.add_directory(src)
    writer.write(archive)

    with pytest.raises(WWPakAuthenticationError):
        WWPakReader(archive, key=generate_key())


def test_wrong_passphrase_fails_authentication(tmp_path):
    src = _sample_tree(tmp_path)
    archive = tmp_path / "p.wwpak"
    writer = WWPakWriter(passphrase="corretta")
    writer.add_directory(src)
    writer.write(archive)
    with WWPakReader(archive, passphrase="corretta") as reader:
        assert reader.read_bytes("graphics/logo.bin").startswith(b"\x89PNG")
    with pytest.raises(WWPakAuthenticationError):
        WWPakReader(archive, passphrase="sbagliata")


def test_tampered_data_detected(tmp_path):
    key = generate_key()
    src = _sample_tree(tmp_path)
    archive = tmp_path / "t.wwpak"
    writer = WWPakWriter(key=key)
    writer.add_directory(src)
    writer.write(archive)

    raw = bytearray(archive.read_bytes())
    # flip last byte (inside encrypted data section)
    raw[-1] ^= 0xFF
    tampered = tmp_path / "t_tampered.wwpak"
    tampered.write_bytes(raw)

    with WWPakReader(tampered, key=key) as reader:
        # index may still decode or not depending on what changed; tamper is at end so index is fine.
        with pytest.raises((WWPakAuthenticationError, WWPakIntegrityError, WWPakCorruptError)):
            # read every entry to ensure tamper is observed
            for name in reader.list_names():
                reader.read_bytes(name)


def test_tampered_index_detected(tmp_path):
    key = generate_key()
    src = _sample_tree(tmp_path)
    archive = tmp_path / "i.wwpak"
    writer = WWPakWriter(key=key)
    writer.add_directory(src)
    writer.write(archive)
    raw = bytearray(archive.read_bytes())
    # flip a byte in index area (just after fixed+json header)
    # fixed header size is 48; read header_len from bytes
    header_len = int.from_bytes(raw[10:14], "big")
    idx_pos = 48 + header_len + 5
    raw[idx_pos] ^= 0xFF
    tampered = tmp_path / "i_tampered.wwpak"
    tampered.write_bytes(raw)
    with pytest.raises(WWPakAuthenticationError):
        WWPakReader(tampered, key=key)


def test_truncated_archive_rejected(tmp_path):
    key = generate_key()
    src = _sample_tree(tmp_path)
    archive = tmp_path / "trunc.wwpak"
    writer = WWPakWriter(key=key)
    writer.add_directory(src)
    writer.write(archive)
    raw = archive.read_bytes()
    truncated = tmp_path / "trunc2.wwpak"
    truncated.write_bytes(raw[: len(raw) // 2])
    with pytest.raises(WWPakCorruptError):
        WWPakReader(truncated, key=key)


def test_bad_magic_and_unsupported_version(tmp_path):
    key = generate_key()
    src = _sample_tree(tmp_path)
    archive = tmp_path / "v.wwpak"
    writer = WWPakWriter(key=key)
    writer.add_directory(src)
    writer.write(archive)
    raw = bytearray(archive.read_bytes())

    bad_magic = tmp_path / "badmagic.wwpak"
    bad_magic.write_bytes(b"NOTPAK" + raw[6:])
    with pytest.raises(WWPakFormatError):
        WWPakReader(bad_magic, key=key)

    bad_ver = bytearray(raw)
    # version is uint16 at offset 6
    bad_ver[6:8] = (999).to_bytes(2, "big")
    bad_ver_path = tmp_path / "badver.wwpak"
    bad_ver_path.write_bytes(bad_ver)
    with pytest.raises(WWPakUnsupportedVersionError):
        WWPakReader(bad_ver_path, key=key)


def test_embedded_obfuscated_key_roundtrip(tmp_path):
    key = generate_key()
    mask = os.urandom(32)
    obf = obfuscate_key(key, mask=mask)
    assert obf != key
    assert len(obf) == KEY_SIZE
    assert deobfuscate_key(obf, mask=mask) == key
    # wrong mask -> wrong key -> auth failure
    src = _sample_tree(tmp_path)
    archive = tmp_path / "obf.wwpak"
    writer = WWPakWriter(key=key)
    writer.add_directory(src)
    writer.write(archive)
    provider = KeyProvider(obfuscated_key=obf, mask=mask)
    with WWPakReader(archive, key_provider=provider) as reader:
        assert reader.read_bytes("graphics/logo.bin").startswith(b"\x89PNG")
    bad_provider = KeyProvider(obfuscated_key=obf, mask=os.urandom(32))
    with pytest.raises(WWPakAuthenticationError):
        WWPakReader(archive, key_provider=bad_provider)


def test_duplicate_name_rejected(tmp_path):
    writer = WWPakWriter(key=generate_key())
    writer.add_bytes("a.txt", b"one")
    with pytest.raises(WWPakFormatError):
        writer.add_bytes("a.txt", b"two")
    # also normalized collision
    with pytest.raises(WWPakFormatError):
        writer.add_bytes("b/../a.txt", b"three")


def test_temporary_file_cleanup(tmp_path):
    key = generate_key()
    writer = WWPakWriter(key=key)
    writer.add_bytes("music/theme.mp3", b"fake-mp3-data")
    archive = tmp_path / "m.wwpak"
    writer.write(archive)
    with WWPakReader(archive, key=key) as reader:
        with reader.temporary_file("music/theme.mp3") as p:
            assert p.exists()
            assert p.read_bytes() == b"fake-mp3-data"
        assert not p.exists()


def test_empty_and_binary_payloads(tmp_path):
    key = generate_key()
    writer = WWPakWriter(key=key, compression="zlib")
    writer.add_bytes("empty.bin", b"", kind="binary")
    writer.add_bytes("big.bin", os.urandom(1024 * 32), kind="binary")
    archive = tmp_path / "bin.wwpak"
    writer.write(archive)
    with WWPakReader(archive, key=key) as reader:
        assert reader.read_bytes("empty.bin") == b""
        assert len(reader.read_bytes("big.bin")) == 1024 * 32


def _pygame_ready():
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import pygame

    pygame.init()
    if not pygame.display.get_surface():
        pygame.display.set_mode((1, 1))
    if not pygame.font.get_init():
        pygame.font.init()
    if not pygame.mixer.get_init():
        try:
            pygame.mixer.init()
        except Exception:
            pass
    return pygame


def test_pygame_image_font_sound_music_from_memory(tmp_path):
    pygame = _pygame_ready()
    # create real assets in memory
    surface = pygame.Surface((8, 6), pygame.SRCALPHA)
    surface.fill((255, 0, 0, 255))
    img_bytes = pygame.image.tobytes(surface, "RGBA")
    # Use an actual PNG file from repo for realistic decoding path.
    png_bytes = Path("graphics/backgrounds/arena.png").read_bytes()
    font_bytes = Path("fonts/DynaPuff.ttf").read_bytes()
    music_bytes = Path("music/background.mp3").read_bytes()

    key = generate_key()
    writer = WWPakWriter(key=key)
    writer.add_bytes("images/arena.png", png_bytes)
    writer.add_bytes("fonts/DynaPuff.ttf", font_bytes)
    writer.add_bytes("audio/background.mp3", music_bytes)
    archive = tmp_path / "game.wwpak"
    writer.write(archive)

    from wwpak.pygame_loader import load_font, load_image, load_music, load_sound

    with WWPakReader(archive, key=key) as reader:
        img = load_image(reader, "images/arena.png")
        assert img.get_width() > 0 and img.get_height() > 0

        font = load_font(reader, "fonts/DynaPuff.ttf", 24)
        rendered = font.render("ciao", True, (255, 255, 255))
        assert rendered.get_width() > 0

        # Sound: encoded mp3 loaded via file=BytesIO
        snd = load_sound(reader, "audio/background.mp3")
        assert snd.get_length() > 0

        # Music: BytesIO path (preferred, no permanent extraction)
        load_music(reader, "audio/background.mp3")
        # stop/unload so Windows can clean temp files later if any
        pygame.mixer.music.stop()
        try:
            pygame.mixer.music.unload()
        except Exception:
            pass

    pygame.quit()

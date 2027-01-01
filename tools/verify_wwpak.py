"""Tool di sviluppo: verifica l'equivalenza risorse in chiaro vs .wwpak.

Confronta i dati effettivamente caricati dal gioco (Surface in pixel,
metrice dei font, durata audio, JSON, lista sfondi) tra:
1. modalità compatibile con i file in chiaro;
2. modalità con archivio .wwpak cifrato e fallback disabilitato.

Uso:
    .venv\\Scripts\\python.exe tools/verify_wwpak.py
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from resource_manager import ResourceManager, development_key_provider


def load_game():
    spec = importlib.util.spec_from_file_location("mathwizard_verify", ROOT / "math-wizard.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def snapshot(MW):
    """Carica le risorse tramite il gioco e restituisce un confronto deterministico."""
    game = MW.Game.__new__(MW.Game)
    game.load_resources()

    def px(surf):
        return pygame.image.tobytes(surf, "RGBA")

    snap = {
        "bg": px(game.bg),
        "bg_menu": px(game.bg_menu),
        "bg_options": px(game.bg_options),
        "heart_red": px(game.heart_red),
        "heart_grey": px(game.heart_grey),
        "logo": px(game.logo),
        "gear": px(game.gear_img),
        "git_icon": px(game.git_icon),
        "kofi_icon": px(game.kofi_icon),
        "bg_names": list(game._bg_names),
        "bg_files": dict(game._bg_files),
        "char_frames": {
            key: {kind: [px(f) for f in frames] if isinstance(frames, list) else px(frames)
                  for kind, frames in data.items()}
            for key, data in game.char_data.items()
        },
        "font_title": MW.resources.font(MW.FONT_PATH, 120).size("Math Wizard 1+2=3"),
        "font_small": MW.resources.font(MW.FONT_PATH, 26).size("Sessioni"),
        "icon": px(MW.resources.image("graphics/misc/icon.png", convert=False)),
        "cursor": px(MW.resources.image("graphics/misc/mouse.cur", convert=False)),
        "sounds": {
            name: round(MW.resources.sound(f"music/{name}.mp3").get_length(), 3)
            for name in ("zap", "hit")
        },
        "json": {
            name: MW.resources.json(name)
            for name in ("data/levels.json", "data/story.json", "data/challenge.json", "data/tutorial.json")
        },
        "music_exists": MW.resources.exists("music/background.mp3"),
        "music_bytes": len(MW.resources.bytes("music/background.mp3") or b""),
        "list_names": list(MW.resources.list_names()),
        "levels_built": MW.LEVELS,
    }
    return snap


def compare(a, b, path=""):
    diffs = []
    if type(a) is not type(b):
        return [f"{path}: tipo {type(a).__name__} != {type(b).__name__}"]
    if isinstance(a, dict):
        if set(a) != set(b):
            diffs.append(f"{path}: chiavi {set(a) ^ set(b)}")
        for k in set(a) & set(b):
            diffs.extend(compare(a[k], b[k], f"{path}/{k}"))
    elif isinstance(a, (list, tuple)):
        if len(a) != len(b):
            diffs.append(f"{path}: lunghezza {len(a)} != {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            diffs.extend(compare(x, y, f"{path}[{i}]"))
    elif a != b:
        diffs.append(f"{path}: {str(a)[:120]} != {str(b)[:120]}")
    return diffs


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", default=str(ROOT / "build" / "math_wizard.wwpak"))
    args = parser.parse_args(argv)
    archive = Path(args.archive)
    if not archive.is_file():
        parser.error(f"Archivio non trovato: {archive} (generalo con tools/pack_math_wizard.py)")

    pygame.init()
    pygame.display.set_mode((1920, 1080))
    MW = load_game()

    plain = ResourceManager(base_dir=ROOT, allow_plain_fallback=True)
    MW.resources = plain
    baseline = snapshot(MW)
    plain_stats = dict(plain.stats)
    plain.close()

    encrypted = ResourceManager(base_dir=ROOT, allow_plain_fallback=False)
    encrypted.add_shared_archive(archive, key_provider=development_key_provider())
    MW.resources = encrypted
    packed = snapshot(MW)
    encrypted_stats = dict(encrypted.stats)
    print("Archivi caricati:", encrypted.archives)
    encrypted.close()

    diffs = compare(baseline, packed)
    print("Verifica musica da .wwpak:", end=" ")
    tmp = ResourceManager(base_dir=ROOT, allow_plain_fallback=False)
    tmp.add_shared_archive(archive, key_provider=development_key_provider())
    ok_music = tmp.music("music/background.mp3", loops=0)
    pygame.mixer.music.stop()
    tmp.close()
    print("OK" if ok_music else "FALLITA")

    print("Confronto chiaro vs .wwpak:", "IDENTITY" if not diffs else f"{len(diffs)} DIFFERENZE")
    for d in diffs[:20]:
        print("  -", d)
    print("Statistiche chiaro:", plain_stats)
    print("Statistiche .wwpak:", encrypted_stats)
    pygame.quit()
    return 0 if not diffs and ok_music else 1


if __name__ == "__main__":
    raise SystemExit(main())

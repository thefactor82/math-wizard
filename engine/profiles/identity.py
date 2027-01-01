"""Identità del personaggio e impostazioni condivise dei profili.

Include genere/personaggio, UUID e preferenze comuni (display, volumi),
che devono avere la stessa semantica in tutti i mondi; le configurazioni
matematiche e la progressione restano invece specifiche del mondo Math.
"""

from __future__ import annotations

from engine.core.constants import WINDOWED_SIZES
from engine.core.helpers import new_profile_uuid
from .paths import profile_config_path, profile_dir
from .store import read_profile_config

GENDERS = ("F", "M")
DEFAULT_GENDER = "F"


def normalize_gender(value, default=DEFAULT_GENDER):
    return value if value in GENDERS else default


def shared_settings_dict(gender, fullscreen, window_mode, music_volume, sfx_volume, profile_uuid):
    """Chiavi condivise serializzate in ``config.json``."""
    return {
        "gender": normalize_gender(gender),
        "fullscreen": bool(fullscreen),
        "window_mode": window_mode,
        "music_volume": int(music_volume),
        "effects_volume": int(sfx_volume),
        "uuid": profile_uuid,
    }


def apply_shared_settings(data, target):
    """Applica a ``target`` genere, UUID e preferenze comuni da ``config.json``.

    Mantiene la compatibilità con le chiavi legacy ``genere``,
    ``volume_musica`` e ``volume_effetti``.
    """
    target.config_gender = normalize_gender(
        data.get("gender", data.get("genere", getattr(target, "config_gender", DEFAULT_GENDER)))
    )
    saved_uuid = data.get("uuid")
    if isinstance(saved_uuid, str) and saved_uuid.strip():
        target.profile_uuid = saved_uuid.strip()
    if "fullscreen" in data:
        target.fullscreen = bool(data["fullscreen"])
    if "window_mode" in data and str(data["window_mode"]) in WINDOWED_SIZES:
        target.window_mode = str(data["window_mode"])
    if "music_volume" in data:
        target.music_volume = max(0, min(100, int(data["music_volume"])))
    if "effects_volume" in data:
        target.sfx_volume = max(0, min(100, int(data["effects_volume"])))
    if "volume_musica" in data:
        target.music_volume = max(0, min(100, int(data["volume_musica"])))
    if "volume_effetti" in data:
        target.sfx_volume = max(0, min(100, int(data["volume_effetti"])))


def read_profile_gender(profiles_dir, name):
    """Genere salvato per un profilo (usato per le miniature nella selezione)."""
    data = read_profile_config(profiles_dir, name)
    if not isinstance(data, dict):
        return DEFAULT_GENDER
    return normalize_gender(data.get("gender", data.get("genere")))


def profile_file_paths(profiles_dir, name, fallback=False):
    """Comodità: restituisce (cartella profilo, percorso config.json)."""
    return profile_dir(profiles_dir, name, fallback=fallback), profile_config_path(
        profiles_dir, name
    )


__all__ = [
    "DEFAULT_GENDER",
    "GENDERS",
    "apply_shared_settings",
    "new_profile_uuid",
    "normalize_gender",
    "profile_file_paths",
    "read_profile_gender",
    "shared_settings_dict",
]

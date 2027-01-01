"""Lettura/scrittura dell'indice e delle configurazioni JSON dei profili."""

from __future__ import annotations

import os

from engine.core.helpers import load_json_file, sanitize_profile_name, save_json_file
from .paths import (
    profile_config_path,
    profile_dir,
    profile_index_path,
    valid_profile_dirs,
)


def load_profile_index(profiles_dir):
    """Legge ``profiles.json`` grezzo; None se assente o non valido."""
    data = load_json_file(profile_index_path(profiles_dir))
    return data if isinstance(data, dict) else None


def save_profile_index(profiles_dir, profiles, current):
    save_json_file(profile_index_path(profiles_dir), {"profiles": profiles, "current": current})


def read_profile_index(profiles_dir):
    """Restituisce (profili validi, profilo corrente) filtrando nomi e cartelle."""
    data = load_profile_index(profiles_dir)
    if not isinstance(data, dict):
        return [], ""
    profiles = []
    for raw in data.get("profiles", []):
        name = sanitize_profile_name(raw)
        if name and os.path.isdir(profile_dir(profiles_dir, name)):
            profiles.append(name)
    profiles = list(dict.fromkeys(profiles))
    current = sanitize_profile_name(data.get("current", ""))
    return profiles, (current if current in profiles else "")


def read_profile_config(profiles_dir, name):
    """Legge ``config.json`` di un profilo; None se assente o non valido."""
    path = profile_config_path(profiles_dir, name)
    if not path or not os.path.exists(path):
        return None
    data = load_json_file(path)
    return data if isinstance(data, dict) else None


def write_profile_config(profiles_dir, name, data):
    """Scrive ``config.json`` nella cartella del profilo, creandola se serve."""
    path = profile_config_path(profiles_dir, name)
    if not path:
        return False
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    save_json_file(path, data)
    return True


def iter_profile_configs(profiles_dir):
    """Genera (nome, config) per ogni cartella profilo valida presente su disco."""
    for nome in valid_profile_dirs(profiles_dir):
        yield nome, read_profile_config(profiles_dir, nome)

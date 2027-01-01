"""Percorsi e directory dei profili condivisi tra i mondi di School Wizard.

La logica è indipendente dal mondo attivo: conosce solo la struttura su disco
(``profiles/profiles.json``, ``profiles/<nome>/config.json``,
``profiles/<nome>/sessions.txt``) e valida i nomi tramite
``engine.core.helpers.sanitize_profile_name``.
"""

from __future__ import annotations

import os
import shutil
import sys

from engine.core.helpers import sanitize_profile_name

PROFILE_INDEX_FILENAME = "profiles.json"
PROFILE_CONFIG_FILENAME = "config.json"
SESSION_LOG_FILENAME = "sessions.txt"
FALLBACK_PROFILE_NAME = ".fallback"


def resolve_profiles_dir(base_dir, app_support_name="MathWizard"):
    """Sceglie una cartella profili scrivibile accanto all'app o in ~/Library."""
    candidates = [os.path.join(base_dir, "profiles")]
    if getattr(sys, "frozen", False) and sys.platform == "darwin":
        candidates.append(
            os.path.join(
                os.path.expanduser("~"),
                "Library",
                "Application Support",
                app_support_name,
                "profiles",
            )
        )
    for cand in candidates:
        try:
            os.makedirs(cand, exist_ok=True)
            if os.access(cand, os.W_OK):
                return cand
        except OSError:
            continue
    return candidates[0]


def profile_index_path(profiles_dir):
    return os.path.join(profiles_dir, PROFILE_INDEX_FILENAME)


def profile_dir(profiles_dir, name, fallback=False):
    """Cartella di un profilo, con optional fallback per nomi non sanitizzabili."""
    safe = sanitize_profile_name(name)
    if safe is None:
        safe = FALLBACK_PROFILE_NAME if fallback else None
    return os.path.join(profiles_dir, safe) if safe else None


def profile_config_path(profiles_dir, name):
    safe = sanitize_profile_name(name)
    return os.path.join(profiles_dir, safe, PROFILE_CONFIG_FILENAME) if safe else None


def session_log_path(profiles_dir, name):
    safe = sanitize_profile_name(name)
    if safe is None:
        safe = FALLBACK_PROFILE_NAME
    return os.path.join(profiles_dir, safe, SESSION_LOG_FILENAME)


def valid_profile_dirs(profiles_dir):
    """Nomi delle cartelle di profilo valide presenti su disco, ordinati."""
    try:
        names = [
            nome
            for nome in os.listdir(profiles_dir)
            if os.path.isdir(os.path.join(profiles_dir, nome))
            and not nome.startswith(".")
            and sanitize_profile_name(nome) == nome
        ]
    except OSError:
        return []
    return sorted(names)


def delete_profile_dir(profiles_dir, name):
    """Rimuove la cartella di un profilo sanitizzato; False se nome non valido."""
    path = profile_dir(profiles_dir, name)
    if not path or not os.path.isdir(path):
        return False
    shutil.rmtree(path)
    return True

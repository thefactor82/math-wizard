"""Verifica del terzo batch: profili e identità condivisa in engine/profiles."""

from __future__ import annotations

import json
from pathlib import Path

from conftest import load_app
from engine import profiles as engine_profiles

MW = load_app()


class _IdentityTarget:
    """Bersaglio minimo per apply_shared_settings, senza pygame."""

    def __init__(self):
        self.config_gender = engine_profiles.DEFAULT_GENDER
        self.profile_uuid = engine_profiles.new_profile_uuid()
        self.fullscreen = True
        self.window_mode = "1920x1080"
        self.music_volume = 20
        self.sfx_volume = 50


def test_wrapper_resolve_profiles_dir_delega_al_motore(tmp_path, monkeypatch):
    monkeypatch.setattr(MW, "app_base_dir", lambda: str(tmp_path))
    assert MW.resolve_profiles_dir() == engine_profiles.resolve_profiles_dir(str(tmp_path))
    assert MW.resolve_profiles_dir() == str(tmp_path / "profiles")

    monkeypatch.setattr(MW.sys, "frozen", True, raising=False)
    monkeypatch.setattr(MW.sys, "platform", "darwin")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    blocker = tmp_path / "bloccato"
    blocker.write_text("file", encoding="utf-8")
    monkeypatch.setattr(MW, "app_base_dir", lambda: str(blocker))
    assert MW.resolve_profiles_dir() == str(
        tmp_path / "Library" / "Application Support" / "MathWizard" / "profiles"
    )


def test_percorsi_profilo_e_fallback(tmp_path):
    store = str(tmp_path / "store")
    assert engine_profiles.profile_index_path(store) == str(tmp_path / "store" / "profiles.json")
    assert engine_profiles.profile_dir(store, " Giulia ") == str(tmp_path / "store" / "Giulia")
    assert engine_profiles.profile_dir(store, "../x") is None
    assert engine_profiles.profile_dir(store, "../x", fallback=True) == str(
        tmp_path / "store" / ".fallback"
    )
    assert engine_profiles.profile_config_path(store, "Giulia") == str(
        tmp_path / "store" / "Giulia" / "config.json"
    )
    assert engine_profiles.profile_config_path(store, "../x") is None
    assert engine_profiles.session_log_path(store, "../x") == str(
        tmp_path / "store" / ".fallback" / "sessions.txt"
    )

    for name in ("Giulia", "Mario", ".nascosto", "..bad"):
        (tmp_path / "store" / name).mkdir(parents=True)
    assert engine_profiles.valid_profile_dirs(store) == ["Giulia", "Mario"]


def test_indice_profili_lettura_filtraggio_e_scrittura(tmp_path):
    (tmp_path / "Giulia").mkdir()
    (tmp_path / "profiles.json").write_text(
        json.dumps({"profiles": ["Giulia", "../fuori", "Assente"], "current": "../fuori"}),
        encoding="utf-8",
    )
    assert engine_profiles.load_profile_index(str(tmp_path))["profiles"][0] == "Giulia"
    assert engine_profiles.read_profile_index(str(tmp_path)) == (["Giulia"], "")

    engine_profiles.save_profile_index(str(tmp_path), ["Giulia", "Mario"], "Giulia")
    assert engine_profiles.read_profile_index(str(tmp_path)) == (["Giulia"], "Giulia")

    assert engine_profiles.delete_profile_dir(str(tmp_path), "../x") is False
    assert engine_profiles.delete_profile_dir(str(tmp_path), "Giulia") is True
    assert not (tmp_path / "Giulia").exists()
    assert engine_profiles.delete_profile_dir(str(tmp_path), "Giulia") is False


def test_config_profilo_lettura_scrittura_e_genere(tmp_path):
    store = str(tmp_path / "store")
    assert engine_profiles.read_profile_config(store, "Giulia") is None
    assert engine_profiles.write_profile_config(
        store, "Giulia", {"gender": "M", "uuid": "abc123"}
    )
    assert engine_profiles.read_profile_config(store, "Giulia") == {
        "gender": "M",
        "uuid": "abc123",
    }
    assert engine_profiles.read_profile_gender(store, "Giulia") == "M"
    assert engine_profiles.read_profile_gender(store, "Assente") == "F"
    assert [name for name, _ in engine_profiles.iter_profile_configs(store)] == ["Giulia"]


def test_identita_e_impostazioni_condivise():
    assert engine_profiles.normalize_gender("M") == "M"
    assert engine_profiles.normalize_gender("X") == "F"
    data = engine_profiles.shared_settings_dict("M", False, "1280x720", 35, 80, "uuid-1")
    assert data == {
        "gender": "M",
        "fullscreen": False,
        "window_mode": "1280x720",
        "music_volume": 35,
        "effects_volume": 80,
        "uuid": "uuid-1",
    }

    target = _IdentityTarget()
    engine_profiles.apply_shared_settings(
        {
            "genere": "M",
            "fullscreen": False,
            "window_mode": "1280x720",
            "volume_musica": 40,
            "volume_effetti": 75,
            "uuid": "uuid-2",
        },
        target,
    )
    assert (target.config_gender, target.profile_uuid) == ("M", "uuid-2")
    assert (target.fullscreen, target.window_mode) == (False, "1280x720")
    assert (target.music_volume, target.sfx_volume) == (40, 75)

    target = _IdentityTarget()
    engine_profiles.apply_shared_settings({"window_mode": "non_valida", "uuid": "  "}, target)
    assert target.window_mode == "1920x1080"
    assert target.profile_uuid != "  "


def test_monolite_usa_le_helper_condivise_per_profilo(tmp_path, monkeypatch):
    monkeypatch.setattr(MW, "PROFILES_DIR", str(tmp_path))
    game = MW.Game.__new__(MW.Game)
    game.fullscreen = True
    game.window_mode = "1920x1080"
    game.music_volume = 20
    game.sfx_volume = 50
    game.profile_uuid = engine_profiles.new_profile_uuid()
    game.reset_profile_config()
    game.num_story_levels = MW.story_level_index_for_initial_level([], 0)
    game.current_profile = "Giulia"
    game.profiles = ["Giulia"]
    game._profile_gender_cache = {}

    saved = game.profile_config_data()
    for key in ("gender", "fullscreen", "window_mode", "music_volume", "effects_volume", "uuid"):
        assert saved[key] == engine_profiles.shared_settings_dict(
            game.config_gender, game.fullscreen, game.window_mode,
            game.music_volume, game.sfx_volume, game.profile_uuid,
        )[key]

    game.save_profile_config()
    assert Path(engine_profiles.profile_config_path(str(tmp_path), "Giulia")).is_file()
    assert game._profile_gender("Giulia") == game.config_gender
    assert Path(game.sessions_path()) == tmp_path / "Giulia" / "sessions.txt"

    game.save_profiles()
    assert engine_profiles.read_profile_index(str(tmp_path)) == (["Giulia"], "Giulia")

"""Verifica lettura/scrittura dei profili JSON e migrazione del formato.

Tutti i test usano una directory temporanea: nessun file in ``profiles/``
viene letto o scritto.
"""

import json
from pathlib import Path

from conftest import load_app

MW = load_app()


def _new_game():
    """Istanza minima con gli attributi inizializzati da ``Game.__init__``.

    Evita di aprire una finestra SDL: imposta solo i campi necessari alle
    funzioni di profilo/progressione, senza modificare il gioco.
    """
    game = MW.Game.__new__(MW.Game)
    game.fullscreen = True
    game.window_mode = "1920x1080"
    game.num_story_levels = MW.story_level_index_for_initial_level([], 0)
    game.reset_profile_config()
    return game


def test_load_e_save_json_file_con_direttorie_annidate(tmp_path):
    target = tmp_path / "nested" / "dir" / "config.json"
    data = {"gender": "F", "story_progress": {"multiplication": 3}}
    MW.save_json_file(str(target), data)
    assert json.loads(target.read_text(encoding="utf-8")) == data
    assert MW.load_json_file(str(target)) == data
    assert MW.load_json_file(str(tmp_path / "assente.json")) is None
    broken = tmp_path / "broken.json"
    broken.write_text("{non json", encoding="utf-8")
    assert MW.load_json_file(str(broken)) is None


def test_profile_config_data_mantiene_le_chiavi_canoniche_del_formato():
    game = _new_game()
    data = game.profile_config_data()
    expected = {
        "gender", "story_operation", "auto_timeout", "story_timeout_reduction",
        "initial_level", "initial_level_by_op", "difficulty_position",
        "difficulty_position_by_op", "story_progress", "story_completed",
        "plus_unlocked", "plus_missing_operand", "plus_three_operands",
        "plus_mixed_operations", "plus_inequalities", "plus_mixed_ops",
        "fullscreen", "window_mode", "music_volume", "effects_volume", "uuid",
        "multiplication", "addition", "subtraction", "division",
    }
    assert set(data) == expected


def test_save_e_load_profile_config_fanno_roundtrip_completo(tmp_path, monkeypatch):
    monkeypatch.setattr(MW, "PROFILES_DIR", str(tmp_path))
    game = _new_game()
    game.config_gender = "M"
    game.config_story_operation = "divisione"
    game.story_progress = {"moltiplicazione": 7, "divisione": 2}
    game.story_completed = {"divisione": True}
    game.auto_timeout = 9
    game.story_timeout_reduction = False
    game.plus_unlocked = True
    game.config_plus_three_operands = True
    game.config_plus_inequalities = False
    game.fullscreen = False
    game.window_mode = "1280x720"
    game.music_volume = 35
    game.sfx_volume = 80
    game.profile_uuid = "0123456789abcdef0123456789abcdef"
    game.config_by_operation["addizione"]["risultato_massimo"] = 150
    game.config_by_operation["addizione"]["riporto"] = 75
    game.current_profile = "ProvaRoundtrip"

    game.save_profile_config()

    saved_path = tmp_path / "ProvaRoundtrip" / "config.json"
    assert saved_path.exists()
    raw = json.loads(saved_path.read_text(encoding="utf-8"))
    assert raw["story_operation"] == "division"
    assert raw["story_progress"]["multiplication"] == 7
    assert raw["addition"]["risultato_massimo"] == 150

    restored = _new_game()
    restored.load_profile_config("ProvaRoundtrip")
    assert restored.config_gender == "M"
    assert restored.config_story_operation == "divisione"
    assert restored.story_progress["moltiplicazione"] == 7
    assert restored.story_progress["divisione"] == 2
    assert restored.story_completed["divisione"] is True
    assert restored.auto_timeout == 9
    assert restored.story_timeout_reduction is False
    assert restored.plus_unlocked is True
    assert restored.config_plus_three_operands is True
    assert restored.fullscreen is False
    assert restored.window_mode == "1280x720"
    assert restored.music_volume == 35
    assert restored.sfx_volume == 80
    assert restored.profile_uuid == "0123456789abcdef0123456789abcdef"
    assert restored.config_by_operation["addizione"]["risultato_massimo"] == 150
    assert restored.config_by_operation["addizione"]["riporto"] == 75


def test_ensure_profile_configs_migra_chiavi_legacy(tmp_path, monkeypatch):
    monkeypatch.setattr(MW, "PROFILES_DIR", str(tmp_path))
    prof = tmp_path / "Vecchio"
    prof.mkdir()
    cfg = {
        "genere": "M",
        "storia_operazione": "moltiplicazione",
        "storia_progresso": {"moltiplicazione": 4, "addizione": 2},
        "somma_massima": 10,
        "addition": {
            "pool_a": [True] * 10 + [False] * 190,
            "pool_b": [True] * 20 + [False] * 180,
            "risultato_massimo": 120,
        },
    }
    (prof / "config.json").write_text(json.dumps(cfg), encoding="utf-8")

    game = _new_game()
    game.ensure_profile_configs()

    aligned = json.loads((prof / "config.json").read_text(encoding="utf-8"))
    assert aligned["gender"] == "M"
    assert aligned["story_operation"] == "multiplication"
    assert aligned["story_progress"]["multiplication"] == 4
    assert aligned["story_progress"]["addition"] == 2
    assert "somma_massima" not in aligned["addition"]
    assert "genere" not in aligned and "storia_progresso" not in aligned
    assert aligned["addition"]["pool_c"] == aligned["addition"]["pool_b"]


def test_setup_profiles_legge_indice_e_filtra_nomi_non_validi(tmp_path, monkeypatch):
    monkeypatch.setattr(MW, "PROFILES_DIR", str(tmp_path))
    (tmp_path / "Giulia").mkdir()
    (tmp_path / "Giulia" / "config.json").write_text(
        json.dumps({"gender": "M", "uuid": "abcdef0123456789abcdef0123456789"}),
        encoding="utf-8",
    )
    (tmp_path / "profiles.json").write_text(
        json.dumps({"profiles": ["Giulia", "../fuori", "Inesistente"], "current": "Giulia"}),
        encoding="utf-8",
    )

    game = _new_game()
    game.update_char_image = lambda: None
    game.setup_profiles()

    assert game.profiles == ["Giulia"]
    assert game.current_profile == "Giulia"
    assert game.version == "1.5.22"
    assert game.profile_uuid == "abcdef0123456789abcdef0123456789"
    assert game.num_story_levels > 0


def test_save_profiles_e_delete_current_profile(tmp_path, monkeypatch):
    monkeypatch.setattr(MW, "PROFILES_DIR", str(tmp_path))
    game = _new_game()
    game.profiles = ["Giulia", "Mario"]
    game.current_profile = "Giulia"
    game.state = MW.GAME_STATE_OPTIONS
    prof = tmp_path / "Giulia"
    prof.mkdir()
    (prof / "config.json").write_text("{}", encoding="utf-8")
    (prof / "sessions.txt").write_text("riga\n", encoding="utf-8")
    game._profile_gender_cache = {"Giulia": "F"}

    game.save_profiles()
    assert json.loads((tmp_path / "profiles.json").read_text(encoding="utf-8")) == {
        "profiles": ["Giulia", "Mario"], "current": "Giulia"
    }

    game.delete_current_profile()
    assert not prof.exists()
    assert game.profiles == ["Mario"]
    assert game.current_profile == ""
    assert game.state == MW.GAME_STATE_PROFILE_SELECT
    assert "Giulia" not in game._profile_gender_cache
    assert json.loads((tmp_path / "profiles.json").read_text(encoding="utf-8")) == {
        "profiles": ["Mario"], "current": ""
    }

    game.state = MW.GAME_STATE_OPTIONS
    game.delete_current_profile()
    assert game.state == MW.GAME_STATE_OPTIONS


def test_sessions_path_usato_fallback_per_profilo_non_sanitizzabile(tmp_path, monkeypatch):
    monkeypatch.setattr(MW, "PROFILES_DIR", str(tmp_path))
    game = _new_game()
    game.current_profile = "Giulia"
    assert Path(game.sessions_path()) == tmp_path / "Giulia" / "sessions.txt"
    game.current_profile = "../esterno"
    assert Path(game.sessions_path()) == tmp_path / ".fallback" / "sessions.txt"


def test_resolve_profiles_dir_usabile_sia_in_locale_che_su_macos_frozen(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(MW.sys, "frozen", False, raising=False)
    monkeypatch.setattr(MW, "app_base_dir", lambda: str(tmp_path))
    assert MW.resolve_profiles_dir() == str(tmp_path / "profiles")
    assert (tmp_path / "profiles").is_dir()

    # Primo candidato non utilizzabile: forza il fallback macOS in ~/Library/...
    blocker = tmp_path / "bloccato"
    blocker.write_text("file, non directory", encoding="utf-8")
    monkeypatch.setattr(MW.sys, "frozen", True, raising=False)
    monkeypatch.setattr(MW.sys, "platform", "darwin")
    monkeypatch.setattr(MW, "app_base_dir", lambda: str(blocker))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    assert MW.resolve_profiles_dir() == str(
        tmp_path / "Library" / "Application Support" / "MathWizard" / "profiles"
    )

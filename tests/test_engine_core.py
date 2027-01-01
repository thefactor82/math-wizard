"""Verifica del primo batch di modularizzazione: engine.core e compatibilità nel monolite."""

from __future__ import annotations

import json

from conftest import load_app
from engine.core import constants, helpers, logging_setup, state

MW = load_app()


def test_monolite_riesporta_le_costanti_e_gli_stati_del_motore():
    assert MW.CANVAS_WIDTH == constants.CANVAS_WIDTH == 1920
    assert MW.FPS == constants.FPS == 60
    assert MW.FONT_PATH == constants.FONT_PATH
    assert MW.SESSION_LOG_HEADERS is constants.SESSION_LOG_HEADERS
    assert MW.ANIMATED_STATES is state.ANIMATED_STATES
    assert MW.GAME_STATE_MENU is state.GAME_STATE_MENU == "menu"
    assert MW.SCENE_PHASE_ENTER is state.SCENE_PHASE_ENTER == "enter"


def test_monolite_riesporta_gli_helper_puri():
    for name in (
        "sanitize_profile_name",
        "parse_version",
        "make_placeholder_surface",
        "scale_to_fit",
        "load_json_file",
        "save_json_file",
        "format_total_time",
        "fit_session_line",
        "parse_session_line",
        "new_profile_uuid",
        "dedupe_challenge_rows",
    ):
        assert getattr(MW, name) is getattr(helpers, name)
    for name in ("normalize_game_state", "normalize_scene_phase"):
        assert getattr(MW, name) is getattr(state, name)


def test_normalizzazione_stati_e_fasi():
    assert state.normalize_game_state("  LEVEL_COMPLETE ") == "level_complete"
    assert state.normalize_game_state(None) is None
    assert state.normalize_scene_phase(" Dialogue ") == "dialogue"
    assert state.normalize_scene_phase(123) == 123


def test_helper_sessioni_e_profilo():
    assert helpers.sanitize_profile_name("  Giulia_1 ") == "Giulia_1"
    assert helpers.sanitize_profile_name("../x") is None
    assert helpers.parse_version("v1.5.22") == (1, 5, 22)
    assert helpers.format_total_time(133.4) == "2m 13s"
    fields = helpers.parse_session_line(
        "2026-12-29 16:49 | Allenamento | Addizione | Corrette: 9 | Sbagliate: 1"
    )
    assert fields["C/S"] == "9/1"
    assert fields["Operazione"] == "Addizione"
    assert fields["Data/Ora"] == "2026-12-29 16:49"


def test_json_e_dedupe_classifica(tmp_path):
    path = tmp_path / "sub" / "config.json"
    helpers.save_json_file(str(path), {"valore": 7})
    assert json.loads(path.read_text(encoding="utf-8")) == {"valore": 7}
    assert helpers.load_json_file(str(path)) == {"valore": 7}
    assert helpers.load_json_file(str(tmp_path / "assente.json")) is None

    rows = [
        {"uuid": "a", "name": "Ana", "correct": 10, "total_time": 30},
        {"uuid": "a", "name": "Ana", "correct": 12, "total_time": 28},
        {"uuid": "b", "name": "Bob", "correct": 11, "total_time": 40},
        {"uuid": "", "name": "X", "correct": 99, "total_time": 1},
    ]
    best = helpers.dedupe_challenge_rows(rows)
    assert [r["uuid"] for r in best] == ["a", "b"]
    assert best[0]["correct"] == 12


def test_logging_wrapper_usa_le_globali_attive_del_monolite(tmp_path, monkeypatch):
    log = tmp_path / "app.log"
    monkeypatch.setattr(MW, "LOG_FILE", str(log))
    monkeypatch.setattr(MW, "LOG_FILES", [str(log)])

    MW.log_message("messaggio di prova")
    MW.log_critical("crash di prova")

    content = log.read_text(encoding="utf-8")
    assert "messaggio di prova" in content
    assert "crash di prova" in content
    assert MW.LOG_MAX_BYTES == logging_setup.LOG_MAX_BYTES

"""Progressione, statistiche e sessioni senza GUI.

I test costruiscono un ``Game`` headless tramite ``make_headless_game`` e
verificano i percorsi di gioco che non richiedono finestre né risorse esterne.
"""

import json
import re
from pathlib import Path

from conftest import load_app, make_headless_game

MW = load_app()


def _setup_question(game, *, correct=12, answer="12", level=2, mode="auto"):
    game.mode = mode
    game.level = level
    game.operation = "addizione"
    game.a, game.b, game.c = 7, 5, None
    game.op1 = game.op2 = None
    game.expected_result = correct
    game.input_utente = answer
    game.question_active = True
    game.question_start = 0
    game.timeout_limit = 15
    game.stats = {}
    game.answer_times = []
    game.monster_times = []
    game.boss_times = []
    game.wrong_questions = []
    game.current_block = []
    game.reinforcement_queue.clear()
    game.lives = MW.WIZARD_LIVES
    game.consecutive_correct = 0
    game.is_correct = 0
    game.game_over = False
    game.wait_for_enter = False
    game.tutorial_active = False
    game.boss_active = False
    game.boss_phase = None
    game.feedback = None


def test_reset_game_state_azzera_statistiche_code_e_vite():
    game = make_headless_game()
    game.mode = "fixed"
    game.stats = {0: {"corrette": 3, "sbagliate": 1, "tempi": [1.0]}}
    game.answer_times = [1.0]
    game.reinforcement_queue.append((2, 3))
    game.lives = 0

    game.reset_game_state()

    assert game.mode == "auto"
    assert game.lives == MW.WIZARD_LIVES
    assert game.stats == {}
    assert game.answer_times == []
    assert game.monster_times == []
    assert len(game.reinforcement_queue) == 0
    assert game.current_block == []
    assert game.question_active is False


def test_check_answer_corretta_aggiorna_statistiche_e_tempi(monkeypatch):
    monkeypatch.setattr(MW.pygame.time, "get_ticks", lambda: 0)
    game = make_headless_game()
    _setup_question(game, correct=12, answer="12", level=2)

    game.check_answer()

    assert game.is_correct is True
    assert game.feedback is True
    assert game.lives == MW.WIZARD_LIVES
    assert game.stats[2]["corrette"] == 1
    assert game.stats[2]["sbagliate"] == 0
    assert game.stats[2]["tempi"] == [0.0]
    assert game.answer_times == [0.0]
    assert game.monster_times == [0.0]
    assert game.wrong_questions == []
    assert game.current_block == [(True, 0.0)]
    assert game.question_active is False
    assert game.consecutive_correct == 1


def test_check_answer_errata_registra_errore_e_coda_di_rinforzo(monkeypatch):
    monkeypatch.setattr(MW.pygame.time, "get_ticks", lambda: 0)
    game = make_headless_game()
    _setup_question(game, correct=12, answer="99", level=0, mode="fixed")

    game.check_answer()

    assert game.is_correct is False
    assert game.feedback is False
    assert game.wait_for_enter is True
    assert game.lives == MW.WIZARD_LIVES - 1
    assert game.stats[0]["corrette"] == 0
    assert game.stats[0]["sbagliate"] == 1
    assert game.wrong_questions == [(7, 5, None, "addizione", "99", 12)]
    assert list(game.reinforcement_queue) == [(7, 5)] * 3
    assert game.consecutive_correct == 0


def test_check_answer_25_risposte_corrette_restituiscono_una_vita(monkeypatch):
    monkeypatch.setattr(MW.pygame.time, "get_ticks", lambda: 0)
    game = make_headless_game()
    _setup_question(game, correct=12, answer="12", level=0, mode="fixed")
    game.consecutive_correct = 24
    game.lives = 1

    game.check_answer()

    assert game.lives == 2
    assert game.heart_reward_active is True
    assert game.consecutive_correct == 0
    assert game.game_over is False


def test_check_answer_con_risposta_vuota_e_non_numerica(monkeypatch):
    monkeypatch.setattr(MW.pygame.time, "get_ticks", lambda: 0)
    game = make_headless_game()
    for text in ("", "abc"):
        _setup_question(game, correct=12, answer=text, level=0, mode="fixed")
        game.check_answer()
        assert game.is_correct is False
        assert game.wrong_questions[-1][4] == text


def test_handle_timeout_e_idempotente(monkeypatch):
    monkeypatch.setattr(MW.pygame.time, "get_ticks", lambda: 0)
    game = make_headless_game()
    _setup_question(game, correct=12, answer="12", level=1)
    game.timeout_limit = 15

    game.handle_timeout()
    game.handle_timeout()

    assert game.stats[1]["sbagliate"] == 1
    assert game.stats[1]["tempi"] == [15]
    assert game.answer_times == [15]
    assert game.monster_times == [15]
    assert game.wrong_questions == [(7, 5, None, "addizione", None, 12)]
    assert list(game.reinforcement_queue) == [(7, 5)] * 3
    assert game.lives == MW.WIZARD_LIVES - 1
    assert game.wait_for_enter is True


def test_story_timeout_would_drop_rispetta_soglia_e_eccezioni():
    game = make_headless_game()
    game.monster_times = [2.0] * 5
    game.timeout_limit = 15
    assert game._story_timeout_would_drop() is True

    game.story_timeout_reduction = False
    assert game._story_timeout_would_drop() is False
    game.story_timeout_reduction = True

    game.tutorial_active = True
    assert game._story_timeout_would_drop() is False
    game.tutorial_active = False

    game.level = game.num_story_levels - 1
    assert game._story_timeout_would_drop() is False
    game.level = 2

    game.monster_times = [7.5] * 5
    assert game._story_timeout_would_drop() is False

    game.timeout_limit = MW.MIN_STORY_TIMEOUT
    game.monster_times = [1.0] * 5
    assert game._story_timeout_would_drop() is False


def test_advance_level_complete_aggiorna_progresso_salva_config_e_timeout():
    game = make_headless_game()
    game.config_story_operation = "moltiplicazione"
    game.level = 2
    game.timeout_limit = 15
    game.story_progress["moltiplicazione"] = 2
    game.story_completed["moltiplicazione"] = False
    game.initial_level = 3
    game.monster_times = [2.0] * 7

    game._advance_level_complete()

    assert game.level == 3
    assert game.story_progress["moltiplicazione"] == 3
    assert game.story_completed["moltiplicazione"] is False
    assert game.timeout_limit == 14
    assert game.state == MW.GAME_STATE_PLAYER_EXIT
    saved = json.loads(
        (Path(MW.PROFILES_DIR) / "Test" / "config.json").read_text(encoding="utf-8")
    )
    assert saved["story_progress"]["multiplication"] == 3
    assert saved["initial_level"] == 3


def test_advance_level_complete_all_ultimo_livello_segna_storia_completata():
    game = make_headless_game()
    game.config_story_operation = "addizione"
    game.level = game.num_story_levels - 1
    game.timeout_limit = MW.MIN_STORY_TIMEOUT
    game.monster_times = [1.0] * 5
    game.story_progress["addizione"] = 0
    game.story_completed["addizione"] = False

    game._advance_level_complete()

    assert game.story_completed["addizione"] is True
    assert game.story_progress["addizione"] == game.num_story_levels
    assert game.timeout_limit == MW.MIN_STORY_TIMEOUT


def test_difficulty_position_rispetta_minimo_divisione_e_massimo():
    game = make_headless_game()
    game.config_story_operation = "divisione"
    assert game.min_difficulty_position() == 6
    game.set_difficulty_position(-5)
    assert game.difficulty_position == 6
    game.set_difficulty_position(999)
    assert game.difficulty_position == game.max_difficulty_position()
    assert game.difficulty_position_by_op["divisione"] == game.difficulty_position

    game.config_story_operation = "addizione"
    assert game.min_difficulty_position() == 0
    game.set_difficulty_position(2)
    assert game.difficulty_position_by_op["addizione"] == 2
    game.config_story_operation = "divisione"
    game.difficulty_position_by_op["divisione"] = 0
    game.restore_difficulty_position()
    assert game.difficulty_position == 6


def test_save_session_modalita_storia_e_load_sessions_inverso():
    game = make_headless_game()
    game.mode = "auto"
    game.config_story_operation = "moltiplicazione"
    game.level = 3
    game.stats = {3: {"corrette": 8, "sbagliate": 2, "tempi": []}}
    game.answer_times = [4.0, 6.0]
    game.wrong_questions = [(2, 3, None, "moltiplicazione", "5", 6)]
    game.save_session()
    game.save_session()

    lines = game.load_sessions()
    assert len(lines) == 2
    assert lines[0] == lines[1]
    assert "| Storia | Moltiplicazione | Corrette: 8 | Sbagliate: 2" in lines[0]
    assert "| Livello: 4/10 | Tempo medio: 5.0s | Tempo totale: 10s" in lines[0]
    assert "| Errori: 2x3=5" in lines[0]
    assert game.load_sessions(limit=1) == [lines[0]]
    assert game.load_sessions(limit=0) == []


def test_save_session_modalita_allenamento_e_sfida():
    game = make_headless_game()
    game.mode = "fixed"
    game.operation = "divisione"
    game.risultato_intero = True
    game.pool_a = list(range(10))
    game.pool_b = list(range(1, 10))
    game.questions_asked = game.total_questions = 10
    game.stats = {0: {"corrette": 9, "sbagliate": 1, "tempi": []}}
    game.answer_times = [2.0]
    game.wrong_questions = [(8, 2, None, "divisione", None, 4)]
    game.save_session()

    game.mode = "challenge"
    game.challenge_operation = "addizione"
    game.questions_asked = 30
    game.total_questions = 50
    game.wrong_questions = []
    game.save_session()

    lines = game.load_sessions(limit=None)
    assert len(lines) == 2
    fixed, challenge = lines[1], lines[0]
    assert "| Allenamento | Divisione |" in fixed
    assert "| Pool A: [0-9] | Pool B: [1-9] | Domande: 10/10" in fixed
    assert "| Ris. intero: ON | Errori: 8:2=(nessuna risposta)" in fixed
    assert "| Sfida | Addizione | Corrette: 9 | Sbagliate: 1 | Domande: 30/50" in challenge
    assert " | Errori:" not in challenge


def test_save_session_ignora_tutorial():
    game = make_headless_game()
    game.tutorial_active = True
    game.save_session()
    assert game.load_sessions(limit=None) == []


def test_format_pool_compact_e_challenge_level_index():
    assert MW.format_pool_compact([]) == "[]"
    assert MW.format_pool_compact([3, 1, 2, 5, 7, 6]) == "1-3,5-7"
    assert MW.format_pool_compact([True, False, True]) == "False-True"
    assert MW.challenge_level_index(0, 50, 5) == 0
    assert MW.challenge_level_index(49, 50, 5) == 4
    assert MW.challenge_level_index(999, 50, 5) == 4
    assert MW.challenge_level_index(5, 50, 0) == 0


def test_build_challenge_report_mantiene_tipi_e_campi():
    report = MW.build_challenge_report(
        "Giulia", "abc123", "F", "addition", 50, 44, 6, 3.456, 172.8, "1.5.22"
    )
    assert report["name"] == "Giulia"
    assert report["uuid"] == "abc123"
    assert report["operation"] == "addition"
    assert report["questions_total"] == 50
    assert (report["correct"], report["wrong"]) == (44, 6)
    assert report["average_time"] == 3.46
    assert report["total_time"] == 172.8
    assert report["version"] == "1.5.22"
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", report["created_at"])


def test_integrazione_headless_profilo_config_sessione_e_parser():
    """Percorso completo senza finestra: crea profilo, salva config e sessioni, rilegge."""
    game = make_headless_game()
    game.profiles = ["Nuovo"]
    game.current_profile = "Nuovo"
    game.config_gender = "F"
    game.config_story_operation = "sottrazione"
    game.story_progress = {"sottrazione": 4}
    game.config_by_operation["sottrazione"]["domande"] = 20
    game.save_profiles()
    game.save_profile_config()

    game.mode = "fixed"
    game.operation = "sottrazione"
    game.pool_a = list(range(0, 20))
    game.pool_b = list(range(0, 20))
    game.questions_asked = game.total_questions = 20
    game.stats = {0: {"corrette": 18, "sbagliate": 2, "tempi": []}}
    game.answer_times = [5.5, 6.5]
    game.wrong_questions = [(3, 5, None, "sottrazione", "-2", -2)]
    game.save_session()

    index = json.loads((Path(MW.PROFILES_DIR) / "profiles.json").read_text(encoding="utf-8"))
    assert index == {"profiles": ["Nuovo"], "current": "Nuovo"}
    config = json.loads(
        (Path(MW.PROFILES_DIR) / "Nuovo" / "config.json").read_text(encoding="utf-8")
    )
    assert config["story_operation"] == "subtraction"
    assert config["story_progress"] == {"subtraction": 4}

    restored = make_headless_game()
    restored.setup_profiles()
    assert restored.profiles == ["Nuovo"]
    assert restored.current_profile == "Nuovo"
    assert restored.config_story_operation == "sottrazione"
    assert restored.story_progress["sottrazione"] == 4
    assert restored.config_by_operation["sottrazione"]["domande"] == 20

    line = restored.load_sessions(limit=1)[0]
    fields = MW.parse_session_line(line)
    assert fields["Modalità"] == "Allenamento"
    assert fields["Operazione"] == "Sottrazione"
    assert fields["C/S"] == "18/2"
    assert fields["Dom./Liv."] == "20/20"
    assert fields["Errori"] == "3-5=-2"

"""Test puri su matematica, generazione e normalizzazione dei dati.

Nessuna finestra, nessun profilo reale, nessuna rete: tutte le funzioni sono
top-level in ``math-wizard.py`` e verificabili in isolamento.
"""

import random
from collections import deque

from conftest import load_app

MW = load_app()


# --- Normalizzazione dei dati e delle chiavi ---


def test_normalize_operation_name_accetta_italiano_inglese_e_casi_misti():
    assert MW.normalize_operation_name("Moltiplicazione") == "multiplication"
    assert MW.normalize_operation_name(" multiplication ") == "multiplication"
    assert MW.normalize_operation_name("ADDIZIONE") == "addition"
    assert MW.normalize_operation_name("sottrazione") == "subtraction"
    assert MW.normalize_operation_name("Division") == "division"
    assert MW.normalize_operation_name("altro") == "altro"
    assert MW.normalize_operation_name(None) is None


def test_legacy_operation_name_e_operation_key_list():
    assert MW.legacy_operation_name("multiplication") == "moltiplicazione"
    assert MW.legacy_operation_name("Addition") == "addizione"
    assert MW.legacy_operation_name("subtraction") == "sottrazione"
    assert MW.legacy_operation_name("division") == "divisione"
    assert MW.legacy_operation_name("sconosciuta") == "sconosciuta"
    assert MW.operation_key_list() == ["multiplication", "addition", "subtraction", "division"]


def test_parse_pool_gestisce_liste_e_intervalli():
    assert MW.parse_pool([1, 2, 3]) == [1, 2, 3]
    assert MW.parse_pool("1, 3-5, 9") == [1, 3, 4, 5, 9]
    assert MW.parse_pool("0-2") == [0, 1, 2]
    assert MW.parse_pool(None) is None


def test_normalize_pool_list_converte_flag_e_indici():
    assert MW.normalize_pool_list([True, False, True], 5) == [True, False, True, False, False]
    assert MW.normalize_pool_list([True] * 8, 4) == [True] * 4
    assert MW.normalize_pool_list("0-2, 5", 6) == [True, True, True, False, False, True]
    assert MW.normalize_pool_list([0, 2, 99, -1], 4) == [True, False, True, False]
    assert MW.normalize_pool_list(None, 3) == [False] * 3


def test_sanitize_profile_name_blocca_percorsi_e_caratteri_non_ammessi():
    assert MW.sanitize_profile_name("Giulia") == "Giulia"
    assert MW.sanitize_profile_name("  Marco_1-2 ") == "Marco_1-2"
    for bad in (None, "", "  ", ".", "..", "a/b", "a\\b", "Giulia!", "annà"):
        assert MW.sanitize_profile_name(bad) is None


def test_parse_version_e_uuid():
    assert MW.parse_version("v1.5.22") == (1, 5, 22)
    assert MW.parse_version("1.5.22") == (1, 5, 22)
    assert MW.parse_version("nessuna") == ()
    uuid = MW.new_profile_uuid()
    assert len(uuid) == 32
    assert all(c in "0123456789abcdef" for c in uuid.lower())
    assert MW.new_profile_uuid() != uuid


def test_normalize_story_entry_normalizza_alias_di_tipo_e_gestisce_non_dizionari():
    assert MW.normalize_story_entry({"type": "livello", "background": "forest1"})["type"] == "level"
    assert MW.normalize_story_entry({"type": "scena"})["type"] == "scene"
    assert MW.normalize_story_entry({"type": "testo"})["type"] == "text"
    assert MW.normalize_story_entry("non un dizionario") == {"type": "text", "text": "non un dizionario"}


def test_story_level_index_for_initial_level_con_lista_vuota():
    assert MW.story_level_index_for_initial_level([], 0) == 0
    assert MW.story_level_index_for_initial_level([{"type": "text"}], 3) == 0


# --- Matematica di base ---


def test_calculate_result_quattro_operazioni_e_divisione_per_zero():
    assert MW.calculate_result(7, 5, "addizione") == 12
    assert MW.calculate_result(7, 5, "sottrazione") == 2
    assert MW.calculate_result(7, 5, "moltiplicazione") == 35
    assert MW.calculate_result(7, 2, "divisione") == 3
    assert MW.calculate_result(7, 2, "divisione", integer_result=False) == 3.5
    assert MW.calculate_result(7, 0, "divisione") == 0
    assert MW.calculate_result(7, 0, "divisione", integer_result=False) == 0


def test_is_answer_correct_con_int_e_float():
    assert MW.is_answer_correct(12, 12) is True
    assert MW.is_answer_correct(12, 13) is False
    assert MW.is_answer_correct(3.5, 3.5) is True
    assert MW.is_answer_correct(3.5000001, 3.5) is True
    assert MW.is_answer_correct(3.51, 3.5) is False
    assert MW.is_answer_correct(3.5, 3) is False


def test_finite_decimal_places():
    assert MW.finite_decimal_places(1, 2) == 1
    assert MW.finite_decimal_places(1, 4) == 2
    assert MW.finite_decimal_places(1, 3) is None
    assert MW.finite_decimal_places(1, 0) is None
    assert MW.finite_decimal_places(6, 3) == 0


def test_needs_carry_e_needs_borrow_su_piu_cifre():
    assert MW.needs_carry(99, 1) is True
    assert MW.needs_carry(12, 7) is False
    assert MW.needs_carry(109, 901) is True
    assert MW.needs_borrow(100, 1) is True
    assert MW.needs_borrow(19, 10) is False
    assert MW.needs_borrow(203, 105) is True


def test_select_operands_riutilizza_coda_di_rinforzo(monkeypatch):
    monkeypatch.setattr(MW.random, "random", lambda: 0.0)
    pool_a = list(range(0, 10))
    pool_b = list(range(1, 10))
    queue = deque([(4, 6), (7, 8)])
    a, b, fb, fq = MW.select_operands(pool_a, pool_b, queue, "addizione")
    assert (a, b) == (4, 6)
    assert fb is False and fq is True
    assert len(queue) == 1


def test_select_operands_rispetta_limiti_e_riporto():
    random.seed(42)
    pool_a = list(range(0, 40))
    pool_b = list(range(0, 30))
    for prob in (0.0, 1.0):
        for _ in range(60):
            a, b, _fb, _fq = MW.select_operands(
                pool_a, pool_b, deque(), "addizione",
                min_value=0, max_value=69, carry_prob=prob,
            )
            assert 0 <= a + b <= 69
            assert MW.needs_carry(a, b) == bool(prob)


def test_formattazione_risposte_errate_e_tempi():
    assert MW.get_operation_symbol("addizione") == "+"
    assert MW.get_operation_symbol("sottrazione") == "-"
    assert MW.get_operation_symbol("divisione") == ":"
    assert MW.get_operation_symbol("moltiplicazione") == "x"
    assert MW.format_wrong_entry(3, 4, None, "moltiplicazione", "11") == "3x4=11"
    assert MW.format_wrong_entry(3, 4, 5, "addizione", None) == "3+4+5=(nessuna risposta)"
    assert MW.format_wrong_entry_mixed(2, 3, 4, "moltiplicazione", "addizione", "10") == "2x3+4=10"
    assert MW.format_total_time(45) == "45s"
    assert MW.format_total_time(133.4) == "2m 13s"


def test_mixed_result_rispetta_precedenza():
    assert MW.mixed_result(2, "addizione", 3, "moltiplicazione", 4) == 14
    assert MW.mixed_result(12, "divisione", 2, "addizione", 3) == 9
    assert MW.mixed_result(10, "sottrazione", 2, "divisione", 4) == 10
    res, steps = MW.mixed3_steps(2, "addizione", 3, "moltiplicazione", 4)
    assert res == 14 and len(steps) == 2
    assert steps[0][0] == "moltiplicazione"

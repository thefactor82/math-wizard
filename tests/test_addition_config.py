import json
import random
from collections import deque

from conftest import load_app

MODULE = load_app()


def _prepare_profiles_dir(tmp_path, monkeypatch, profile):
    """Profilo sintetico equivalente ai parametri registrati, senza file locali."""
    monkeypatch.setattr(MODULE, "PROFILES_DIR", str(tmp_path))
    dst = tmp_path / profile / "config.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    cfg = {
        "gender": "F",
        "addition": {
            "pool_a": [True] * 40 + [False] * 160,
            "pool_b": [True] * 30 + [False] * 170,
            "domande": 20,
            "swap": True,
            "timeout": 15,
            "risultato_minimo": 0,
            "risultato_massimo": 199,
            "riporto": 60,
        },
    }
    dst.write_text(json.dumps(cfg), encoding="utf-8")
    (tmp_path / "profiles.json").write_text(
        json.dumps({"profiles": [profile], "current": profile}), encoding="utf-8"
    )
    return dst


def test_giulia_addition_config_uses_result_bounds_not_legacy_somma_massima(tmp_path, monkeypatch):
    random.seed(123)
    cfg_path = _prepare_profiles_dir(tmp_path, monkeypatch, "Giulia")
    game = MODULE.Game()
    cfg = game.config_by_operation["addizione"]

    assert "somma_massima" not in cfg
    assert "somma_massima" not in json.loads(cfg_path.read_text(encoding="utf-8"))["addition"]
    assert cfg["risultato_minimo"] == 0
    assert cfg["risultato_massimo"] == 199
    assert cfg["riporto"] == 60

    pool_a = [n for n, on in enumerate(cfg["pool_a"]) if on]
    pool_b = [n for n, on in enumerate(cfg["pool_b"]) if on]
    results = []
    carries = 0
    for _ in range(400):
        a, b, fb, fq = MODULE.select_operands(
            pool_a,
            pool_b,
            deque(),
            "addizione",
            min_value=cfg["risultato_minimo"],
            max_value=cfg["risultato_massimo"],
            carry_prob=cfg["riporto"] / 100,
        )
        res = a + b
        assert cfg["risultato_minimo"] <= res <= cfg["risultato_massimo"]
        results.append(res)
        if MODULE.needs_carry(a, b):
            carries += 1

    assert max(results) > 10
    assert sum(1 for r in results if r > 10) > 200
    assert 0.45 < carries / len(results) < 0.75


def test_new_distinct_pair_fixed_honors_bounds_and_carry():
    random.seed(321)
    game = MODULE.Game.__new__(MODULE.Game)
    game.mode = "fixed"
    game.operation = "addizione"
    game.integer_result = True
    game.pool_a = list(range(60))
    game.pool_b = list(range(50))
    game.config = {
        "risultato_minimo": 0,
        "risultato_massimo": 199,
        "riporto": 60,
    }
    game.prev_a, game.prev_b = -1, -1
    assert not hasattr(game, "max_sum")

    results = []
    carries = 0
    for _ in range(300):
        a, b, fb = game._new_distinct_pair()
        assert (a, b) != (game.prev_a, game.prev_b)
        res = a + b
        assert 0 <= res <= 199
        results.append(res)
        if MODULE.needs_carry(a, b):
            carries += 1
        game.prev_a, game.prev_b = a, b

    assert max(results) > 10
    assert 0.45 < carries / len(results) < 0.75


def test_ensure_profile_configs_drops_legacy_somma_massima(tmp_path, monkeypatch):
    monkeypatch.setattr(MODULE, "PROFILES_DIR", str(tmp_path))
    prof_dir = tmp_path / "Vecchio"
    prof_dir.mkdir()
    cfg_path = prof_dir / "config.json"
    cfg = {
        "addition": {
            "pool_a": [True] * 20 + [False] * 180,
            "pool_b": [True] * 20 + [False] * 180,
            "domande": 12,
            "somma_massima": 10,
            "risultato_minimo": 0,
            "risultato_massimo": 150,
            "riporto": 40,
        }
    }
    cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
    (tmp_path / "profiles.json").write_text(
        json.dumps({"profiles": ["Vecchio"], "current": "Vecchio"}), encoding="utf-8"
    )

    MODULE.Game()
    aligned = json.loads(cfg_path.read_text(encoding="utf-8"))

    assert "somma_massima" not in aligned["addition"]
    assert aligned["addition"]["risultato_massimo"] == 150
    assert aligned["addition"]["riporto"] == 40
    assert aligned["addition"]["domande"] == 12

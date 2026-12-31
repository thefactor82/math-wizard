"""Isolamento comune della suite di test.

Obiettivi:
- caricare ``math-wizard.py`` una sola volta per processo (invece di 14 volte);
- impostare driver SDL fittizi prima di qualsiasi import di pygame;
- fornire a ogni test directory dedicated per profili e log, senza leggere o
  scrivere i file reali in ``profiles/`` (ignorati da Git) né ``mathwizard.log``;
- bloccare le chiamate di rete non esplicitamente simulate dal test.

Il modulo di gioco non viene modificato: vengono solo redirette le globali
``PROFILES_DIR``, ``LOG_FILES`` e ``LOG_FILE`` dentro il processo di test.
"""

import importlib.util
import os
import sys
import tempfile
from pathlib import Path

import pytest

# Driver fittizi: la suite deve funzionare anche su macchine senza display
# fisico e senza dispositivi audio, con profondità 32bpp deterministica.
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

REPO_ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = REPO_ROOT / "math-wizard.py"
APP_MODULE_NAME = "mathwizard_app"
_SESSION_DIR = Path(tempfile.mkdtemp(prefix="mathwizard-tests-"))


def load_app(name=APP_MODULE_NAME):
    """Carica il monolite una sola volta e lo restituisce."""
    existing = sys.modules.get(name)
    if existing is not None:
        return existing
    spec = importlib.util.spec_from_file_location(name, MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    # L'import calcola LOG_FILES/PROFILES_DIR con i percorsi reali: li si
    # redirige subito verso una directory usa-e-getta del processo di test.
    module.PROFILES_DIR = str(_SESSION_DIR / "profiles")
    module.LOG_FILES = [str(_SESSION_DIR / "mathwizard.log")]
    module.LOG_FILE = module.LOG_FILES[0]
    return module


@pytest.fixture(scope="session")
def app():
    return load_app()


@pytest.fixture(autouse=True)
def isolated_app(tmp_path, monkeypatch):
    """Ogni test opera su profili/log temporanei e senza accessi di rete."""
    module = load_app()
    profiles = tmp_path / "profiles"
    profiles.mkdir(exist_ok=True)
    log = tmp_path / "mathwizard.log"
    monkeypatch.setattr(module, "PROFILES_DIR", str(profiles))
    monkeypatch.setattr(module, "LOG_FILES", [str(log)])
    monkeypatch.setattr(module, "LOG_FILE", str(log))

    def _forbid_network(*_args, **_kwargs):
        raise AssertionError("Chiamata di rete non prevista nel test")

    monkeypatch.setattr(module.urllib.request, "urlopen", _forbid_network)
    return module


def sample_session_lines():
    """Righe di sessione sintetiche nel formato reale, senza dipendere da profiles/."""
    target = (
        "2026-12-29 16:49 | Allenamento | Addizione | Corrette: 19 | Sbagliate: 1 "
        "| Pool A: [0-39] | Pool B: [0-29] | Domande: 20/20 | Tempo medio: 6.7s "
        "| Tempo totale: 2m 13s | Errori: 24+38=721"
    )
    long_line = (
        "2026-12-29 16:50 | Allenamento | Addizione | Corrette: 19 | Sbagliate: 1 "
        "| Pool A: [0-39] | Pool B: [0-29] | Domande: 20/20 | Tempo medio: 6.7s "
        "| Tempo totale: 2m 13s | Errori: 24+38=721, 12+34=46, 5+6=11, 7+8=15, 9+1=10"
    )
    filler = [
        f"2026-12-28 1{i}:00 | Allenamento | Moltiplicazione | Corrette: {i} | Sbagliate: 0 "
        "| Pool A: [0-9] | Pool B: [0-9] | Domande: 10/10 | Tempo medio: 3.0s | Tempo totale: 30s"
        for i in range(22)
    ]
    # 24 righe: `load_sessions` restituisce l'ordine inverso, quindi `target`
    # (indice 17 nel file) finisce alla posizione 6 e resta visibile con offset=2.
    lines = filler + [long_line]
    lines.insert(17, target)
    return lines


def make_headless_game(module=None):
    """Istanza di ``Game`` senza display: inizializza i soli campi di logica.

    ``Game.__init__`` apre una finestra e carica le risorse; qui si ricostruiscono
    gli attributi che-imposta e che sono usati da profili, statistiche e
    progressione, senza toccare il codice del gioco.
    """
    module = module or load_app()
    game = module.Game.__new__(module.Game)
    game.fullscreen = True
    game.window_mode = "1920x1080"
    game.num_story_levels = 10
    game.levels = [{"pool_a": [i], "pool_b": [i]} for i in range(10)]
    game.state = module.GAME_STATE_MENU
    game.current_profile = "Test"
    game.profiles = ["Test"]
    game.version = "1.5.22"
    game.story_entries = []
    game.story_idx = 0
    game.char_data = {}
    game.update_char_image = lambda: None
    game.play_sfx = lambda _name: None
    game.reset_profile_config()
    game.reset_game_state()
    game.timeout_limit = 15
    game.monster_hit_img = None
    game.wrong_questions = []
    return game

# Esecuzione dei test — Math Wizard

Questa guida descrive come eseguire la suite di test dopo la fase di
isolamento preparatoria alla migrazione incrementale (`MIGRATION_ANALYSIS.md`).
Nessun file del gioco, dei profili, dei workflow di build o degli installer è
stato modificato.

## Come eseguire i test

Dalla radice del repository:

```powershell
# Tutti i test (consigliato)
.venv\Scripts\python.exe -m pytest -q

# Singolo file / singolo test
.venv\Scripts\python.exe -m pytest -q tests/test_math_core.py
.venv\Scripts\python.exe -m pytest -q tests/test_profile_json.py::test_save_e_load_profile_config_fanno_roundtrip_completo

# Output dettagliato in caso di errore
.venv\Scripts\python.exe -m pytest -v --tb=short
```

Su macOS/Linux: `python3 -m pytest -q` (serve `pytest`, `pygame` e `cryptography`
per i test WWPAK/Resource Manager). È stata aggiunta la sola dipendenza
`cryptography` (necessaria per AES-256-GCM/scrypt), senza modificare
`pytest.ini`, `pyproject.toml` o i workflow `.github/workflows/build-*.yml`.

## Isolamento

`tests/conftest.py` centralizza:

- **caricamento unico** di `math-wizard.py` per processo (`load_app()`), invece
  di 14 import separati durante la raccolta;
- **driver SDL fittizi** (`SDL_VIDEODRIVER=dummy`, `SDL_AUDIODRIVER=dummy`)
  impostati prima dell'import di `pygame`: la suite funziona senza monitor,
  senza audio e con profondità display 32bpp deterministica;
- **fixture autouse `isolated_app`**: per ogni test redirige `PROFILES_DIR`,
  `LOG_FILES` e `LOG_FILE` verso una directory temporanea `tmp_path` e blocca
  `urllib.request.urlopen` (nessun accesso di rete non simulato);
- **dati sintetici** (`sample_session_lines()`, `make_headless_game()`): righe
  di sessione e istanza `Game` minima costruita senza aprire finestre.

Risultato: nessun test legge o scrive `profiles/Giulia/config.json`,
`profiles/Giulia/sessions.txt` o gli altri profile locali (ignorati da Git), né
modifica `mathwizard.log`. I 4 test che prima richiedevano il profilo locale e
quello che riscriveva i `config.json` reali (`test_three_operands.py`) ora
operano solo su directory temporanee; gli hook globali di eccezione modificati
da `test_startup_logging.py` vengono ripristinati tramite `monkeypatch`.

## Cosa è coperto

| File | Ambito |
| --- | --- |
| `tests/test_math_core.py` | normalizzazione nomi operazioni/pool/storie, `sanitize_profile_name`, `parse_version`, `calculate_result` (+3), `is_answer_correct`, riporto/prestito, coda di rinforzo, formattazione errori e tempi, `mixed3_steps`/`mixed_result` |
| `tests/test_profile_json.py` | `load_json_file`/`save_json_file`, round-trip di `profile_config_data`/`save_profile_config`/`load_profile_config`, allineamento chiavi legacy (`ensure_profile_configs`), indice `profiles.json`, `delete_current_profile`, `sessions_path`, `resolve_profiles_dir` |
| `tests/test_progression_and_stats.py` | `reset_game_state`, `check_answer` (corretta/errata/premio vite), `handle_timeout`, `_story_timeout_would_drop`, `_advance_level_complete`, difficulà e progressione, `save_session`/`load_sessions` per tutte le modalità, `build_challenge_report`, integrazione headless profilo → config → sessione → parser |
| `tests/test_session_format.py` | `parse_session_line` e `fit_session_line` (con font fittizio, senza GUI) |
| `tests/test_wwpak.py` | formato `.wwpak`: round-trip, integrità, chiavi errate, corruzione, versioni, chiave offuscata, caricamento Pygame da memoria |
| `tests/test_resource_manager.py` | fallback in chiaro, archivi condivisi/per mondo con namespace, cache e rilascio, errori e log, equivalenza pixel/audio/JSON tra file fisici e `.wwpak` |
| `tests/test_three_operands.py`, `test_inequalities.py`, `test_story_timeout*.py`, `test_state_helpers.py`, `test_addition_config.py`, `test_session_lines.py`, `test_session_log_screen.py`, `test_fade_alpha.py`, `test_menu_profile_thumbnail.py`, `test_profile_select_thumbnails.py`, `test_leaderboard_friendly.py`, `test_startup_logging.py`, `test_macos_canvas_scale.py` | suite preesistente (91 test), ora isolata |

**Test di integrazione eseguibili senza GUI** (nessuna finestra, nessun gioco
interattivo): `test_progression_and_stats.py::test_integrazione_headless_profilo_config_sessione_e_parser`,
tutti i test in `test_profile_json.py`, `test_session_format.py` e
`test_math_core.py`. I test di rendering preesistenti disegnano su
`pygame.Surface` in memoria con driver fittizio; `test_macos_canvas_scale.py`
apre una superficie SDL fittizia 1280×960 a 32bpp senza mostrare finestre.

Per principio **non vengono automatizzate tutte le interazioni GUI**: il ciclo
eventi mouse/tastiera, la navigazione dei menu, il tutorial, le scene narrative,
i boss, l'audio e il punteggio/challenge live restano verificati manualmente.

## Verifica risorse in chiaro vs `.wwpak`

Tool di sviluppo (nessuna modifica a build/PyInstaller):

```powershell
.venv\Scripts\python.exe tools/pack_math_wizard.py   # crea build/math_wizard.wwpak
.venv\Scripts\python.exe tools/verify_wwpak.py       # confronto pixel/audio/JSON
```

`verify_wwpak.py` carica le risorse tramite `Game.load_resources()` e le API
del Resource Manager in modalità file in chiaro e con archivio cifrato (fallback
disattivato), confrontando byte per byte Surface, font, SFX, musica, JSON ed
elenco risorse: **identità confermata (0 differenze)** sui 62 asset attuali.

## Stato della suite (esecuzione corrente)

- `159 passed, 0 failed` (91 preesistenti + 46 di isolamento/logica + 14 WWPAK + 8 Resource Manager).
- Verifica su clone pulito di `HEAD` con la sola cartella `tests/` aggiornata e
  **senza** `profiles/` locale: `137 passed, 0 failed` (prima dell'introduzione di WWPAK/Resource Manager).

## Problemi pre-esistenti e limiti noti

1. **Effetto collaterale all'import del gioco**: `math-wizard.py` esegue
   `resolve_log_files()` e `resolve_profiles_dir()` a livello di modulo, quindi
   tocca `<repo>/mathwizard.log`, `<temp>/mathwizard.log` e crea `<repo>/profiles`
   se assente. Non è stato modificato per non cambiare il comportamento del
   gioco; i test non leggono né scrivono quei contenuti.
2. **Nessuna esecuzione automatica in CI**: i workflow esistenti costruiscono
   gli installer ma non lanciano pytest; l'esecuzione della suite resta una
   verifica locale finché non viene deciso un cambio ai workflow (fuori scope).
3. **Aree non coperte**: loop principale e transizioni di stato guidate da
   input, tutorial/scene/boss, riproduzione musicale e SFX, modifica della
   configurazione via GUI, invio challenge a Supabase e controllo aggiornamenti
   live (`check_for_update` è bloccato dalla fixture).

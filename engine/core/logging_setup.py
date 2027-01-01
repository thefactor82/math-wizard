"""Scrittura dei log di gioco e hook per eccezioni non gestite.

I percorsi attivi (``LOG_FILES``, ``LOG_FILE``) restano gestiti dal bootstrap
per mantenere la compatibilità con i test che li sostituiscono a runtime.
"""

from __future__ import annotations

import datetime
import os
import sys
import tempfile
import threading
import traceback

LOG_MAX_BYTES = 512 * 1024


def _write_log_file(path, text, max_bytes=LOG_MAX_BYTES):
    if os.path.exists(path) and os.path.getsize(path) > max_bytes:
        try:
            os.replace(path, path + ".old")
        except OSError:
            pass
    with open(path, "a", encoding="utf-8") as f:
        f.write(text)


def resolve_log_files(app_base_dir, data_path):
    """Restituisce i percorsi di log scrivibili, in ordine di priorità."""
    if getattr(sys, "frozen", False) and sys.platform == "darwin":
        home = os.path.expanduser("~")
        candidates = [
            os.path.join(home, "Library", "Application Support", "MathWizard", "mathwizard.log"),
            os.path.join(home, "Library", "Logs", "MathWizard", "mathwizard.log"),
            os.path.join(app_base_dir(), "mathwizard.log"),
        ]
    else:
        candidates = [data_path("mathwizard.log")]
    candidates.append(os.path.join(tempfile.gettempdir(), "mathwizard.log"))
    paths = []
    for cand in candidates:
        if cand in paths:
            continue
        try:
            os.makedirs(os.path.dirname(cand), exist_ok=True)
            with open(cand, "a", encoding="utf-8") as f:
                pass
            paths.append(cand)
        except OSError:
            continue
    return paths or [candidates[0]]


def resolve_log_file(app_base_dir, data_path):
    return resolve_log_files(app_base_dir, data_path)[0]


def log_message(text, log_file):
    """Log generico del gioco: mai far esplodere il gioco per un problema di log."""
    try:
        stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        _write_log_file(log_file, f"[{stamp}] {text}\n")
    except Exception:
        pass


def log_critical(text, log_files, log_file):
    """Log di avvio/crash: scritto su tutti i percorsi disponibili."""
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] {text}\n"
    for path in list(dict.fromkeys(list(log_files) + [log_file])):
        try:
            _write_log_file(path, line)
        except Exception:
            pass


def install_exception_logging(log_critical_fn):
    default_hook = sys.excepthook

    def _excepthook(exc_type, exc_value, exc_tb):
        if not issubclass(exc_type, (SystemExit, KeyboardInterrupt)):
            log_critical_fn(
                "Eccezione non gestita:\n"
                + "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
            )
        default_hook(exc_type, exc_value, exc_tb)

    sys.excepthook = _excepthook

    def _thread_excepthook(args):
        log_critical_fn(
            "Eccezione non gestita in thread:\n"
            + "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
        )

    threading.excepthook = _thread_excepthook

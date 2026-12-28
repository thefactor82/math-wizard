# Hook PyInstaller eseguito prima degli import del gioco: registra l'avvio e
# le eccezioni non gestite su file, cosi' anche un crash durante gli import
# iniziali (es. dylib mancanti su macOS) lascia una traccia raccoglibile.
import os
import sys
import tempfile
import traceback
from datetime import datetime


def _resolve_log_file():
    if getattr(sys, "frozen", False) and sys.platform == "darwin":
        primary = os.path.join(
            os.path.expanduser("~"), "Library", "Application Support",
            "MathWizard", "mathwizard.log"
        )
    else:
        primary = os.path.join(os.path.dirname(sys.executable), "mathwizard.log")
    for cand in (primary, os.path.join(tempfile.gettempdir(), "mathwizard.log")):
        try:
            os.makedirs(os.path.dirname(cand), exist_ok=True)
            with open(cand, "a", encoding="utf-8"):
                pass
            return cand
        except OSError:
            continue
    return None


LOG_FILE = _resolve_log_file()


def _write(text):
    if LOG_FILE is None:
        return
    try:
        if os.path.exists(LOG_FILE) and os.path.getsize(LOG_FILE) > 512 * 1024:
            try:
                os.replace(LOG_FILE, LOG_FILE + ".old")
            except OSError:
                pass
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{stamp}] {text}\n")
    except Exception:
        pass


_default_excepthook = sys.excepthook


def _excepthook(exc_type, exc_value, exc_tb):
    if not issubclass(exc_type, (SystemExit, KeyboardInterrupt)):
        _write("Eccezione non gestita (runtime hook):\n"
               + "".join(traceback.format_exception(exc_type, exc_value, exc_tb)))
    _default_excepthook(exc_type, exc_value, exc_tb)


sys.excepthook = _excepthook
_write(f"Avvio bundle Math Wizard | platform={sys.platform} | "
       f"frozen={getattr(sys, 'frozen', False)} | exe={sys.executable} | log={LOG_FILE}")

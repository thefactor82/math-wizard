# Hook PyInstaller eseguito prima degli import del gioco: registra l'avvio e
# le eccezioni non gestite su file, cosi' anche un crash durante gli import
# iniziali (es. dylib mancanti su macOS) lascia una traccia raccoglibile.
import os
import sys
import tempfile
import threading
import traceback
from datetime import datetime

LOG_MAX_BYTES = 512 * 1024


def _resolve_log_files():
    if getattr(sys, "frozen", False) and sys.platform == "darwin":
        home = os.path.expanduser("~")
        candidates = [
            os.path.join(home, "Library", "Application Support", "MathWizard", "mathwizard.log"),
            os.path.join(home, "Library", "Logs", "MathWizard", "mathwizard.log"),
            os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(sys.executable))), "mathwizard.log"),
        ]
    else:
        candidates = [os.path.join(os.path.dirname(sys.executable), "mathwizard.log")]
    candidates.append(os.path.join(tempfile.gettempdir(), "mathwizard.log"))
    paths = []
    for cand in candidates:
        if cand in paths:
            continue
        try:
            os.makedirs(os.path.dirname(cand), exist_ok=True)
            with open(cand, "a", encoding="utf-8"):
                pass
            paths.append(cand)
        except OSError:
            continue
    return paths or [candidates[0]]


LOG_FILES = _resolve_log_files()


def _write(text):
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] {text}\n"
    for path in LOG_FILES:
        try:
            if os.path.exists(path) and os.path.getsize(path) > LOG_MAX_BYTES:
                try:
                    os.replace(path, path + ".old")
                except OSError:
                    pass
            with open(path, "a", encoding="utf-8") as f:
                f.write(line)
        except Exception:
            pass


_default_excepthook = sys.excepthook


def _excepthook(exc_type, exc_value, exc_tb):
    if not issubclass(exc_type, (SystemExit, KeyboardInterrupt)):
        _write("Eccezione non gestita (runtime hook):\n"
               + "".join(traceback.format_exception(exc_type, exc_value, exc_tb)))
    _default_excepthook(exc_type, exc_value, exc_tb)


sys.excepthook = _excepthook
threading.excepthook = lambda args: _write(
    "Eccezione non gestita in thread (runtime hook):\n"
    + "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
)
_write(f"Avvio bundle Math Wizard | platform={sys.platform} | "
       f"frozen={getattr(sys, 'frozen', False)} | exe={sys.executable} | "
       f"meipass={getattr(sys, '_MEIPASS', None)} | log={LOG_FILES}")

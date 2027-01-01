"""Risoluzione dei percorsi dell'applicazione e delle risorse in chiaro.

Indipendente dal mondo attivo e dal sistema di profili: fornisce la radice
sorgente (o la cartella temporanea ``_MEIPASS`` negli exe onefile) e i
percorsi dei dati installati accanto all'applicazione.
"""

from __future__ import annotations

import os
import sys

# engine/resources/paths.py -> radice del repository (in un exe onefile: _MEIPASS)
SOURCE_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def resource_path(relative):
    """Percorso di una risorsa incorporata nel bundle o presente nei sorgenti."""
    return os.path.join(getattr(sys, "_MEIPASS", SOURCE_ROOT), relative)


def app_base_dir():
    """Cartella base dell'applicazione (bundle macOS, exe o sorgenti)."""
    if (
        getattr(sys, "frozen", False)
        and sys.platform == "darwin"
        and os.path.basename(os.path.dirname(os.path.dirname(sys.executable))) == "Contents"
    ):
        return os.path.normpath(os.path.join(os.path.dirname(sys.executable), "..", "..", ".."))
    return os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else SOURCE_ROOT


def data_path(relative):
    """Percorso di un file di dati relativo alla cartella base."""
    return os.path.join(app_base_dir(), relative)

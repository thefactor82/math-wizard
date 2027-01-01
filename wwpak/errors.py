"""Eccezioni specifiche del formato WWPAK."""


class WWPakError(Exception):
    """Errore base del formato WWPAK."""


class WWPakFormatError(WWPakError):
    """Struttura del file non valida o non riconosciuta."""


class WWPakUnsupportedVersionError(WWPakFormatError):
    """Versione del formato non supportata dal reader."""


class WWPakCorruptError(WWPakError):
    """Archivio danneggiato o incompleto."""


class WWPakIntegrityError(WWPakCorruptError):
    """Un hash o un controllo di integrita' non corrisponde."""


class WWPakAuthenticationError(WWPakError):
    """Chiave errata o dati autenticati non validi (AES-GCM)."""


class WWPakNotFoundError(WWPakError, KeyError):
    """La risorsa richiesta non esiste nell'archivio."""

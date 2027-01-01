"""Compatibilità: il Resource Manager vive ora in ``engine.resources.manager``.

Questo modulo di facciata mantiene gli import esistenti di test, tool e codice
di avvio senza duplicare l'implementazione.
"""

from engine.resources.manager import (
    ResourceError,
    ResourceManager,
    ResourceNotFoundError,
    development_key_provider,
    env_key_provider,
)

__all__ = [
    "ResourceError",
    "ResourceManager",
    "ResourceNotFoundError",
    "development_key_provider",
    "env_key_provider",
]

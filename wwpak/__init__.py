"""WWPAK - formato archivio proprietario per le risorse di School Wizard.

API pubblica minima:
- ``build_archive`` / ``WWPakWriter`` per creare un archivio.
- ``WWPakReader`` per leggerlo.
- ``load_pygame_*`` helper per caricare risorse in Pygame.
"""

from .errors import (
    WWPakAuthenticationError,
    WWPakCorruptError,
    WWPakError,
    WWPakFormatError,
    WWPakIntegrityError,
    WWPakNotFoundError,
    WWPakUnsupportedVersionError,
)
from .packer import WWPakWriter, build_archive
from .reader import WWPakReader

__all__ = [
    "WWPakAuthenticationError",
    "WWPakCorruptError",
    "WWPakError",
    "WWPakFormatError",
    "WWPakIntegrityError",
    "WWPakNotFoundError",
    "WWPakUnsupportedVersionError",
    "WWPakWriter",
    "WWPakReader",
    "build_archive",
]

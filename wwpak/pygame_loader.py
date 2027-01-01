"""Helper per caricare risorse WWPAK in Pygame.

Queste funzioni non importano pygame a livello di modulo: il pacchetto
``wwpak`` resta utilizzabile anche senza pygame.

Note di compatibilita' (verificate con pygame 2.6.1 / SDL2 su Python 3.13):
- Immagini: ``pygame.image.load(BytesIO(data), namehint)`` funziona.
- Font: ``pygame.font.Font(BytesIO(data), size)`` funziona.
- Effetti sonori codificati (wav/ogg/mp3): usare ``pygame.mixer.Sound(file=BytesIO(data))``.
  NON usare ``Sound(buffer=...)`` con bytes codificati: ``buffer`` si aspetta
  campioni audio raw/decodificati.
- Musica: ``pygame.mixer.music.load(BytesIO(data), namehint)`` funziona in questo
  ambiente; come fallback portabile e' disponibile ``load_music_via_tempfile``.

Non assumere che ogni backend pygame/piattaforma accetti gli stessi stream:
i test di questo progetto verificano il comportamento dell'ambiente supportato.
"""

from __future__ import annotations

import io
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from .reader import WWPakReader


def _namehint(name: str) -> str:
    # pygame accetta sia filename sia estensione come namehint.
    suffix = Path(name).suffix.lower().lstrip(".")
    return suffix or Path(name).name


def load_image(reader: WWPakReader, name: str):
    """Carica un'immagine come ``pygame.Surface`` da bytes in memoria."""
    import pygame

    data = reader.read_bytes(name)
    bio = io.BytesIO(data)
    hint = _namehint(name)
    try:
        return pygame.image.load(bio, hint)
    except TypeError:
        # Compatibilita' con chiamate pygame che non accettano namehint posizionale/keyword.
        bio.seek(0)
        return pygame.image.load(bio, name)


def load_font(reader: WWPakReader, name: str, size: int):
    """Carica un font TTF/OTF da bytes in memoria."""
    import pygame

    data = reader.read_bytes(name)
    return pygame.font.Font(io.BytesIO(data), size)


def load_sound(reader: WWPakReader, name: str):
    """Carica un effetto sonoro codificato da bytes in memoria.

    Usa ``file=BytesIO(...)`` (corretto per formati codificati).
    """
    import pygame

    data = reader.read_bytes(name)
    return pygame.mixer.Sound(file=io.BytesIO(data))


def load_music(reader: WWPakReader, name: str, *, loops: int = 0, start: float = 0.0, fade_ms: int = 0) -> None:
    """Carica musica in ``pygame.mixer.music`` da memoria.

    Se il backend non supporta stream in memoria, usare ``play_music_via_tempfile``.
    """
    import pygame

    data = reader.read_bytes(name)
    bio = io.BytesIO(data)
    hint = _namehint(name)
    try:
        pygame.mixer.music.load(bio, namehint=hint)
    except TypeError:
        bio.seek(0)
        try:
            pygame.mixer.music.load(bio, hint)
        except TypeError:
            bio.seek(0)
            pygame.mixer.music.load(bio)
    pygame.mixer.music.play(loops=loops, start=start, fade_ms=fade_ms)


@contextmanager
def play_music_via_tempfile(
    reader: WWPakReader,
    name: str,
    *,
    loops: int = 0,
    start: float = 0.0,
    fade_ms: int = 0,
    delete_after: bool = False,
) -> Iterator[Path]:
    """Fallback: materializza la musica in un file temporaneo e la riproduce.

    Il file NON viene cancellato di default mentre la musica e' in riproduzione
    (su Windows un file aperto non puo' essere rimosso). Se ``delete_after`` e'
    True, il chiamante deve aver gia' fermato la musica prima di uscire dal
    context; in caso contrario il file resta nel temp dir finche' il chiamante
    non lo rimuove manualmente.

    Per questo motivo il percorso preferito e' ``load_music`` da memoria.
    """
    import pygame

    data = reader.read_bytes(name)
    suffix = Path(name).suffix
    with reader.temporary_file(name, suffix=suffix) as tmp:
        pygame.mixer.music.load(str(tmp))
        pygame.mixer.music.play(loops=loops, start=start, fade_ms=fade_ms)
        yield tmp
        if delete_after:
            try:
                pygame.mixer.music.stop()
                pygame.mixer.music.unload()
            except Exception:
                pass

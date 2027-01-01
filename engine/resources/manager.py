"""Resource Manager centralizzato per Math Wizard / School Wizard.

Tutte le risorse del gioco (immagini, font, musica, SFX, JSON) vengono
richieste tramite un **nome logico** (es. ``graphics/misc/logo.png``,
``fonts/DynaPuff.ttf``, ``music/background.mp3``, ``data/levels.json``),
indipendentemente dal fatto che siano contenute in un archivio ``.wwpak``
cifrato oppure presenti come file in chiaro durante la fase di migrazione.

Ordine di risoluzione:
1. archivi specifici del mondo attivo (``add_world_archive`` + ``set_world``);
2. archivi condivisi (``add_shared_archive`` / ``add_archive`` con ``world=None``);
3. fallback ai file fisici sotto ``base_dir`` (solo in sviluppo/test).

All'interno dello stesso livello prevale l'archivio aggiunto per ultimo.
Le risorse caricate sono memorizzate in cache; ``release`` / ``release_prefix``
/ ``release_world`` / ``close`` permettono di liberarle.

La chiave di cifratura non è mai letta da un file di configurazione esterno:
in sviluppo/test si usa ``WWPAK_KEY_HEX`` oppure una chiave di sviluppo
incorporata offuscata (``development_key_provider``), esplicitamente NON
sicura per la produzione.
"""

from __future__ import annotations

import copy
import io
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

from .paths import SOURCE_ROOT

# Chiave di SVILUPPO/TEST incorporata in forma offuscata (XOR + permutazione).
# NON usare per distribuzioni pubbliche: l'offuscamento è reversibile e
# chi controlla il codice può ricostruire la chiave.
_DEV_MASK = bytes.fromhex(
    "c3c1d99c169e468bcc0af45172d1adea2b75053548a8ddc6f82fa1380396a586"
)
_DEV_OBFUSCATED_KEY = bytes.fromhex(
    "fa7ad331d7d80b8e29a4fad82acdb60d25fc040656f85da17ba9d5d15b5acac8"
)


class ResourceNotFoundError(FileNotFoundError):
    """La risorsa logica non è presente né negli archivi né nel fallback."""


class ResourceError(Exception):
    """Errore generale del Resource Manager."""


def _normalize_logical_name(name: str) -> str:
    if not isinstance(name, str) or not name.strip():
        raise ResourceError("Nome logico risorsa non valido")
    name = name.replace("\\", "/").strip()
    parts = []
    for part in name.split("/"):
        if part in ("", "."):
            continue
        if part == ".." or ":" in part or any(ord(ch) < 32 for ch in part):
            raise ResourceError(f"Nome logico non valido: {name!r}")
        parts.append(part)
    if not parts:
        raise ResourceError(f"Nome logico non valido: {name!r}")
    return "/".join(parts)


def _namehint(name: str) -> str:
    suffix = Path(name).suffix.lower().lstrip(".")
    return suffix or Path(name).name


def _placeholder_surface(size, color=(80, 80, 90)):
    import pygame

    surf = pygame.Surface(size, pygame.SRCALPHA)
    surf.fill(color)
    return surf


def development_key_provider():
    """Provider con chiave di sviluppo offuscata incorporata (NON sicura)."""
    from wwpak.crypto import KeyProvider

    return KeyProvider(obfuscated_key=_DEV_OBFUSCATED_KEY, mask=_DEV_MASK)


def env_key_provider():
    """Usa ``WWPAK_KEY_HEX`` se impostata, altrimenti la chiave di sviluppo."""
    from wwpak.crypto import KeyProvider

    raw = os.environ.get("WWPAK_KEY_HEX", "").strip()
    if raw:
        return KeyProvider(raw_key=bytes.fromhex(raw))
    return development_key_provider()


class _Mount:
    def __init__(self, reader, *, world: Optional[str], namespace: str):
        self.reader = reader
        self.world = world
        self.namespace = _normalize_logical_name(namespace) if namespace else ""

    def maps(self, name: str) -> Optional[str]:
        if self.namespace and name.startswith(self.namespace + "/"):
            inner = name[len(self.namespace) + 1 :]
            return inner if self.reader.exists(inner) else None
        return name if self.reader.exists(name) else None

    def contains(self, name: str) -> bool:
        return self.maps(name) is not None

    def read(self, name: str) -> Optional[bytes]:
        inner = self.maps(name)
        if inner is None:
            return None
        return self.reader.read_bytes(inner)


class ResourceManager:
    def __init__(
        self,
        *,
        base_dir: Optional[str | os.PathLike[str]] = None,
        logger: Optional[Callable[[str], None]] = None,
        allow_plain_fallback: bool = True,
        key_provider=None,
        resource_prefixes: tuple[str, ...] = ("graphics", "data", "fonts", "music"),
    ):
        self.base_dir = Path(base_dir) if base_dir is not None else Path(SOURCE_ROOT)
        self.base_dir = self.base_dir.resolve()
        self._logger = logger
        self.allow_plain_fallback = allow_plain_fallback
        self.resource_prefixes = tuple(_normalize_logical_name(p) for p in resource_prefixes)
        self._default_key_provider = key_provider
        self._mounts: list[_Mount] = []
        self._world: Optional[str] = None
        self._cache: dict[tuple, Any] = {}
        self._pending_temp_files: list[Path] = []
        self._stats = {"cache_hits": 0, "archive_reads": 0, "file_reads": 0, "missing": 0}

    # ---- configurazione --------------------------------------------------

    def configure(
        self,
        *,
        base_dir: Optional[str | os.PathLike[str]] = None,
        logger: Optional[Callable[[str], None]] = None,
        key_provider=None,
        allow_plain_fallback: Optional[bool] = None,
    ) -> None:
        if base_dir is not None:
            self.base_dir = Path(base_dir).resolve()
        if logger is not None:
            self._logger = logger
        if key_provider is not None:
            self._default_key_provider = key_provider
        if allow_plain_fallback is not None:
            self.allow_plain_fallback = allow_plain_fallback

    def set_world(self, world: Optional[str]) -> None:
        """Imposta il mondo attivo per la selezione degli archivi specifici."""
        self._world = world

    @property
    def world(self) -> Optional[str]:
        return self._world

    @property
    def stats(self) -> dict[str, int]:
        return dict(self._stats)

    @property
    def archives(self) -> list[dict[str, Any]]:
        """Elenco degli archivi caricati (ispezione/diagnostica)."""
        return [
            {
                "path": str(m.reader.path),
                "world": m.world,
                "namespace": m.namespace,
                "version": m.reader.version,
                "entry_count": m.reader.entry_count,
            }
            for m in self._mounts
        ]

    def _log(self, level: str, message: str) -> None:
        text = f"[ResourceManager:{level}] {message}"
        if self._logger is not None:
            try:
                self._logger(text)
            except Exception:
                pass
        else:
            print(text)

    def add_archive(
        self,
        path: str | os.PathLike[str],
        *,
        world: Optional[str] = None,
        namespace: str = "",
        key=None,
        passphrase: str | bytes | None = None,
        key_provider=None,
    ):
        """Carica un archivio .wwpak e lo registra come condiviso o di mondo."""
        from wwpak import WWPakReader

        # Una chiave/passphrase esplicita ha priorità sul provider di default.
        provider = None if (key is not None or passphrase is not None) else (
            key_provider or self._default_key_provider or env_key_provider()
        )
        reader = WWPakReader(path, key=key, passphrase=passphrase, key_provider=provider)
        mount = _Mount(reader, world=world, namespace=namespace)
        self._mounts.append(mount)
        self._log(
            "INFO",
            f"archivio caricato: {reader.path} "
            f"(world={world or 'shared'}, risorse={reader.entry_count}, v{reader.version})",
        )
        return reader

    def add_shared_archive(self, path, **kwargs):
        """Archivio disponibile in tutti i mondi."""
        kwargs.pop("world", None)
        return self.add_archive(path, world=None, **kwargs)

    def add_world_archive(self, world: str, path, **kwargs):
        """Archivio specifico di un mondo (es. ``math``)."""
        return self.add_archive(path, world=world, **kwargs)

    def close(self) -> None:
        """Chiude gli archivi, libera la cache e rimuove eventuali file temporanei."""
        self.clear_cache()
        for mount in self._mounts:
            try:
                mount.reader.close()
            except Exception as exc:
                self._log("WARN", f"chiusura archivio {mount.reader.path}: {exc}")
        self._mounts.clear()
        for path in self._pending_temp_files:
            try:
                path.unlink()
            except OSError:
                pass
        self._pending_temp_files.clear()

    # ---- cache ------------------------------------------------------------

    def clear_cache(self) -> None:
        self._cache.clear()

    def release(self, name: str) -> int:
        """Rilascia tutte le varianti in cache della risorsa logica ``name``."""
        name = _normalize_logical_name(name)
        keys = [k for k in self._cache if k[1] == name]
        for k in keys:
            del self._cache[k]
        return len(keys)

    def release_prefix(self, prefix: str) -> int:
        """Rilascia tutte le risorse in cache sotto un prefisso logico."""
        prefix = _normalize_logical_name(prefix).rstrip("/") + "/"
        keys = [k for k in self._cache if k[1].startswith(prefix)]
        for k in keys:
            del self._cache[k]
        return len(keys)

    def release_world(self, world: str) -> int:
        """Chiude e rimuove gli archivi di un mondo e la relativa cache."""
        kept = []
        for mount in self._mounts:
            if mount.world == world:
                try:
                    mount.reader.close()
                except Exception:
                    pass
            else:
                kept.append(mount)
        removed = len(self._mounts) - len(kept)
        self._mounts = kept
        self.clear_cache()
        self._log("INFO", f"rilasciato mondo '{world}' ({removed} archivi)")
        return removed

    # ---- risoluzione ------------------------------------------------------

    def _active_mounts(self) -> list[_Mount]:
        world_mounts = [m for m in reversed(self._mounts) if m.world == self._world]
        shared_mounts = [m for m in reversed(self._mounts) if m.world is None]
        return world_mounts + shared_mounts

    def _plain_path(self, name: str) -> Optional[Path]:
        if not self.allow_plain_fallback:
            return None
        if not any(name == p or name.startswith(p + "/") for p in self.resource_prefixes):
            return None
        candidate = (self.base_dir / name).resolve()
        try:
            candidate.relative_to(self.base_dir)
        except ValueError:
            return None
        return candidate if candidate.is_file() else None

    def exists(self, name: str) -> bool:
        try:
            name = _normalize_logical_name(name)
        except ResourceError:
            return False
        if any(m.contains(name) for m in self._active_mounts()):
            return True
        return self._plain_path(name) is not None

    def _load_bytes(self, name: str, *, optional: bool = False) -> Optional[bytes]:
        name = _normalize_logical_name(name)
        for mount in self._active_mounts():
            if not mount.contains(name):
                continue
            try:
                data = mount.read(name)
            except Exception as exc:
                self._log("ERROR", f"lettura '{name}' da {mount.reader.path} fallita: {exc}")
                raise
            if data is not None:
                self._stats["archive_reads"] += 1
                return data

        plain = self._plain_path(name)
        if plain is not None:
            try:
                data = plain.read_bytes()
                self._stats["file_reads"] += 1
                return data
            except OSError as exc:
                self._log("ERROR", f"lettura file '{plain}' fallita: {exc}")
                if not optional:
                    raise
                return None

        self._stats["missing"] += 1
        self._log(
            "WARN",
            f"risorsa mancante '{name}' "
            f"(mondo={self._world or 'shared'}, archivi={len(self._mounts)}, "
            f"fallback={'on' if self.allow_plain_fallback else 'off'})",
        )
        if optional:
            return None
        raise ResourceNotFoundError(f"Risorsa non trovata: {name}")

    def bytes(self, name: str, *, optional: bool = False) -> Optional[bytes]:
        return self._load_bytes(name, optional=optional)

    def json(self, name: str, *, optional: bool = True) -> Any:
        """Carica un JSON logico (restituisce una copia per evitare aliasing)."""
        key = ("json", _normalize_logical_name(name))
        if key in self._cache:
            self._stats["cache_hits"] += 1
            return copy.deepcopy(self._cache[key])
        data = self._load_bytes(name, optional=optional)
        if data is None:
            return None
        try:
            obj = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._log("ERROR", f"JSON non valido per '{name}': {exc}")
            return None
        self._cache[key] = obj
        return copy.deepcopy(obj)

    def list_names(self, prefix: str = "") -> Iterable[str]:
        """Elenca i nomi logici disponibili con un prefisso opzionale."""
        prefix = _normalize_logical_name(prefix) if prefix else ""
        names = set()
        for mount in self._active_mounts():
            for full in mount.reader.list_names():
                logical = mount.namespace + "/" + full if mount.namespace else full
                logical = _normalize_logical_name(logical)
                if not prefix or logical == prefix or logical.startswith(prefix + "/"):
                    names.add(logical)
        if self.allow_plain_fallback and self.base_dir.is_dir():
            roots = [prefix] if prefix else list(self.resource_prefixes)
            for rel in roots:
                root = (self.base_dir / rel).resolve()
                try:
                    root.relative_to(self.base_dir)
                except ValueError:
                    continue
                if not root.is_dir():
                    continue
                for path in root.rglob("*"):
                    if not path.is_file():
                        continue
                    logical = _normalize_logical_name(path.relative_to(self.base_dir).as_posix())
                    if not prefix or logical == prefix or logical.startswith(prefix + "/"):
                        names.add(logical)
        return sorted(names)

    # ---- caricamento Pygame ------------------------------------------------

    def image(self, name, *, scale=None, convert_alpha=True, convert=True, use_cache=True):
        """Carica un'immagine come Surface (placeholder + log se mancante)."""
        import pygame

        name = _normalize_logical_name(name)
        key = ("image", name, scale, convert_alpha, convert)
        if use_cache and key in self._cache:
            self._stats["cache_hits"] += 1
            return self._cache[key]

        data = self._load_bytes(name, optional=True)
        if data is None:
            return _placeholder_surface(scale if scale is not None else (100, 100))

        try:
            img = pygame.image.load(io.BytesIO(data), _namehint(name))
            if convert:
                if convert_alpha:
                    img = img.convert_alpha()
                else:
                    img = img.convert()
            if scale is not None and img.get_size() != scale:
                img = pygame.transform.scale(img, scale)
        except (pygame.error, OSError) as exc:
            self._log("ERROR", f"immagine non decodificabile '{name}': {exc}")
            return _placeholder_surface(scale if scale is not None else (100, 100))

        if use_cache:
            self._cache[key] = img
        return img

    def font(self, name, size: int):
        """Carica un font da dati in memoria (``None`` = font di default)."""
        import pygame

        if name is None:
            return pygame.font.Font(None, size)
        name = _normalize_logical_name(name)
        key = ("font", name, size)
        if key in self._cache:
            self._stats["cache_hits"] += 1
            return self._cache[key]
        data = self._load_bytes(name, optional=True)
        if data is None:
            self._log("WARN", f"font mancante '{name}', uso font di default")
            return pygame.font.Font(None, size)
        try:
            font = pygame.font.Font(io.BytesIO(data), size)
        except (pygame.error, OSError) as exc:
            self._log("ERROR", f"font non caricabile '{name}': {exc}")
            return pygame.font.Font(None, size)
        self._cache[key] = font
        return font

    def sound(self, name):
        """Carica un effetto sonoro codificato da dati in memoria."""
        import pygame

        name = _normalize_logical_name(name)
        key = ("sound", name)
        if key in self._cache:
            self._stats["cache_hits"] += 1
            return self._cache[key]
        data = self._load_bytes(name, optional=True)
        if data is None:
            return None
        try:
            snd = pygame.mixer.Sound(file=io.BytesIO(data))
        except (pygame.error, OSError) as exc:
            self._log("ERROR", f"effetto sonoro non caricabile '{name}': {exc}")
            return None
        self._cache[key] = snd
        return snd

    def music(self, name, *, loops: int = -1) -> bool:
        """Carica (e avvia) la musica in ``pygame.mixer.music`` senza file permanenti.

        Il percorso preferito è ``BytesIO``; se il backend Pygame/SDL non lo
        supporta si ripiega su un file temporaneo rimosso al più presto (o in
        ``close()`` se il sistema operativo trattiene il file aperto).
        """
        import pygame

        name = _normalize_logical_name(name)
        self.release_prefix("__music__")
        data = self._load_bytes(name, optional=True)
        if data is None:
            return False
        try:
            pygame.mixer.music.load(io.BytesIO(data), namehint=_namehint(name))
        except (TypeError, pygame.error) as exc:
            self._log("WARN", f" BytesIO non supportato per '{name}' ({exc}), uso file temporaneo")
            fd, path = tempfile.mkstemp(prefix="mw_wwpak_music_", suffix="." + _namehint(name))
            tmp = Path(path)
            try:
                with os.fdopen(fd, "wb") as fh:
                    fh.write(data)
                pygame.mixer.music.load(str(tmp))
            except (pygame.error, OSError) as exc2:
                self._log("ERROR", f"musica non caricabile '{name}': {exc2}")
                try:
                    tmp.unlink()
                except OSError:
                    self._pending_temp_files.append(tmp)
                return False
            try:
                tmp.unlink()
            except OSError:
                self._pending_temp_files.append(tmp)
        try:
            pygame.mixer.music.play(loops)
        except pygame.error as exc:
            self._log("ERROR", f"riproduzione musica '{name}' fallita: {exc}")
            return False
        self._cache[("music", "__music__/" + name)] = True
        return True

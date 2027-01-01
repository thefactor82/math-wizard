"""Lettura archivi WWPAK."""

from __future__ import annotations

import hashlib
import io
import json
import os
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Optional

from .crypto import KeyProvider, decrypt_bytes, normalize_key
from .errors import (
    WWPakAuthenticationError,
    WWPakCorruptError,
    WWPakFormatError,
    WWPakIntegrityError,
    WWPakNotFoundError,
)
from .format import (
    FIXED_HEADER_SIZE,
    FileHeader,
    entry_aad,
    index_aad,
    parse_file_header,
)
from .packer import normalize_resource_name

try:
    import zlib
except Exception:  # pragma: no cover
    zlib = None


@dataclass(frozen=True)
class ResourceInfo:
    name: str
    size_plain: int
    size_stored: int
    sha256: str
    compression: str
    kind: str
    offset: int


class WWPakReader:
    """Apre un archivio WWPAK e legge risorse on-demand.

    L'indice viene decifrato in memoria una sola volta; i blob vengono
    decifrati solo quando richiesti.
    """

    def __init__(
        self,
        source: str | os.PathLike[str],
        *,
        key: bytes | None = None,
        passphrase: str | bytes | None = None,
        key_provider: KeyProvider | None = None,
    ):
        self.path = Path(source)
        self._file = self.path.open("rb")
        try:
            self._file_size = self.path.stat().st_size
            self._header = self._read_header()
            if key_provider is not None:
                self._key_provider = key_provider
            else:
                self._key_provider = KeyProvider(raw_key=key, passphrase=passphrase)
            self._key = self._key_provider.resolve(salt=self._header.salt)
            self._key = normalize_key(self._key)
            self._index = self._read_index()
        except Exception:
            self._file.close()
            raise

    @property
    def version(self) -> int:
        return self._header.version

    @property
    def header(self) -> dict:
        return dict(self._header.header_obj)

    @property
    def entry_count(self) -> int:
        return len(self._index)

    def close(self) -> None:
        if not self._file.closed:
            self._file.close()

    def __enter__(self) -> "WWPakReader":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def _read_exact(self, offset: int, size: int, *, what: str) -> bytes:
        if offset < 0 or size < 0 or offset + size > self._file_size:
            raise WWPakCorruptError(f"{what} fuori dai limiti dell'archivio")
        self._file.seek(offset)
        data = self._file.read(size)
        if len(data) != size:
            raise WWPakCorruptError(f"{what} troncato")
        return data

    def _read_header(self) -> FileHeader:
        fixed_plus = self._read_exact(0, min(self._file_size, FIXED_HEADER_SIZE + 1024 * 64), what="Header")
        # We may not have read full JSON header yet; parse fixed first to know length.
        fixed = fixed_plus[:FIXED_HEADER_SIZE]
        # parse_file_header needs fixed+header bytes.
        from .format import FIXED_HEADER as _FH

        if len(fixed) < FIXED_HEADER_SIZE:
            raise WWPakCorruptError("File troppo piccolo per essere un archivio WWPAK")
        _, _, _, header_len, *_ = _FH.unpack(fixed)
        raw = self._read_exact(0, FIXED_HEADER_SIZE + header_len, what="Header")
        return parse_file_header(raw, file_size=self._file_size)

    def _read_index(self) -> dict[str, dict]:
        header = self._header
        nonce_hex = header.header_obj.get("index_nonce")
        try:
            nonce = bytes.fromhex(nonce_hex)
        except Exception as exc:
            raise WWPakCorruptError("Nonce indice non valido") from exc
        index_cipher = self._read_exact(header.index_offset, header.index_cipher_len, what="Indice")
        plain = decrypt_bytes(self._key, nonce, index_cipher, aad=index_aad(header.header_bytes))
        obj = json.loads(plain.decode("utf-8"))
        if not isinstance(obj, dict) or not isinstance(obj.get("entries"), dict):
            raise WWPakCorruptError("Indice WWPAK non valido")
        entries = obj["entries"]
        declared = int(header.header_obj.get("entry_count", -1))
        if declared != len(entries):
            raise WWPakCorruptError("Numero entry incoerente con l'indice")
        # validazione minima metadati
        for name, meta in entries.items():
            try:
                normalized = normalize_resource_name(name)
            except Exception as exc:
                raise WWPakCorruptError(f"Nome risorsa non valido nell'indice: {name!r}") from exc
            if normalized != name:
                raise WWPakCorruptError(f"Nome risorsa non normalizzato nell'indice: {name!r}")
            if not isinstance(meta, dict):
                raise WWPakCorruptError(f"Metadati non validi per {name!r}")
            for k in ("offset", "size_plain", "size_stored", "sha256", "nonce", "compression", "kind"):
                if k not in meta:
                    raise WWPakCorruptError(f"Metadati incompleti per {name!r}")
            offset = int(meta["offset"])
            size_stored = int(meta["size_stored"])
            size_plain = int(meta["size_plain"])
            if offset < 0 or size_stored <= 12 + 16 or size_plain < 0:
                raise WWPakCorruptError(f"Metadati non validi per {name!r}")
            end = header.data_offset + offset + size_stored
            if end > header.data_offset + header.data_len or end > self._file_size:
                raise WWPakCorruptError(f"Blob fuori dai limiti per {name!r}")
            bytes.fromhex(str(meta["nonce"]))
            bytes.fromhex(str(meta["sha256"]))
        return entries

    def list_names(self) -> list[str]:
        return sorted(self._index)

    def iter_entries(self) -> Iterator[ResourceInfo]:
        for name in self.list_names():
            yield self.info(name)

    def info(self, name: str) -> ResourceInfo:
        name = normalize_resource_name(name)
        meta = self._index.get(name)
        if meta is None:
            raise WWPakNotFoundError(f"Risorsa non trovata: {name}")
        return ResourceInfo(
            name=name,
            size_plain=int(meta["size_plain"]),
            size_stored=int(meta["size_stored"]),
            sha256=str(meta["sha256"]),
            compression=str(meta["compression"]),
            kind=str(meta.get("kind", "binary")),
            offset=int(meta["offset"]),
        )

    def exists(self, name: str) -> bool:
        try:
            name = normalize_resource_name(name)
        except WWPakFormatError:
            return False
        return name in self._index

    def read_bytes(self, name: str) -> bytes:
        """Legge, decifra, decomprime e verifica una singola risorsa."""
        name = normalize_resource_name(name)
        meta = self._index.get(name)
        if meta is None:
            raise WWPakNotFoundError(f"Risorsa non trovata: {name}")

        offset = int(meta["offset"])
        size_stored = int(meta["size_stored"])
        blob = self._read_exact(self._header.data_offset + offset, size_stored, what=f"Blob {name}")
        nonce = bytes.fromhex(str(meta["nonce"]))
        # il blob e' nonce || ciphertext+tag: verifichiamo che il nonce
        # ripetuto nel blob coincida con quello autenticato dall'indice.
        if blob[: len(nonce)] != nonce:
            raise WWPakIntegrityError(f"Nonce incoerente per {name}")
        ciphertext = blob[len(nonce) :]
        stored_plain = decrypt_bytes(self._key, nonce, ciphertext, aad=entry_aad(name, meta))

        compression = str(meta["compression"])
        if compression == "zlib":
            if zlib is None:
                raise WWPakFormatError("zlib non disponibile")
            try:
                plain = zlib.decompress(stored_plain)
            except Exception as exc:
                raise WWPakCorruptError(f"Dati compressi corrotti per {name}") from exc
        elif compression == "none":
            plain = stored_plain
        else:
            raise WWPakCorruptError(f"Compressione sconosciuta per {name}: {compression}")

        expected_size = int(meta["size_plain"])
        if len(plain) != expected_size:
            raise WWPakIntegrityError(f"Dimensione non valida per {name}")
        expected_hash = str(meta["sha256"])
        actual_hash = hashlib.sha256(plain).hexdigest()
        if actual_hash != expected_hash:
            raise WWPakIntegrityError(f"Hash SHA-256 non valido per {name}")
        return plain

    def open_bytes_io(self, name: str) -> io.BytesIO:
        """Restituisce la risorsa come BytesIO in memoria (nessun file su disco)."""
        return io.BytesIO(self.read_bytes(name))

    @contextmanager
    def temporary_file(self, name: str, *, suffix: str | None = None):
        """Materializza la risorsa in un file temporaneo, poi lo rimuove.

        Da usare solo per API che richiedono obbligatoriamente un path
        (fallback per musica). Il file viene cancellato all'uscita dal context.
        """
        data = self.read_bytes(name)
        suffix = suffix if suffix is not None else Path(name).suffix
        fd, path = tempfile.mkstemp(prefix="wwpak_", suffix=suffix)
        tmp = Path(path)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            yield tmp
        finally:
            try:
                tmp.unlink()
            except FileNotFoundError:
                pass

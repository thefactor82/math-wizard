"""Definizione binaria del formato WWPAK v1.

Layout file (big-endian / network byte order per tutti gli interi):

Offset  Size  Campo
0       6     Magic: b"WWPAK\\0"
6       2     Versione formato (uint16) = 1
8       2     Flag (uint16) - riservati, devono essere 0 in v1
10      4     Lunghezza header JSON (uint32)
14      8     Lunghezza indice cifrato (uint64)
22      8     Lunghezza data section (uint64)
30      16    Salt (per derivazione chiave da passphrase; random se chiave raw)
46      2     Reserved (uint16) = 0
48      N     Header JSON UTF-8 (non cifrato, autenticato come AAD)
48+N    M     Indice cifrato (AES-256-GCM)
...     ...   Data section: blob cifrati concatenati

Header JSON (v1):
{
  "format": "WWPAK",
  "format_version": 1,
  "cipher": "AES-256-GCM",
  "compression": "zlib",
  "kdf": "scrypt" | "none",
  "kdf_params": {...} | null,
  "created_utc": "...",
  "entry_count": <int>,
  "index_nonce": "<hex>",
  "index_size_plain": <int>,
  "index_size_cipher": <int>,
  "data_size": <int>
}

L'indice cifrato decifra a un JSON:
{
  "entries": {
    "graphics/foo.png": {
      "offset": <int>,          # offset relativo all'inizio della data section
      "size_plain": <int>,
      "size_stored": <int>,     # bytes del blob cifrato (nonce+ciphertext)
      "sha256": "<hex>",        # hash del contenuto in chiaro
      "nonce": "<hex>",
      "compression": "zlib"|"none",
      "kind": "image"|"audio"|"font"|"json"|"text"|"binary"
    }, ...
  }
}

Ogni blob nella data section e': nonce (12 byte) || ciphertext+tag GCM.
Il plaintext e' il contenuto del file, eventualmente compresso con zlib.
L'AAD usata per indice e blob lega il blob al percorso e ai metadati critici.
"""

from __future__ import annotations

import json
import struct
from dataclasses import dataclass
from typing import Any

from .errors import WWPakCorruptError, WWPakFormatError, WWPakUnsupportedVersionError

MAGIC = b"WWPAK\x00"
FORMAT_VERSION = 1
SUPPORTED_VERSIONS = {1}
FLAGS_V1 = 0
RESERVED = 0

# magic(6) + version(2) + flags(2) + header_len(4) + index_len(8) + data_len(8) + salt(16) + reserved(2)
FIXED_HEADER = struct.Struct(">6sHHIQQ16sH")
FIXED_HEADER_SIZE = FIXED_HEADER.size
assert FIXED_HEADER_SIZE == 48

MAX_HEADER_LEN = 1024 * 1024  # 1 MiB: header JSON deve essere piccolo
MAX_INDEX_PLAIN_LEN = 64 * 1024 * 1024  # 64 MiB
MAX_ENTRIES = 200_000


@dataclass
class FileHeader:
    version: int
    flags: int
    header_len: int
    index_cipher_len: int
    data_len: int
    salt: bytes
    header_obj: dict[str, Any]
    header_bytes: bytes

    @property
    def index_offset(self) -> int:
        return FIXED_HEADER_SIZE + self.header_len

    @property
    def data_offset(self) -> int:
        return self.index_offset + self.index_cipher_len


def _json_dumps_compact(obj: Any) -> bytes:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")


def _json_loads_bytes(data: bytes, *, what: str) -> Any:
    try:
        return json.loads(data.decode("utf-8"))
    except Exception as exc:
        raise WWPakCorruptError(f"{what} non e' un JSON valido") from exc


def build_header_bytes(header_obj: dict[str, Any]) -> bytes:
    data = _json_dumps_compact(header_obj)
    if len(data) > MAX_HEADER_LEN:
        raise WWPakFormatError("Header WWPAK troppo grande")
    return data


def pack_fixed_header(
    *,
    version: int,
    flags: int,
    header_len: int,
    index_cipher_len: int,
    data_len: int,
    salt: bytes,
) -> bytes:
    if not isinstance(salt, (bytes, bytearray)) or len(salt) != 16:
        raise WWPakFormatError("Salt header non valido")
    return FIXED_HEADER.pack(
        MAGIC,
        version,
        flags,
        header_len,
        index_cipher_len,
        data_len,
        bytes(salt),
        RESERVED,
    )


def parse_file_header(raw: bytes, *, file_size: int | None = None) -> FileHeader:
    if len(raw) < FIXED_HEADER_SIZE:
        raise WWPakCorruptError("File troppo piccolo per essere un archivio WWPAK")
    magic, version, flags, header_len, index_cipher_len, data_len, salt, reserved = FIXED_HEADER.unpack(
        raw[:FIXED_HEADER_SIZE]
    )
    if magic != MAGIC:
        raise WWPakFormatError("Magic WWPAK non valido")
    if version not in SUPPORTED_VERSIONS:
        raise WWPakUnsupportedVersionError(f"Versione WWPAK non supportata: {version}")
    if flags != FLAGS_V1:
        raise WWPakUnsupportedVersionError(f"Flag WWPAK non supportati: {flags}")
    if reserved != 0:
        raise WWPakFormatError("Campo riservato WWPAK non valido")
    if header_len <= 0 or header_len > MAX_HEADER_LEN:
        raise WWPakCorruptError("Lunghezza header WWPAK non valida")
    if index_cipher_len <= 0:
        raise WWPakCorruptError("Lunghezza indice WWPAK non valida")
    if data_len < 0:
        raise WWPakCorruptError("Lunghezza data section non valida")

    total = FIXED_HEADER_SIZE + header_len + index_cipher_len + data_len
    if file_size is not None and file_size < total:
        raise WWPakCorruptError("Archivio WWPAK troncato")

    header_bytes = raw[FIXED_HEADER_SIZE : FIXED_HEADER_SIZE + header_len]
    if len(header_bytes) != header_len:
        raise WWPakCorruptError("Header WWPAK incompleto")
    header_obj = _json_loads_bytes(header_bytes, what="Header WWPAK")
    if not isinstance(header_obj, dict):
        raise WWPakCorruptError("Header WWPAK deve essere un oggetto JSON")

    for key in ("format", "format_version", "cipher", "compression", "entry_count", "index_nonce"):
        if key not in header_obj:
            raise WWPakCorruptError(f"Header WWPAK incompleto: manca '{key}'")
    if header_obj.get("format") != "WWPAK":
        raise WWPakFormatError("Header WWPAK: formato non valido")
    if int(header_obj.get("format_version")) != version:
        raise WWPakCorruptError("Versione header WWPAK incoerente")
    if header_obj.get("cipher") != "AES-256-GCM":
        raise WWPakUnsupportedVersionError("Cipher WWPAK non supportato")
    if header_obj.get("compression") not in ("zlib", "none"):
        raise WWPakUnsupportedVersionError("Compressione WWPAK non supportata")

    entry_count = header_obj.get("entry_count")
    if not isinstance(entry_count, int) or entry_count < 0 or entry_count > MAX_ENTRIES:
        raise WWPakCorruptError("Numero entry WWPAK non valido")

    return FileHeader(
        version=version,
        flags=flags,
        header_len=header_len,
        index_cipher_len=index_cipher_len,
        data_len=data_len,
        salt=bytes(salt),
        header_obj=header_obj,
        header_bytes=header_bytes,
    )


def index_aad(header_bytes: bytes) -> bytes:
    return b"WWPAK1:INDEX:" + header_bytes


def entry_aad(name: str, meta: dict[str, Any]) -> bytes:
    # L'AAD lega ciphertext a percorso logico e metadati non segreti.
    payload = {
        "name": name,
        "offset": int(meta["offset"]),
        "size_plain": int(meta["size_plain"]),
        "size_stored": int(meta["size_stored"]),
        "sha256": str(meta["sha256"]),
        "compression": str(meta["compression"]),
        "kind": str(meta.get("kind", "binary")),
    }
    return b"WWPAK1:ENTRY:" + _json_dumps_compact(payload)

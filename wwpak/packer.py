"""Creazione archivi WWPAK."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import os
from pathlib import Path
from typing import Iterable

from .crypto import (
    KEY_SIZE,
    KeyProvider,
    derive_key_from_passphrase,
    encrypt_bytes,
    generate_key,
    generate_nonce,
    normalize_key,
)
from .errors import WWPakError, WWPakFormatError
from .format import (
    FIXED_HEADER_SIZE,
    FLAGS_V1,
    FORMAT_VERSION,
    MAX_ENTRIES,
    build_header_bytes,
    entry_aad,
    index_aad,
    pack_fixed_header,
)

try:
    import zlib
except Exception:  # pragma: no cover
    zlib = None


def normalize_resource_name(name: str) -> str:
    """Normalizza un percorso logico interno all'archivio.

    Regole: separatori POSIX, nessun percorso assoluto, nessun ``..``,
    nessun segmento vuoto/``.``.
    """
    if not isinstance(name, str) or not name.strip():
        raise WWPakFormatError("Nome risorsa non valido")
    name = name.replace("\\", "/").strip()
    if name.startswith("/"):
        raise WWPakFormatError(f"Percorso assoluto non consentito: {name!r}")
    # Normalizza segmenti manualmente (os.path.normpath su Windows e' ambiguo).
    parts = []
    for part in name.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            raise WWPakFormatError(f"Percorso con traversal non consentito: {name!r}")
        # rifiuta drive/colon Windows o caratteri di controllo
        if ":" in part or any(ord(ch) < 32 for ch in part):
            raise WWPakFormatError(f"Nome risorsa non valido: {name!r}")
        parts.append(part)
    if not parts:
        raise WWPakFormatError(f"Nome risorsa non valido: {name!r}")
    return "/".join(parts)


def guess_kind(name: str) -> str:
    ext = Path(name).suffix.lower()
    if ext in {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp"}:
        return "image"
    if ext in {".mp3", ".ogg", ".wav", ".flac"}:
        return "audio"
    if ext in {".ttf", ".otf"}:
        return "font"
    if ext == ".json":
        return "json"
    if ext in {".txt", ".md", ".csv", ".xml", ".yml", ".yaml"}:
        return "text"
    return "binary"


def _compress(data: bytes, *, compression: str) -> bytes:
    if compression == "none":
        return data
    if compression == "zlib":
        if zlib is None:
            raise WWPakFormatError("zlib non disponibile")
        return zlib.compress(data, level=9)
    raise WWPakFormatError(f"Compressione non supportata: {compression}")


class WWPakWriter:
    def __init__(
        self,
        *,
        key: bytes | None = None,
        passphrase: str | bytes | None = None,
        salt: bytes | None = None,
        compression: str = "zlib",
        kdf: str | None = None,
        kdf_params: dict | None = None,
    ):
        self.compression = compression
        if compression not in ("zlib", "none"):
            raise WWPakFormatError(f"Compressione non supportata: {compression}")
        self.salt = bytes(salt) if salt is not None else os.urandom(16)
        if len(self.salt) != 16:
            raise WWPakFormatError("Salt deve essere di 16 byte")

        if passphrase is not None:
            self.kdf = kdf or "scrypt"
            if self.kdf != "scrypt":
                raise WWPakFormatError("KDF supportato: scrypt")
            params = dict(kdf_params or {})
            n = int(params.get("n", 2**14))
            r = int(params.get("r", 8))
            p = int(params.get("p", 1))
            self.kdf_params = {"n": n, "r": r, "p": p, "salt_len": len(self.salt)}
            self.key = derive_key_from_passphrase(passphrase, salt=self.salt, n=n, r=r, p=p)
        else:
            self.kdf = "none"
            self.kdf_params = None
            if key is None:
                raise WWPakFormatError("Fornire key o passphrase")
            self.key = normalize_key(key)

        self.entries: dict[str, dict] = {}
        self._blobs: dict[str, bytes] = {}

    def add_bytes(self, name: str, data: bytes, *, kind: str | None = None, compression: str | None = None) -> str:
        if not isinstance(data, (bytes, bytearray)):
            raise WWPakFormatError("I dati della risorsa devono essere bytes")
        name = normalize_resource_name(name)
        if name in self.entries:
            raise WWPakFormatError(f"Risorsa duplicata: {name}")
        if len(self.entries) >= MAX_ENTRIES:
            raise WWPakFormatError("Troppe risorse nell'archivio")
        comp = self.compression if compression is None else compression
        plain = bytes(data)
        stored_plain = _compress(plain, compression=comp)
        sha256 = hashlib.sha256(plain).hexdigest()
        kind = kind or guess_kind(name)

        # offset/size_stored vengono finalizzati in build(); AAD usa i valori finali.
        meta = {
            "offset": None,
            "size_plain": len(plain),
            "size_stored": None,
            "sha256": sha256,
            "nonce": None,
            "compression": comp,
            "kind": kind,
        }
        self.entries[name] = meta
        # conserviamo il plaintext compresso temporaneamente; verra' cifrato in build
        self._blobs[name] = stored_plain
        return name

    def add_file(self, source_path: str | os.PathLike[str], *, arcname: str | None = None, kind: str | None = None) -> str:
        path = Path(source_path)
        data = path.read_bytes()
        name = arcname if arcname is not None else path.name
        return self.add_bytes(name, data, kind=kind)

    def add_directory(
        self,
        root: str | os.PathLike[str],
        *,
        prefix: str = "",
        include_hidden: bool = False,
        extensions: Iterable[str] | None = None,
    ) -> list[str]:
        root_path = Path(root)
        if not root_path.is_dir():
            raise WWPakFormatError(f"Directory non trovata: {root_path}")
        allowed = None
        if extensions is not None:
            allowed = {e.lower() if e.startswith(".") else f".{e.lower()}" for e in extensions}
        added = []
        for path in sorted(root_path.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(root_path)
            if not include_hidden and any(part.startswith(".") for part in rel.parts):
                continue
            if allowed is not None and path.suffix.lower() not in allowed:
                continue
            arcname = normalize_resource_name(str(Path(prefix) / rel) if prefix else str(rel))
            self.add_bytes(arcname, path.read_bytes())
            added.append(arcname)
        return added

    def build_bytes(self) -> bytes:
        # Ordine stabile: nome logico.
        names = sorted(self.entries)
        data_section = bytearray()
        finalized: dict[str, dict] = {}

        # prima passata: assegna offset e cifra con AAD finale
        for name in names:
            meta = dict(self.entries[name])
            stored_plain = self._blobs[name]
            offset = len(data_section)
            nonce = generate_nonce()
            # size_stored noto dopo encrypt (nonce + ciphertext+tag)
            # calcoliamo ciphertext una volta con size_stored placeholder? no.
            # AES-GCM ciphertext length = plaintext + 16 tag; blob = nonce + ciphertext.
            size_stored = 12 + len(stored_plain) + 16
            meta["offset"] = offset
            meta["size_stored"] = size_stored
            meta["nonce"] = nonce.hex()
            aad = entry_aad(name, meta)
            actual_nonce, ciphertext = encrypt_bytes(self.key, stored_plain, aad=aad, nonce=nonce)
            blob = actual_nonce + ciphertext
            if len(blob) != size_stored:
                raise WWPakError("Incoerenza interna dimensione blob")
            data_section.extend(blob)
            finalized[name] = meta

        index_obj = {"entries": finalized}
        index_plain = build_header_bytes(index_obj)
        # header provvisorio per calcolare AAD? L'AAD dell'indice include header_bytes.
        header_obj = {
            "format": "WWPAK",
            "format_version": FORMAT_VERSION,
            "cipher": "AES-256-GCM",
            "compression": self.compression,
            "kdf": self.kdf,
            "kdf_params": self.kdf_params,
            "created_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
            "entry_count": len(finalized),
            "index_nonce": "",  # riempito sotto
            "index_size_plain": len(index_plain),
            "index_size_cipher": 0,  # riempito sotto
            "data_size": len(data_section),
        }

        # cifratura indice: nonce noto prima, ma header include nonce/size_cipher.
        index_nonce = generate_nonce()
        # size_cipher = nonce? no: salviamo nonce in header e ciphertext nell'area indice.
        # ciphertext len = plain + 16
        index_cipher_len = len(index_plain) + 16
        header_obj["index_nonce"] = index_nonce.hex()
        header_obj["index_size_cipher"] = index_cipher_len
        header_bytes = build_header_bytes(header_obj)

        aad = index_aad(header_bytes)
        actual_nonce, index_cipher = encrypt_bytes(self.key, index_plain, aad=aad, nonce=index_nonce)
        if actual_nonce != index_nonce or len(index_cipher) != index_cipher_len:
            raise WWPakError("Incoerenza interna dimensione indice")

        fixed = pack_fixed_header(
            version=FORMAT_VERSION,
            flags=FLAGS_V1,
            header_len=len(header_bytes),
            index_cipher_len=len(index_cipher),
            data_len=len(data_section),
            salt=self.salt,
        )
        return fixed + header_bytes + index_cipher + bytes(data_section)

    def write(self, destination: str | os.PathLike[str]) -> Path:
        dest = Path(destination)
        dest.parent.mkdir(parents=True, exist_ok=True)
        data = self.build_bytes()
        tmp = dest.with_suffix(dest.suffix + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(dest)
        return dest


def build_archive(
    source_dir: str | os.PathLike[str],
    destination: str | os.PathLike[str],
    *,
    key: bytes | None = None,
    passphrase: str | bytes | None = None,
    compression: str = "zlib",
    prefix: str = "",
) -> Path:
    """Crea un archivio WWPAK da una cartella."""
    writer = WWPakWriter(key=key, passphrase=passphrase, compression=compression)
    writer.add_directory(source_dir, prefix=prefix)
    return writer.write(destination)


def _parse_key_arg(value: str) -> bytes:
    value = value.strip()
    if value.startswith("hex:"):
        value = value[4:]
    try:
        key = bytes.fromhex(value)
    except ValueError as exc:
        raise SystemExit("Chiave non valida: usare esadecimale (64 caratteri / 32 byte)") from exc
    if len(key) != KEY_SIZE:
        raise SystemExit("La chiave deve essere di 32 byte (64 hex chars)")
    return key


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Crea un archivio .wwpak da una cartella di risorse")
    parser.add_argument("source", help="Cartella sorgente")
    parser.add_argument("output", help="File .wwpak di destinazione")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--key-hex", help="Chiave AES-256 in hex (32 byte)")
    group.add_argument("--passphrase", help="Passphrase (derivata con scrypt)")
    group.add_argument("--generate-key", action="store_true", help="Genera una chiave casuale e la stampa")
    parser.add_argument("--prefix", default="", help="Prefisso percorso interno (es. assets)")
    parser.add_argument("--no-compress", action="store_true", help="Disabilita compressione zlib")
    args = parser.parse_args(argv)

    if args.generate_key:
        key = generate_key()
        print("WWPAK_KEY_HEX=" + key.hex())
    elif args.key_hex:
        key = _parse_key_arg(args.key_hex)
    else:
        key = None

    writer = WWPakWriter(
        key=key,
        passphrase=args.passphrase,
        compression="none" if args.no_compress else "zlib",
    )
    added = writer.add_directory(args.source, prefix=args.prefix)
    out = writer.write(args.output)
    print(f"Creato {out} ({len(added)} risorse)")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

"""Primitiva crittografica e derivazione chiave per WWPAK.

La chiave reale non va salvata in chiaro nel repository o in un file esterno.
Questo modulo supporta:
- uso di una chiave raw a 32 byte (per test/tooling controllato);
- derivazione della chiave raw da una passphrase (scrypt);
- ricostruzione della chiave da una chiave "offuscata" incorporata nel
  programma (XOR con maschera + rimescolamento deterministico).

Nota di sicurezza: l'offuscamento incorporato protegge solo dall'accesso
casuale/strumenti comuni. Un attaccante che controlla il codice o la memoria
del processo puo' recuperare la chiave.
"""

from __future__ import annotations

import hashlib
import hmac
import os
from typing import Optional

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from .errors import WWPakAuthenticationError, WWPakCorruptError, WWPakFormatError

KEY_SIZE = 32
NONCE_SIZE = 12
SALT_SIZE = 16
SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1
_OBFUSCATION_CONTEXT = b"SchoolWizard/WWPAK/key-v1"


def generate_key() -> bytes:
    """Genera una chiave AES-256 casuale."""
    return AESGCM.generate_key(bit_length=256)


def generate_nonce() -> bytes:
    return os.urandom(NONCE_SIZE)


def normalize_key(key: bytes) -> bytes:
    if not isinstance(key, (bytes, bytearray)):
        raise WWPakFormatError("La chiave deve essere bytes")
    key = bytes(key)
    if len(key) != KEY_SIZE:
        raise WWPakFormatError(f"La chiave AES-256 deve essere di {KEY_SIZE} byte")
    return key


def derive_key_from_passphrase(
    passphrase: str | bytes,
    *,
    salt: bytes,
    n: int = SCRYPT_N,
    r: int = SCRYPT_R,
    p: int = SCRYPT_P,
) -> bytes:
    """Deriva una chiave AES-256 da passphrase (per uso tooling)."""
    if isinstance(passphrase, str):
        passphrase = passphrase.encode("utf-8")
    if not isinstance(passphrase, (bytes, bytearray)) or not passphrase:
        raise WWPakFormatError("Passphrase non valida")
    if not isinstance(salt, (bytes, bytearray)) or len(salt) < 8:
        raise WWPakFormatError("Salt non valido")
    kdf = Scrypt(salt=bytes(salt), length=KEY_SIZE, n=n, r=r, p=p)
    return kdf.derive(bytes(passphrase))


def _keystream(mask: bytes, length: int) -> bytes:
    # Keystream deterministico HMAC-SHA256, usato solo per offuscamento locale.
    if not isinstance(mask, (bytes, bytearray)) or len(mask) < 16:
        raise WWPakFormatError("Maschera di offuscamento non valida")
    mask = bytes(mask)
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hmac.new(
            mask,
            _OBFUSCATION_CONTEXT + counter.to_bytes(4, "big"),
            hashlib.sha256,
        ).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def _permute(data: bytes, mask: bytes, *, reverse: bool = False) -> bytes:
    # Permutazione reversibile dipendente dalla maschera (non crittografica).
    n = len(data)
    idx = list(range(n))
    # Fisher-Yates con PRNG HMAC deterministico.
    seed = 0
    for i in range(n - 1, 0, -1):
        digest = hmac.new(
            mask,
            b"perm" + i.to_bytes(2, "big") + seed.to_bytes(4, "big"),
            hashlib.sha256,
        ).digest()
        j = int.from_bytes(digest[:8], "big") % (i + 1)
        idx[i], idx[j] = idx[j], idx[i]
        seed += 1
    out = bytearray(n)
    if reverse:
        for src, dst in enumerate(idx):
            out[src] = data[dst]
    else:
        for src, dst in enumerate(idx):
            out[dst] = data[src]
    return bytes(out)


def obfuscate_key(key: bytes, *, mask: bytes) -> bytes:
    """Offusca una chiave (reversibile, NON cifratura robusta)."""
    key = normalize_key(key)
    xored = bytes(a ^ b for a, b in zip(key, _keystream(mask, len(key))))
    return _permute(xored, mask, reverse=False)


def deobfuscate_key(obfuscated: bytes, *, mask: bytes) -> bytes:
    """Recupera la chiave offuscata incorporata nel programma."""
    if not isinstance(obfuscated, (bytes, bytearray)) or len(obfuscated) != KEY_SIZE:
        raise WWPakFormatError("Blob chiave offuscata non valido")
    unpermuted = _permute(bytes(obfuscated), mask, reverse=True)
    key = bytes(a ^ b for a, b in zip(unpermuted, _keystream(mask, len(unpermuted))))
    return normalize_key(key)


class KeyProvider:
    """Fornisce la chiave AES-256 al reader/packer.

    ``raw_key`` ha priorita' (utile per test/tooling). In alternativa il
    chiamante passa una chiave offuscata incorporata nel programma e la maschera.
    """

    def __init__(
        self,
        *,
        raw_key: Optional[bytes] = None,
        obfuscated_key: Optional[bytes] = None,
        mask: Optional[bytes] = None,
        passphrase: Optional[str | bytes] = None,
        salt: Optional[bytes] = None,
    ):
        self._raw_key = bytes(raw_key) if raw_key is not None else None
        self._obfuscated_key = bytes(obfuscated_key) if obfuscated_key is not None else None
        self._mask = bytes(mask) if mask is not None else None
        self._passphrase = passphrase
        self._salt = bytes(salt) if salt is not None else None

    def resolve(self, *, salt: Optional[bytes] = None) -> bytes:
        if self._raw_key is not None:
            return normalize_key(self._raw_key)
        if self._passphrase is not None:
            actual_salt = salt if salt is not None else self._salt
            if actual_salt is None:
                raise WWPakFormatError("Serve un salt per derivare la chiave dalla passphrase")
            return derive_key_from_passphrase(self._passphrase, salt=actual_salt)
        if self._obfuscated_key is not None and self._mask is not None:
            return deobfuscate_key(self._obfuscated_key, mask=self._mask)
        raise WWPakFormatError(
            "Nessuna chiave disponibile: fornire raw_key, passphrase o chiave offuscata+maschera"
        )


def encrypt_bytes(key: bytes, plaintext: bytes, *, aad: bytes, nonce: Optional[bytes] = None) -> tuple[bytes, bytes]:
    key = normalize_key(key)
    if not isinstance(plaintext, (bytes, bytearray)):
        raise WWPakFormatError("Il payload da cifrare deve essere bytes")
    if not isinstance(aad, (bytes, bytearray)):
        raise WWPakFormatError("AAD non valido")
    nonce = generate_nonce() if nonce is None else bytes(nonce)
    if len(nonce) != NONCE_SIZE:
        raise WWPakFormatError("Nonce non valido")
    ciphertext = AESGCM(key).encrypt(nonce, bytes(plaintext), bytes(aad))
    return nonce, ciphertext


def decrypt_bytes(key: bytes, nonce: bytes, ciphertext: bytes, *, aad: bytes) -> bytes:
    key = normalize_key(key)
    if not isinstance(nonce, (bytes, bytearray)) or len(nonce) != NONCE_SIZE:
        raise WWPakCorruptError("Nonce mancante o non valido")
    if not isinstance(ciphertext, (bytes, bytearray)):
        raise WWPakCorruptError("Ciphertext non valido")
    try:
        return AESGCM(key).decrypt(bytes(nonce), bytes(ciphertext), bytes(aad))
    except Exception as exc:
        # cryptography solleva InvalidTag (sottoclasse di Exception) per
        # chiave/AAD/nonce/ciphertext errati; non distinguiamo volutamente.
        raise WWPakAuthenticationError(
            "Decifratura fallita: chiave errata oppure archivio danneggiato"
        ) from exc

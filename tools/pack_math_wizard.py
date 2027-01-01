"""Tool di sviluppo: crea il primo archivio .wwpak di Math Wizard.

Non modifica i file sorgente né i workflow di build: produce unarchivio
cifrato contenente le cartelle di risorse attualmente usate dal gioco
(``graphics``, ``data``, ``fonts``, ``music``), con nomi logici identici ai
percorsi relativi che il gioco richiedeva prima del Resource Manager.

Esempio:
    .venv\\Scripts\\python.exe tools/pack_math_wizard.py
    .venv\\Scripts\\python.exe tools/pack_math_wizard.py --output build/math_wizard.wwpak --key-hex <64hex>
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from resource_manager import env_key_provider
from wwpak import WWPakWriter

RESOURCE_DIRS = ("graphics", "data", "fonts", "music")


def pack_all(*, output: Path, key=None, passphrase=None, compression: str = "zlib") -> dict:
    """Crea un unico .wwpak condiviso con tutte le risorse attuali."""
    writer = WWPakWriter(key=key, passphrase=passphrase, compression=compression)
    for folder in RESOURCE_DIRS:
        source = ROOT / folder
        if not source.is_dir():
            raise FileNotFoundError(f"Cartella risorse mancante: {source}")
        writer.add_directory(source, prefix=folder)
    writer.write(output)
    return writer.header_info() if hasattr(writer, "header_info") else {"entries": len(writer.entries)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Crea il primo .wwpak di Math Wizard (tool di sviluppo)")
    parser.add_argument("--output", default=str(ROOT / "build" / "math_wizard.wwpak"))
    parser.add_argument("--key-hex", default=None, help="Chiave AES-256 in hex; default: WWPAK_KEY_HEX o chiave dev incorporata")
    parser.add_argument("--passphrase", default=None, help="Deriva la chiave con scrypt invece di usare una chiave raw")
    parser.add_argument("--no-compress", action="store_true")
    args = parser.parse_args(argv)

    key = None
    if args.passphrase is None and args.key_hex is None:
        provider = env_key_provider()
        key = provider.resolve()
    elif args.key_hex is not None:
        key = bytes.fromhex(args.key_hex.strip().removeprefix("hex:"))
        if len(key) != 32:
            parser.error("La chiave deve essere di 32 byte (64 caratteri hex)")

    out = Path(args.output)
    result = pack_all(
        output=out,
        key=key,
        passphrase=args.passphrase,
        compression="none" if args.no_compress else "zlib",
    )
    print(f"Creato {out} ({result['entries']} risorse, {out.stat().st_size} byte)")
    print("Per usarlo: .venv\\Scripts\\python.exe -m pytest -q tests/test_resource_manager.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# Formato archivio WWPAK (v1)

`.wwpak` è il formato archivio proprietario progettato per le risorse di
**School Wizard** (immagini, musica, effetti sonori, font, JSON e dati
generici). Questa specifica descrive la versione 1, implementata nei moduli
indipendenti `wwpak/` senza integrazione nel gioco e senza conversione degli
asset esistenti.

## Obiettivi e garanzie

- **Compressione** delle singole risorse (`zlib`, livello 9; disattivabile).
- **Cifratura AES-256-GCM** con nonce casuale a 12 byte per ogni oggetto.
- **Integrità/autenticità**: tag GCM + hash SHA-256 del contenuto in chiaro +
  AAD che lega ogni blob al percorso logico e ai metadati.
- **Versionamento** del formato (campo `version` + `format_version` nell'header).
- **Lettura selettiva**: si decifra l'indice una volta e poi solo il blob della
  risorsa richiesta; non è richiesta l'estrazione dell'intero archivio.
- **Nessuna estrazione permanente in chiaro**: le risorse restano nell'archivio
  cifrato; in memoria vengono usati `bytes`/`BytesIO`. Un file temporaneo
  opzionale (`temporary_file`) viene rimosso all'uscita dal context manager.
- **Protezione ragionevole contro accesso casuale e strumenti comuni**, **non**
  impossibilità di estrazione: chi ha accesso al codice o alla memoria del
  processo può recuperare la chiave.

## Layout binario

Tutti gli interi sono **big-endian** (network byte order).

| Offset | Size | Campo | Note |
| ---: | ---: | --- | --- |
| 0 | 6 | Magic | `b"WWPAK\0"` |
| 6 | 2 | `version` | `uint16`, attualmente `1` |
| 8 | 2 | `flags` | `uint16`, deve essere `0` in v1 |
| 10 | 4 | `header_len` | `uint32`, lunghezza dell'header JSON (max 1 MiB) |
| 14 | 8 | `index_cipher_len` | `uint64`, lunghezza dell'indice cifrato |
| 22 | 8 | `data_len` | `uint64`, lunghezza della data section |
| 30 | 16 | `salt` | salt casuale per derivazione passphrase (scrypt) |
| 46 | 2 | `reserved` | `uint16`, deve essere `0` |
| 48 | `header_len` | Header JSON | UTF-8 compatto, **non cifrato**, usato come AAD |
| `48 + header_len` | `index_cipher_len` | Indice cifrato | `AES-256-GCM` |
| ... | `data_len` | Data section | concatenazione dei blob cifrati |

Dimensione totale attesa:
`48 + header_len + index_cipher_len + data_len`.

### Header JSON (in chiaro)

```json
{
  "format": "WWPAK",
  "format_version": 1,
  "cipher": "AES-256-GCM",
  "compression": "zlib",
  "kdf": "scrypt",
  "kdf_params": {"n": 16384, "r": 8, "p": 1, "salt_len": 16},
  "created_utc": "2027-01-01T12:00:00+00:00",
  "entry_count": 4,
  "index_nonce": "<24 hex chars>",
  "index_size_plain": 512,
  "index_size_cipher": 528,
  "data_size": 2048
}
```

- `kdf` è `"scrypt"` se l'archivio è stato creato con passphrase, `"none"` se
  creato con chiave raw a 32 byte (`kdf_params: null`).
- `index_size_cipher = index_size_plain + 16` (tag GCM); il nonce dell'indice
  è in `index_nonce`, quindi l'indice cifrato contiene **solo** il
  ciphertext+tag (nessun prefisso nonce).
- L'header JSON è serializzato con chiavi ordinate, separatori compatti e
  `ensure_ascii=False`, quindi è deterministico e viene autenticato come AAD.

### Indice cifrato

Decifrando l'indice con la chiave, `index_nonce` e AAD
`b"WWPAK1:INDEX:" + header_bytes` si ottiene:

```json
{
  "entries": {
    "graphics/backgrounds/arena.png": {
      "offset": 0,
      "size_plain": 184320,
      "size_stored": 56241,
      "sha256": "<64 hex chars>",
      "nonce": "<24 hex chars>",
      "compression": "zlib",
      "kind": "image"
    }
  }
}
```

| Campo | Significato |
| --- | --- |
| `offset` | offset **relativo all'inizio della data section** |
| `size_plain` | dimensione del contenuto in chiaro (prima della compressione) |
| `size_stored` | dimensione del blob `nonce (12) + ciphertext + tag (16)` |
| `sha256` | SHA-256 del contenuto in chiaro |
| `nonce` | nonce GCM a 12 byte, esadecimale |
| `compression` | `"zlib"` oppure `"none"` |
| `kind` | `"image"`, `"audio"`, `"font"`, `"json"`, `"text"`, `"binary"` (derivato dall'estensione, usato solo come metadato) |

### Data section (blob per singola risorsa)

Ogni blob è:

```text
nonce (12 byte) || AES-256-GCM(key, nonce, compress(contenuto), AAD_entry)
```

dove `AAD_entry` è:

```text
b"WWPAK1:ENTRY:" + JSON compatto ordinato di
{name, offset, size_plain, size_stored, sha256, compression, kind}
```

L'AAD impedisce di spostare, rinominare o alterare i metadati di un blob
senza invalidare l'autenticazione. Alla decifratura il reader verifica
nell'ordine: tag GCM, decompressione, `len(plain) == size_plain`,
`sha256(plain) == sha256`.

## Nomi e percorsi interni

I percorsi logici usano sempre separatori `/` e sono normalizzati da
`normalize_resource_name()`:

- accettati: `graphics/arena.png`, `.\data\config.json` → `data/config.json`;
- rifiutati: percorsi assoluti (`/x.png`, `C:/x.png`), segmenti `..`
  (path traversal), `:` nei segmenti, caratteri di controllo, nomi vuoti.

L'ordine delle entry nell'archivio è deterministico (nomi ordinati).
`MAX_ENTRIES = 200_000`, `MAX_HEADER_LEN = 1 MiB`.

## Gestione della chiave

La chiave AES-256 (32 byte) **non viene salvata in un file di configurazione
esterno**. `wwpak/crypto.py` supporta tre modalità tramite `KeyProvider`:

1. **`raw_key`** — chiave a 32 byte passata a runtime (test / tooling
   controllato).
2. **`passphrase` + `salt`** — derivazione `scrypt` (`n=2^14`, `r=8`, `p=1`;
   salt nell'header). Utile per archivi creati da CLI.
3. **`obfuscated_key` + `mask`** — chiave offuscata da incorporare nel
   programma: XOR con un keystream deterministico HMAC-SHA256 dipendente dalla
   maschera, seguito da una permutazione Fisher-Yates reversibile
   (`obfuscate_key` / `deobfuscate_key`).

### Limiti di sicurezza

L'offuscamento incorporato **non è cifratura robusta**: è una barriera contro
l'accesso casuale e contro strumenti comuni di ispezione (es. ricerca di
stringhe o unpack generico). Chiunque controlli il binario, il codice sorgente
o la memoria del processo può ricostruire maschera e chiave. Una protezione
più forte richiederebbe materiale chiave esterno all'app (es. keystore di
sistema), che è una decisione separata non presa in questa fase.

Non dichiarare le risorse «impossibili da estrarre».

## Gestione degli errori

Eccezioni in `wwpak/errors.py` (gerarchia sotto `WWPakError`):

| Eccezione | Causa |
| --- | --- |
| `WWPakFormatError` | magic non valido, header JSON malformato, chiave/nome non validi |
| `WWPakUnsupportedVersionError` | `version`, `flags`, cipher o compressione non supportati |
| `WWPakCorruptError` | file troncato, campi fuori limiti, indice o blob incompleti |
| `WWPakIntegrityError` | dimensione o hash SHA-256 del plaintext non corrispondenti |
| `WWPakAuthenticationError` | tag AES-GCM non valido (chiave errata o dati alterati) |
| `WWPakNotFoundError` | percorso logico assente dall'indice (anche `KeyError`) |

Nota: con AES-GCM una modifica dei dati cifrati e una chiave errata producono
lo stesso errore di autenticazione; il formato non tenta di distinguerli.

## Dipendenza `cryptography`

- L'implementazione usa **`cryptography`** (verificata con `46.0.6` su Python
  `3.13.13`, lo stesso Python dei workflow di build; PyInstaller `6.15.0`
  include hook built-in per `cryptography`, da ricontrollare in una build reale
  al momento dell'integrazione).
- È l'unica dipendenza aggiunta, necessaria per AES-256-GCM e scrypt nella
  libreria standard non sono disponibili. Installazione locale per i test:
  `.venv\Scripts\python.exe -m pip install cryptography`.
- Non sono stati modificati workflow, build, installer né file di requisiti.

## Caricamento in Pygame

Comportamento **verificato** con `pygame 2.6.1` / SDL `2.28.4` / Python
`3.13.13` (driver `dummy`) in `tests/test_wwpak.py`:

| Tipo di risorsa | API verificata | Esito |
| --- | --- | --- |
| Immagini | `pygame.image.load(BytesIO(data), namehint)` | ✅ in memoria |
| Font | `pygame.font.Font(BytesIO(data), size)` | ✅ in memoria |
| Effetti sonori codificati | `pygame.mixer.Sound(file=BytesIO(data))` | ✅ in memoria |
| Musica | `pygame.mixer.music.load(BytesIO(data), namehint=...)` | ✅ in memoria |
| Effetti sonori (errato) | `pygame.mixer.Sound(buffer=bytes_codificati)` | ❌ `buffer` attende campioni raw, non file codificato |

Gli helper in `wwpak/pygame_loader.py` (`load_image`, `load_font`,
`load_sound`, `load_music`) non importano `pygame` a livello di modulo e
ritornano oggetti costruiti dai dati decifrati in memoria.

`play_music_via_tempfile()` è un fallback per backend che non accettino
stream in memoria: scrive un file temporaneo con `temporary_file()` e lo
rimuove all'uscita dal context. Su Windows un file aperto da SDL non può
essere cancellato finché la musica non viene fermata/scaricata; per questo il
percorso preferito resta `load_music()` da memoria.

## Esempi di utilizzo

```python
from wwpak import WWPakWriter, WWPakReader, build_archive
from wwpak.crypto import generate_key, obfuscate_key, KeyProvider

key = generate_key()  # 32 byte
build_archive("assets/", "assets.wwpak", key=key)

# oppure costruzione esplicita
writer = WWPakWriter(key=key)
writer.add_directory("assets/", prefix="game")
writer.add_bytes("data/extra.json", b'{"ok":true}', kind="json")
writer.write("assets.wwpak")

with WWPakReader("assets.wwpak", key=key) as pak:
    print(pak.list_names())
    cfg = pak.read_bytes("game/data/config.json")     # singola risorsa
    bio = pak.open_bytes_io("game/graphics/logo.png") # nessun file su disco

# chiave offuscata incorporata
mask = b"..."  # 16+ byte nel programma
obf = obfuscate_key(key, mask=mask)
with WWPakReader("assets.wwpak", key_provider=KeyProvider(obfuscated_key=obf, mask=mask)) as pak:
    ...
```

```python
from wwpak.pygame_loader import load_image, load_font, load_sound, load_music

with WWPakReader("assets.wwpak", key=key) as pak:
    image = load_image(pak, "game/graphics/logo.png")
    font  = load_font(pak, "game/fonts/DynaPuff.ttf", 24)
    sound = load_sound(pak, "game/music/hit.mp3")
    load_music(pak, "game/music/background.mp3")
```

```powershell
# CLI packer
.venv\Scripts\python.exe -m wwpak.packer assets assets.wwpak --generate-key
.venv\Scripts\python.exe -m wwpak.packer assets assets.wwpak --key-hex <64 hex>
.venv\Scripts\python.exe -m wwpak.packer assets assets.wwpak --passphrase "..."
```

## Integrazione nel gioco: Resource Manager

`resource_manager.py` è l'interfaccia centralizzata usata da `math-wizard.py`:
nessun chiamante di runtime apre più direttamente `graphics/`, `fonts/`,
`music/` o `data/`. Le richieste usano **nomi logici** identici ai vecchi
percorsi relativi, risolti nell'ordine:

1. archivi specifici del mondo attivo (`add_world_archive` + `set_world`);
2. archivi condivisi (`add_shared_archive`);
3. fallback ai file fisici in chiaro (`allow_plain_fallback=True`, solo in
   sviluppo/test, limitato ai prefissi `graphics`, `data`, `fonts`, `music`).

API principali: `image`, `font`, `sound`, `music`, `json`, `bytes`, `exists`,
`list_names`, `add_archive`/`add_shared_archive`/`add_world_archive`,
`set_world`, `release`, `release_prefix`, `release_world`, `clear_cache`,
`close`, `archives` e `stats`. Le risorse caricate sono memorizzate in cache
per tipo/nome/parametri; `json` restituisce copie per evitare aliasing sui
dati mutati dal gioco (es. `LEVELS`).

### Chiave in sviluppo/test

- `WWPAK_KEY_HEX` (variabile d'ambiente, **non** un file di configurazione):
  chiave raw a 32 byte usata dal tool `tools/pack_math_wizard.py` e dal reader.
- In assenza della variabile, `development_key_provider()` usa una chiave di
  sviluppo **incorporata offuscata** in `resource_manager.py`
  (`obfuscate_key` con maschera): serve solo per verificare il formato in
  locale ed è chiaramente marcata come **non sicura per la produzione**.
- La produzione richiederà una decisione separata (iniezione a build o
  keystore di sistema); PyInstaller non è stato modificato in questa fase.

### Tool di sviluppo

```powershell
.venv\Scripts\python.exe tools/pack_math_wizard.py   # genera build/math_wizard.wwpak (62 risorse)
.venv\Scripts\python.exe tools/verify_wwpak.py       # confronto chiaro vs cifrato
```

## Test

`.venv\Scripts\python.exe -m pytest -q tests/test_wwpak.py` copre:
creazione/lettura di singola risorsa, round-trip JSON/binari vuoti,
passphrase/scrypt, chiave offuscata, chiave errata, indice e dati manomessi,
archivio troncato, magic/versione non validi, duplicati, pulizia del file
temporaneo e caricamento Pygame da memoria.

Stato attuale: `151 passed` sull'intera suite (137 preesistenti + 14 WWPAK).

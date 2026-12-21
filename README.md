# c64esp32televideo

Televideo RAI sul Commodore 64 usando una ESP32 sulla cartuccia
[`c64esp32cart`](https://github.com/matt199394/c64esp32cart).

La strada principale è il **firmware dedicato `esp32Televideo`**: l'ESP32
scarica direttamente da RAI il PNG della pagina, lo decodifica con un OCR
deterministico 40x25, e invia al C64 screen codes + color RAM + data/ora.
**Non servono PC né SD**: il PRG C64 (`televideo.prg`) è incorporato nel
firmware dell'ESP32.

| Menu | Pagina 100 — INDICE GENERALE |
|---|---|
| ![menu](docs/vice_menu.png) | ![pagina 100](docs/vice_page_100.png) |
| **Pagina 101 — ULTIM'ORA** | **Pagina 401 — ALMANACCO** |
| ![pagina 101](docs/vice_page_101.png) | ![pagina 401](docs/vice_page_401.png) |

*(screenshot catturati con VICE eseguendo `c64/televideo_mock.prg`, che
include 12 pagine e un orario simulato)*

## Caratteristiche

- Download HTTPS diretto da `www.rainews.it` con **TLS verificato** (CA root
  DigiCert Global Root G2 in `esp32Televideo/rai_ca.h`).
- **NTP** con timezone italiana (`CET-1CEST,...`) per data/ora locale.
- Decodifica PNG **in streaming** (tinfl dalla ROM ESP32 + unfilter a bande) e
  OCR 40x25 con 82 template (`esp32Televideo/televideo_font.h`).
- Pulizia pagina (`clean_page`): intestazione `PAGINA nnn`, separatore, testo
  interpretabile; riquadri resi con reverse video.
- **Data e ora** in alto a destra (`Ve 18 dic 23:08:59`), orologio del C64
  tenuto dal TOD di CIA2, `:` lampeggianti ogni secondo.
- **Titolo grande** in cima alla pagina (righe 1-2, lettere 16x16 gialle
  generate dal charset 8x8 in RAM a `$3800`).
- Firmware autonomo: il bootstrap EPROM chiede all'ESP32 i comandi
  `112/51/53/60` e riceve il PRG incorporato; nessuna SD, nessun PC.

## Hardware

- Cartuccia **c64esp32cart** (ESP32 + EEPROM 27C512 con bootstrap 8K a
  `$8000`) su Commodore 64 PAL.
- La EPROM va programmata con `c64/bootstrap.asm` (vedi sotto) oppure si può
  provare il bootstrap da SD2IEC con `c64/boot_sd.prg`.
- La C64 deve avere la BASIC attiva per il caricamento iniziale del PRG
  (SYS 2061); il Televideo poi usa screen RAM/color RAM standard.

## Struttura del repository

```
.
├── esp32Televideo/      sketch Arduino dedicato (firmware ESP32)
│   ├── esp32Televideo.ino
│   ├── tv_core.cpp/.h   OCR + clean_page + conversione C64
│   ├── televideo_font.h template OCR
│   ├── tv_prg.h         televideo.prg incorporato
│   ├── rai_ca.h         CA root DigiCert Global Root G2
│   ├── miniz.h          header ROM Espressif (tinfl, Apache-2.0)
│   ├── make_assets.py   rigenera televideo_font.h e tv_prg.h
│   └── secrets.example.h
├── c64/                 lato C64
│   ├── televideo.asm/.prg  client Televideo (menu, pagine, titolo, ora)
│   ├── televideo_mock.*    versione mock per VICE
│   ├── bootstrap.asm       bootstrap 8K per EPROM 27C512
│   ├── bootstrap_sd.asm/.prg  bootstrap avviabile da SD2IEC
│   ├── boot_loader.inc, boot_menu.inc
├── tools/               script utili (menu EPROM, immagine 27C512)
├── c64_petscii_preview/ anteprima PETSCII solo testo per VICE
├── teletext_ocr.py      OCR PNG -> 40x25 (versione Python di riferimento)
├── teletext_font.py     template OCR Python
├── televideo_tty.py     viewer curses per terminale
├── televideo_server.py  gateway HTTP LAN (formato TTX1, uso con gateway PC)
├── AGENTS.md            diario di sviluppo
└── requirements.txt
```

## Build e flash

### 1. Configurare il WiFi

```bash
cd esp32Televideo
cp secrets.example.h secrets.h
# modificare ssid / password in secrets.h
```

`secrets.h` è in `.gitignore` e non va committato.

### 2. Compilare e caricare il firmware ESP32

```bash
arduino-cli compile --fqbn esp32:esp32:mhetesp32minikit esp32Televideo
arduino-cli upload  -p /dev/ttyACM0 --fqbn esp32:esp32:mhetesp32minikit esp32Televideo
```

Al boot il log seriale (115200 baud) mostra:

```
=== esp32Televideo (RAI Televideo diretto) ===
PRG incorporato: 4240 byte, entry $080D
WiFi OK, IP 192.168.1.214
NTP OK: 23:08:59
EXROM basso: attendo il bootstrap (comando 112)
```

### 3. Ricompilare il PRG C64 e gli asset (solo se modificati)

Il PRG incorporato nel firmware è generato da `c64/televideo.asm`:

```bash
cd c64
acme televideo.asm          # -> c64/televideo.prg
acme -DMOCK=1 televideo.asm # -> c64/televideo_mock.prg (per VICE)
cd ../esp32Televideo
python3 make_assets.py      # rigenera televideo_font.h e tv_prg.h
```

Poi ricompilare e riflashare il firmware.

### 4. Bootstrap EPROM 27C512 (o SD2IEC)

```bash
cd c64
acme bootstrap.asm          # -> c64esp8kBOOT.bin (8K)
acme bootstrap_sd.asm       # -> boot_sd.prg (per SD2IEC)
cd ..
./tools/make_eprom_image.sh all c64/c64esp8kBOOT.bin
# -> W27C512_c64esp8kBOOT.bin (64K, 8K replicati in tutti i banchi)
```

Il menu del bootstrap chiede `1` o `2`: con il firmware `esp32Televideo`
entrambe le scelte caricano il PRG Televideo incorporato.

## Uso

Menu:

| Tasto | Azione |
|---|---|
| Su/Giù | seleziona pagina |
| Invio | apri la pagina |
| Q | esci / reset C64 |

Pagina:

| Tasto | Azione |
|---|---|
| Su/Giù | pagina precedente / successiva nell'elenco |
| Sx/Dx (o F3/F5, `.`/`,`) | sottopagina successiva / precedente |
| cifre `0`..`9` + Invio | vai a pagina (1..999) |
| Delete | cancella una cifra |
| R | ricarica la pagina (aggiorna anche data/ora da NTP) |
| F1 | torna al menu |
| Q | esci / reset C64 |

Pagine nel menu: 100, 101, 102, 103, 120, 121, 130, 140, 150, 160, 200, 401.

### Layout della pagina

```
riga  0: PAGINA nnn 1/3      Ve 18 dic 23:08:59
riga  1:          ULTIM'ORA            <- titolo grande 16x16 (giallo)
riga  2:          (seconda metà titolo)
riga  3: ────────────────────────────── (separatore ciano)
righe 4-22: testo della pagina (fino a 19 righe)
riga 23: barra help
riga 24: barra stato (pagina, indice, input)
```

- **Sottopagine**: per le pagine con piu' sottopagine (es. 100 con 11,
  102 con 3) l'ESP32 scarica l'elenco dall'API RAI e il C64 mostra
  l'indicatore `n/m` in riga 0 dopo `PAGINA nnn`; Sx/Dx cambiano
  sottopagina (ciclico) e la richiesta successiva scarica il PNG corretto.
- **Data/ora**: l'ESP32 invia ora BCD (12h+PM) e data ASCII; il C64 scrive
  l'ora nel TOD di CIA2 (`$DD08-$DD0B`, 50 Hz) e la legge da lì ogni
  secondo. La data viene aggiornata a ogni caricamento pagina.
- **Titolo grande**: mappa per le 12 pagine del menu (`INDICE GENERALE`,
  `ULTIM'ORA`, `24 ORE`, `PRIMA`, `POLITICA`, `CRONACA`, `ECONOMIA`,
  `DALL'ITALIA`, `DAL MONDO`, `CULTURE`, `SPORT`, `ALMANACCO`). Per pagine
  fuori elenco resta solo `PAGINA nnn`.

## Protocollo C64 <-> ESP32

### Comando 120 (pagina Televideo)

1. C64 invia `120`, poi `page_lo`, `page_hi`, `sub` (indice sottopagina
   0-based) con flow control D7 su `$DF00`.
2. ESP32 scarica l'elenco sottopagine RAI (una volta, poi cache in RAM) e il
   PNG `https://www.rainews.it/tlvd/images/nazionale/16_9_page-<pagina>.png`
   (prima sottopagina) oppure `...-<pagina>.<valoreAPI+1>.png`, esegue OCR
   e invia un blocco a `$A000`:

| Offset | Dimensione | Contenuto |
|---|---|---|
| `$A000` | 1000 | screen codes |
| `$A3E8` | 1000 | color RAM (codici C64) |
| `$A7D0` | 1 | colore sfondo globale (`$D021`) |
| `$A7D1` | 4 | TOD CIA2: ore 12h BCD+PM, min, sec, decimi |
| `$A7D5` | 9 | data ASCII `"Ve 18 dic"` |
| `$A7DE` | 1 | indice sottopagina corrente (`0..count-1`) |
| `$A7DF` | 1 | numero sottopagine della pagina (`>=1`) |
| `$A7E0` | 1 | flags: bit0 = ora valida, bit1 = data valida |

Lunghezza totale 2020 byte (`$07E4`, header `E4 07 00 A0`). Il PRG accetta
anche blocchi vecchi da 2001, 2005 e 2014 byte (senza sottopagine/data/ora).

In caso di errore l'ESP32 invia comunque una schermata di errore.

### Comandi bootstrap usati da `esp32Televideo`

- `112` → EXROM alto (EPROM via, `$8000-$9FFF` torna RAM), risponde blocco zero;
- `51` → riceve nome file (ignorato);
- `53` → invia il PRG incorporato: header len + load address `$0801` + bytes;
- `60` → entry point in 2 byte a `$0339` (`$080D`).

### Formato gateway `TTX1` (opzionale, per `televideo_server.py`)

Header 12 byte little-endian: `"TTX1"`, pagina uint16, sottopagina uint16,
cols=40, rows=25, flags, region_len, region name; poi 1000 ASCII, 1000 fg C64,
1000 bg C64. Usato dal gateway sul PC (firmware `c64esp32Cart`), non dal
firmware dedicato.

## Tool PC (opzionali)

```bash
pip install -r requirements.txt

python3 televideo_tty.py          # viewer curses per terminale
python3 televideo_server.py --port 8080   # gateway HTTP LAN (TTX1)
```

`c64_petscii_preview/` contiene una versione C64 solo testo per VICE con 6
pagine incorporate (vedi relativo README).

## Note e limiti noti

- L'API/immagini RAI non sono documentate ufficialmente e possono cambiare.
- Il decoder PNG gestisce solo 644x400 RGB8 8-bit non interlacciato; pagine
  con banner diversi danno schermata di errore.
- La verifica TLS richiede l'orario NTP sincronizzato; senza rete NTP il
  download fallisce con errore TLS nel log seriale.
- Il titolo grande è disponibile per le 12 pagine mappate; la data viene
  aggiornata al caricamento pagina (non a mezzanotte senza ricaricare).
- `miniz.h` è l'header della ROM Espressif (Apache-2.0) per `tinfl_decompress`.

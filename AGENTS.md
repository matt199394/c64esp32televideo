# AGENTS.md — Progetto Televideo RAI web → C64

Diario/riepilogo del lavoro svolto. Stato al 2026-12-17.

## Obiettivo

Mostrare il Televideo RAI sul Commodore 64 usando la cartuccia
`c64esp32cart` (ESP32 + EEPROM bootstrap 8K + 27C512), partendo dal sito
RaiNews e arrivando a una schermata C64 40x25 in modalità testo/PETSCII.

Sono state sviluppate due strade:

1. **Gateway sul PC** (funzionante e testato su hardware reale):
   PC scarica RAI + OCR → ESP32 scarica dal PC via LAN → C64.
2. **ESP32 dedicata** (sketch separato, compilato e testato lato host, non
   ancora flashata): ESP32 scarica direttamente da RAI, decodifica PNG, OCR
   e manda al C64; PRG C64 incorporato per il bootstrap, niente PC né SD.

---

## Scoperte sull'API RAI

Endpoint usati dal sito RaiNews (non documentati ufficialmente):

- `GET https://www.rainews.it/atomatic/televideo-service/api/televideo/list`
  → elenco regioni (`nazionale`, `toscana`, ...).
- `GET .../api/televideo/<regione>/list`
  → elenco pagine + sottopagine.
- `GET .../api/televideo/<regione>/<pagina>/<sottopagina>`
  → `subPage` con `imagePath`, `title`, `body`.

**Attenzione:** solo poche pagine hanno `body` in JSON. Per la maggior parte
delle pagine l'API restituisce solo `imagePath`, cioè un PNG 644x400 con la
pagina Televideo già renderizzata (testo + colori + riquadri).

Immagine diretta per le pagine principali:

```
https://www.rainews.it/tlvd/images/nazionale/16_9_page-<pagina>.png
```

Il PNG è 644x400, RGB 8 bit, non interlacciato (circa 20–40 KB).

---

## OCR / decodifica PNG → 40x25

La griglia Televideo è 40 colonne x 25 righe; ogni cella è 16x16 pixel
(larghezza cella `644/40 = 16.1`).

Pipeline (implementata sia in Python sia in C++ portabile):

1. campionamento bilineare di ogni cella in una griglia 16x16 RGB;
2. quantizzazione sulla palette a 8 colori:
   `0 nero, 1 blu, 2 rosso, 3 magenta, 4 verde, 5 ciano, 6 giallo, 7 bianco`
   (indice = bit RGB: blu=1, rosso=2, verde=4);
3. scelta colore sfondo (più frequente) e primo piano (secondo più frequente);
4. maschera binaria 16x16 del primo piano (16 righe di 16 bit);
5. classificazione con template in `teletext_font.py` / `televideo_font.h`
   (82 varianti per 75 caratteri), distanza di Hamming, match esatto e poi
   fallback con shift ±1 px;
6. rilevamento righe doppie (titoli): accoppiamento righe consecutive,
   compressione verticale (offset 0/1), confronto con i template;
7. blocchi grafici non riconosciuti → caratteri blocco Unicode.

Colori mappati poi in codici C64:

```
DECODER_TO_C64 = [0, 6, 2, 4, 5, 3, 7, 1]
# decoder: nero, blu, rosso, magenta, verde, ciano, giallo, bianco
# C64:     0 nero, 1 bianco, 2 rosso, 3 ciano, 4 viola, 5 verde, 6 blu, 7 giallo
```

### Pulizia pagina (`clean_page`)

Su richiesta, prima della visualizzazione:

- eliminate le prime 5 righe (testata/loghi/titoli grafici) e l'ultima;
- eliminata l'area footer (barre grafiche, URL, promozioni);
- eliminate le righe senza testo alfanumerico (separatori/barre);
- i blocchi grafici residui vengono rimossi (le celle di sfondo colorato
  vengono mantenute);
- aggiunta intestazione `PAGINA nnn` (giallo) + riga separatrice `─` (ciano).

Risultato: 25 righe con numero pagina e testo interpretabile.

---

## Struttura progetti

### `/home/matteo/lavoro/esp32televideo/`

- `info.md` — note iniziali sull'API (domanda a ChatGPT).
- `teletext_ocr.py` — OCR Python PNG → griglia 40x25, righe doppie,
  `clean_page()`, `page_to_text()`.
- `teletext_font.py` — 82 template 16x16 (hex) generati dalle pagine campione.
- `televideo_tty.py` — viewer terminale curses con navigazione pagine,
  sottopagine, regioni, auto-refresh 60 s, dump, immagine locale, mock.
- `televideo_server.py` — gateway HTTP LAN per ESP32:
  - `/televideo/ping`
  - `/televideo/list`
  - `/televideo/<regione>/list`
  - `/televideo/<regione>/<pagina>[/<sub>]`
  - formati: `ttx1` (binario), `txt`, `json`; `?refresh=1`
  - cache breve (10 s pagine, 60 s liste)
- `README.md`, `requirements.txt`
- `AGENTS.md` — questo file.
- `c64_petscii_preview/` — versione C64 standalone per VICE con 6 pagine
  decodificate e ripulite (100, 101, 102, 103, 200, 401), solo testo/PETSCII.
  - `make_petscii_pages.py`, `televideo_petscii.asm`, `build.sh`,
    `pages_data.inc`, `pages/`, `preview/`, `build/televideo_petscii.prg`.

### `/home/matteo/lavoro/c64esp32cart/`

Modifiche/nuovi file:

- `c64esp32Cart/c64esp32Cart.ino` — firmware gateway con nuovo **comando 120**:
  - il C64 invia `120`, `page_lo`, `page_hi` (flow control D7 su `$DF00`);
  - l'ESP32 fa `GET http://<televideoHost>:<televideoPort>/televideo/nazionale/<pagina>/0?format=ttx1`;
  - converte la pagina in screen codes + color RAM;
  - invia blocco **2001 byte** a `$A000`:
    1000 screen codes + 1000 color RAM + 1 byte bg globale a `$A7D0`.
- `c64esp32Cart/secrets.example.h` — aggiunti `televideoHost`, `televideoPort`.
- `c64esp32Cart/secrets.h` (locale, gitignored) — configurato
  `televideoHost = "192.168.1.163"`, `televideoPort = 8080`.
- `televideo.asm` — PRG C64 autonomo con interfaccia PETSCII (menu 12 pagine:
  100, 101, 102, 103, 120, 121, 130, 140, 150, 160, 200, 401).
  - Build reale: `acme televideo.asm` → `televideo.prg` (3133 byte).
  - Build mock VICE: `acme -DMOCK=1 televideo.asm` → `televideo_mock.prg`.
  - Tasti:
    - menu: Su/Giù + Invio, Q esce/reset;
    - pagina: Su/Giù o Sx/Dx pagine elenco, cifre + Invio pagina diretta,
      Delete cancella cifra, F1 menu, R ricarica, Q esce/reset.
  - Bottom overlay: riga 23 help, riga 24 status bar azzurra reverse.
- `televideo.prg`, `televideo_mock.prg`, `televideo_mock.inc`
- `TELEVIDEO.md` — documentazione protocollo/uso gateway.
- `esp32Televideo/` — **sketch dedicato** (diretto a RAI, senza PC/SD):
  - `esp32Televideo.ino`
  - `tv_core.cpp`, `tv_core.h` — OCR + clean + conversione C64 portati in C++
  - `televideo_font.h` — font OCR C (82 varianti)
  - `tv_prg.h` — `televideo.prg` incorporato (3133 byte, load `$0801`,
    entry `$080D`)
  - `miniz.h` — header ROM tinfl Espressif (Apache-2.0)
  - `secrets.h`, `secrets.example.h` — WiFi
  - `make_assets.py` — rigenera `televideo_font.h` e `tv_prg.h`
  - `README.md`

---

## Protocollo C64 ↔ ESP32

### Comando 120 (Televideo)

1. C64 arma ricezione NMI (`rxState=1`), invia `120` a `$DE00`;
2. attende D7 alto (`$DF00` bit 7) → invia `page_lo`;
3. attende D7 alto → invia `page_hi`;
4. ESP32 scarica/decodifica e invia blocco:
   - header NMI: `len_lo, len_hi, addr_lo, addr_hi` = `D1 07 00 A0`
   - 2001 byte a `$A000`: screen[1000], color[1000], bg a `$A7D0`;
5. C64 copia screen→`$0400`, color→`$D800`, `bg`→`$D021`.

In caso di errore l'ESP32 invia comunque una schermata di errore (2001 byte).

### Comandi bootstrap usati da `esp32Televideo`

- `112` → EXROM alto (`CLED` LOW), risponde blocco zero;
- `51` → riceve nome file (ignorato);
- `53` → invia PRG incorporato: header len + load address `$0801` + bytes;
- `60` → invia entry point in 2 byte a `$0339`.

### Formato gateway `TTX1` (per il firmware gateway)

Header 12 byte little-endian:

```
0  magic "TTX1"
4  uint16 pagina
6  uint16 sottopagina
8  uint8 cols=40
9  uint8 rows=25
10 uint8 flags (bit0 = righe doppie)
11 uint8 region_len
12 region name ASCII
poi 1000 ASCII (traslitterati), 1000 colori fg C64, 1000 colori bg C64
```

---

## Stato test / hardware

### Funzionante e testato su hardware reale

- PC: `televideo_server.py` su `0.0.0.0:8080` (IP PC `192.168.1.163`).
- ESP32: firmware gateway `c64esp32Cart` compilato e caricato via
  `/dev/ttyACM0`; WiFi OK, IP ESP32 `192.168.1.135`.
- SD: `televideo.prg` copiato nella root; bootstrap/menu carica il PRG;
  il C64 visualizza le pagine Televideo scaricate dal PC.
- Navigazione, menu, input pagina verificati in VICE con `televideo_mock.prg`.

### Flashata e funzionante su C64 reale

- Sketch dedicato `esp32Televideo`: compilato (79% flash, 107 KB RAM statica,
  220 KB heap libero), validato su host (pipeline PNG→OCR→template identica
  al PC su 12 pagine, 0 differenze) e **flashata** sull'ESP32 via
  `/dev/ttyACM0`. Al boot: WiFi OK (IP `192.168.1.214`), attende il comando
  `112` del bootstrap. Non richiede SD né PC.
- **Fix memoria (2026-12-18)**: al primo test reale il C64 mostrava "PAGINA
  NON DISPONIBILE / CONTROLLA WIFI / RAI"; il log dava `TV: memoria
  insufficiente per OCR` (~89 KB di decoder non allocabili nell'heap
  frammentato dopo TLS). `tv_core.cpp` ora decodifica in streaming (tiene solo
  2 righe raw invece di 25, -33 KB) e il decoder è un'istanza statica
  (`esp32Televideo.ino`). Log verificato: `TV: pagina 100 pronta (bg 0)`.
- **TLS + NTP + data/ora (2026-12-18)**: `rai_ca.h` con DigiCert Global Root
  G2 e `setCACert()` al posto di `setInsecure()`; NTP (`configTzTime`
  `CET-1CEST,...`) e log errori TLS. Il blocco pagina è esteso a 2014 byte
  (`$07DE`): oltre a screen/colori/bg, 4 byte TOD (12h BCD+PM) a
  `$A7D1-$A7D4` e 9 byte data ASCII `"Ve 18 dic"` a `$A7D5-$A7DD`.
  `televideo.asm` accetta 2001/2005/2014 byte, sincronizza il TOD di CIA2
  (`$DD08-$DD0B`, 50 Hz) e mostra in riga 0 `PAGINA nnn` a sinistra e
  `Ve 18 dic 23:08:59` a destra (data bianca, ora gialla, `:` lampeggianti
  ogni secondo, secondi dal TOD).
- **Titolo grande (2026-12-18)**: charset copiato in RAM a `$3800` (`$D018`
  `$1E`); il PRG genera tile 16x16 (scalando 2x il font 8x8) e mostra il
  titolo della sezione (mappa per le 12 pagine del menu: `ULTIM'ORA`,
  `POLITICA`, `SPORT`, ...) in righe 1-2 giallo centrato. Layout pagina:
  riga 0 intestazione, righe 1-2 titolo, riga 3 separatore, righe 4-22 testo
  (aggiornati anche `tv_core.cpp` e `teletext_ocr.py`).
  Verificato su hardware reale: pagina, data/ora, secondi, titolo e blink OK.
- **Repo dedicata**: creata `matt199394/c64esp32televideo` (copia organizzata
  di firmware dedicato, PRG, bootstrap e tool PC). Layout del repo:
  `esp32Televideo/`, `c64/`, `tools/`, `c64_petscii_preview/`, tool PC e
  Python OCR nella root, screenshot in `docs/`.
- **Mock e screenshot VICE (2026-12-18)**: `c64/televideo_mock.inc` rigenerato
  con il layout attuale (titolo righe 1-2, separatore riga 3, testo da riga 4)
  per le 12 pagine; nel build `MOCK` `mock_set_clock` simula data/ora
  `Ve 18 dic 23:08:59` scrivendo il TOD di CIA2 e `date_buf`. Aggiunto
  `tools/make_mock_pages.py` per rigenerare il mock. Aggiunta stringa menu
  `PAGINE TELEVIDEO DIRETTE DA RAI` e rigenerato `tv_prg.h` (PRG 4249 byte).
  Quattro screenshot reali catturati con VICE (`x64sc` headless,
  `-autostartprgmode 1 -limitcycles ... -exitscreenshot`):
  `docs/vice_menu.png`, `docs/vice_page_100.png`,
  `docs/vice_page_101.png`, `docs/vice_page_401.png`; i vecchi
  `snap1.png`/`snap2.png` (presi da un altro programma come riferimento) sono
  stati rimossi e rinominati per evitare cache GitHub.

- **Sottopagine + boot diretto (2026-12-21)**: lo stub di avvio
  (`c64/boot_loader.inc`, schermata in `tools/make_boot_menu.py`) non chiede
  piu' 1/2: boot diretto al PRG Televideo; `c64/boot_sd.prg` provato OK da
  SD2IEC prima di scrivere la EPROM. Firmware `esp32Televideo` + 
  `c64/televideo.asm`: comando 120 ora invia anche `sub` (indice 0-based);
  l'ESP32 scarica l'elenco sottopagine RAI
  (`/api/televideo/nazionale/list`, cache compatta ~3 KB in RAM) e il PNG
  `16_9_page-N.png` / `16_9_page-N.<valoreAPI+1>.png` (gestisce valori con
  buchi tipo [0,2,3,4]); blocco pagina 2020 byte (`$07E4`) con sub/count/flags
  a `$A7DE-$A7E0`. C64: Sx/Dx (o F3/F5, `.`/`,`) cambiano sottopagina
  (ciclico), indicatore `n/m` in riga 0 (es. `PAGINA 102 2/3`), help
  aggiornato (`SU/GIU=PAG SX/DX=SOTTOPAG F1=MENU Q=ESC`). Mock VICE
  aggiornato (100 -> 11, 102 -> 3 sottopagine) e verificato. Firmware
  compilato (79% flash, ~110 KB RAM statica, ~217 KB heap libero), flashata
  su `/dev/ttyACM0` e **testata OK su C64 reale** (sottopagine comprese).
- **EPROM AM27C256 (2026-12-21)**: la prima AM27C256 (ID `0x0110`) era
  difettosa: lettura ID/blank/pin test OK ma scrittura sempre in
  `Overcurrent protection!` a ogni VPP (9-13 V) e VDD; sostituita con una
  D27C256 (ID `0x898C`, profilo minipro `27C256@DIP28`, VPP 12 V/VDD 5.5 V),
  cancellata con UV, blank check OK e scritta con
  `AM27C256_c64esp8kBOOT.bin` (32K = stub 8K replicato in 4 banchi,
  verifica OK). Con questa EPROM montata nella cartuccia il C64 parte
  direttamente sul PRG Televideo gestito dall'ESP32.

---

## Comandi utili

Tutti i comandi qui sotto sono relativi al repository dedicato
`/home/matteo/lavoro/c64esp32televideo` (https://github.com/matt199394/c64esp32televideo).

### Configurazione WiFi

```bash
cd /home/matteo/lavoro/c64esp32televideo/esp32Televideo
cp secrets.example.h secrets.h    # inserire ssid/password; non committare
```

### Firmware dedicato ESP32

```bash
cd /home/matteo/lavoro/c64esp32televideo
arduino-cli compile --fqbn esp32:esp32:mhetesp32minikit esp32Televideo
arduino-cli upload  -p /dev/ttyACM0 --fqbn esp32:esp32:mhetesp32minikit esp32Televideo
```

### PRG C64 (reale e mock VICE)

```bash
cd /home/matteo/lavoro/c64esp32televideo/c64
acme televideo.asm              # -> televideo.prg (incorporato nel firmware)
acme -DMOCK=1 televideo.asm     # -> televideo_mock.prg (per VICE)
x64sc -autostartprgmode 1 -autostart televideo_mock.prg
```

### Bootstrap EPROM 27C512 / 27C256 / SD2IEC

```bash
cd /home/matteo/lavoro/c64esp32televideo/c64
acme bootstrap.asm              # -> c64esp8kBOOT.bin (8K)
acme bootstrap_sd.asm           # -> boot_sd.prg
cd ..
# 27C512 (64K): 8K replicato in tutti gli 8 banchi
./tools/make_eprom_image.sh all c64/c64esp8kBOOT.bin
# 27C256 (32K): 8K replicato nei 4 banchi
python3 -c "d=open('c64/c64esp8kBOOT.bin','rb').read(); open('AM27C256_c64esp8kBOOT.bin','wb').write(d*4)"

# Scrittura con TL866II+ (minipro)
minipro -p "27C256@DIP28" -b                                   # blank check
minipro -p "27C256@DIP28" -w AM27C256_c64esp8kBOOT.bin         # scrittura+verify
# (per AM27C256 con ID 0x0110 usare -p "AM27C256@DIP28")
```

### Rigenerare asset / mock

Se si modifica `c64/televideo.asm` o `teletext_font.py`:

```bash
cd /home/matteo/lavoro/c64esp32televideo/esp32Televideo
python3 make_assets.py          # -> televideo_font.h + tv_prg.h
```

Se si vuole rigenerare il mock a 12 pagine per VICE:

```bash
cd /home/matteo/lavoro/c64esp32televideo
python3 tools/make_mock_pages.py   # -> c64/televideo_mock.inc
```

### PC (opzionale)

```bash
cd /home/matteo/lavoro/c64esp32televideo
python3 televideo_tty.py          # viewer curses
python3 televideo_server.py --port 8080   # gateway HTTP LAN (TTX1)
```

### Gateway ESP32 separato (repo c64esp32cart)

```bash
cd /home/matteo/lavoro/c64esp32cart
arduino-cli compile --fqbn esp32:esp32:mhetesp32minikit c64esp32Cart
arduino-cli upload  -p /dev/ttyACM0 --fqbn esp32:esp32:mhetesp32minikit c64esp32Cart
```

---

## Note e limiti noti

- L'API/immagini RAI non sono documentate: possono cambiare.
- Nel gateway l'HTTPS è gestito dal PC; nello sketch dedicato l'ESP32 usa
  `WiFiClientSecure` con `setCACert(RAI_ROOT_CA)` (DigiCert Global Root G2) e
  richiede l'orario NTP valido per la verifica del certificato.
- Il modello PNG gestito è solo 644x400 RGB8 non interlacciato; pagine con
  banner di dimensioni diverse danno schermata di errore.
- Nel firmware dedicato la decodifica PNG usa `tinfl` della ROM ESP32, con
  dizionario 32 KB e `tinfl_decompressor` allocati su heap durante la
  richiesta; il decoder OCR (~56 KB) è un'istanza statica. Uso attuale:
  79% flash, 107 KB RAM statica, ~220 KB heap libero.
- Il titolo grande è disponibile solo per le 12 pagine del menu; per pagine
  fuori elenco resta `PAGINA nnn`. La data viene aggiornata al caricamento
  pagina (non a mezzanotte senza ricaricare).
- Il logo/riquadri del Televideo vengono approssimati con reverse video e
  caratteri PETSCII; il testo e i colori principali sono fedeli.
- `esp32Televideo/secrets.h` non va committato (già in `.gitignore`).

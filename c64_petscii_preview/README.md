# Televideo RAI su C64 - preview solo PETSCII

Questa è la versione "emulatore" che mostra alcune pagine Televideo usando
**solo grafica PETSCII** (modalità testo standard del C64): niente bitmap,
niente Koala, niente charset personalizzato.

## Cosa fa

- Include 6 pagine decodificate e ripulite: **100** (indice), **101**
  (Ultim'ora), **102** (24 ore), **103** (Prima), **200** (Sport), **401**
  (Almanacco).
- Di ogni pagina vengono eliminate le prime 5 righe (testata/loghi/titoli),
  l'ultima riga e l'area footer, le righe solo grafiche e i blocchi non
  testuali. In cima resta un'intestazione `PAGINA nnn` con riga separatrice
  PETSCII, poi solo il testo chiaramente interpretabile.
- Ogni pagina è convertita in:
  - 1000 byte di **screen codes** (con bit 7 = reverse video per i riquadri);
  - 1000 byte di **color RAM** (codici colore C64);
  - un colore di sfondo globale per pagina.
- Usa il charset standard C64 minuscolo/maiuscolo (`$D018 = $17`), screen RAM
  a `$0400`, color RAM a `$D800`.
- I riquadri colorati del Televideo vengono riprodotti con reverse video
  (spazio inverso = cella piena del colore di sfondo del riquadro, carattere
  inverso = testo scuro su sfondo colorato).
- I riquadri colorati restano resi con reverse video; i blocchi grafici
  residui vengono rimossi. La riga separatrice usa il carattere PETSCII
  linea orizzontale (`screen code 64`).

## Tasti

| Tasto | Azione |
|---|---|
| `SPACE` / `N` / CRSR destra / CRSR giù / `F7` | pagina successiva |
| `P` / CRSR sinistra / CRSR su / `F1` | pagina precedente |
| `1`..`6` | salta direttamente alla pagina 1..6 dell'elenco |
| `Q` | esce (reset C64 → BASIC) |

## Build

```bash
cd /home/matteo/lavoro/esp32televideo/c64_petscii_preview
./build.sh --offline     # usa i PNG già in pages/
# oppure ./build.sh       # riscarica le pagine aggiornate da RAI
```

Il PRG viene creato in:

```
build/televideo_petscii.prg
```

## Esecuzione su VICE

```bash
x64sc -autostartprgmode 1 -autostart build/televideo_petscii.prg
```

`-autostartprgmode 1` inietta il PRG direttamente in RAM (evita il
"SEARCHING FOR *" con alcune configurazioni di VICE).

Per aggiornare le pagine bisogna avere `Pillow` e `requests` installati (sono
gli stessi richiesti dal viewer Python); il decodificatore OCR è quello di
`../teletext_ocr.py`.

## File

- `make_petscii_pages.py` — scarica/decodifica le pagine e genera
  `pages_data.inc` + anteprime in `preview/`.
- `televideo_petscii.asm` — programma C64 ACME con navigazione tra pagine.
- `pages_data.inc` — dati generati (screen codes, colori, sfondi).
- `pages/` — PNG Televideo scaricati (cache/offline).
- `preview/` — anteprime PNG simulate con il charset C64.
- `build/televideo_petscii.prg` — PRG pronto per VICE.

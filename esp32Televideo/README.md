# esp32Televideo — firmware dedicato Televideo RAI

Sketch Arduino per una ESP32 dedicata solo al Televideo, senza SD e senza PC.
Vedi il README nella root del repository per il quadro completo.

## Cosa fa

1. All'avvio tiene la EPROM 8K mappata a `$8000` (bootstrap `c64/`) e
   resetta la C64.
2. Risponde ai comandi del bootstrap:
   - `112` → alza EXROM (EPROM via, `$8000-$9FFF` torna RAM)
   - `51` → riceve il nome file (ignorato)
   - `53` → invia il PRG incorporato `televideo.prg` a `$0801`
   - `60` → invia l'entry point `$080D` (SYS 2061)
3. Al comando `120` (dal PRG C64, che invia pagina e indice sottopagina):
   - scarica l'elenco sottopagine (`.../api/televideo/nazionale/list`, una
     volta sola dopo il boot, tenuto in una tabella compatta in RAM);
   - scarica il PNG della sottopagina richiesta con TLS verificato
     (CA root in `rai_ca.h`):
     `16_9_page-<pagina>.png` per la prima, `16_9_page-<pagina>.<n>.png`
     per le successive (formula `suffix = valore API + 1`);
   - decodifica il PNG in streaming (ROM `tinfl` + unfilter a bande);
   - esegue l'OCR 40x25 (82 template in `televideo_font.h`);
   - pulisce la pagina (intestazione `PAGINA nnn`, separatore, testo);
   - invia al C64 un blocco a `$A000`: 1000 screen + 1000 colori + bg +
     4 byte TOD (12h BCD+PM, min, sec, 0) + 9 byte data ASCII
     (`Ve 18 dic`) + indice sottopagina + numero sottopagine + flags
     = 2020 byte.

Nessun PC, nessuna SD: il PRG C64 è incorporato in `tv_prg.h`.

## Configurazione

```bash
cp secrets.example.h secrets.h
# editare ssid e password
```

## Build e upload

Dalla root del repository:

```bash
arduino-cli compile --fqbn esp32:esp32:mhetesp32minikit esp32Televideo
arduino-cli upload  -p /dev/ttyACM0 --fqbn esp32:esp32:mhetesp32minikit esp32Televideo
```

Al boot della C64 parte direttamente il PRG Televideo (lo stub non chiede
piu' `1` o `2`).

## Rigenerare gli asset

Se si modifica `../c64/televideo.asm` o `../teletext_font.py`:

```bash
cd esp32Televideo
python3 make_assets.py
```

Genera `televideo_font.h` (82 template OCR) e `tv_prg.h` (PRG incorporato),
leggendo `../c64/televideo.prg` e `../teletext_font.py`.

## Memoria

- Flash: ~79% della app partition di default (1.31 MB).
- RAM statica: ~110 KB (include ~3 KB per la tabella sottopagine); il decoder OCR è un'istanza statica (~56 KB dopo la
  conversione a streaming) e `pngDict`/`pngDecomp` sono allocati su heap solo
  durante la richiesta.
- `miniz.h` è la copia dell'header ROM di Espressif (Apache-2.0) per
  `tinfl_decompress*`.

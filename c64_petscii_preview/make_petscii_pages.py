#!/usr/bin/env python3
"""Generate C64 PETSCII screen data from RAI Televideo pages.

Outputs (ACME include):
  pages_data.inc  : screen codes (1000 bytes/page), colour RAM (1000 bytes/page),
                    per-page background colour + pointer tables.

Uses only the standard C64 text mode (lowercase/uppercase charset at $1800),
no bitmap mode and no custom charset.

Run from this directory or pass --out.
"""

from __future__ import annotations

import argparse
import io
import os
import sys
import time
from collections import Counter

import requests
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from teletext_ocr import clean_page, decode_image, page_to_text  # noqa: E402
from televideo_tty import TelevideoClient, WEBSITE_BASE, make_text_page  # noqa: E402

# Decoder palette index -> C64 VIC-II colour code.
# Decoder: 0 black, 1 blue, 2 red, 3 magenta, 4 green, 5 cyan, 6 yellow, 7 white
# C64:     0 black, 1 white, 2 red, 3 cyan, 4 purple, 5 green, 6 blue, 7 yellow
DEC_TO_C64 = [0, 6, 2, 4, 5, 3, 7, 1]

ACCENTS = {
    "à": "a", "á": "a", "â": "a", "ä": "a",
    "è": "e", "é": "e", "ê": "e", "ë": "e",
    "ì": "i", "í": "i", "î": "i", "ï": "i",
    "ò": "o", "ó": "o", "ô": "o", "ö": "o",
    "ù": "u", "ú": "u", "û": "u", "ü": "u",
    "ç": "c", "ñ": "n", "°": "o",
    "→": ">", "←": "<", "↑": "^", "↓": "v",
    "─": "-", "│": "|", "┼": "+",
}

# PETSCII block graphics available in the C64 lowercase/uppercase charset.
# Values are (screen code, reverse_flag); colour comes from the cell fg.
BLOCK_MAP = {
    "█": (32, True),    # solid: reverse space
    "▀": (98, True),    # reverse bottom-half = top-half block
    "▄": (98, False),   # bottom-half block
    "▌": (97, False),   # left-half block
    "▐": (97, True),    # reverse left-half = right-half block
    "▓": (102, False),  # 50% checker
    "▒": (105, False),  # diagonal checker
    "░": (105, False),
}


def ascii_char(ch: str) -> str:
    """Transliterate a Televideo character to ASCII for the C64."""
    if not ch:
        return " "
    if ch in ACCENTS:
        return ACCENTS[ch]
    if ch in BLOCK_MAP:
        return ch
    o = ord(ch)
    if 32 <= o < 127:
        return ch
    return " "


def screen_code_for(ch: str):
    """Return (screen_code, is_reverse) for a normal C64 character."""
    if ch in BLOCK_MAP:
        code, rev = BLOCK_MAP[ch]
        return code, rev
    if ch == "─":
        return 64, False       # PETSCII horizontal line
    if ch == "│":
        return 93, False       # PETSCII vertical line
    if ch == "┼":
        return 91, False       # PETSCII crossing line
    ch = ascii_char(ch)
    if ch == " ":
        return 32, False
    o = ord(ch)
    if 32 <= o <= 63:
        return o, False
    if ch == "@":
        return 0, False
    if "A" <= ch <= "Z":
        return 65 + (o - ord("A")), False
    if "a" <= ch <= "z":
        return 1 + (o - ord("a")), False
    if ch == "[":
        return 27, False
    if ch == "£":
        return 30, False
    if ch == "]":
        return 29, False
    if ch == "↑":
        return 30, False
    if ch == "←":
        return 95, False
    return 32, False


def choose_global_bg(page):
    """Most common background colour in the decoded page (decoder index)."""
    cnt = Counter()
    for row in page.rows:
        for cell in row:
            cnt[cell.bg] += 1
    return cnt.most_common(1)[0][0]


def convert_page(page, global_bg_dec=None, policy="auto"):
    """Return (chars bytes, colours bytes, c64 bg colour index, global_bg_dec)."""
    if global_bg_dec is None:
        global_bg_dec = choose_global_bg(page)
    c64_global = DEC_TO_C64[global_bg_dec]
    chars = bytearray(1000)
    colors = bytearray(1000)
    idx = 0
    for row in page.rows:
        for cell in row:
            ch = cell.ch or " "
            fg = DEC_TO_C64[cell.fg & 7]
            bg = DEC_TO_C64[cell.bg & 7]
            bg_dec = cell.bg & 7
            fg_dec = cell.fg & 7

            if ch in BLOCK_MAP:
                # PETSCII graphic cell: draw with the cell foreground colour.
                code, rev = screen_code_for(ch)
                if rev:
                    code += 128
                chars[idx] = code
                colors[idx] = fg
                idx += 1
                continue

            if ch == " ":
                if bg_dec == global_bg_dec:
                    chars[idx] = 32
                    colors[idx] = 0
                else:
                    chars[idx] = 32 + 128  # reverse space = solid bg cell
                    colors[idx] = bg
                idx += 1
                continue

            if bg_dec == global_bg_dec:
                code, _rev = screen_code_for(ch)
                chars[idx] = code
                colors[idx] = fg
            else:
                # This cell has a background different from the page-wide one.
                if fg_dec == global_bg_dec:
                    # Reverse video reproduces it exactly:
                    # glyph = global background, cell background = colour RAM.
                    code, _rev = screen_code_for(ch)
                    chars[idx] = code + 128
                    colors[idx] = bg
                else:
                    # Two different non-global colours: cannot be exact in C64
                    # text mode.  Decide between:
                    #   reverse -> correct background box, glyph in global bg
                    #   normal  -> correct glyph colour, background = global bg
                    bright_bg = bg_dec in (7, 6, 5, 4)   # white/yellow/cyan/green
                    dark_bg = bg_dec in (1, 2, 3)       # blue/red/magenta
                    if policy == "reverse":
                        use_rev = True
                    elif policy == "normal":
                        use_rev = False
                    else:
                        # Keep solid boxes on bright backgrounds (yellow box
                        # with red/blue text); for dark blue/red boxes prefer
                        # readable foreground text on the page background.
                        use_rev = bright_bg and not dark_bg
                    code, _rev = screen_code_for(ch)
                    if use_rev:
                        chars[idx] = code + 128
                        colors[idx] = bg
                    else:
                        chars[idx] = code
                        colors[idx] = fg
            idx += 1
    return bytes(chars), bytes(colors), c64_global, global_bg_dec


def fetch_png(client, region, page_no, sub, cache_dir):
    os.makedirs(cache_dir, exist_ok=True)
    cache_path = os.path.join(cache_dir, f"{region}_{page_no}_{sub}.png")
    try:
        info = client.page_info(region, page_no, sub)
        path = info.get("imagePath")
        if not path:
            raise RuntimeError("imagePath mancante")
        url = path if path.startswith("http") else WEBSITE_BASE + path
        data = client._get(url, binary=True)
        with open(cache_path, "wb") as f:
            f.write(data)
        return data, info
    except Exception:
        if os.path.exists(cache_path):
            with open(cache_path, "rb") as f:
                data = f.read()
            return data, {}
        raise


def render_preview(chars, colors, c64_bg, out_path, chargen_path):
    """Simulate the C64 text screen with the standard lowercase charset."""
    rom = open(chargen_path, "rb").read()[2048:2048 + 2048]
    c64_pal = [
        (0x00, 0x00, 0x00),  # 0 black
        (0xFF, 0xFF, 0xFF),  # 1 white
        (0x88, 0x39, 0x32),  # 2 red
        (0x67, 0xB6, 0xBD),  # 3 cyan
        (0x8B, 0x3F, 0x96),  # 4 purple
        (0x55, 0xA0, 0x49),  # 5 green
        (0x2E, 0x2C, 0x9B),  # 6 blue
        (0x8E, 0x8E, 0x46),  # 7 yellow
    ]
    im = Image.new("RGB", (320, 200), c64_pal[c64_bg])
    px = im.load()
    for r in range(25):
        for c in range(40):
            code = chars[r * 40 + c]
            col = colors[r * 40 + c] & 15
            fg = c64_pal[col] if col < 8 else (255, 255, 255)
            bg = c64_pal[c64_bg]
            rev = bool(code & 128)
            idx = code & 127
            glyph = rom[idx * 8:idx * 8 + 8]
            for gy in range(8):
                b = glyph[gy]
                for gx in range(8):
                    on = bool(b & (0x80 >> gx))
                    if rev:
                        on = not on
                    px[c * 8 + gx, r * 8 + gy] = fg if on else bg
    im = im.resize((640, 400), Image.NEAREST)
    im.save(out_path)


def write_inc(pages, out_path):
    # pages: list of dicts with page, chars, colors, bg
    lines = []
    lines.append("; Auto-generated by make_petscii_pages.py -- do not edit.\n")
    lines.append(f"NUM_PAGES = {len(pages)}\n")
    lines.append("page_bg:\n")
    for p in pages:
        lines.append(f"        !byte {p['bg']}    ; page {p['page']}\n")
    lines.append("\npage_screen_lo:\n")
    for p in pages:
        lines.append(f"        !byte <page{p['page']}_screen\n")
    lines.append("page_screen_hi:\n")
    for p in pages:
        lines.append(f"        !byte >page{p['page']}_screen\n")
    lines.append("page_color_lo:\n")
    for p in pages:
        lines.append(f"        !byte <page{p['page']}_colors\n")
    lines.append("page_color_hi:\n")
    for p in pages:
        lines.append(f"        !byte >page{p['page']}_colors\n")
    lines.append("")
    for p in pages:
        lines.append(f"; ---- page {p['page']} ----\n")
        lines.append(f"page{p['page']}_screen:\n")
        ch = p["chars"]
        for i in range(0, 1000, 20):
            lines.append("        !byte " + ",".join(str(b) for b in ch[i:i + 20]) + "\n")
        lines.append(f"page{p['page']}_colors:\n")
        co = p["colors"]
        for i in range(0, 1000, 20):
            lines.append("        !byte " + ",".join(str(b) for b in co[i:i + 20]) + "\n")
        lines.append("")
    with open(out_path, "w") as f:
        f.writelines(lines)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", default="nazionale")
    ap.add_argument("--pages", default="100,101,102,103,200,401",
                    help="lista pagine separate da virgola")
    ap.add_argument("--cache-dir", default=os.path.join(HERE, "pages"))
    ap.add_argument("--out", default=os.path.join(HERE, "pages_data.inc"))
    ap.add_argument("--preview-dir", default=os.path.join(HERE, "preview"))
    ap.add_argument("--policy", default="auto", choices=["auto", "reverse", "normal"])
    ap.add_argument("--chargen", default="/usr/local/share/vice/C64/chargen-901225-01.bin")
    ap.add_argument("--offline", action="store_true", help="usa solo PNG in cache")
    args = ap.parse_args(argv)

    client = TelevideoClient()
    pages = []
    os.makedirs(args.preview_dir, exist_ok=True)
    for txt in args.pages.split(","):
        page_no = int(txt.strip())
        sub = 0
        cache_name = os.path.join(args.cache_dir, f"{args.region}_{page_no}_{sub}.png")
        if args.offline:
            if not os.path.exists(cache_name):
                raise SystemExit(f"--offline: manca {cache_name}")
            data = open(cache_name, "rb").read()
            info = {}
        else:
            data, info = fetch_png(client, args.region, page_no, sub, args.cache_dir)
        im = Image.open(io.BytesIO(data))
        if im.size != (644, 400):
            print(f"pagina {page_no}: immagine {im.size} non 644x400, salto")
            continue
        page = clean_page(decode_image(io.BytesIO(data), blocks=True), page_no)
        chars, colors, c64_bg, bg_dec = convert_page(page, policy=args.policy)
        pages.append({
            "page": page_no,
            "chars": chars,
            "colors": colors,
            "bg": c64_bg,
            "bg_dec": bg_dec,
        })
        print(f"pagina {page_no}: bg globale decoder={bg_dec} c64={c64_bg} "
              f"titolo={info.get('title','')[:50]}")
        if os.path.exists(args.chargen):
            render_preview(chars, colors, c64_bg,
                           os.path.join(args.preview_dir, f"page_{page_no}.png"),
                           args.chargen)
            with open(os.path.join(args.preview_dir, f"page_{page_no}.txt"), "w") as f:
                f.write(page_to_text(page))
    write_inc(pages, args.out)
    print(f"Scritto {args.out} con {len(pages)} pagine")


if __name__ == "__main__":
    main()

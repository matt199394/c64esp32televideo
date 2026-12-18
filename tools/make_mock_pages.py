#!/usr/bin/env python3
"""Rigenera c64/televideo_mock.inc per la build MOCK (VICE).

Usa la pipeline Python (teletext_ocr + convert_page): per ogni pagina del menu
scarica il PNG (o usa la cache in c64_petscii_preview/pages) e produce
1000 screen code + 1000 colori + colore di sfondo.

Uso:
    python3 tools/make_mock_pages.py
"""
import os
import sys
import tempfile
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'c64_petscii_preview'))

from teletext_ocr import decode_image, clean_page  # noqa: E402
from make_petscii_pages import convert_page  # noqa: E402

PAGES = [100, 101, 102, 103, 120, 121, 130, 140, 150, 160, 200, 401]
URL = 'https://www.rainews.it/tlvd/images/nazionale/16_9_page-%d.png'
CACHE = os.path.join(ROOT, 'c64_petscii_preview', 'pages')


def get_png(page):
    path = os.path.join(CACHE, f'nazionale_{page}_0.png')
    if os.path.exists(path):
        return path
    fd, tmp = tempfile.mkstemp(suffix='.png')
    os.close(fd)
    urllib.request.urlretrieve(URL % page, tmp)
    return tmp


def emit_ptrs(lines, prefix, kind, n):
    lines.append(f'mock_{prefix}_lo:')
    lines.append('        !byte ' + ','.join(f'<mock_{kind}{i}' for i in range(n)))
    lines.append(f'mock_{prefix}_hi:')
    lines.append('        !byte ' + ','.join(f'>mock_{kind}{i}' for i in range(n)))


def emit_data(lines, name, data):
    lines.append(f'{name}:')
    for i in range(0, 1000, 20):
        lines.append('        !byte ' + ','.join(str(b) for b in data[i:i + 20]))


def main():
    screens, colors, bgs = [], [], []
    for p in PAGES:
        png = get_png(p)
        page = clean_page(decode_image(png), p)
        ch, co, bg, _ = convert_page(page)
        screens.append(ch)
        colors.append(co)
        bgs.append(bg)
        print(p, 'bg', bg)
    lines = []
    lines.append('; Auto-generated mock pages for VICE (televideo_mock.prg) -- do not edit.')
    lines.append('; Rigenerato con tools/make_mock_pages.py (layout attuale + titolo/ora).')
    lines.append('mock_bg:')
    lines.append('        !byte ' + ','.join(str(b) for b in bgs))
    emit_ptrs(lines, 'screen', 's', len(PAGES))
    emit_ptrs(lines, 'color', 'c', len(PAGES))
    for i, p in enumerate(PAGES):
        lines.append('')
        lines.append(f'; page {p}')
        emit_data(lines, f'mock_s{i}', screens[i])
        emit_data(lines, f'mock_c{i}', colors[i])
    out = os.path.join(ROOT, 'c64', 'televideo_mock.inc')
    with open(out, 'w') as f:
        f.write('\n'.join(lines) + '\n')
    print('wrote', out, os.path.getsize(out), 'bytes')


if __name__ == '__main__':
    main()

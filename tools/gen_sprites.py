#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The five pendants of SHH-1's mobile, drawn as SVG here and written as RGB565 sprites to
firmware/gen/shh_sprites.h (as tools make felucca_font.h: the header is checked in, this runs on a computer).

    python3 tools/gen_sprites.py            (needs rsvg-convert and Pillow)
    python3 tools/gen_sprites.py --sheet build/pendants.png      also a sheet to look at

A sprite is its colours (px) and, apart, how much of each pixel it covers (a, 0 = sky .. 255): the firmware
lays it over its sky, so a soft edge melts into whatever colour that is.
"""
import argparse
import io
import math
import subprocess
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SKY = (168, 198, 224)           # the firmware's N_SKY, for the sheet only

STAR_PTS = " ".join(
    f"{math.cos(math.radians(-90 + i * 36)) * (30 if i % 2 == 0 else 13.5):.1f},"
    f"{math.sin(math.radians(-90 + i * 36)) * (30 if i % 2 == 0 else 13.5):.1f}" for i in range(10))

# name, viewBox, width in pixels, the drawing (the same shapes as the stickers of art/shh-1-render.svg)
PENDANTS = [
    ("star", "-36 -36 72 72", 30,
     f'<polygon points="{STAR_PTS}" fill="#f0e2ae" stroke="#f0e2ae" stroke-width="9" stroke-linejoin="round"/>'
     '<path d="M-10 0 q4.500 5 9 0 M1 0 q4.500 5 9 0" fill="none" stroke="#7d7556" stroke-width="3" stroke-linecap="round"/>'),
    ("teddy", "-48 -48 96 90", 36,
     '<circle cx="-30" cy="-30" r="17" fill="#d8c7b1"/><circle cx="30" cy="-30" r="17" fill="#d8c7b1"/>'
     '<circle cx="-30" cy="-30" r="8" fill="#eadfce"/><circle cx="30" cy="-30" r="8" fill="#eadfce"/>'
     '<circle r="41" fill="#d8c7b1"/>'
     '<ellipse cx="0" cy="13" rx="19" ry="15" fill="#f0e7da"/>'
     '<ellipse cx="0" cy="6" rx="6.500" ry="4.800" fill="#5f5951"/>'
     '<path d="M0 11 v6 M-7 18 q7 6 14 0" fill="none" stroke="#5f5951" stroke-width="3" stroke-linecap="round"/>'
     '<path d="M-24 -8 q6.500 7 13 0 M11 -8 q6.500 7 13 0" fill="none" stroke="#5f5951" stroke-width="3.600" stroke-linecap="round"/>'),
    ("moon", "-45 -66 97 110", 38,
     '<mask id="bite"><rect x="-45" y="-66" width="97" height="110" fill="#fff"/><circle cx="24" cy="-7" r="35" fill="#000"/></mask>'
     '<circle r="42" fill="#ece5c4" mask="url(#bite)"/>'
     '<path d="M-33 -2 q6.500 7 13 0" fill="none" stroke="#6f6c64" stroke-width="3.600" stroke-linecap="round"/>'
     '<path d="M-27 15 q5 4.500 10 1" fill="none" stroke="#6f6c64" stroke-width="3" stroke-linecap="round"/>'
     '<path d="M-22 -34 q22 -34 58 -20 q-20 2 -26 26 q-14 -12 -32 -6z" fill="#e6b7b1"/>'
     '<circle cx="40" cy="-55" r="9" fill="#ffffff"/>'),
    ("duck", "-72 -59 156 116", 42,
     '<path d="M-46 6 q-20 -8 -24 -28 q22 8 38 2z" fill="#eedfa8"/>'
     '<ellipse cx="-2" cy="20" rx="52" ry="35" fill="#f0e2ae"/>'
     '<circle cx="30" cy="-28" r="29" fill="#f0e2ae"/>'
     '<path d="M54 -32 q26 -3 28 8 q-15 9 -32 3z" fill="#e4bb96"/>'
     '<path d="M30 -33 q7 7 14 0" fill="none" stroke="#55524d" stroke-width="4.400" stroke-linecap="round"/>'
     '<path d="M-28 16 q24 -24 48 0 q-22 24 -48 0z" fill="#e5d391"/>'),
    ("cloud", "-50 -36 102 66", 40,
     '<circle cx="-27" cy="6" r="21" fill="#ffffff"/><circle cx="1" cy="-8" r="27" fill="#ffffff"/>'
     '<circle cx="30" cy="6" r="21" fill="#ffffff"/><rect x="-46" y="4" width="94" height="23" rx="11.500" fill="#ffffff"/>'
     '<path d="M-14 3 q5 5.500 10 0 M6 3 q5 5.500 10 0" fill="none" stroke="#7f8c98" stroke-width="3" stroke-linecap="round"/>'
     '<path d="M-3 14 q4 3 8 0" fill="none" stroke="#7f8c98" stroke-width="2.600" stroke-linecap="round"/>'),
]


def raster(viewbox, width, body):
    x, y, w, h = (float(v) for v in viewbox.split())
    height = round(width * h / w)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{viewbox}" width="{width}" height="{height}">{body}</svg>'
    png = subprocess.run(["rsvg-convert", "-w", str(width), "-h", str(height)], input=svg.encode(),
                         capture_output=True, check=True).stdout
    return Image.open(io.BytesIO(png)).convert("RGBA")


def rgb565(img):
    """Its colours as RGB565 and its coverage, pixel by pixel."""
    px, cover = [], []
    for r, g, b, a in img.getdata():
        px.append(((r >> 3) << 11 | (g >> 2) << 5 | (b >> 3)) if a else 0)
        cover.append(a)
    return px, cover


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", type=Path, help="also write the sprites side by side, 6x, to this PNG")
    a = ap.parse_args()
    images = [(name, raster(vb, w, body)) for name, vb, w, body in PENDANTS]
    lines = ["/* SPDX-License-Identifier: GPL-3.0-only */",
             "/* The pendants of SHH-1's mobile: px its colours (RGB565), a how much of each pixel it covers (0 = sky .. 255).",
             " * Made by tools/gen_sprites.py: do not edit. */",
             "typedef struct { uint8_t w, h; const uint16_t *px; const uint8_t *a; } sprite_t;"]
    for name, img in images:
        px, cover = rgb565(img)
        lines.append(f"static const uint16_t SPR_{name.upper()}_PX[{len(px)}] = {{")
        for i in range(0, len(px), 16):
            lines.append("    " + ", ".join(f"0x{v:04X}" for v in px[i:i + 16]) + ",")
        lines.append("};")
        lines.append(f"static const uint8_t SPR_{name.upper()}_A[{len(cover)}] = {{")
        for i in range(0, len(cover), 24):
            lines.append("    " + ", ".join(str(v) for v in cover[i:i + 24]) + ",")
        lines.append("};")
    lines.append(f"#define NPENDANT {len(images)}u")
    lines.append("static const sprite_t PENDANT[NPENDANT] = {")
    for name, img in images:
        lines.append(f"    {{{img.width}, {img.height}, SPR_{name.upper()}_PX, SPR_{name.upper()}_A}},   /* {name} */")
    lines.append("};")
    out = ROOT / "firmware" / "gen" / "shh_sprites.h"
    out.write_text("\n".join(lines) + "\n")
    print(out, *(f"{n} {i.width}x{i.height}" for n, i in images))
    if a.sheet:
        sheet = Image.new("RGB", (sum(i.width for _, i in images) + 8 * (len(images) + 1), 60), SKY)
        x = 8
        for _, img in images:
            sheet.paste(img, (x, (60 - img.height) // 2), img)
            x += img.width + 8
        a.sheet.parent.mkdir(parents=True, exist_ok=True)
        sheet.resize((sheet.width * 6, sheet.height * 6), Image.NEAREST).save(a.sheet)
        print(a.sheet)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The machine cut out of a photograph of it, so the landing page can show the real thing afloat.

    python3 art/cut_photo.py PHOTO.jpg OUT.png

PHOTO.jpg is the product picture of an FM-1 that Tiago sent on 2026-12-08: the machine seen from above on a white
ground, 1254 x 1254. It is not ours and it is in neither repository; every number below was read off that one file.
OUT.png (the page keeps it as src/machine.png) is the machine alone, 2000 wide, nothing behind it, its display
black: tools/site_assets.py puts SHH-1's own screen there, in the box this file writes into the PNG as its "lcd"
text (left top width height, in OUT's pixels). Nothing else of the picture is touched.

Needs numpy and Pillow.
"""
import math
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from PIL.PngImagePlugin import PngInfo

LEFT, TOP, RIGHT, BOTTOM, CORNER = 45.5, 278.5, 1205.5, 983.5, 61.0     # the machine's outline, near enough to look from
REACH = 9.0                                 # how far either side of that the real edge is looked for
INSET = 0.9                                 # the cut runs this far inside the edge: no rim of the white ground
MARGIN = 4                                  # empty pixels kept around the machine, in the photo's
WIDE = 2000                                 # OUT's width
LCD = (382.0, 370.5, 200.4)                 # the display's lit square: left, top, side
GLASS = (380.6, 369.0, 583.6, 574.8)        # what of the glass is painted black first (the lit part and its glow)
BEZEL = (350, 400, 370, 540)                # a piece of plain black glass, to take that black from


def nominal(step=1.0):
    """Points along the outline, clockwise from the top left, each with the direction that points out of it."""
    pts = []

    def line(x0, y0, x1, y1, nx, ny):
        n = max(1, round(math.hypot(x1 - x0, y1 - y0) / step))
        pts.extend((x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n, nx, ny) for k in range(n))

    def arc(cx, cy, a0):
        n = max(1, round(CORNER * math.pi / 2 / step))
        for k in range(n):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + CORNER * math.cos(a), cy + CORNER * math.sin(a), math.cos(a), math.sin(a)))

    r = CORNER
    line(LEFT + r, TOP, RIGHT - r, TOP, 0, -1)
    arc(RIGHT - r, TOP + r, -90)
    line(RIGHT, TOP + r, RIGHT, BOTTOM - r, 1, 0)
    arc(RIGHT - r, BOTTOM - r, 0)
    line(RIGHT - r, BOTTOM, LEFT + r, BOTTOM, 0, 1)
    arc(LEFT + r, BOTTOM - r, 90)
    line(LEFT, BOTTOM - r, LEFT, TOP + r, -1, 0)
    arc(LEFT + r, TOP + r, 180)
    return pts


def at(img, x, y):
    """img at a place between pixels."""
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    return (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0 + 1] * fx * (1 - fy)
            + img[y0 + 1, x0] * (1 - fx) * fy + img[y0 + 1, x0 + 1] * fx * fy)


def smooth(v, median, mean):
    """Round a closed line of numbers: first without its outliers, then without its jitter."""
    n = len(v)
    idx = (np.arange(n)[:, None] + np.arange(-(median // 2), median // 2 + 1)[None, :]) % n
    v = np.median(v[idx], axis=1)
    idx = (np.arange(n)[:, None] + np.arange(-(mean // 2), mean // 2 + 1)[None, :]) % n
    return v[idx].mean(axis=1)


def outline(dark):
    """Where the machine ends: going outwards across its edge, the place where the picture brightens fastest. That
    is the white ground at the top and the sides, and under the machine it is the ground's shadow, which is paler
    than the line where the two touch."""
    pts = np.array(nominal())
    t = np.arange(-REACH, REACH + 0.01, 0.5)
    prof = at(dark, pts[:, 0, None] + t[None, :] * pts[:, 2, None], pts[:, 1, None] + t[None, :] * pts[:, 3, None])
    rise = prof[:, 2:] - prof[:, :-2]                                   # over one pixel, centred on t[1:-1]
    d = smooth(t[1:-1][np.argmax(rise, axis=1)], 41, 31) - INSET       # (wide: round a bottom corner the edge found
                                                                        # strays out along the shadow for a moment)
    return np.stack([pts[:, 0] + d * pts[:, 2], pts[:, 1] + d * pts[:, 3]], axis=1), d + INSET


def main(photo, out):
    im = Image.open(photo).convert("RGB")
    assert im.size == (1254, 1254), "the numbers in this file are that one picture's"
    edge, moved = outline(np.asarray(im).astype(float).min(axis=2))
    x0, y0 = math.floor(edge[:, 0].min()) - MARGIN, math.floor(edge[:, 1].min()) - MARGIN
    x1, y1 = math.ceil(edge[:, 0].max()) + MARGIN, math.ceil(edge[:, 1].max()) + MARGIN
    k = WIDE / (x1 - x0)
    size = (WIDE, round((y1 - y0) * k))

    big = im.resize(size, Image.LANCZOS, box=(x0, y0, x1, y1))
    big = big.filter(ImageFilter.UnsharpMask(radius=1.4, percent=55, threshold=2))

    def to(x, y):
        return (x - x0) * k, (y - y0) * k

    black = tuple(int(v) for v in np.median(np.asarray(im.crop(BEZEL)).reshape(-1, 3), axis=0))
    ImageDraw.Draw(big).rectangle([*to(*GLASS[:2]), *to(*GLASS[2:])], fill=black)

    over = 4                                                            # the cut, drawn four times too big and shrunk
    mask = Image.new("L", (size[0] * over, size[1] * over), 0)
    ImageDraw.Draw(mask).polygon([(x * over, y * over) for x, y in (to(*p) for p in edge)], fill=255)
    big.putalpha(mask.resize(size, Image.LANCZOS))

    left, top = to(*LCD[:2])
    side = LCD[2] * k
    lcd = (round(left), round(top), round(side), round(side))
    info = PngInfo()
    info.add_text("lcd", " ".join(str(v) for v in lcd))
    big.save(out, pnginfo=info, optimize=True)
    print(f"wrote {out}: {size[0]} x {size[1]}, the display at {lcd}; the edge was found "
          f"{moved.min():+.1f} to {moved.max():+.1f} px from where it was looked for")


if __name__ == "__main__":
    main(*sys.argv[1:3])

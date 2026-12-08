#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The FM-1 as it really is, measured off a picture of one seen from above: where its knobs, screen, buttons and
keys are, how big, what colour, and what is printed on it. art/make_mockup.py builds the machine from these numbers.

One unit is one pixel of that picture: the case is 1159 x 695 of them, x to the right, y down, from the case's top
left corner. The lettering is redrawn here, not copied: the case's legends and the buttons' in a stroke alphabet of
this file, the keys' in a bold sans.

    python3 art/fm1_panel.py OUT.svg       everything that is printed, flat, one unit to a pixel: cream where the
                                           case is, blue where the silicone is
"""
import sys

W, H, CORNER = 1159, 695, 60

CREAM, BLUE = "#f4efe6", "#5b86b0"          # the case; the silicone of the keys and buttons
NAVY, INK, WHITE = "#2a3f5c", "#1b2330", "#f3f6f9"       # the case's legends; the silicone's; HOME's
SLOT, SLOT_RIM, HOLE = "#4c4948", "#2b3340", "#0b0c0f"

# ---- knobs: name, x, y, and whether it has a pointer (MASTER) or turns without end ------------------------------
KNOBS = [("MASTER", 98, 111, "pot"), ("SELECT", 218.5, 111, "encoder"), ("PRESETS", 98, 233, "encoder"),
         ("ALGORITHM", 218.5, 233, "encoder"), ("KNOB1", 651.5, 111, "encoder"), ("KNOB2", 781, 111, "encoder"),
         ("KNOB3", 911.5, 111, "encoder"), ("KNOB4", 1042, 111, "encoder")]
KNOB_R, FLANGE_R = 26, 29.5
LEGEND_UP = 56                              # from a knob's middle up to the middle of its name

# ---- the screen: a square of black glass, the display in its middle --------------------------------------------
BEZEL = (297.5, 50.5, 276, 276, 38)         # x, y, w, h, corner
LCD = (335.5, 88.5, 200, 200)

# ---- the two pads of buttons: (x, y, w, h, corner) of the pad, then each button ---------------------------------
OCT_PAD = (68, 299.5, 179, 57.5, 12)
OCT = [("OCT-", 79.5, 306, 66, 46), ("OCT+", 169.5, 306, 66, 46)]
PAD = (616.5, 193, 464, 164, 22)
BUTTON_W, BUTTON_H, BUTTON_R = 60, 64, 12
BUTTONS = [(name, 848.5 + 73.6 * (col - 2.5) - BUTTON_W / 2, top)
           for top, row in ((205, ("FX", "SEL", "ENV", "LFO", "EDIT", "GLO")),
                            (281, ("HOME", "SAVE", "ARP", "SEQ", "PLAY/STOP", "REC")))
           for col, name in enumerate(row)]
PAD_HOLE = (849.5, 275.5, 4.5)

# ---- the keys: a bed of silicone, sixteen long keys below, eleven shorter ones above where a piano's black keys are
BED = (45, 402, 1066, 250, 40)
KEY_W = 55
LOW = [(89 + 65.1 * i, 528, 115) for i in range(16)]                     # middle x, top, height
HIGH = [(89 + 65.1 * (i + 0.5), 414, 113, name) for i, name in
        zip((0, 1, 2, 4, 5, 7, 8, 9, 11, 12, 14), ("OP1", "OP2", "OP3", "OP4", "OP5", "OP6", "PIT", "GLO", "MONO", "POLY", ""))]
BED_HOLES = [(89 + 65.1 * (i + 0.5), 527.5, 4) for i in (3, 6, 10, 13)]     # where there is no key above

# ---- the stroke alphabet: each letter on a grid 4 wide and 6 high, as lines ---------------------------------------
O_ = [(1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0)]
P_ = [(0, 6), (0, 0), (3, 0), (4, 1), (4, 2.5), (3, 3.5), (0, 3.5)]
GLYPHS = {
    "A": [[(0, 6), (0, 1), (1, 0), (3, 0), (4, 1), (4, 6)], [(0, 3.6), (4, 3.6)]],
    "B": [[(0, 3), (3, 3), (4, 2), (4, 1), (3, 0), (0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3)]],
    "C": [[(4, 1), (3, 0), (1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5)]],
    "D": [[(0, 0), (3, 0), (4, 1), (4, 5), (3, 6), (0, 6), (0, 0)]],
    "E": [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3.2, 3)]],
    "F": [[(4, 0), (0, 0), (0, 6)], [(0, 3), (3.2, 3)]],
    "G": [[(4, 1), (3, 0), (1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5), (4, 3.2), (2.2, 3.2)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "I": [[(1, 0), (3, 0)], [(2, 0), (2, 6)], [(1, 6), (3, 6)]],
    "K": [[(0, 0), (0, 6)], [(4, 0), (0, 3.4)], [(1.3, 2.4), (4, 6)]],
    "L": [[(0, 0), (0, 6), (4, 6)]],
    "M": [[(0, 6), (0, 0), (2, 3), (4, 0), (4, 6)]],
    "N": [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    "O": [O_],
    "P": [P_],
    "Q": [O_, [(2.4, 4.3), (4.2, 6.3)]],
    "R": [P_, [(2, 3.5), (4, 6)]],
    "S": [[(4, 1), (3, 0), (1, 0), (0, 1), (0, 2), (1, 3), (3, 3), (4, 4), (4, 5), (3, 6), (1, 6), (0, 5)]],
    "T": [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    "U": [[(0, 0), (0, 5), (1, 6), (3, 6), (4, 5), (4, 0)]],
    "V": [[(0, 0), (2, 6), (4, 0)]],
    "X": [[(0, 0), (4, 6)], [(4, 0), (0, 6)]],
    "Y": [[(0, 0), (2, 3), (4, 0)], [(2, 3), (2, 6)]],
    "1": [[(1, 1.2), (2, 0), (2, 6)], [(1, 6), (3, 6)]],
    "2": [[(0, 1), (1, 0), (3, 0), (4, 1), (4, 2.2), (0, 6), (4, 6)]],
    "3": [[(0, 0.9), (1, 0), (3, 0), (4, 1), (4, 2), (3, 3), (1.6, 3)], [(3, 3), (4, 4), (4, 5), (3, 6), (1, 6), (0, 5.1)]],
    "4": [[(3.2, 6), (3.2, 0), (0, 4.2), (4, 4.2)]],
    "-": [[(0.4, 3), (2.6, 3)]],
    "+": [[(0, 3), (3, 3)], [(1.5, 1.5), (1.5, 4.5)]],
}
BOLD_GLYPHS = dict(GLYPHS, I=[[(0, 0), (0, 6)]], M=[[(0, 6), (0, 0), (2.7, 3.4), (5.4, 0), (5.4, 6)]],
                   A=[[(0, 6), (2, 0), (4, 6)], [(0.9, 4.1), (3.1, 4.1)]])
WIDE = {"I": 0, "M": 5.4, "-": 3, "+": 3}                               # (in the bold face; the rest are 4 wide)

# a face: how big a grid square is, how thick the line, the room between two letters, and how the line ends
THIN = dict(ux=2.0, uy=1.8, sw=1.3, room=2.6, glyphs=GLYPHS, wide={}, ends="square", joins="miter")
BOLD = dict(ux=1.55, uy=1.5, sw=2.5, room=3.7, glyphs=BOLD_GLYPHS, wide=WIDE, ends="round", joins="round")
SMALL = dict(BOLD, ux=1.45, uy=1.36, sw=2.3, room=3.5)                    # PLAY over STOP, on one button


def word(text, cx, cy, face, ink):
    """`text` in the stroke alphabet, its middle at (cx, cy)."""
    wide = [face["wide"].get(c, 4) * face["ux"] for c in text]
    x = cx - (sum(wide) + face["room"] * (len(text) - 1)) / 2
    y = cy - 3 * face["uy"]
    d = []
    for c, w in zip(text, wide):
        for line in face["glyphs"][c]:
            d.append("M" + " L".join(f"{x + px * face['ux']:.2f} {y + py * face['uy']:.2f}" for px, py in line))
        x += w + face["room"]
    return (f'<path d="{" ".join(d)}" fill="none" stroke="{ink}" stroke-width="{face["sw"]}" '
            f'stroke-linecap="{face["ends"]}" stroke-linejoin="{face["joins"]}"/>')


def rect(x, y, w, h, r, fill, extra=""):
    return f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{r:.2f}" fill="{fill}"{extra}/>'


def slot(cx, top, long):
    return rect(cx - 3.1, top, 6.2, long, 3.1, SLOT, f' stroke="{SLOT_RIM}" stroke-width="0.9"')


def svg():
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
           rect(0, 0, W, H, 0, CREAM)]
    for x, y, w, h, r in (OCT_PAD, PAD, BED):                              # the silicone, a little past its own edge
        out.append(rect(x - 3, y - 3, w + 6, h + 6, r + 3, BLUE))
    for name, x, y, _ in KNOBS:
        out.append(word(name, x, y - LEGEND_UP, THIN, NAVY))
    for name, x, y, w, h in OCT:
        out.append(word(name, x + w / 2, y + h / 2, BOLD, INK))
    for name, x, y in BUTTONS:
        cx, cy = x + BUTTON_W / 2, y + BUTTON_H / 2
        if "/" in name:
            over, under = name.split("/")
            out += [word(over, cx, cy - 11, SMALL, INK), word(under, cx, cy + 11, SMALL, INK),
                    f'<path d="M{cx - 20.5} {cy} H{cx + 20.5}" stroke="{INK}" stroke-width="1.6"/>']
        else:
            out.append(word(name, cx, cy, BOLD, WHITE if name == "HOME" else INK))
    for cx, cy, r in [PAD_HOLE] + BED_HOLES:
        out.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r}" fill="{HOLE}"/>')
    for cx, top, tall in LOW:
        out.append(slot(cx, top + 28, tall - 56))
    for cx, top, tall, name in HIGH:
        if name:
            out += [slot(cx, top + 33, 31),
                    f'<text x="{cx:.2f}" y="{top + 86}" text-anchor="middle" font-family="Arial, Helvetica, sans-serif" '
                    f'font-weight="700" font-size="14" fill="{INK}">{name}</text>']
        else:
            out.append(slot(cx, top + 30, 60))
    return "\n".join(out + ["</svg>", ""])


if __name__ == "__main__":
    open(sys.argv[1], "w").write(svg())

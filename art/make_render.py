"""SHH-1: a white and grey FM-1, top-down, with baby stickers. Writes an SVG.

Layout follows the FM-1 panel as FM-x draws it (reference crop, 1628 x 1052).

    python3 art/make_render.py OUT.svg [--site] [--decals]

--site is the picture on the landing page, where SHH-1 is a white noise machine and nothing else: each control is
named for what it does on SHH-1 (firmware/src/shh1.c), and the ones that do nothing there are left bare.

--decals is what is printed and stuck on the top of the case, and nothing that stands up from it: the legends, the
stickers, the colours of the recesses and of the buttons' tops, with no light and no shadow drawn in. Just the case
(1588 x 1006). art/make_mockup.py lays it on the model, whose knobs, keys and screen are real.
"""
import math
import random
import sys

random.seed(11)
W, H = 1800, 1300
OX, OY = 86, 112
BODY = (20, 22, 1588, 1006, 46)             # the case in the drawing: x, y, width, height, corner
DECALS = "--decals" in sys.argv[2:]

MONO = "'SF Mono','Menlo','DejaVu Sans Mono',monospace"
ROUND = "'Arial Rounded MT Bold','SF Pro Rounded','Helvetica Neue',sans-serif"

o = []
A = o.append

if DECALS:
    A(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{OX + BODY[0]} {OY + BODY[1]} {BODY[2]} {BODY[3]}" '
      f'width="{BODY[2]}" height="{BODY[3]}">')
else:
    A(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">')
A('''<defs>
<radialGradient id="bg" cx="50%" cy="38%" r="75%">
  <stop offset="0" stop-color="#ffffff"/><stop offset=".55" stop-color="#f6f5f3"/><stop offset="1" stop-color="#e6e5e2"/>
</radialGradient>
<linearGradient id="body" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#faf9f7"/><stop offset="1" stop-color="#eeece9"/>
</linearGradient>
<linearGradient id="bed" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#d9d7d3"/><stop offset="1" stop-color="#e2e0dc"/>
</linearGradient>
<linearGradient id="inset" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#dfddd9"/><stop offset="1" stop-color="#e7e5e1"/>
</linearGradient>
<linearGradient id="keyw" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#f1efec"/>
</linearGradient>
<linearGradient id="keyg" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#cfcdc9"/><stop offset="1" stop-color="#bcbab5"/>
</linearGradient>
<linearGradient id="btn" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#fbfaf8"/><stop offset="1" stop-color="#ecebe7"/>
</linearGradient>
<linearGradient id="skirt" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#dcdad6"/><stop offset="1" stop-color="#bfbdb8"/>
</linearGradient>
<linearGradient id="cap" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#fdfcfb"/><stop offset="1" stop-color="#dddbd7"/>
</linearGradient>
<radialGradient id="scr" cx="50%" cy="40%" r="75%">
  <stop offset="0" stop-color="#222326"/><stop offset="1" stop-color="#151618"/>
</radialGradient>
<linearGradient id="glass" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="#fff" stop-opacity=".07"/><stop offset=".45" stop-color="#fff" stop-opacity="0"/>
</linearGradient>
<linearGradient id="peel" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#d6d2c4"/>
</linearGradient>
<filter id="floor" x="-20%" y="-20%" width="140%" height="150%"><feGaussianBlur stdDeviation="34"/></filter>
<filter id="blur4" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="4"/></filter>
<filter id="blur7" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="7"/></filter>
<filter id="glow" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="9"/></filter>
<filter id="diecut" x="-40%" y="-40%" width="180%" height="180%" color-interpolation-filters="sRGB">
  <feMorphology in="SourceAlpha" operator="dilate" radius="7" result="dil"/>
  <feGaussianBlur in="dil" stdDeviation="2" result="soft"/>
  <feComponentTransfer in="soft" result="edge"><feFuncA type="linear" slope="14" intercept="-6.5"/></feComponentTransfer>
  <feFlood flood-color="#ffffff" result="w"/>
  <feComposite in="w" in2="edge" operator="in" result="border"/>
  <feGaussianBlur in="edge" stdDeviation="5" result="sb"/>
  <feOffset in="sb" dy="5" result="so"/>
  <feComponentTransfer in="so" result="shadow"><feFuncA type="linear" slope=".2"/></feComponentTransfer>
  <feMerge><feMergeNode in="shadow"/><feMergeNode in="border"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
</defs>''')

if not DECALS:
    A(f'<rect width="{W}" height="{H}" fill="url(#bg)"/>')
A(f'<g transform="translate({OX},{OY})">')

# ---- body -------------------------------------------------------------
if DECALS:
    A('<rect x="0" y="0" width="1628" height="1052" fill="url(#body)"/>')
else:
    A('<rect x="52" y="86" width="1524" height="980" rx="70" fill="#3a3731" opacity=".24" filter="url(#floor)"/>')
    A('<rect x="20" y="36" width="1588" height="1006" rx="46" fill="#cfcdc8"/>')
    A('<rect x="20" y="22" width="1588" height="1006" rx="46" fill="url(#body)"/>')
    A('<rect x="21.5" y="23.5" width="1585" height="1003" rx="45" fill="none" stroke="#ffffff" stroke-width="3" opacity=".9"/>')


SITE = "--site" in sys.argv[2:]
AS_SOLD = {"MASTER": "VOLUME", "SELECT": "BREATH", "KNOB1": "NOISE", "KNOB2": "TONE", "KNOB3": "MOBILE", "KNOB4": "SLEEP",
           "OCT-": "OCT-", "OCT+": "OCT+", "HOME": "HOME", "SAVE": "SAVE", "PLAY": "PLAY", "FM-1  ·  SHH-1": "SHH-1"}


def label(x, y, s, size=21, fill="#a9a7a2"):
    if SITE:
        s = AS_SOLD.get(s)
        if not s:
            return
    A(f'<text x="{x}" y="{y}" font-family="{MONO}" font-size="{size}" letter-spacing="1.5" '
      f'text-anchor="middle" fill="{fill}">{s}</text>')


def knob(cx, cy, r, ang=0):
    if DECALS:
        return
    A(f'<g transform="translate({cx},{cy})">')
    A(f'<ellipse cx="0" cy="9" rx="{r + 3}" ry="{r + 1}" fill="#3a3731" opacity=".22" filter="url(#blur7)"/>')
    A(f'<circle r="{r}" fill="url(#skirt)"/>')
    for i in range(36):
        a = math.radians(i * 10)
        x1, y1 = math.sin(a) * (r - 9), -math.cos(a) * (r - 9)
        x2, y2 = math.sin(a) * (r - 2), -math.cos(a) * (r - 2)
        A(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#b3b1ac" stroke-width="2.2" stroke-linecap="round"/>')
    A(f'<circle r="{r - 12}" fill="url(#cap)"/>')
    A(f'<circle r="{r - 12.8}" fill="none" stroke="#ffffff" stroke-width="1.6" opacity=".8"/>')
    A(f'<line x1="0" y1="{-(r - 17)}" x2="0" y2="{-(r - 37)}" stroke="#8d8b86" stroke-width="5" '
      f'stroke-linecap="round" transform="rotate({ang})"/>')
    A('</g>')


def button(x, y, w, h):
    if DECALS:                       # (its top only: the model gives it its sides)
        A(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="#f6f5f2"/>')
        return
    A(f'<rect x="{x}" y="{y + 4}" width="{w}" height="{h}" rx="10" fill="#c9c7c2"/>')
    A(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="url(#btn)" stroke="#dcdad6"/>')


# left knobs; MASTER is turned well down, as it should be
for (cx, cy, name, ang) in [(143, 178, "MASTER", -128), (320, 178, "SELECT", 0),
                            (143, 380, "PRESETS", 0), (320, 380, "ALGORITHM", 0)]:
    label(cx, cy - 73, name)
    knob(cx, cy, 58, ang)

# oct buttons
A('<rect x="66" y="497" width="329" height="80" rx="18" fill="url(#inset)"/>')
for x, name in [(80, "OCT-"), (238, "OCT+")]:
    button(x, 509, 142, 56)
    label(x + 71, 545, name, 20)

# right knobs
for i, cx in enumerate([1189, 1306, 1422, 1539]):
    label(cx, 96, f"KNOB{i + 1}")
    knob(cx, 160, 47, 0)

# button block
A('<rect x="1139" y="287" width="457" height="201" rx="20" fill="url(#inset)"/>')
names = [["FX", "SCL", "ENV", "LFO", "EDIT", "GLO"], ["HOME", "SAVE", "ARP", "SEQ", "PLAY", "REC"]]
for r_, y in enumerate([299, 396]):
    for c_, x in enumerate([1151, 1225, 1298, 1372, 1445, 1519]):
        button(x, y, 64, 80)
        label(x + 32, y + 47, names[r_][c_], 18.5)

# ---- screen -----------------------------------------------------------


def screen():
    A('<rect x="449" y="35" width="654" height="653" rx="32" fill="#26272a"/>')
    A('<rect x="450.5" y="36.5" width="651" height="650" rx="31" fill="none" stroke="#45464a" stroke-width="2"/>')
    A('<rect x="472" y="58" width="610" height="610" rx="8" fill="url(#scr)"/>')
    SX = 777
    # moon and z z z
    A(f'<g transform="translate({SX - 62},196)">'
      '<path d="M12 -44 A46 46 0 1 0 12 44 A35 35 0 1 1 12 -44z" fill="#cfcdc7"/>'
      '<path d="M-26 2 q6 6 12 0" fill="none" stroke="#55565a" stroke-width="3" stroke-linecap="round"/>'
      '</g>')
    for (x, y, s, op) in [(SX + 2, 226, 26, .55), (SX + 30, 196, 34, .7), (SX + 66, 160, 44, .85)]:
        A(f'<text x="{x}" y="{y}" font-family="{ROUND}" font-size="{s}" fill="#cfcdc7" opacity="{op}">z</text>')
    # name
    A(f'<text x="{SX}" y="402" font-family="{ROUND}" font-size="140" letter-spacing="3" text-anchor="middle" '
      f'fill="#e3e1dc" opacity=".22" filter="url(#glow)">SHH-1</text>')
    A(f'<text x="{SX}" y="402" font-family="{ROUND}" font-size="140" letter-spacing="3" text-anchor="middle" '
      f'fill="#e3e1dc">SHH-1</text>')
    # the noise, very calm
    pts = []
    x = 536.0
    while x <= 1018:
        edge = min(1.0, (x - 536) / 60, (1018 - x) / 60)
        pts.append(f"{x:.1f},{470 + random.uniform(-7, 7) * edge:.1f}")
        x += 4.2
    A(f'<polyline points="{" ".join(pts)}" fill="none" stroke="#7d7e82" stroke-width="2.4" stroke-linejoin="round"/>')
    A(f'<text x="{SX}" y="566" font-family="{MONO}" font-size="24" letter-spacing="1.5" text-anchor="middle" fill="#8b8c90">it plays itself.</text>')
    A(f'<text x="{SX}" y="606" font-family="{MONO}" font-size="19" letter-spacing="1.2" text-anchor="middle" fill="#5f6064">keys: xylophone, quietly</text>')
    A('<rect x="472" y="58" width="610" height="610" rx="8" fill="url(#glass)"/>')


if not DECALS:                       # (the model has a screen of its own)
    screen()
label(777, 707, "FM-1  ·  SHH-1", 11, "#b9b7b2")

# ---- keys -------------------------------------------------------------
A('<rect x="45" y="716" width="1538" height="300" rx="44" fill="url(#bed)"/>')
if not DECALS:
    A('<rect x="46" y="717" width="1536" height="298" rx="43" fill="none" stroke="#c9c7c2" stroke-width="2"/>')


def key(cx, y, h, grad, line):
    if DECALS:
        return
    A(f'<rect x="{cx - 37}" y="{y + 8}" width="74" height="{h}" rx="37" fill="#3a3731" opacity=".2" filter="url(#blur4)"/>')
    A(f'<rect x="{cx - 39}" y="{y + 5}" width="78" height="{h}" rx="39" fill="#b5b3ad"/>')
    A(f'<rect x="{cx - 39}" y="{y}" width="78" height="{h}" rx="39" fill="url(#{grad})"/>')
    A(f'<line x1="{cx}" y1="{y + 32}" x2="{cx}" y2="{y + h - 32}" stroke="{line}" stroke-width="4" stroke-linecap="round"/>')


for cx in [165, 258, 351, 536, 628, 814, 906, 999, 1184, 1277, 1462]:
    key(cx, 733, 118, "keyg", "#e4e2de")
for i in range(16):
    key(round(119 + i * 92.6, 1), 868, 132, "keyw", "#dedcd8")


# ---- stickers ---------------------------------------------------------
def sticker(x, y, rot, scale, inner):
    A(f'<g transform="translate({x},{y}) rotate({rot}) scale({scale})"><g filter="url(#diecut)">{inner}</g></g>')


bottle = (
    '<path d="M-17 -40 q0 -16 9 -21 q-1 -15 8 -15 q9 0 8 15 q9 5 9 21z" fill="#eedfca"/>'
    '<rect x="-30" y="-42" width="60" height="22" rx="8" fill="#c6d3df"/>'
    '<rect x="-28" y="-22" width="56" height="96" rx="17" fill="#f3f4f4" stroke="#cdd5dc" stroke-width="3"/>'
    '<path d="M-26.500 22 h53 v35 a15.500 15.500 0 0 1 -15.500 15.500 h-22 a15.500 15.500 0 0 1 -15.500 -15.500z" fill="#fbf7ee"/>'
    '<path d="M-27 4 h15 M-27 22 h11 M-27 40 h15" stroke="#bcc7d1" stroke-width="3" stroke-linecap="round"/>'
)
pacifier = (
    '<circle cx="0" cy="28" r="20" fill="none" stroke="#b7c5d2" stroke-width="9"/>'
    '<path d="M-13 -22 q-2 -30 13 -30 q15 0 13 30z" fill="#f0e0cd"/>'
    '<path d="M-44 -4 q0 -22 44 -22 q44 0 44 22 q0 22 -44 22 q-44 0 -44 -22z" fill="#e7c8c8"/>'
    '<circle cx="-24" cy="-4" r="5" fill="#d7b1b1"/><circle cx="24" cy="-4" r="5" fill="#d7b1b1"/>'
    '<circle cx="0" cy="-4" r="8" fill="#dcb9b9"/>'
)
teddy = (
    '<circle cx="-30" cy="-30" r="17" fill="#d8c7b1"/><circle cx="30" cy="-30" r="17" fill="#d8c7b1"/>'
    '<circle cx="-30" cy="-30" r="8" fill="#eadfce"/><circle cx="30" cy="-30" r="8" fill="#eadfce"/>'
    '<circle r="41" fill="#d8c7b1"/>'
    '<ellipse cx="0" cy="13" rx="19" ry="15" fill="#f0e7da"/>'
    '<ellipse cx="0" cy="6" rx="6.500" ry="4.800" fill="#6b655d"/>'
    '<path d="M0 11 v6 M-7 18 q7 6 14 0" fill="none" stroke="#6b655d" stroke-width="2.600" stroke-linecap="round"/>'
    '<path d="M-23 -8 q6 6 12 0 M11 -8 q6 6 12 0" fill="none" stroke="#6b655d" stroke-width="3" stroke-linecap="round"/>'
)
duck = (
    '<path d="M-46 6 q-20 -8 -24 -28 q22 8 38 2z" fill="#eedfa8"/>'
    '<ellipse cx="-2" cy="20" rx="52" ry="35" fill="#f0e2ae"/>'
    '<circle cx="30" cy="-28" r="29" fill="#f0e2ae"/>'
    '<path d="M54 -32 q26 -3 28 8 q-15 9 -32 3z" fill="#e4bb96"/>'
    '<circle cx="37" cy="-35" r="4.600" fill="#55524d"/>'
    '<path d="M-28 16 q24 -24 48 0 q-22 24 -48 0z" fill="#e5d391"/>'
)
moon = (
    '<path d="M12 -40 A42 42 0 1 0 12 40 A31 31 0 1 1 12 -40z" fill="#ece5c4"/>'
    '<path d="M-22 0 q6 6 12 0" fill="none" stroke="#7a776f" stroke-width="3" stroke-linecap="round"/>'
    '<path d="M-20 15 q5 4 10 1" fill="none" stroke="#7a776f" stroke-width="2.400" stroke-linecap="round"/>'
    '<path d="M-22 -34 q22 -34 58 -20 q-20 2 -26 26 q-14 -12 -32 -6z" fill="#c6d3df"/>'
    '<circle cx="40" cy="-55" r="9" fill="#f5f5f5" stroke="#c6d3df" stroke-width="2"/>'
)
pts_star = []
for i in range(10):
    rr = 30 if i % 2 == 0 else 13.5
    a = math.radians(-90 + i * 36)
    pts_star.append(f"{math.cos(a) * rr:.1f},{math.sin(a) * rr:.1f}")
star = (
    f'<polygon points="{" ".join(pts_star)}" fill="#f0e2ae" stroke="#f0e2ae" stroke-width="9" stroke-linejoin="round"/>'
    '<path d="M-9 0 q4 4 8 0 M1 0 q4 4 8 0" fill="none" stroke="#8a8266" stroke-width="2.200" stroke-linecap="round"/>'
)
cloud = (
    '<circle cx="-27" cy="6" r="21" fill="#dbe4ec"/><circle cx="1" cy="-8" r="27" fill="#dbe4ec"/>'
    '<circle cx="30" cy="6" r="21" fill="#dbe4ec"/><rect x="-46" y="4" width="94" height="23" rx="11.500" fill="#dbe4ec"/>'
    '<path d="M-12 4 q4 4 8 0 M6 4 q4 4 8 0" fill="none" stroke="#8794a0" stroke-width="2.400" stroke-linecap="round"/>'
    '<path d="M-3 13 q4 3 8 0" fill="none" stroke="#8794a0" stroke-width="2.200" stroke-linecap="round"/>'
)
diamond = (
    '<g transform="rotate(45)">'
    '<path d="M-45 -57 H33 L57 -33 V45 a12 12 0 0 1 -12 12 H-45 a12 12 0 0 1 -12 -12 V-45 a12 12 0 0 1 12 -12z" fill="#f1e2a6"/>'
    '<path d="M-39 -48 H29 L48 -29 V39 a9 9 0 0 1 -9 9 H-39 a9 9 0 0 1 -9 -9 V-39 a9 9 0 0 1 9 -9z" fill="none" stroke="#55524d" stroke-width="3.200"/>'
    '<path d="M33 -57 L57 -33 L35 -35z" fill="url(#peel)"/>'
    '</g>'
    f'<text font-family="{ROUND}" text-anchor="middle" fill="#55524d">'
    '<tspan x="0" y="-13" font-size="22">BABY</tspan><tspan x="0" y="7" font-size="16">ON</tspan>'
    '<tspan x="0" y="30" font-size="22">BOARD</tspan></text>'
)

# left strip under the OCT buttons
sticker(140, 650, -82, 0.92, bottle)
sticker(286, 644, 14, 0.88, pacifier)
sticker(386, 652, -9, 0.82, teddy)
# strip between the right knobs and the button block
sticker(1218, 250, 12, 0.78, star)
sticker(1508, 251, -5, 0.74, cloud)
# the big free corner, lower right
sticker(1232, 600, -6, 1.16, diamond)
sticker(1386, 614, 5, 0.96, duck)
sticker(1524, 606, 8, 0.9, moon)

A('</g></svg>')
open(sys.argv[1], 'w').write("\n".join(o))
print("wrote", sys.argv[1], len("\n".join(o)), "bytes")

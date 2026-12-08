#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""A film of SHH-1, to see and hear it without an FM-1: the firmware itself (the host build, tests/host.c) plays a
scripted minute; its screen is laid into the render (art/shh-1-render.png), the keys and knobs it is given light
up, a caption says what is happening, and the sound is the WAV the same run leaves.

    python3 tools/demo_film.py                      -> docs/shh-1-demo.mp4, docs/mobile.gif, docs/screen.png
    python3 tools/demo_film.py --out X.mp4 --work DIR   (needs Pillow, cc and ffmpeg)

The sound is what the FM-1 sends to its output with MASTER all the way up, not what its small speaker makes of it.
"""
import argparse
import platform
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FPS = 25

# ---- the minute: (seconds, what the caption says from then on) and the panel's part
CAPTIONS = [
    (0.0, "It starts by itself: a soft noise that breathes, and the mobile chimes"),
    (10.2, "White keys: a xylophone with no wrong notes"),
    (20.2, "Black keys: the mobile's bells"),
    (27.8, "KNOB 2 changes the tone: rain"),
    (33.8, "KNOB 2: deep"),
    (39.8, "KNOB 2: shh"),
    (45.8, "KNOB 2: soft, where it starts"),
    (48.3, "KNOB 3: the mobile chimes more often"),
    (60.8, "KNOB 4: a sleep timer, 15 to 120 minutes"),
    (67.6, "PLAY: hush"),
]
END_S = 74.0
# keys: (seconds, the keys' numbers, 0 = F3 .. 26 = G5), each held a quarter of a second
KEYS = [(10.5, [12]), (11.1, [16]), (11.7, [18]), (12.6, [19]), (13.2, [18]), (13.8, [16]), (14.7, [14]), (15.3, [12]),
        (16.2, [9]), (16.8, [11]), (17.4, [12]), (18.6, [7, 9]),
        (20.5, [3]), (21.9, [5]), (23.3, [8]), (24.7, [10]), (26.1, [13])]
# knobs: (seconds, the encoder as scripts name it (0 SELECT, 2..5 KNOB 1..4), detents)
KNOBS = [(28.0, 3, 1), (34.0, 3, 1), (40.0, 3, -3), (46.0, 3, 1), (48.5, 4, 5), (59.0, 4, -5),
         (61.0, 5, 1), (63.0, 5, 1), (65.0, 5, -2)]
BUTTONS = [(68.0, 12)]                              # PLAY

# ---- the render (art/make_render.py): where things are in its 1800 x 1300, and the film's scale (the glass 480 px)
OX, OY = 86, 112
GLASS = (472 + OX, 58 + OY, 610)
SCALE = 480 / 610
KNOB_AT = {0: (320 + OX, 178 + OY, 58), 2: (1189 + OX, 160 + OY, 47), 3: (1306 + OX, 160 + OY, 47),
           4: (1422 + OX, 160 + OY, 47), 5: (1539 + OX, 160 + OY, 47)}
BUTTON_AT = {12: (1445 + OX, 396 + OY, 64, 80)}
BLACK_CX = [165, 258, 351, 536, 628, 814, 906, 999, 1184, 1277, 1462]
BLACK_KEYS = [1, 3, 5, 8, 10, 13, 15, 17, 20, 22, 25]
WHITE_KEYS = [k for k in range(27) if k not in BLACK_KEYS]
TOUCH = (128, 172, 212)                             # the colour of a touch: the sky's blue, a little deeper


def key_box(k):
    if k in BLACK_KEYS:
        cx, y, h = BLACK_CX[BLACK_KEYS.index(k)], 733, 118
    else:
        cx, y, h = 119 + WHITE_KEYS.index(k) * 92.6, 868, 132
    return cx - 39 + OX, y + OY, 78, h


def s(v):
    return int(round(v * SCALE))


def run_firmware(work):
    """Build the host firmware, play the minute: the frames (240 x 240 PPM), the WAV, what the panel was given."""
    work.mkdir(parents=True, exist_ok=True)
    for old in work.glob("film-*.ppm"):
        old.unlink()
    lines = []
    for t, keys in KEYS:
        lines.append((int(t * 1000), f"keys {sum(1 << k for k in keys):#x}"))
        lines.append((int(t * 1000) + 250, "keys 0"))
    lines += [(int(t * 1000), f"enc {e} {n}") for t, e, n in KNOBS]
    lines += [(int(t * 1000), f"btn {b}") for t, b in BUTTONS]
    script = work / "film.txt"
    script.write_text("".join(f"{t} {what}\n" for t, what in sorted(lines)) + f"{int(END_S * 1000)} end\n")
    version = re.search(r"^## (\d+\.\d+)", (ROOT / "CHANGELOG.md").read_text(), re.M)[1]
    exe = work / "shh1-film"
    cmd = ["cc", "-O2", "-Wall", "-Wno-unused-function", "-DDINGHY_HOST", f'-DAPP_VER="{version}"', "-Ifirmware/hal",
           "-Ifirmware/src", "-Ifirmware/gen", "-o", str(exe), "firmware/src/shh1.c"]
    if platform.system() == "Darwin":
        cmd.insert(1, "-Dsection(x)=unused")
    subprocess.run(cmd, cwd=ROOT, check=True)
    log = subprocess.run([str(exe), str(work / "film"), str(script), str(FPS)], cwd=ROOT, check=True,
                         capture_output=True, text=True).stdout
    dark = [(int(m[1]), m[2] == "0") for m in re.finditer(r"^\s*(\d+) ms  backlight (\d)", log, re.M)]
    held = [int(line.split()[1]) for line in (work / "film-log.txt").read_text().splitlines()]
    return sorted(work.glob("film-*.ppm")), work / "film.wav", held, dark


def base_picture():
    """The render at the film's size (even numbers of pixels, as H.264 wants)."""
    im = Image.open(ROOT / "art" / "shh-1-render.png").convert("RGB")
    w, h = s(1800) & ~1, s(1300) & ~1
    return im.resize((s(1800), s(1300)), Image.LANCZOS).crop((0, 0, w, h))


def film(out, work):
    frames, wav, held, dark = run_firmware(work)
    base = base_picture()
    font = ImageFont.truetype("/System/Library/Fonts/Avenir Next.ttc", 30, index=5)
    gx, gy, gw = s(GLASS[0]), s(GLASS[1]), 480
    round_glass = Image.new("L", (gw, gw), 0)
    ImageDraw.Draw(round_glass).rounded_rectangle((0, 0, gw - 1, gw - 1), 6, fill=255)
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{base.width}x{base.height}",
         "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-af", f"afade=t=out:st={END_S - 0.6}:d=0.6", "-movflags", "+faststart", "-shortest",
         str(out)], stdin=subprocess.PIPE)
    for i, path in enumerate(frames):
        t = i / FPS
        im = base.copy()
        off = [d for ms, d in dark if ms <= t * 1000]
        lcd = Image.new("RGB", (gw, gw), (12, 13, 15)) if off and off[-1] else Image.open(path).convert("RGB").resize((gw, gw), Image.NEAREST)
        im.paste(lcd, (gx, gy), round_glass)
        touch = Image.new("RGBA", im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(touch)
        for k in range(27):                          # the keys held
            if held[min(i, len(held) - 1)] >> k & 1:
                x, y, w, h = key_box(k)
                d.rounded_rectangle((s(x), s(y), s(x + w), s(y + h)), s(39), fill=TOUCH + (150,))
        for tk, e, _ in KNOBS:                       # a knob just turned: a ring that fades
            if 0 <= t - tk < 1.2:
                cx, cy, r = KNOB_AT[e]
                d.ellipse((s(cx - r - 7), s(cy - r - 7), s(cx + r + 7), s(cy + r + 7)), outline=TOUCH + (int(230 * (1 - (t - tk) / 1.2)),), width=5)
        for tb, b in BUTTONS:
            if 0 <= t - tb < 0.6:
                x, y, w, h = BUTTON_AT[b]
                d.rounded_rectangle((s(x), s(y), s(x + w), s(y + h)), s(10), fill=TOUCH + (int(170 * (1 - (t - tb) / 0.6)),))
        im.paste(touch, (0, 0), touch)
        text = [c for t0, c in CAPTIONS if t0 <= t][-1]
        ImageDraw.Draw(im).text((im.width // 2, 52), text, font=font, fill=(112, 124, 138), anchor="mm")
        ff.stdin.write(im.tobytes())
    ff.stdin.close()
    if ff.wait():
        raise SystemExit("ffmpeg failed")
    return frames


def stills(frames):
    """The README's pictures, from the same run: the screen alone, 2x."""
    big = lambda p: Image.open(p).convert("RGB").resize((480, 480), Image.NEAREST)
    big(frames[int(8.0 * FPS)]).save(ROOT / "docs" / "screen.png")
    seq = [big(p).quantize(64, dither=Image.NONE) for p in frames[int(3.2 * FPS):int(19.2 * FPS):4]]     # 16 s, 6 a second
    seq[0].save(ROOT / "docs" / "mobile.gif", save_all=True, append_images=seq[1:], duration=160, loop=0, optimize=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "docs" / "shh-1-demo.mp4")
    ap.add_argument("--work", type=Path, default=ROOT / "build" / "film")
    a = ap.parse_args()
    frames = film(a.out, a.work)
    stills(frames)
    print(a.out, f"{len(frames) / FPS:.0f} s")


if __name__ == "__main__":
    main()

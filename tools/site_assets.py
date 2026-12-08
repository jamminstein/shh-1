#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""What SHH-1's landing page (the folder ../shh, https://jamminstein.github.io/shh/) shows and plays, made from the
firmware itself so the page cannot drift from the machine:

    sound/{shh,soft,rain,deep}.mp3   seven seconds of each tone, one breath long, that loop without a seam
    sound/notes.flac                 the five bells and the sixteen bars, one after the other
    sound/sounds.json                where each is in those files, and the mobile's paces
    img/{star,teddy,moon,duck,cloud}.svg   the pendants (the drawings of tools/gen_sprites.py)
    img/shh-1.webp, img/shh-1-900.webp, img/og.jpg   the render with the screen as it is now, and its controls
                                     named for what they do here (art/make_render.py --site): on the page
                                     SHH-1 is a white noise machine and nothing else
    img/shh-1-float.webp, img/shh-1-float-1000.webp   the machine as the object it really is (an FM-1, measured
                                     in art/fm1_panel.py), this screen on it, afloat with no background
                                     (art/make_mockup.py: Blender)

    python3 tools/site_assets.py [--out ../shh]       (needs numpy, Pillow, cc, ffmpeg, Google Chrome, Blender)
"""
import argparse
import json
import platform
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import gen_sprites  # noqa: E402

FS = 44100
SRC = (ROOT / "firmware" / "src" / "shh1.c").read_text()
TONES = ["shh", "soft", "rain", "deep"]             # KNOB 2, in its order; it starts on soft
BELL_KEYS = [13, 3, 5, 8, 10]                       # the black keys that ring A5 C5 D5 E5 G5: star teddy moon duck cloud
BAR_KEYS = [0, 2, 4, 6, 7, 9, 11, 12, 14, 16, 18, 19, 21, 23, 24, 26]
BAR_NAMES = ["G3", "A3", "C4", "D4", "E4", "G4", "A4", "C5", "D5", "E5", "G5", "A5", "C6", "D6", "E6", "G6"]
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"


def numbers(name):
    """The numbers of a table in shh1.c."""
    body = re.search(name + r"\[[^\]]*\]\s*=\s*\{([^}]*)\}", SRC)[1]
    return [int(v.rstrip("u"), 0) for v in re.findall(r"-?(?:0x[0-9A-Fa-f]+|\d+)u?", body)]


def build(work):
    work.mkdir(parents=True, exist_ok=True)
    exe = work / "shh1-site"
    cmd = ["cc", "-O2", "-Wall", "-Wno-unused-function", "-DDINGHY_HOST", '-DAPP_VER="site"', "-Ifirmware/hal",
           "-Ifirmware/src", "-Ifirmware/gen", "-o", str(exe), "firmware/src/shh1.c"]
    if platform.system() == "Darwin":
        cmd.insert(1, "-Dsection(x)=unused")
    subprocess.run(cmd, cwd=ROOT, check=True)
    return exe


def play(exe, work, name, script):
    """Run a script on the host firmware: its sound (frames x 2, float) and the path its screens start with."""
    path = work / f"{name}.txt"
    path.write_text(script.strip() + "\n")
    subprocess.run([str(exe), str(work / name), str(path)], cwd=ROOT, check=True, capture_output=True)
    with wave.open(str(work / f"{name}.wav")) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").reshape(-1, 2).astype(np.float64)


def write_wav(path, x):
    x = np.clip(np.round(x), -32767, 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1 if x.ndim == 1 else x.shape[1])
        w.setsampwidth(2)
        w.setframerate(FS)
        w.writeframes(x.tobytes())


def ffmpeg(src, dst, *args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), *args, str(dst)], check=True)


def noise_loops(exe, work, out):
    """Each tone for exactly one breath, its end faded into its start (two stretches of noise, so at equal power):
    it loops with no seam. A quarter second of the loop is repeated before and after it, so the loop points sit
    well inside the file whatever an MP3 decoder pads it with."""
    period = round(2 ** 32 / int(re.search(r"#define BREATH_INC (\d+)u", SRC)[1]) * 256)      # frames in one breath
    fade, t0, margin = FS // 2, 8 * FS, FS // 4
    up = np.sin(np.linspace(0.0, np.pi / 2, fade))[:, None]
    peak_at = []
    for i, tone in enumerate(TONES):
        x = play(exe, work, tone, f"100 enc 4 -20\n100 enc 3 {i - 1}\n17000 end")           # (the mobile still)
        body = x[t0:t0 + period].copy()
        body[:fade] = x[t0:t0 + fade] * up + x[t0 + period:t0 + period + fade] * up[::-1]
        hop = FS // 20
        env = np.array([np.sqrt(np.mean(body[k:k + hop] ** 2)) for k in range(0, period - hop, hop)])
        c = np.sum(env * np.exp(-2j * np.pi * (np.arange(len(env)) * hop + hop / 2) / period))
        peak_at.append(float((-np.angle(c) / (2 * np.pi)) % 1.0 * period / FS))               # where the breath is fullest
        write_wav(work / f"{tone}-loop.wav", np.concatenate([body[-margin:], body, body[:margin]]))
        ffmpeg(work / f"{tone}-loop.wav", out / "sound" / f"{tone}.mp3", "-c:a", "libmp3lame", "-q:a", "2")
    return {"start": margin / FS, "length": period / FS, "breath_peak": float(np.mean(peak_at)),
            "breath_depth": numbers("BREATH_Q15")[3] / 32768}


def notes(exe, work, out):
    """The bells and the bars alone (noise off, the mobile still), each cut from its first sample to where it has
    nearly died away (48 dB down, or 4 s of a bell, 2.6 s of a bar: the rest is faded), laid end to end."""
    lines, at, t = [], [], 3000
    for k in BELL_KEYS + BAR_KEYS:
        lines += [f"{t} keys {1 << k:#x}", f"{t + 200} keys 0"]
        at.append(t)
        t += 6000 if len(at) <= 5 else 5000          # (a bell rings longer than a bar)
    x = play(exe, work, "notes", "100 enc 2 -20\n100 enc 4 -20\n100 enc 0 -20\n" + "\n".join(lines) + f"\n{t} end")
    assert np.abs(x[FS:, 0] - x[FS:, 1]).max() < 2, "a key is not in the middle"     # (the first second: the noise, going)
    mono = x.mean(axis=1)
    gap, pos, parts, where = np.zeros(FS // 20), 0, [], []
    for i, ms in enumerate(at):
        a = int(ms * FS / 1000) - FS // 100
        b = int((at[i + 1] if i + 1 < len(at) else t) * FS / 1000) - FS // 50
        s = mono[a:b]
        loud = np.flatnonzero(np.abs(s) > np.abs(s).max() * 0.004)
        s = s[loud[0]:min(loud[-1] + 1, loud[0] + int((4.0 if i < 5 else 2.6) * FS))].copy()
        tail = min(len(s), FS // 5)
        s[-tail:] *= np.linspace(1.0, 0.0, tail) ** 2
        where.append({"at": pos / FS, "dur": len(s) / FS})
        parts += [s, gap]
        pos += len(s) + len(gap)
    write_wav(work / "notes.wav", np.concatenate(parts))
    # 24 kHz is plenty: the highest partial is 6.3 kHz, and above 11 kHz there is 68 dB less than nothing much
    ffmpeg(work / "notes.wav", out / "sound" / "notes.flac", "-ar", "24000", "-c:a", "flac", "-compression_level", "8")
    bars = [dict(w, name=n) for w, n in zip(where[5:], BAR_NAMES)]
    return {"bells": where[:5], "bars": bars}, float(np.abs(mono).max())


def shot(svg, png, size, times=2):
    """An SVG as headless Chrome draws it, `times` its size."""
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--force-device-scale-factor={times}",
                    f"--window-size={size[0]},{size[1]}", f"--screenshot={png}", svg.as_uri()], check=True,
                   capture_output=True)
    return png


def drawn(work, name, size):
    """art/make_render.py's drawing as the page shows it (--site), at twice its size, as art/shh-1-render.png was.
    Returns the PNG's path."""
    svg, png = (work / f"{name}.svg").resolve(), (work / f"{name}.png").resolve()
    subprocess.run([sys.executable, str(ROOT / "art" / "make_render.py"), str(svg), "--site"], check=True,
                   capture_output=True)
    return shot(svg, png, size)


def lit(screen):
    """The firmware's screen (240 x 240) as the glass shows it: five times the size, a rim of sky around it."""
    glass = Image.new("RGB", (1220, 1220), screen.getpixel((0, 0)))
    glass.paste(screen.resize((1200, 1200), Image.NEAREST), (10, 10))
    return glass


def mockup(work, out, screen):
    """SHH-1 as the object it is, afloat: Blender builds an FM-1 from its measures (art/fm1_panel.py, whose drawing
    of what is printed on the machine goes on the model), puts this screen on it and photographs it with nothing
    behind (art/make_mockup.py). Cut to the machine and saved with its transparency."""
    svg, panel = (work / "fm1-panel.svg").resolve(), (work / "fm1-panel.png").resolve()
    lcd, png = (work / "lcd.png").resolve(), (work / "float.png").resolve()
    subprocess.run([sys.executable, str(ROOT / "art" / "fm1_panel.py"), str(svg)], check=True, capture_output=True)
    shot(svg, panel, (1159, 695), times=3)
    screen.resize((1200, 1200), Image.NEAREST).save(lcd)
    subprocess.run([BLENDER, "-b", "--factory-startup", "-P", str(ROOT / "art" / "make_mockup.py"), "--",
                    str(panel), str(lcd), str(png)], check=True, capture_output=True)
    im = Image.open(png).convert("RGBA")
    x0, y0, x1, y1 = im.getbbox()
    im = im.crop((x0 - 8, y0 - 8, x1 + 8, y1 + 8))
    for name, width in (("shh-1-float.webp", 2000), ("shh-1-float-1000.webp", 1000)):
        small = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
        small.save(out / "img" / name, quality=86, method=6)
    return small.size[0] * 2, small.size[1] * 2          # (what the page should say the picture measures)


def pictures(exe, work, out):
    for name, viewbox, width, body in gen_sprites.PENDANTS:
        x, y, w, h = (float(v) for v in viewbox.split())
        (out / "img" / f"{name}.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{viewbox}" width="{w:g}" height="{h:g}">{body}</svg>\n')
    # the render's glass is 1220 px at (1116, 340); the screen goes in at 5x
    play(exe, work, "screen", "100 enc 4 -20\n6000 shot\n6500 end")
    screen = Image.open(work / "screen-6000.ppm").convert("RGB")
    im = Image.open(drawn(work, "render-site", (1800, 1300))).convert("RGB")
    assert im.size == (3600, 2600), im.size
    glass = lit(screen)
    mask = Image.new("L", glass.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, 1219, 1219), 16, fill=255)
    im.paste(glass, (1116, 340), mask)
    im.resize((1800, 1300), Image.LANCZOS).save(out / "img" / "shh-1.webp", quality=86, method=6)
    im.resize((900, 650), Image.LANCZOS).save(out / "img" / "shh-1-900.webp", quality=84, method=6)
    card = Image.new("RGB", (1200, 630), im.getpixel((8, 8)))
    small = im.resize((872, 630), Image.LANCZOS)
    card.paste(small, ((1200 - 872) // 2, 0))
    card.save(out / "img" / "og.jpg", quality=88)
    print("the floating one measures", mockup(work, out, screen))
    return [name for name, *_ in gen_sprites.PENDANTS]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT.parent / "shh")
    ap.add_argument("--work", type=Path, default=ROOT / "build" / "site")
    a = ap.parse_args()
    for d in ("sound", "img"):
        (a.out / d).mkdir(parents=True, exist_ok=True)
    exe = build(a.work)
    loop = noise_loops(exe, a.work, a.out)
    where, note_peak = notes(exe, a.work, a.out)
    names = pictures(exe, a.work, a.out)
    block = 256 / FS                                 # the firmware moves the mobile once per block of sound
    inc, start, pan = numbers("PEND_INC"), numbers("pend_ph"), numbers("PEND_PAN")
    pendants = [{"name": n, "period": 2 ** 32 / inc[k] * block, "phase": start[k] / 2 ** 32, "pan": pan[k] / 128}
                for k, n in enumerate(names)]
    manifest = {"loop": loop, "tones": {t: f"sound/{t}.mp3" for t in TONES}, "notes": dict(where, file="sound/notes.flac"),
                "pendants": pendants, "chance": numbers("MOBILE_P16")[4] / 65536}
    (a.out / "sound" / "sounds.json").write_text(json.dumps(manifest, indent=1) + "\n")
    for p in sorted((a.out / "sound").iterdir()) + sorted((a.out / "img").iterdir()):
        print(f"{p.stat().st_size:9d}  {p.relative_to(a.out)}")
    print(f"loudest note sample {note_peak:.0f} of 32767; a breath {loop['length']:.3f} s, fullest at {loop['breath_peak']:.2f} s")


if __name__ == "__main__":
    main()

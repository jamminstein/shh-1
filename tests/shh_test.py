# SPDX-License-Identifier: GPL-3.0-only
"""SHH-1 on the host (tests/host.c): what a night with it should sound and look like.

    python3 tests/shh_test.py            (needs numpy and Pillow; builds build/host/shh1-test*)

Each test runs the real firmware/src/shh1.c against a script of knob turns, key presses and time, and listens to
the WAV it leaves (the sound as the FM-1 sends it over USB, MASTER all the way up) or looks at its screens.

The panel, as scripts name it: enc 0 SELECT (breath), enc 2..5 KNOB 1..4 (noise, tone, mobile, sleep);
btn 0 OCT-, 1 OCT+, 8 HOME, 9 SAVE, 12 PLAY; keys: bit k = key k, 0 = F3 .. 26 = G5.

The same nights on the package itself, run by an emulated FM-1 instead of this computer's build of shh1.c:

    SHH_EMU=.../fm1-live SHH_FWSC=build/shh1-X.Y.fwsc python3 tests/shh_test.py

(fm1-live of https://github.com/joakimeriksson/fm1-emu, headless; the sound is then what the chip sends to its
converter, MASTER all the way up.) The tests that need a build of their own or the harness's log are skipped
there: tests/emu_test.py tries those things on the package as it is.
"""
import os
import platform
import re
import subprocess
import sys
import unittest
import wave
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "host"
FS = 44100
FULL = 32767.0

# knobs to their ends, in one script line each
NOISE_OFF = "100 enc 2 -20"
MOBILE_STILL = "100 enc 4 -20"
BREATH_OFF = "100 enc 0 -20"

EMU = os.environ.get("SHH_EMU")                                 # fm1-live: the nights run on the package, emulated
PKG = Path(os.environ.get("SHH_FWSC") or ROOT / "build" / "shh1.fwsc").resolve()
LCD = (370, 42)                                                 # the screen in fm1-live's picture of the panel, twice its size

_built = {}
_runs = {}
_boot = []
_nights = []


def emulate(keys, ms, out, flash=None, env=()):
    """fm1-live runs the package for `ms` milliseconds from the chip's reset, with `keys` its script of the panel
    (ms:ID a button or key down, ms:ID^ up, ms:eN:CLICKS a knob, ms:mHEX MIDI in, ms:pot:N MASTER). Leaves
    `out`.raw (the sound, s16le stereo) and `out`.panel.ppm (the panel at the end); gives what it printed."""
    script = Path(str(out) + ".keys")
    script.write_text(keys)
    cmd = [EMU, "--fwsc", str(PKG), "--bench", str(ms)] + (["--flash", str(flash)] if flash else [])
    r = subprocess.run(cmd, cwd=OUT, capture_output=True, text=True,
                       env=dict(os.environ, FM1_BENCH_KEYS="@" + str(script), FM1_BENCH_WAV=str(out) + ".raw",
                                FM1_BENCH_PANEL=str(out) + ".panel.ppm", **dict(env)))
    if r.returncode or "halt" in r.stderr:
        raise RuntimeError(f"the emulated FM-1 stopped:\n{r.stdout[-600:]}\n{r.stderr[-1200:]}")
    return r.stdout + r.stderr


def emu_boot():
    """How long after its reset the emulated FM-1 starts to sound (ms): the nights' scripts count from there, as
    this computer's harness counts from the firmware's first block of sound."""
    if not _boot:
        OUT.mkdir(parents=True, exist_ok=True)
        emulate("0:pot:1023", 1000, OUT / "emu-boot")
        _boot.append(1000 - round((OUT / "emu-boot.raw").stat().st_size / 4 * 1000 / FS))
    return _boot[0]


def emu_keys(script):
    """A night's script as fm1-live takes it, the time it ends (ms) and the times it wants the screen. A knob
    there turns as a hand turns it, a detent in 8 ms: a turn waits until that knob's last one is over (the harness
    here turns 20 detents in no time, and scripts turn a knob down and up again 100 ms apart)."""
    boot = emu_boot()
    out, held, end, shots, turning = ["0:pot:1023"], 0, None, [], {}
    for line in script.strip().splitlines():
        t, what, *args = line.split()
        at = int(t) + boot
        if what == "end":
            end = int(t)
        elif what == "shot":
            shots.append(int(t))
        elif what == "enc":
            at = max(at, turning.get(args[0], 0))
            turning[args[0]] = at + 8 * abs(int(args[1])) + 24
            out.append(f"{at}:e{args[0]}:{int(args[1]):+d}")
        elif what == "btn":                                     # a tap
            out += [f"{at}:{args[0]}", f"{at + 120}:{args[0]}^"]
        elif what in ("btndown", "btnup"):
            out.append(f"{at}:{args[0]}" + ("^" if what == "btnup" else ""))
        elif what == "keys":                                    # the keys that are down from now on: bit k = key 14 + k
            mask = int(args[0], 0)
            out += [f"{at}:{14 + k}" + ("" if mask >> k & 1 else "^") for k in range(27) if (mask ^ held) >> k & 1]
            held = mask
        elif what == "midi":
            out.append(f"{at}:m" + "".join(f"{int(a, 0):02x}" for a in args))
        else:
            raise ValueError(f"the emulator has no '{what}': {line}")
    return ",".join(out), end, shots


def emu_screen(panel):
    """The FM-1's screen out of fm1-live's picture of the panel: 240 x 240, as the chip sent it."""
    im = Image.open(panel).convert("RGB")
    return im.crop((LCD[0], LCD[1], LCD[0] + 480, LCD[1] + 480)).resize((240, 240), Image.NEAREST)


def build(defs=()):
    """The host build of shh1.c with these extra defines (once per set)."""
    key = tuple(defs)
    if key not in _built:
        OUT.mkdir(parents=True, exist_ok=True)
        exe = OUT / ("shh1-test" + ("-" + str(len(_built)) if _built else ""))
        cmd = ["cc", "-O2", "-Wall", "-Wno-unused-function", "-DDINGHY_HOST", '-DAPP_VER="test"', *defs,
               "-Ifirmware/hal", "-Ifirmware/src", "-Ifirmware/gen", "-o", str(exe), "firmware/src/shh1.c"]
        if platform.system() == "Darwin":           # Mach-O section names (tests/run_host.sh has the same)
            cmd.insert(1, "-Dsection(x)=unused")
        subprocess.run(cmd, cwd=ROOT, check=True)
        _built[key] = exe
    return _built[key]


class Night:
    """One run: .x the sound (frames x 2, int16 as float), .log the harness's lines, .shot(ms) a screen."""

    def __init__(self, script, defs=(), flash=None, env=()):
        if EMU:
            return self.emulated(script, defs, flash, env)
        exe = build(defs)
        n = len(_runs)
        self.base = OUT / f"night-{n}"
        for old in OUT.glob(f"night-{n}-*.ppm"):
            old.unlink()
        path = OUT / f"night-{n}.txt"
        path.write_text(script.strip() + "\n")
        self.log = subprocess.run([str(exe), str(self.base), str(path)], cwd=ROOT, check=True,
                                  capture_output=True, text=True).stdout
        with wave.open(str(self.base) + ".wav") as w:
            assert w.getframerate() == FS and w.getnchannels() == 2 and w.getsampwidth() == 2
            self.raw = w.readframes(w.getnframes())
        self.x = np.frombuffer(self.raw, dtype="<i2").reshape(-1, 2).astype(np.float64)
        self.mono = self.x.mean(axis=1)

    def emulated(self, script, defs, flash, env):
        """The same night on the package, in the emulator. A screen asked for at some time is a run of its own up
        to that time (fm1-live shows the panel as a run ends); .screen is the screen as the night ends. `flash`:
        the chip's flash is this file, read as the night starts if it is there and written back as it ends (what
        SAVE keeps, kept); `env`: more of fm1-live's switches."""
        if defs:
            raise unittest.SkipTest("needs a build of its own: tests/emu_test.py tries it on the package as it is")
        OUT.mkdir(parents=True, exist_ok=True)
        _nights.append(script)
        self.base = OUT / f"emu-{len(_nights)}"
        keys, end, shots = emu_keys(script)
        assert not (shots and flash), "a screen on the way is a run of its own: it would start from the flash as this one left it"
        self.log = emulate(keys, end + emu_boot(), self.base, flash, env)
        self.raw = Path(str(self.base) + ".raw").read_bytes()
        self.x = np.frombuffer(self.raw, dtype="<i2").reshape(-1, 2).astype(np.float64)
        self.mono = self.x.mean(axis=1)
        self.screen = np.asarray(emu_screen(str(self.base) + ".panel.ppm")).astype(np.int32)
        for t in shots:
            emulate(keys, t + emu_boot(), f"{self.base}-{t}")
            emu_screen(f"{self.base}-{t}.panel.ppm").save(f"{self.base}-{t}.ppm")

    def seg(self, t0, t1, ch=None):
        a = self.mono if ch is None else self.x[:, ch]
        return a[int(t0 * FS):int(t1 * FS)]

    def rms(self, t0, t1):
        return float(np.sqrt(np.mean(self.seg(t0, t1) ** 2)))

    def peak(self, t0=0.0, t1=1e9):
        return float(np.abs(self.x[int(t0 * FS):int(min(t1, len(self.x) / FS) * FS)]).max())

    def tone(self, f, t0, t1):
        """The amplitude of a sine of f Hz in t0..t1 (a sine of amplitude A reads A)."""
        s = self.seg(t0, t1)
        n = np.arange(len(s))
        return float(2.0 * abs(np.dot(s, np.exp(-2j * np.pi * f * n / FS))) / len(s))

    def band(self, f0, f1, t0, t1):
        """The power between f0 and f1 Hz in t0..t1."""
        s = self.seg(t0, t1)
        p = np.abs(np.fft.rfft(s * np.hanning(len(s)))) ** 2
        f = np.fft.rfftfreq(len(s), 1.0 / FS)
        return float(p[(f >= f0) & (f < f1)].sum())

    def follow(self, f, hop=0.05):
        """How loud f Hz is over time: one value per hop seconds, each from 2 hops under a Hann window (a note
        31 Hz away, the nearest a semitone gets up here, then reads under 3 %; while one is being struck, 10 %)."""
        n = np.arange(len(self.mono))
        z = self.mono * np.exp(-2j * np.pi * f * n / FS)
        h = int(hop * FS)
        w = np.hanning(2 * h)
        k = len(z) // h - 1
        return np.array([2.0 * abs(np.dot(z[i * h:i * h + 2 * h], w)) / w.sum() for i in range(k)])

    def strikes(self, f, floor=300.0, hop=0.05):
        """The times (s) a note of f Hz is struck: its level jumps up from next to nothing. (The floor is above
        what a neighbour's strike leaks, well below a chime: 1270 at its softest.)"""
        m = self.follow(f, hop)
        out = []
        for k in range(3, len(m)):
            if m[k] > floor and m[k] > 3.0 * m[k - 3] and (not out or k * hop - out[-1] > 1.0):
                out.append(k * hop)
        return out

    def logged(self, what):
        """The times (ms) of the harness's log lines that contain `what`."""
        if EMU:
            raise unittest.SkipTest("only this computer's harness logs that: tests/emu_test.py looks at the chip instead")
        return [int(m.group(1)) for m in re.finditer(r"^\s*(\d+) ms  (.*)$", self.log, re.M) if what in m.group(2)]

    def shot(self, ms):
        return np.asarray(Image.open(f"{self.base}-{ms}.ppm").convert("RGB")).astype(np.int32)


def night(script, defs=()):
    key = (script, tuple(defs))
    if key not in _runs:
        _runs[key] = Night(script, defs)
    return _runs[key]


def db(ratio):
    return 20.0 * np.log10(max(ratio, 1e-12))


def sky_of(img):
    """The colour most of a screen is, and how much of the screen it is (0..1)."""
    colours, counts = np.unique(img.reshape(-1, 3), axis=0, return_counts=True)
    return colours[counts.argmax()], float(counts.max()) / (img.shape[0] * img.shape[1])


def unlike(img, colour, by=12):
    """Where a screen is not that colour (True per pixel): off by more than `by`, the three channels summed."""
    return np.abs(img - colour).sum(axis=2) > by


def contrast(a, b):
    """How well colour a reads on colour b: the WCAG contrast ratio, 1 (the same) .. 21 (black on white)."""
    def lum(c):
        c = np.asarray(c, dtype=np.float64) / 255.0
        c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
        return float(c @ np.array([0.2126, 0.7152, 0.0722]))
    lo, hi = sorted((lum(a), lum(b)))
    return (hi + 0.05) / (lo + 0.05)


# notes, in Hz (equal temperament, A4 = 440)
G3, C4, E4, A4, C5, D5, E5, G5, A5 = 196.00, 261.63, 329.63, 440.00, 523.25, 587.33, 659.26, 783.99, 880.00
CS5, F5, AS5 = 554.37, 698.46, 932.33          # never in a lullaby here
PENDANTS = (C5, D5, E5, G5, A5)


class TheNoise(unittest.TestCase):
    def test_it_starts_by_itself_and_comes_in_gently(self):
        n = night(f"{MOBILE_STILL}\n{BREATH_OFF}\n8000 end")
        steady = n.rms(6.0, 8.0)
        self.assertGreater(steady, 0.02 * FULL, "no noise without anybody touching it")
        self.assertLess(n.rms(0.0, 0.3), 0.25 * steady, "the noise is there at once: it should fade in")
        self.assertGreater(n.rms(1.5, 2.5), 0.2 * steady, "the fade-in takes too long")

    def test_the_noise_knob_all_the_way_down_is_silence(self):
        n = night(f"{NOISE_OFF}\n{MOBILE_STILL}\n6000 end")
        self.assertEqual(n.peak(1.0), 0.0)

    def test_the_noise_knob_makes_it_louder(self):
        quiet = night(f"100 enc 2 -20\n200 enc 2 3\n{MOBILE_STILL}\n{BREATH_OFF}\n8000 end").rms(6.0, 8.0)
        loud = night(f"100 enc 2 20\n{MOBILE_STILL}\n{BREATH_OFF}\n8000 end").rms(6.0, 8.0)
        self.assertGreater(quiet, 0.0)
        self.assertGreater(loud, 4.0 * quiet)

    def test_as_loud_as_it_goes_it_never_clips(self):
        # everything up, both hands on the keys
        n = night("100 enc 2 20\n100 enc 4 20\n100 enc 0 20\n6000 keys 0x7FFFFFF\n6500 keys 0\n7000 keys 0x7FFFFFF\n9000 end")
        self.assertLess(n.peak(), 30000.0)

    def test_left_and_right_are_not_the_same_noise(self):
        n = night(f"{MOBILE_STILL}\n{BREATH_OFF}\n8000 end")
        l, r = n.seg(5.0, 8.0, 0), n.seg(5.0, 8.0, 1)
        self.assertLess(abs(float(np.corrcoef(l, r)[0, 1])), 0.1)


def tone_night(turns):
    """The tone knob from its lowest setting (shh) `turns` detents up; no mobile, no breath."""
    return night(f"100 enc 3 -20\n200 enc 3 {turns}\n{MOBILE_STILL}\n{BREATH_OFF}\n12000 end" if turns else
                 f"100 enc 3 -20\n{MOBILE_STILL}\n{BREATH_OFF}\n12000 end")


class TheTone(unittest.TestCase):
    def test_shh_is_white_the_same_power_in_every_hertz(self):
        n = tone_night(0)
        low, high = n.band(100, 5000, 6, 12), n.band(5000, 20000, 6, 12)
        self.assertAlmostEqual(db(np.sqrt(high / low)), db(np.sqrt(15000 / 4900)), delta=1.0)

    def test_soft_takes_the_hiss_off(self):
        white, soft = tone_night(0), tone_night(1)
        hiss = lambda n: n.band(8000, 20000, 6, 12) / n.band(100, 20000, 6, 12)
        self.assertLess(hiss(soft), 0.35 * hiss(white))
        self.assertGreater(hiss(soft), 0.01, "soft is still a shh, not a rumble")

    def test_rain_is_pink_the_same_power_in_every_octave(self):
        n = tone_night(2)
        octaves = [n.band(f, 2 * f, 6, 12) for f in (250, 500, 1000, 2000, 4000)]
        for p in octaves:
            self.assertAlmostEqual(db(np.sqrt(p / octaves[2])), 0.0, delta=2.0)

    def test_deep_is_a_rumble_with_no_hiss_at_all(self):
        n = tone_night(3)
        self.assertLess(n.band(5000, 20000, 6, 12), 0.01 * n.band(50, 5000, 6, 12))

    @staticmethod
    def loudest(n, t0, t1, ms=5.0):
        """The loudest `ms` milliseconds between t0 and t1 (RMS)."""
        a, w = n.seg(t0, t1), int(ms * FS / 1000.0)
        return max(float(np.sqrt(np.mean(a[i:i + w] ** 2))) for i in range(0, len(a) - w, w // 2))

    def test_turning_the_knob_all_the_way_at_once_makes_no_burst_of_noise(self):
        # deep, then shh in one turn: the hiss comes in at the loudness deep had, not at the rumble's gain
        n = night(f"{MOBILE_STILL}\n{BREATH_OFF}\n100 enc 3 2\n6000 enc 3 -3\n9000 end")
        steady = max(self.loudest(n, 4.0, 5.9), self.loudest(n, 6.5, 8.9))
        self.assertLess(self.loudest(n, 5.9, 6.5), 1.3 * steady)

    def test_nor_does_any_step_of_it_either_way(self):
        turns = [(6000, -1), (9000, -1), (12000, -1), (15000, 1), (18000, 1), (21000, 1), (24000, -3), (27000, 3)]
        script = "\n".join(f"{t} enc 3 {d}" for t, d in turns)
        n = night(f"{MOBILE_STILL}\n{BREATH_OFF}\n100 enc 3 2\n{script}\n30000 end")
        for t, d in turns:
            t = t / 1000.0
            steady = max(self.loudest(n, t - 2.0, t - 0.1), self.loudest(n, t + 0.5, t + 2.5))
            self.assertLess(self.loudest(n, t - 0.1, t + 0.5), 1.3 * steady, f"the turn of {d} at {t:.0f} s")

    def test_every_tone_is_about_as_loud(self):
        levels = [tone_night(t).rms(6, 12) for t in range(4)]
        for v in levels:
            self.assertAlmostEqual(db(v / levels[0]), 0.0, delta=3.0)


class TheBreath(unittest.TestCase):
    def swing(self, n):
        v = [n.rms(t, t + 0.25) for t in np.arange(6.0, 36.0, 0.25)]
        return max(v) / min(v)

    def test_with_no_breath_the_noise_is_steady(self):
        self.assertLess(self.swing(night(f"{BREATH_OFF}\n{MOBILE_STILL}\n36000 end")), 1.2)

    def test_the_breath_swells_and_sinks_like_a_slow_shh(self):
        n = night(f"100 enc 0 20\n{MOBILE_STILL}\n36000 end")
        self.assertGreater(self.swing(n), 1.8)
        v = np.array([n.rms(t, t + 0.25) for t in np.arange(6.0, 36.0, 0.25)])
        v = v - v.mean()                            # a breath every 5 to 10 s: 3 to 6 of them in these 30 s
        cycles = int(np.argmax(np.abs(np.fft.rfft(v))[1:15])) + 1
        self.assertIn(cycles, (3, 4, 5, 6))


QUIET = f"{NOISE_OFF}\n{MOBILE_STILL}"


class TheKeys(unittest.TestCase):
    def test_the_white_keys_are_a_xylophone_with_no_wrong_notes(self):
        # 16 bars upwards from G3 in C major pentatonic: the first white key is G3, the fifth (the C4 key) is E4
        n = night(f"{QUIET}\n2000 keys 0x1\n2300 keys 0\n4000 keys 0x80\n4300 keys 0\n6000 end")
        self.assertGreater(n.tone(G3, 2.0, 2.3), 300.0)
        self.assertLess(n.tone(E4, 2.0, 2.3), 0.1 * n.tone(G3, 2.0, 2.3))
        self.assertGreater(n.tone(E4, 4.0, 4.3), 300.0)
        self.assertLess(n.tone(C4, 4.0, 4.3), 0.1 * n.tone(E4, 4.0, 4.3))

    def test_the_black_keys_ring_the_bells_of_the_mobile(self):
        n = night(f"{QUIET}\n2000 keys 0x2\n2300 keys 0\n6000 end")      # F#3, the first black key: A4
        self.assertGreater(n.tone(A4, 2.0, 2.3), 300.0)

    def test_a_bell_rings_on_long_after_a_xylophone_bar_has_gone(self):
        bar = night(f"{QUIET}\n2000 keys 0x800\n2300 keys 0\n6000 end")       # the 7th white key: a bar at A4
        bell = night(f"{QUIET}\n2000 keys 0x2\n2300 keys 0\n6000 end")        # the first black key: a bell at A4
        gone = lambda n: n.tone(A4, 3.5, 3.9) / n.tone(A4, 2.0, 2.2)
        self.assertGreater(gone(bell), 3.0 * gone(bar))

    def test_holding_a_key_changes_nothing_a_bar_is_struck_not_held(self):
        tap = night(f"{QUIET}\n2000 keys 0x80\n2100 keys 0\n6000 end")
        held = night(f"{QUIET}\n2000 keys 0x80\n5900 keys 0\n6000 end")
        self.assertEqual(tap.raw, held.raw)

    def test_a_note_is_subtle_quieter_than_the_noise_it_plays_over(self):
        noise = night(f"{MOBILE_STILL}\n{BREATH_OFF}\n8000 end").rms(6.0, 8.0)
        note = night(f"{QUIET}\n2000 keys 0x80\n2300 keys 0\n6000 end")
        self.assertLess(note.rms(2.0, 2.2), noise)
        self.assertGreater(note.rms(2.0, 2.2), 0.05 * noise, "so subtle that nobody hears it")

    def test_a_note_starts_without_a_click(self):
        n = night(f"{QUIET}\n2000 keys 0x80\n2300 keys 0\n6000 end")
        first = np.flatnonzero(np.abs(n.mono) > 0)[0]
        self.assertLess(np.abs(n.mono[first:first + 22]).max(), 0.3 * n.peak(), "full level within half a millisecond")

    def test_a_note_dies_away_to_nothing(self):
        n = night(f"{QUIET}\n2000 keys 0x80\n2300 keys 0\n14000 end")
        self.assertEqual(n.peak(12.0), 0.0)

    def test_oct_plus_moves_the_bars_an_octave_up(self):
        n = night(f"{QUIET}\n1000 btn 1\n2000 keys 0x80\n2300 keys 0\n6000 end")
        self.assertGreater(n.tone(E5, 2.0, 2.3), 300.0)
        self.assertLess(n.tone(E4, 2.0, 2.3), 0.1 * n.tone(E5, 2.0, 2.3))

    def test_a_midi_note_plays_the_nearest_bar_at_or_below_it(self):
        n = night(f"{QUIET}\n2000 midi 0x90 61 100\n2300 midi 0x80 61 0\n6000 end")   # C#4: the C4 bar
        self.assertGreater(n.tone(C4, 2.0, 2.3), 300.0)


class TheMobile(unittest.TestCase):
    full = f"{NOISE_OFF}\n100 enc 4 20\n100000 end"

    def test_it_plays_itself_each_pendant_swinging_at_its_own_slow_pace(self):
        n = night(self.full)
        paces = []
        for f in PENDANTS:
            t = n.strikes(f)
            self.assertGreaterEqual(len(t), 4, f"the {f} Hz pendant hardly ever chimes")
            gaps = np.diff(t)
            self.assertLess(gaps.std(), 0.3, f"the {f} Hz pendant does not swing evenly")
            paces.append(float(gaps.mean()))
        for p in paces:
            self.assertTrue(6.0 < p < 20.0, f"a pendant chimes every {p:.1f} s")
        self.assertGreater(min(np.diff(sorted(paces))), 1.0, "two pendants swing together: the pattern would repeat")

    def test_it_only_ever_plays_notes_of_the_lullaby(self):
        n = night(self.full)
        near = lambda f: n.band(f - 5.0, f + 5.0, 1.0, 100.0)       # the whole night's power within 5 Hz of f
        quietest = min(near(f) for f in PENDANTS)
        for f in (CS5, F5, AS5):
            self.assertLess(near(f), 0.01 * quietest)

    def test_it_waits_a_moment_before_the_first_chime(self):
        first = min(night(self.full).strikes(f)[0] for f in PENDANTS)
        self.assertGreater(first, 3.0)

    def test_still_means_no_chimes(self):
        self.assertEqual(night(f"{NOISE_OFF}\n{MOBILE_STILL}\n40000 end").peak(1.0), 0.0)

    def test_halfway_it_chimes_less_often_but_still_chimes(self):
        count = lambda n: sum(len(n.strikes(f)) for f in PENDANTS)
        some = count(night(f"{NOISE_OFF}\n100 enc 4 -20\n200 enc 4 4\n100000 end"))
        self.assertGreater(some, 3)
        self.assertLess(some, 0.75 * count(night(self.full)))

    def test_a_chime_is_quieter_than_the_noise(self):
        noise = night(f"{MOBILE_STILL}\n{BREATH_OFF}\n8000 end").rms(6.0, 8.0)
        n = night(self.full)
        t = n.strikes(C5)[0]
        self.assertLess(n.rms(t, t + 0.3), noise)


# a minute that lasts a second, so a sleep timer can be tried in seconds
FAST = ("-DSHH_MINUTE_FRAMES=44100",)


class TheSleepTimer(unittest.TestCase):
    # KNOB 4 one detent up at 1 s: 15 minutes (here: seconds), so it is over at 16 s
    script = f"{MOBILE_STILL}\n{BREATH_OFF}\n1000 enc 5 1\n19000 btn 12\n23000 end"

    def test_all_night_is_the_default(self):
        n = night(f"{MOBILE_STILL}\n{BREATH_OFF}\n200000 end", FAST)        # 200 "minutes"
        self.assertGreater(n.rms(190.0, 199.0), 0.8 * n.rms(6.0, 15.0))

    def test_it_plays_on_until_the_last_minute(self):
        n = night(self.script, FAST)
        self.assertGreater(n.rms(13.0, 14.5), 0.9 * n.rms(6.0, 8.0))

    def test_then_it_fades_it_does_not_stop_dead(self):
        n = night(self.script, FAST)
        steady = n.rms(6.0, 8.0)
        self.assertTrue(0.05 * steady < n.rms(15.4, 15.6) < 0.8 * steady)

    def test_then_it_is_silent(self):
        self.assertEqual(night(self.script, FAST).peak(16.1, 18.9), 0.0)

    def test_play_wakes_it_again(self):
        n = night(self.script, FAST)
        self.assertGreater(n.rms(21.5, 23.0), 0.8 * n.rms(6.0, 8.0))

    def test_a_key_wakes_it_too(self):
        n = night(f"{MOBILE_STILL}\n{BREATH_OFF}\n1000 enc 5 1\n19000 keys 0x80\n19200 keys 0\n23000 end", FAST)
        self.assertGreater(n.rms(21.5, 23.0), 0.8 * n.rms(6.0, 8.0))


    def test_once_it_has_fallen_asleep_the_screen_says_so(self):
        words = slice(140, 162)                     # rows: the line that says what it is doing
        asleep = night(f"{MOBILE_STILL}\n1000 enc 5 1\n8000 shot\n18000 shot\n19000 end", FAST)
        all_night = night("6000 shot\n7000 shot\n8000 end")
        self.assertTrue((asleep.shot(18000)[words] != all_night.shot(6000)[words]).any(),
                        "silent after the timer, and the screen still reads as if it played all night")
        self.assertTrue((asleep.shot(18000)[words] != asleep.shot(8000)[words]).any())


class Play(unittest.TestCase):
    script = f"{MOBILE_STILL}\n{BREATH_OFF}\n8000 btn 12\n12000 btn 12\n16000 end"

    def test_play_hushes_it_gently(self):
        n = night(self.script)
        steady = n.rms(6.0, 8.0)
        self.assertTrue(0.02 * steady < n.rms(8.3, 8.6) < 0.98 * steady, "PLAY should fade it out, not cut it")
        self.assertEqual(n.peak(10.5, 11.9), 0.0)

    def test_play_again_brings_it_back(self):
        n = night(self.script)
        self.assertGreater(n.rms(14.5, 16.0), 0.8 * n.rms(6.0, 8.0))

    def test_while_hushed_the_mobile_keeps_quiet_too(self):
        n = night(f"{NOISE_OFF}\n100 enc 4 20\n8000 btn 12\n60000 end")
        self.assertEqual(n.peak(10.5), 0.0)


class TheLock(unittest.TestCase):
    hold = "1000 btndown 8\n2800 btnup 8"          # HOME held 1.8 s

    def test_locked_the_keys_play_nothing(self):
        n = night(f"{QUIET}\n{self.hold}\n4000 keys 0x80\n4300 keys 0\n8000 end")
        self.assertEqual(n.peak(1.0), 0.0)                          # (the first second: the noise before QUIET's knob turn)

    def test_locked_the_knobs_change_nothing(self):
        untouched = night(f"{MOBILE_STILL}\n{BREATH_OFF}\n8000 end").rms(6.0, 8.0)
        locked = night(f"{MOBILE_STILL}\n{BREATH_OFF}\n{self.hold}\n4000 enc 2 -20\n10000 end")
        self.assertGreater(locked.rms(8.0, 10.0), 0.9 * untouched)

    def test_locked_a_knob_still_lights_the_dark_screen_which_says_locked(self):
        n = night(f"{self.hold}\n45000 enc 2 1\n47000 end")
        self.assertEqual(len(n.logged("backlight 0")), 1)
        self.assertEqual(len([t for t in n.logged("backlight 1") if t >= 45000]), 1)

    def test_a_short_press_of_home_does_not_lock(self):
        n = night(f"{QUIET}\n1000 btn 8\n4000 keys 0x80\n4300 keys 0\n8000 end")
        self.assertGreater(n.tone(E4, 4.0, 4.3), 300.0)

    def test_home_held_again_unlocks(self):
        n = night(f"{QUIET}\n{self.hold}\n4000 btndown 8\n5800 btnup 8\n7000 keys 0x80\n7300 keys 0\n10000 end")
        self.assertGreater(n.tone(E4, 7.0, 7.3), 300.0)


class Saving(unittest.TestCase):
    def test_turning_a_knob_never_interrupts_the_noise_to_save(self):
        n = night(f"{MOBILE_STILL}\n3000 enc 2 -2\n20000 end")
        self.assertEqual(n.logged("settings 0 saved"), [])

    def test_save_writes_the_settings_inside_a_short_silence(self):
        n = night(f"{MOBILE_STILL}\n{BREATH_OFF}\n3000 enc 2 -2\n8000 btn 9\n14000 end")
        t = n.logged("settings 0 saved")
        self.assertEqual(len(t), 1)
        t = t[0] / 1000.0
        self.assertEqual(n.peak(t - 0.02, t + 0.02), 0.0, "an erase while it sounds is a dropout")
        self.assertLess(t, 10.0, "the silence around a save should be short")
        self.assertGreater(n.rms(12.0, 14.0), 0.8 * n.rms(6.0, 8.0), "and the noise comes back")

    def test_what_was_changed_is_saved_once_it_is_hushed_anyway(self):
        n = night(f"{MOBILE_STILL}\n3000 enc 2 -2\n8000 btn 12\n14000 end")
        t = n.logged("settings 0 saved")
        self.assertEqual(len(t), 1)
        self.assertEqual(n.peak(t[0] / 1000.0 - 0.02, t[0] / 1000.0 + 0.02), 0.0)

    def test_nothing_changed_nothing_saved(self):
        n = night(f"8000 btn 12\n14000 end")
        self.assertEqual(n.logged("settings 0 saved"), [])


class TheScreen(unittest.TestCase):
    MOBILE = slice(0, 136)                          # rows: the mobile above, the words below
    STILL = f"{MOBILE_STILL}\n6000 shot\n7000 shot\n8000 end"      # no chime, so no glow: only the mobile

    def test_the_sky_is_a_soft_blue(self):
        (r, g, b), share = sky_of(night(self.STILL).shot(6000))
        self.assertGreater(share, 0.7, "most of the screen is one calm colour")
        self.assertGreater(b, r + 15, f"that colour is blue ({r}, {g}, {b})")
        self.assertGreaterEqual(min(r, g, b), 96, f"soft: not a dark screen ({r}, {g}, {b})")
        self.assertLessEqual(r, 215, f"soft: not a white lamp either ({r}, {g}, {b})")

    def test_a_pendant_s_edge_melts_into_the_sky_with_no_dark_rim(self):
        img = night(self.STILL).shot(6000)[self.MOBILE]
        self.assertGreaterEqual(int(img.sum(axis=2).min()), 200, "something up there is darker than the ink of an eye")

    def test_the_pendants_swing(self):
        n = night("6000 shot\n7000 shot\n8000 end")
        a, b = n.shot(6000), n.shot(7000)
        self.assertGreater(int((a[self.MOBILE] != b[self.MOBILE]).any(axis=2).sum()), 100)
        self.assertGreater(int(unlike(a[self.MOBILE], sky_of(a)[0]).sum()), 1500, "there is no mobile to see")

    def test_five_pendants_hang_side_by_side(self):
        img = night(self.STILL).shot(6000)
        there = unlike(img[70:136], sky_of(img)[0], 40).any(axis=0)       # columns with a pendant in them
        groups = int((np.diff(np.concatenate(([0], there.astype(int), [0]))) == 1).sum())
        self.assertEqual(groups, 5)

    def test_a_pendant_that_chimes_glows_and_only_that_one(self):
        n = night(f"{MOBILE_STILL}\n5000 keys 0x2\n5200 shot\n5300 keys 0\n9000 shot\n10000 end")    # the star's bell
        rung, later = n.shot(5200), n.shot(9000)
        sky = sky_of(later)[0]
        star, others = (slice(36, 136), slice(0, 46)), (slice(36, 136), slice(136, 240))       # (the duck and the cloud)
        self.assertGreater(int(unlike(rung[star], sky).sum()), int(unlike(later[star], sky).sum()) + 300,
                           "its bell rang and nothing glows around the star")
        self.assertLess(abs(int(unlike(rung[others], sky).sum()) - int(unlike(later[others], sky).sum())), 60,
                        "the others glow with it")

    def test_the_words_can_be_read_against_the_sky(self):
        img = night(self.STILL).shot(6000)
        sky = sky_of(img)[0]
        best = lambda rows: max(contrast(c, sky) for c in np.unique(img[rows].reshape(-1, 3), axis=0))
        self.assertGreater(best(slice(188, 204)), 4.5, "what each knob is set to")
        self.assertGreater(best(slice(168, 184)), 3.0, "the names of the knobs")

    def test_left_alone_the_screen_goes_dark(self):
        n = night("45000 end")
        off = n.logged("backlight 0")
        self.assertEqual(len(off), 1)
        self.assertTrue(20000 <= off[0] <= 40000, off)

    def test_a_knob_lights_it_again(self):
        n = night("45000 enc 2 1\n47000 end")
        on = [t for t in n.logged("backlight 1") if t >= 45000]
        self.assertEqual(len(on), 1)
        self.assertLess(on[0], 45200)

    def test_lit_again_it_shows_this_moment_not_the_one_it_went_dark_with(self):
        n = night("45000 enc 2 1\n47000 end")
        self.assertEqual(len([t for t in n.logged("backlight 1") if t >= 45000]), 1)
        m = re.search(r"backlight 1, (\d+) rows redrawn in the dark", n.log)
        self.assertTrue(m, "the harness says how much of the screen was drawn before its light came back")
        self.assertGreater(int(m[1]), 180, "the light came back over the old picture: the mobile and the words are drawn first")

    def test_playing_the_keys_in_the_dark_keeps_it_dark(self):
        n = night("45000 keys 0x80\n45300 keys 0\n47000 end")
        self.assertEqual([t for t in n.logged("backlight 1") if t >= 45000], [])

    def test_no_light_on_the_panel_ever(self):
        n = night("100 enc 4 20\n5000 keys 0x80\n5300 keys 0\n30000 end")
        self.assertEqual(len(n.logged("leds ever lit 0")), 1, n.log[-200:])


class TheSameNightTwice(unittest.TestCase):
    def test_two_runs_of_one_script_sound_identical(self):
        script = "100 enc 4 20\n4000 keys 0x80\n4300 keys 0\n30000 end"
        a = Night(script)
        b = Night(script)
        self.assertEqual(a.raw, b.raw)


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1] + [a for a in sys.argv[1:]], verbosity=1)

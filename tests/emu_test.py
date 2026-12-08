# SPDX-License-Identifier: GPL-3.0-only
"""SHH-1's package on an emulated FM-1: what tests/shh_test.py only tries with a build of its own, or cannot see.

    SHH_EMU=.../fm1-live SHH_FWSC=build/shh1-X.Y.fwsc [SHH_OTHER=another.fwsc] python3 tests/emu_test.py

(fm1-live of https://github.com/joakimeriksson/fm1-emu, headless: nothing plays on this computer. About ten
minutes: the sleep timer is tried with real minutes.) Here the package as it is released runs on the emulated chip:
the sleep timer's quarter of an hour, SAVE on the chip's flash through switching off and through a power cut, the
pins of the screen's light and of the panel's LEDs, and USB: who it says it is, its sound as a computer records
it, and the first step of an update (the running firmware checks a package and hands over to the update loader).
SHH_OTHER is another firmware's package for the FM-1 (Dinghy's, say): then that first step is also tried from
the other firmware to SHH-1 and back.

What the emulator does not run, so this cannot show: the update loader writing a package (the second step of
every install, and so leaving SHH-1 again), an install from M-VAVE's own firmware, and the real speaker, screen
and knobs. Those wait for a real FM-1.
"""
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import fm1_install as I
import shh_test as T

if not T.EMU:
    sys.exit("usage: SHH_EMU=.../fm1-live SHH_FWSC=build/shh1-X.Y.fwsc [SHH_OTHER=another.fwsc] python3 tests/emu_test.py")

OTHER = os.environ.get("SHH_OTHER")
PORT_A = "50000"                    # FM1_DUMP: port A's output register; bit 2 is the screen's light, low = lit
SETTINGS_AT = 0xFC000               # where the settings are kept in the FM-1's flash, one sector (firmware/src/store.h)
SETTINGS = slice(164, 208)          # rows of the screen: the four knobs and what each is set to
WORDS = slice(140, 162)             # the line above them, which says what it is doing


def flash_ops(log):
    """How many times a run erased or programmed the chip's flash (fm1-live says so if it did, or has a chip to keep)."""
    m = re.search(r"flash: (\d+) erases / programs", log)
    return int(m[1]) if m else 0


def silences(x, t0, t1, least=0.02):
    """The stretches of exact silence in t0..t1 of a sound (frames x 2): (start s, length s)."""
    quiet = np.concatenate(([0], (np.abs(x[int(t0 * T.FS):int(t1 * T.FS)]).max(axis=1) == 0).astype(int), [0]))
    edge = np.flatnonzero(np.diff(quiet))
    return [(t0 + a / T.FS, (b - a) / T.FS) for a, b in zip(edge[::2], edge[1::2]) if b - a >= least * T.FS]


def hiss(n, t0, t1):
    """How much of a night's sound is above 4 kHz (0..1)."""
    return n.band(4000, 20000, t0, t1) / n.band(40, 20000, t0, t1)


def chip(script, ms, pkg=None, usb=None, env=()):
    """fm1-live runs a package to `ms` after its reset, the panel worked as `script` says (a night's script, or
    None: left alone). `usb`: plugged into a computer that sends [(ms, bytes)]. -> what it printed."""
    work = T.OUT / "emu-chip"
    (work / "work").mkdir(parents=True, exist_ok=True)
    e = dict(os.environ, FM1_DUMP=PORT_A, FM1_BENCH_KEYS=T.emu_keys((script or "") + "\n0 end")[0], **dict(env))
    cmd = [T.EMU, "--fwsc", str(pkg or T.PKG), "--shot", str(ms)]
    if usb is not None:
        (work / "sends.txt").write_text(";".join(f"{t}:{b.hex()}" for t, b in usb))
        cmd.append("--usb")
        if usb:
            e["FM1_USB_SEND"] = "@" + str(work / "sends.txt")
    r = subprocess.run(cmd, cwd=work, capture_output=True, text=True, env=e)
    if r.returncode or "halt" in r.stderr:
        raise RuntimeError(f"the emulated FM-1 stopped:\n{r.stdout[-600:]}\n{r.stderr[-1200:]}")
    return r.stdout + r.stderr


def lit(out):
    """Is the screen's light on as a run ends?"""
    return int(re.search(r"dump 0x50000: ([0-9a-f]{8})", out)[1], 16) & 4 == 0


def leds(out):
    """The panel's LEDs that were on in a run's last 40 ms."""
    return re.search(r"LEDs lit: \[(.*?)\]", out)[1]


def heard(out):
    """What the computer got over USB in a run: [(ms, bytes)]."""
    return [(int(m[1]), bytes.fromhex(m[2].replace(" ", "")))
            for m in re.finditer(r"^\[\s*(\d+) ms\] usb in:\s*([0-9a-f ]+)$", out, re.M)]


def bus(out):
    """What happened on the USB bus in a run: [(ms, what)]."""
    return [(int(m[1]), m[2]) for m in re.finditer(r"^\[\s*(\d+) ms\] usb: (.*)$", out, re.M)]


class TheSleepTimer(unittest.TestCase):
    # KNOB 4 one detent up at 1 s: 15 minutes, real ones. So it is over at 901 s. At 929 s KNOB 3, which is at its
    # end already: it changes nothing and wakes nothing, but the dark screen comes on. PLAY at 960 s
    script = (f"{T.MOBILE_STILL}\n{T.BREATH_OFF}\n1000 enc 5 1\n8000 shot\n"
              "929000 enc 4 -1\n930000 shot\n960000 btn 12\n972000 end")

    def test_fifteen_minutes_are_fifteen_minutes(self):
        n = T.night(self.script)
        self.assertGreater(n.rms(780.0, 838.0), 0.9 * n.rms(6.0, 8.0), "it should play on until the last minute")

    def test_in_its_last_minute_it_fades(self):
        n = T.night(self.script)
        steady = n.rms(6.0, 8.0)
        self.assertTrue(0.05 * steady < n.rms(870.0, 872.0) < 0.8 * steady)

    def test_then_it_is_silent(self):
        self.assertEqual(T.night(self.script).peak(903.0, 958.0), 0.0)

    def test_play_wakes_it_again(self):
        n = T.night(self.script)
        self.assertGreater(n.rms(966.0, 971.5), 0.8 * n.rms(6.0, 8.0))

    def test_asleep_the_screen_says_so_when_it_is_lit_again(self):
        n = T.night(self.script)                # (in the dark nothing is drawn: the screen holds what it went dark with)
        self.assertTrue((n.shot(930000)[WORDS] != n.shot(8000)[WORDS]).any(),
                        "silent after the timer, and the screen still reads as it did while it played")

    def test_all_night_plays_on_past_the_shortest_timer(self):
        n = T.night(f"{T.MOBILE_STILL}\n{T.BREATH_OFF}\n1200000 end")           # 20 minutes
        self.assertGreater(n.rms(1190.0, 1199.0), 0.8 * n.rms(6.0, 15.0))


class Saving(unittest.TestCase):
    """SAVE on the chip's flash (a file: the same chip when it is switched on again)."""
    # the noise down to 5, the tone from soft to deep, the mobile still, no breath; SAVE at 8 s
    changed = f"{T.MOBILE_STILL}\n{T.BREATH_OFF}\n3000 enc 2 -2\n3000 enc 3 2\n8000 btn 9\n14000 end"

    def chip_of(self, name):
        f = T.OUT / f"emu-flash-{name}.bin"
        f.unlink(missing_ok=True)
        return f

    def test_save_writes_inside_a_short_silence_and_the_noise_comes_back(self):
        n = T.Night(self.changed, flash=self.chip_of("save"))
        self.assertGreaterEqual(flash_ops(n.log), 1)
        gaps = silences(n.x, 8.0, 12.0)
        self.assertEqual(len(gaps), 1, gaps)
        self.assertLess(gaps[0][1], 1.0, "the silence around a save should be short")
        self.assertGreater(n.rms(12.0, 14.0), 0.8 * n.rms(6.0, 8.0))

    def test_what_save_kept_is_there_when_it_is_switched_on_again(self):
        f = self.chip_of("again")
        saved = T.Night(self.changed, flash=f)
        again = T.Night("8000 end", flash=f)                    # nothing touched: as it was left
        fresh = T.night("8000 end")
        self.assertEqual(flash_ops(again.log), 0, "it starts without writing")
        self.assertLess(hiss(again, 6.0, 8.0), 0.1 * hiss(fresh, 6.0, 8.0), "the tone is deep again")
        self.assertLess(abs(again.rms(6.0, 8.0) / saved.rms(12.0, 14.0) - 1.0), 0.1, "as loud as it was left")
        self.assertTrue((again.screen[SETTINGS] == saved.screen[SETTINGS]).all(), "the screen shows what was saved")
        self.assertTrue((again.screen[SETTINGS] != fresh.screen[SETTINGS]).any())

    def test_save_changes_its_own_sector_of_the_flash_and_no_other(self):
        a, b = self.chip_of("untouched"), self.chip_of("sector")
        T.Night("3000 end", flash=a)                            # the chip as an install of the package leaves it
        T.Night(self.changed, flash=b)
        x, y = np.frombuffer(a.read_bytes(), np.uint8), np.frombuffer(b.read_bytes(), np.uint8)
        self.assertEqual((len(x), len(y)), (1 << 20, 1 << 20))
        at = np.flatnonzero(x != y)
        self.assertGreater(len(at), 0)
        self.assertTrue(SETTINGS_AT <= at.min() and at.max() < SETTINGS_AT + 0x1000, f"{at.min():#x}..{at.max():#x}")

    def test_turning_a_knob_alone_writes_nothing(self):
        n = T.Night(f"{T.MOBILE_STILL}\n3000 enc 2 -2\n20000 end", flash=self.chip_of("knob"))
        self.assertEqual(flash_ops(n.log), 0)
        self.assertEqual(silences(n.x, 3.5, 20.0), [])

    def test_what_was_changed_is_saved_once_it_is_hushed_anyway(self):
        f = self.chip_of("hushed")
        n = T.Night(f"{T.MOBILE_STILL}\n{T.BREATH_OFF}\n3000 enc 2 -2\n8000 btn 12\n14000 end", flash=f)
        self.assertGreaterEqual(flash_ops(n.log), 1)
        again = T.Night(f"{T.MOBILE_STILL}\n{T.BREATH_OFF}\n8000 end", flash=f)
        fresh = T.night(f"{T.MOBILE_STILL}\n{T.BREATH_OFF}\n8000 end").rms(6.0, 8.0)
        self.assertTrue(0.2 * fresh < again.rms(6.0, 8.0) < 0.9 * fresh, "switched on again it plays, the noise at 5 as it was left")

    def test_nothing_changed_nothing_saved(self):
        n = T.Night("8000 btn 12\n14000 end", flash=self.chip_of("nothing"))
        self.assertEqual(flash_ops(n.log), 0)

    def test_a_power_cut_in_the_middle_of_a_save_and_it_still_starts(self):
        whole = flash_ops(T.Night(self.changed, flash=self.chip_of("whole")).log)
        for op in range(1, whole + 1):                          # the power goes half way through each write in turn
            with self.subTest(cut_at=op):
                f = self.chip_of(f"cut-{op}")
                cut = T.Night(self.changed, flash=f, env={"FM1_FLASH_CUT": str(op)})
                self.assertIn(f"power cut at op {op}", cut.log)
                again = T.Night("8000 end", flash=f)
                self.assertGreater(again.rms(6.0, 8.0), 300.0, "it starts and plays, with what it had or what it got")


class ThePanelsLights(unittest.TestCase):
    """The pins themselves: the screen's light (PA2) and the panel's LEDs, as the chip drives them."""
    hold = "1000 btndown 8\n2800 btnup 8"                       # HOME held 1.8 s: locked

    def test_the_screen_is_lit_at_first_and_dark_once_it_is_left_alone(self):
        self.assertTrue(lit(chip(None, 10000)))
        self.assertFalse(lit(chip(None, 36000)))

    def test_a_knob_lights_it_again(self):
        self.assertTrue(lit(chip("45000 enc 2 1", 46000)))

    def test_playing_the_keys_in_the_dark_keeps_it_dark(self):
        self.assertFalse(lit(chip("45000 keys 0x80\n45300 keys 0", 46000)))

    def test_locked_a_knob_still_lights_it(self):
        self.assertFalse(lit(chip(self.hold, 36000)))
        self.assertTrue(lit(chip(f"{self.hold}\n45000 enc 2 1", 46000)))

    def test_no_led_on_the_panel_is_lit(self):
        for what, script, ms in (("as it starts", None, 1500), ("playing", None, 10000), ("in the dark", None, 36000),
                                 ("the mobile full, keys held", "100 enc 4 20\n5000 keys 0x7f", 6000),
                                 ("hushed", "3000 btn 12", 6000), ("locked", self.hold, 6000)):
            with self.subTest(what):
                self.assertEqual(leds(chip(script, ms)), "")


class OverUsb(unittest.TestCase):
    def test_it_says_who_it_is(self):
        out = chip(None, 4000, usb=[(2500, I.HS_QUERY)])
        who = [i for i in (I.parse_identity(p) for _, p in heard(out)) if i]
        self.assertEqual(len(who), 1, out[-600:])
        self.assertEqual(who[0].text, I.product_of(T.PKG.read_bytes()))
        self.assertFalse(who[0].loader)
        self.assertRegex(who[0].text, r"^FM-1_744\d$")

    def test_a_computer_records_its_noise_without_a_gap(self):
        wav = T.OUT / "emu-usb.raw"
        wav.unlink(missing_ok=True)
        out = chip(f"{T.MOBILE_STILL}\n{T.BREATH_OFF}", 10000, usb=[], env={"FM1_USB_WAV": str(wav)})
        m = re.search(r"usb audio: (\d+) ch at (\d+) Hz, (\d+) samples in (\d+) packets \((\d+) empty, (\d+) of them underruns\)", out)
        self.assertTrue(m, out[-600:])
        ch, rate, samples, packets, empty, under = map(int, m.groups())
        self.assertEqual((ch, rate), (2, 44100))
        self.assertGreater(packets, 8000, "a packet a millisecond, from the moment it is plugged in")
        self.assertEqual((empty, under), (0, 0))
        x = np.frombuffer(wav.read_bytes(), dtype="<i2").reshape(-1, 2).astype(np.float64)
        tail = x[-3 * T.FS:]
        self.assertGreater(float(np.sqrt(np.mean(tail ** 2))), 500.0, "the noise is in it")
        self.assertEqual(silences(x, len(x) / T.FS - 3.0, len(x) / T.FS, 0.005), [])

    def step_one(self, running, new):
        """An installer starts an update of the firmware `running` with the package `new` and answers what the
        chip asks, as tools/fm1_install.py does. fm1-live takes the computer's side as times and bytes, so it is
        found by running again: each run shows the chip's next request, and its answer joins the plan.
        -> (requests served, the last run's output, when the check was answered (ms))"""
        raw = Path(new).read_bytes()
        image = I.deinterleave(raw)[0]
        plan, checked = [(2500, I.UPGRADE)], None
        for _ in range(120):
            out = chip(None, plan[-1][0] + (14000 if checked else 5000), pkg=running, usb=plan)
            asked = [(t, I.parse_request(p)) for t, p in heard(out) if I.parse_request(p)]
            if checked:
                return len(plan) - 2, out, checked
            self.assertGreater(len(asked), len(plan) - 1, f"the chip asked for nothing more after {len(plan) - 1} answers\n{out[-800:]}")
            t, (fl, addr, n) = asked[len(plan) - 1]
            if addr == I.FINISH_CHECK:
                plan.append((t + 2, I.response(addr, b"success\0")))
                checked = t + 2
            else:
                self.assertTrue(n <= I.MAXDATA and addr + n <= len(image), f"the chip asked for {addr:#x}+{n}")
                plan.append((t + 2, I.response(addr, image[addr:addr + n], fl)))
        self.fail("the check did not finish in 120 requests")

    def checks_and_hands_over(self, running, new):
        served, out, checked = self.step_one(running, new)
        self.assertGreater(served, 4, "it reads the package's head and its update loader")
        after = [what for t, what in bus(out) if t > checked]
        self.assertTrue(any("Detached" in w for w in after), f"after the check it should leave the bus to restart\n{out[-800:]}")
        self.assertGreaterEqual(flash_ops(out), 1, "and it has written the update loader's start to flash")

    def test_an_update_starts_from_shh_1(self):
        self.checks_and_hands_over(T.PKG, T.PKG)

    @unittest.skipUnless(OTHER, "SHH_OTHER=another.fwsc: another firmware's package for the FM-1")
    def test_an_update_to_another_firmware_starts_from_shh_1(self):
        self.checks_and_hands_over(T.PKG, OTHER)

    @unittest.skipUnless(OTHER, "SHH_OTHER=another.fwsc: another firmware's package for the FM-1")
    def test_another_firmware_starts_an_update_to_shh_1(self):
        self.checks_and_hands_over(OTHER, T.PKG)


class Master(unittest.TestCase):
    def night(self, pot):
        """A night with MASTER there (0..1023) from the start. (emu_keys turns it all the way up at 0 ms; fm1-live
        takes the last word for a moment.)"""
        keys, end, _ = T.emu_keys(f"{T.MOBILE_STILL}\n{T.BREATH_OFF}\n8000 end")
        base = T.OUT / f"emu-master-{pot}"
        T.emulate(keys.replace("0:pot:1023", f"0:pot:{pot}", 1), end + T.emu_boot(), base)
        x = np.frombuffer(Path(str(base) + ".raw").read_bytes(), dtype="<i2").reshape(-1, 2).astype(np.float64)
        return float(np.sqrt(np.mean(x[6 * T.FS:8 * T.FS] ** 2)))

    def test_all_the_way_down_is_silence(self):
        self.assertEqual(self.night(0), 0.0)

    def test_half_way_is_quieter_than_all_the_way_up(self):
        half, full = self.night(512), self.night(1023)
        self.assertTrue(0.1 * full < half < 0.6 * full, (half, full))


if __name__ == "__main__":
    unittest.main(verbosity=2)

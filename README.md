<p align="center"><img src="art/shh-1-render.png" width="720" alt="A white and grey FM-1 covered in baby stickers"></p>

# SHH-1

**A firmware that turns the M-VAVE FM-1 pocket synth into a baby's noise machine. Mostly an excuse to buy one.**

Its page, which plays it and has the built package to download: <https://jamminstein.github.io/shh/>

Switch it on and it plays by itself: a soft noise that breathes like a slow "shh", and over it a mobile of five
pendants (a star, a teddy, a moon, a duck, a cloud) that swing each at its own slow pace and chime, quietly, a
lullaby that never comes round the same way twice. The keys are for the moments when it takes a little more: a
xylophone with no wrong notes.

<p align="center"><img src="docs/mobile.gif" width="240" alt="SHH-1's screen: a mobile of five sleeping pendants swinging in a soft blue sky, one glowing as it chimes; under it noise 7, tone soft, mobile 4, sleep night"></p>

A minute of it, with sound: [docs/shh-1-demo.mp4](docs/shh-1-demo.mp4). It is the firmware itself playing, on a
computer, its screen laid into the picture above; the sound is what the FM-1 sends to its output, not what its
small speaker makes of it.

## The panel

| | |
| --- | --- |
| **KNOB 1** noise | how loud the shh is, 0 to 10 (0: only the mobile) |
| **KNOB 2** tone | `shh` white noise, `soft` with the hiss taken off, `rain` pink noise, `deep` a rumble |
| **KNOB 3** mobile | how often the pendants chime, `still` to 9 |
| **KNOB 4** sleep | `night` (never stops), or 15, 30, 45, 60, 90, 120 minutes: the last minute fades out, then silence |
| **SELECT** breath | how much the noise swells and sinks, 0 to 9, a breath every 7 seconds |
| white keys | a xylophone: 16 bars of C major pentatonic from G3. Whatever small hands hit, it is in tune |
| black keys | the mobile's own bells |
| **OCT − / +** | the keys an octave down / up |
| **PLAY** | hush (fades out) and shh again; after the sleep timer it wakes it, as does any key |
| **HOME**, held 1.5 s | locks keys and knobs; held again, unlocks |
| **SAVE** | keeps the settings. The flash cannot be written while it sounds, so there is a short silence; they are also kept by themselves whenever it is silent (hushed, or asleep after the timer) |
| **MASTER** | the volume |
| MIDI in | notes play the xylophone: the nearest bar at or below |

The screen shows the mobile in a soft blue sky, with a glow around the pendant that chimes, and goes dark 30
seconds after the last knob or button. Keys never light it, and no LED is ever lit: it is for a bedroom.

It comes up as it was left: noise 7, tone soft, mobile 4, breath 3, all night, until you save something else.

## A word about volume

SHH-1 has no idea how loud it is in your room: that is MASTER, the speaker or whatever it is plugged into, and
the distance. The usual advice for infant sound machines is far from the cot (across the room, not in it), quiet
(around 50 dB at the baby's ears; a phone app measures that well enough), and not louder for longer. Start with
MASTER low. This is a hobby firmware, not a medical device.

## Status

**0.3, never yet on a real FM-1.** It is built for the device (`build/shh1.fwsc`, 52 KB of app, every one of the
build's checks passes), and the release package runs on an emulated one, in the
[FM-1 emulator](https://github.com/joakimeriksson/fm1-emu):

- 60 tests listen to a night with it on a computer (`tests/shh_test.py`). 43 of them run again on the package in
  the emulator, and pass; the other 17 need a build of their own or the test harness's log.
- `tests/emu_test.py` tries on the emulated chip what those 17 are about, and what a computer cannot show: the
  sleep timer's real quarter of an hour, SAVE on the chip's flash through switching off and through a power cut,
  the pins of the screen's light and of the LEDs, who it says it is and how it sounds over USB, and the first step
  of an update, to and from Dinghy.

The platform under it is Dinghy 0.6.1, which runs on the device.

What only a real FM-1 can tell: whether it installs and can be left again (the emulator runs neither the update
loader that writes a package nor M-VAVE's own firmware to install from), how it sounds through the small speaker,
and whether the screen really goes dark (`fm1_lcd_backlight` is the one thing SHH-1 adds to the hardware layer;
its pin does switch in the emulator).

So it is not on the [FM-1 Firmware Hub](https://thefirmwarehub.com) yet: the hub lists only what its maker has
installed on a real FM-1, from M-VAVE's firmware and from another one, and left again. `fmhub.json` is its card
for that day.

## What it keeps, and other firmwares' data

SHH-1 keeps one thing, its settings, in one 4 KiB sector of the FM-1's flash (0xFC000, where the firmwares built
on Felucca keep their global settings). It reads nothing another firmware saved there, and its first SAVE
replaces it: such a firmware, installed afterwards, starts from its own defaults. While it runs SHH-1 writes
nowhere else (`tests/emu_test.py` compares the whole chip before and after a SAVE), so projects, patterns and
samples that other firmwares keep elsewhere stay as they are.

## Build

```sh
tools/get_toolchain.sh              # JieLi's clang for the chip, to ~/.jieli/toolchain (once)
./build.sh                          # Linux, or a Mac whose Docker can mount this folder
tools/build_in_docker.sh            # a Mac whose Docker cannot (colima): everything inside one container
python3 tests/shh_test.py           # the 60 tests of SHH-1 itself (numpy, Pillow)
SHH_EMU=.../fm1-live SHH_FWSC=build/shh1.fwsc python3 tests/shh_test.py   # those on the package, on an emulated FM-1
SHH_EMU=.../fm1-live SHH_FWSC=build/shh1.fwsc python3 tests/emu_test.py   # and what only the emulated chip shows
sh tests/run_tests.sh               # those, and Dinghy's tests of the platform, on the package just built
tests/run_host.sh                   # run it on this computer: build/host/shh1.wav and its screens
python3 tools/gen_sprites.py        # redraw the pendants (firmware/gen/shh_sprites.h; rsvg-convert)
python3 tools/demo_film.py          # film it: docs/shh-1-demo.mp4 and the pictures of this page (ffmpeg)
python3 tools/site_assets.py        # the landing page's sounds and pictures, into ../shh (ffmpeg)
python3 tools/site_download.py 0.3   # the landing page's download: the release package and how to install it
```

Three files of the JieLi AC79 SDK go into the package (`uboot.boot`, `cfg_tool.bin`, `cfg/eq_cfg_hw.bin` of
`cpu/wl82/tools/`, tag `AC79NN_SDK_V1.2.1_2023-12-13`); `tools/build.py` checks their hashes. They are looked for
in `~/fw-AC79_AIoT_SDK` (a checkout), else `~/.jieli/ac79-sdk` (just the three).

Install `build/shh1.fwsc` like any FM-1 firmware: `python3 tools/fm1_install.py build/shh1.fwsc`, or any of the
web installers. Its identity is `FM-1_7440` (release 0.Y: `FM-1_744Y`).

## Where things are

```
firmware/src/shh1.c         SHH-1: the sound (the audio interrupt), the panel, the screen
firmware/gen/shh_sprites.h  the pendants (tools/gen_sprites.py draws them)
tests/shh_test.py           what a night with it should sound and look like
tests/emu_test.py           the package on an emulated FM-1: real minutes, the flash, the pins, USB
fmhub.json, docs/card.png   its card for the FM-1 Firmware Hub (the screen, as the emulated chip sends it)
firmware/src/platform.c     Dinghy's plumbing: boot, USB, MIDI, updates, storage. Not SHH-1's
docs/                       Dinghy's documentation of that platform (API.md, RULES.md)
art/                        the render above (make_render.py); cut_photo.py cuts the machine out of a photograph
                            of it for the page's floating picture
```

## Thanks

SHH-1 stands on [Dinghy](https://github.com/zvenson/dinghy) by zvenson, which stands on
[Felucca](https://github.com/hugelton/Felucca) by Leo Kuroshita (Hügelton Instruments) as
[SLOOP](https://github.com/isod89/sloop-fm1) (isod89) carries it. [LICENSING.md](LICENSING.md) says who made what.

## License

GPL-3.0-only, as everything it stands on. If you give someone a firmware built from this, give them its source too.

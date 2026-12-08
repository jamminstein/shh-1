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

**0.2, never yet on a real FM-1.** It is built for the device (`build/shh1.fwsc`, 52 KB of app, every one of the
build's checks passes), it runs in the [FM-1 emulator](https://github.com/joakimeriksson/fm1-emu) (boot, screen,
sound), and 59 tests listen to it on a computer (`tests/shh_test.py`). The platform under it is Dinghy 0.6.1, which
runs on the device. What only hardware can tell: how it sounds through the FM-1's small speaker, and whether the
backlight switch (`fm1_lcd_backlight`, the one thing SHH-1 adds to the hardware layer) behaves.

## Build

```sh
tools/get_toolchain.sh              # JieLi's clang for the chip, to ~/.jieli/toolchain (once)
./build.sh                          # Linux, or a Mac whose Docker can mount this folder
tools/build_in_docker.sh            # a Mac whose Docker cannot (colima): everything inside one container
python3 tests/shh_test.py           # the 59 tests of SHH-1 itself (numpy, Pillow)
sh tests/run_tests.sh               # those, and Dinghy's tests of the platform, on the package just built
tests/run_host.sh                   # run it on this computer: build/host/shh1.wav and its screens
python3 tools/gen_sprites.py        # redraw the pendants (firmware/gen/shh_sprites.h; rsvg-convert)
python3 tools/demo_film.py          # film it: docs/shh-1-demo.mp4 and the pictures of this page (ffmpeg)
python3 tools/site_assets.py        # the landing page's sounds and pictures, into ../shh (ffmpeg, Chrome, Blender)
python3 tools/site_download.py 0.2   # the landing page's download: the release package and how to install it
```

Three files of the JieLi AC79 SDK go into the package (`uboot.boot`, `cfg_tool.bin`, `cfg/eq_cfg_hw.bin` of
`cpu/wl82/tools/`, tag `AC79NN_SDK_V1.2.1_2023-12-13`); `tools/build.py` checks their hashes. They are looked for
in `~/fw-AC79_AIoT_SDK` (a checkout), else `~/.jieli/ac79-sdk` (just the three).

Install `build/shh1.fwsc` like any FM-1 firmware: `python3 tools/fm1_install.py build/shh1.fwsc`, or any of the
web installers. Its identity is `FM-1_930` (release 0.Y: `FM-1_93Y`).

## Where things are

```
firmware/src/shh1.c         SHH-1: the sound (the audio interrupt), the panel, the screen
firmware/gen/shh_sprites.h  the pendants (tools/gen_sprites.py draws them)
tests/shh_test.py           what a night with it should sound and look like
firmware/src/platform.c     Dinghy's plumbing: boot, USB, MIDI, updates, storage. Not SHH-1's
docs/                       Dinghy's documentation of that platform (API.md, RULES.md)
art/                        the render above (make_render.py), and SHH-1 on the machine as it really looks, afloat
                            (fm1_panel.py: an FM-1's measures and lettering; make_mockup.py: Blender)
```

## Thanks

SHH-1 stands on [Dinghy](https://github.com/zvenson/dinghy) by zvenson, which stands on
[Felucca](https://github.com/hugelton/Felucca) by Leo Kuroshita (Hügelton Instruments) as
[SLOOP](https://github.com/isod89/sloop-fm1) (isod89) carries it. [LICENSING.md](LICENSING.md) says who made what.

## License

GPL-3.0-only, as everything it stands on. If you give someone a firmware built from this, give them its source too.

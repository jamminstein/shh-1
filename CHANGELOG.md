# Changelog

SHH-1's releases. Identity: FM-1_744Y for release 0.Y (0.1 and 0.2: FM-1_93Y). The platform under it is Dinghy's
([its changelog](https://github.com/zvenson/dinghy/blob/main/CHANGELOG.md)).

## 0.3

- An identity of its own, `FM-1_7443`. 0.2 answered as `FM-1_932`, a number in sloopDX's range, so the FM-1
  Firmware Hub and the installers that read it would have taken an FM-1 running SHH-1 for one running sloopDX.
  The sound and the saved settings are 0.2's.
- Fixed: a knob or button in the dark lit the screen a moment before it was drawn again, so the picture it had
  gone dark with showed for a frame. It is drawn first now, then lit.
- The package now runs on an emulated FM-1 as part of its tests (`tests/emu_test.py`, and `tests/shh_test.py`
  there): the sleep timer's real minutes, SAVE through switching off and a power cut, the screen's light and the
  LEDs, USB. Still not on a real one.

## 0.2

- The screen is a soft blue sky instead of black: the pendants in full colour with soft edges, a warm glow around
  the one that chimes, the words in slate. The cloud is white and the moon's nightcap rose, to stand out on it.
- Fixed: turning the tone knob towards `shh` made a short burst of noise, up to five times too loud (deep to shh
  in one turn). A new tone now comes in at the loudness the last one had.

## 0.1

The first one, on Dinghy 0.6.1. Not yet tried on a real FM-1 (the host tests and the emulator only).

- It plays by itself from power-on: noise in four tones (shh, soft, rain, deep) that breathes, and a mobile of
  five pendants chiming C D E G A, each at its own pace.
- The keys: a pentatonic xylophone on the white ones, the mobile's bells on the black ones.
- A sleep timer (15 to 120 minutes, the last one fading), PLAY to hush, HOME held to lock, SAVE.
- The screen: the mobile, dark after 30 seconds; no LEDs.

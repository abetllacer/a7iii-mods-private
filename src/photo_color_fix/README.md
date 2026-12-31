# Photo Color Fix (A7 III FW 4.04)

Repairs pink / green-tinted photos (JPG and ARW) left by **Cine Clean NR** from v0.9.7 and earlier.

## What went wrong
Cine Clean NR's *Shadow Detail* option wrote one byte at av-cam `0x64340d14` (`0x20` Smooth, `0x10` Sharp).
That byte is part of a saved camera setting (backup value `0x0003002d`, offset `+0x1434`). Sony stores it at
power-off, so if the camera was switched off while Cine Clean NR was on, every photo stayed pink, even after a
battery pull and without any mods. Camera-confirmed 2027-01-01: Cine Clean NR ON → pink, OFF → normal; a
service-mode read showed `+0x1434` going `00 → 20`.

Turning Cine Clean NR OFF helps only while the camera still remembers the original value (no battery pull since
it was switched on). Once the bad value was saved and the battery came out, Cine Clean NR takes `0x20` as the
"original" and puts it back. Cine Clean NR is removed from v0.9.8.

## What this mod does
Auto-on, 0 hooks, 0 threads. The first time the mods list is shown (first MENU open after loading), it:
- checks av-cam is the FW 4.04 image;
- reads the byte; **only if it is `0x10` or `0x20`** writes `0` (the firmware default) and reads it back;
  any other value is left alone and logged;
- if an old Cine Clean NR is still in RAM, clears the original value it kept (if `0x10`/`0x20`), so switching
  that old mod off cannot put the bad value back.

Sony saves the stock value at the next power-off, so the repair stays after a battery pull.
Camera-tested 2027-01-01: stuck camera → `pcf_fixed 00000020`, photos normal, still normal after a battery pull.

Log: `/tmp_bt/mods/photo_color_fix.log` — `pcf_fixed 00000020` (repaired), `pcf_ok` (nothing to do),
`pcf_other xx` (unknown value, not touched).

## Build and test
```bash
python3 src/photo_color_fix/build_photo_color_fix.py
A7M3_AVCAM=/path/to/a7m3_inputs/av-cam.bin python3 src/photo_color_fix/test_photo_color_fix_unicorn.py
```

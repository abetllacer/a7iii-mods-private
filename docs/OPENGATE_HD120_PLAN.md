# Open Gate 3:2 at XAVC S HD 120p (drive 0x46): offline research and test-kit design

Date: 2026-12-23. Status: **test pack built (a14t, `experimental/opengate_hd120`), emulator-tested, NOT camera-tested.**
The built kit uses choices A / L / N (section 3); F 411 from the first draft was replaced by N 420.
Firmware: ILCE-7M3 4.04, av-cam.bin VA base `0x635C6000` (PA = VA - `0x60000000`). NTSC only.

## 1. Result in one paragraph

Every piece of a full-height 120p frame is already proven, either by Sony or by our camera tests, except one: the
sensor line time. At 119.88 fps a frame is 600,600 clocks (72 MHz). The HD sensor line is 455 clocks, so only
1320 lines fit, while full 3:2 needs 1437 received lines plus about 16 blank ones. Full 3:2 therefore needs a
line of 413 clocks or less. Sony never runs the HD readout's timing class below 455. Hence a one-session test
pack with three choices: a control at Sony's timing, a mid step and the tallest exact-rate step (1.536:1).

## 2. Findings

### 2.1 120p shares the 60p receiver chain (proven by Open Gate HD 60p)

DFE descriptor `0x646EFDD4` (120p) equals `0x646EF960` (60p) word for word, except three slots that 120p leaves
empty: `+0x48` transfer list `0x63E1C230`, `+0x5C` port5 `0x63E1D188`, `+0x6C` port9 `0x63E1E7FC`. Receiver
`0x63E1E87C`, link `0x63E1DE60`, image `0x63E1A2E8`, output `0x63E1DD20`, mux `0x63E1D688`, `+0x54`/`+0x58` lists
and the three sync sub-objects (`0x646EFFA0`, `0x646EF4D8`, `0x646EF848`) are the same objects. Open Gate HD
already rewrites all of them to full height (camera-verified at 60p).

Consequence: while Open Gate HD (a13u) is held, switching the Record Setting to 120p gives a 1437-line receiver
inside a 1320-line frame. a13u refuses ON at 120p, but a later rate change to 120p is not blocked by the
hardware. The README says to turn Open Gate OFF before changing the Record Setting.

### 2.2 The full-height receiver values match Sony's own 3:2 live view

Drive 0x44 ("3:2 full-height LV, 1/3 x 1/3", sensor column 5, FE record 28, sensor-paced at H 420) has its own
lists (`0x63E17E90`, `0x63E1A588`, `0x63E1DDC0`, `0x63E19E10`). Our FHD (+208) values against them:

| register | HD stock | Open Gate HD | Sony LV 0x44 |
|---|---|---|---|
| rcv `0xFC0A1224` lines | 1229 | 1437 | 1438 |
| lnk `0xFC0A1320` | 1215 | 1423 | 1424 |
| of `0xFC0AD620` lines | 1148 | 1356 | 1354 |
| mux `0xFC0A7018` total | 595,920 | 705,120 | 703,040 |

The other differences are horizontal start offsets (8 px) and LV-only link registers (`0xFC0A1C50..`).
So Sony itself runs a ~1438-line frame through this DFE at the sensor's pace.

### 2.3 Nothing in the 120p receiver chain depends on the line time

Of all lists in the 60p, 120p and LV descriptors, only the 60p transfer list holds a line period
(`0xFC0A1520` = 909/1153). 120p has no transfer list, so a shorter sensor line needs no receiver change.

### 2.4 The 120p front end is two stripes, like 4K (upstream "1248 wide, soft" is a misreading)

120p uses FE record 6 (sub 10) and record 1 (sub 25), 1248 px each. These are left/right stripes, exactly like
4K's record 10 (sub 10, 3168) + record 26 (sub 25, 3200), the S35 4K pair 16/18 and the 4K-crop pair 2/20.
Stripe records hold `+0x1E4`/`+0x1EC` at half height (583/567 vs 1151/1135 in the single-stripe record 12).
R726 edits records 10 and 26 at the same 65 offsets (camera-verified). Rule for 120p, +X rows:

- every field Open Gate HD changes in record 12 (before-scaler class, `fe_class`) changes by +X in records 6 and 1
  (same offsets, same stock values: 1146, 1136, 1124, 1145, 1147, 1149);
- `+0x1E4` and `+0x1EC` change by +X/2;
- V step `+0x20E` 4096 -> round(4096 * (1136 + X) / 1136); output height `+0x20A` (1136) and H step stay.

### 2.5 No driver record for 120p

DFE code `0x3A` (120p) maps to core resource `0x39`; codes `0x17`/`0x18` (60p/24p) map to `0x3B`
(table `0x63E15CFC`). Only six driver records exist (`0x63E15238`, `0x63E15490`, `0x63E15610`, `0x63E156D0`,
`0x63E1579C`, `0x63E15864`) and none has 120p geometry. Like its missing ports, 120p most likely has no driver
record. The kit still writes the HD record `0x63E1579C` at +X (no effect if 120p does not read it).

### 2.6 Sensor timing families (reglist `0x646F0320`, 229 rows x 20 columns)

- 75 analogue/timing registers split the columns into two families. **C**: cols 1, 3, 4, 16, 17, 18
  (HD video, stills-hi, drive 0x0f); Sony's fastest line in C is 455 (HD). **V**: cols 5-12, 14, 15 (live view,
  4K, 4K crop); fastest 420 (LV), 440 (4K crop), 525 (4K full width). Upstream calls C the 12-bit class [I].
- No register in the list follows the line time (correlation search over all rows and byte pairs), so the
  sensor follows the camera's sync and the line time is a camera-side value only.
- Column 5 (LV 0x44) vs column 17 (HD): the 75 family registers, the readout mode (`0x0003` 19 vs 18,
  `0x0005`/`0x000B`, `0x0012`, `0x002C`/`0x002E`), and the window (LV uses `0x0022..0x0025`, HD the `0x0716..0x079F`
  block). Switching 120p to column 5 would be a different readout, not used here.

### 2.7 Where the line time comes from (needed only for choices L and F)

- SGC0 `0xFC0A1120 = ((H-1) << 16) | (V-1)` is written only by `0x637A4738` from the capture-parameter block
  `0x64326DC4` (`+0x38` H, `+0x3C` V, `+0x18` multiplier). Upstream QEMU (run17I1/J1): patching the ROM timing
  record `0x63E20F58 + 0x18*n` changes SGC0 for mode n (two modes tested). Block `+0x12` (from HMAX) is computed
  by the firmware.
- Row 20 = `{455, 1320, 0, 455, 1320, 0}` at `0x63E21138`. H2 = H, so the derived byte `roundf(24*H2/H)` stays 24.
- Boot-built copies (zero in the file, stock checked on the camera before any write):
  T14 row 20 at `0x64200960` (`+0x00` drive 0x46, `+0x08` H, `+0x68`/`+0x6C` H2/V2; layout camera-checked by the
  v7h kit on row 24: `{0x4C, 3, 455}`); `rt_t18[20]` at `0x641FF0F8` and `rt_t40[20]` at `0x641FFA84` (base
  `0x641FECE8` / `0x641FF674`, stride `0x34`, `+0x10` V-1, `+0x18` V pair; same layout as v7h's row 24 writes).
  Frame period fields stay (same frame rate).
- Build-time refinement (a14t):
  - The capture block is filled by `0x63CED432` from per-mode RAM tables: `+0x30..+0xA7` is the T14 row, so
    T14 `+0x08`/`+0x0C` become block `+0x38`/`+0x3C`, the SGC0 source. T14 is built from ROM at boot, so a ROM
    write alone would not reach SGC0 until the next boot: the kit writes **both** ROM row 20 and T14 row 20 (pair 1
    and pair 2, each checked at 455 / 1320 first).
  - `rt_t10[20]` is at `0x642019C8` (`+0x12` from H, `+0x18` multiplier, `+0x24` derived byte at `0x642019EC`);
    the first draft's `0x64201A6C` was wrong. `rt_t10`, `rt_t18[20]` and `rt_t40[20]` are **logged read-only, never
    written**: their stock values cannot be predicted with certainty (`rt_t18`/`rt_t40` keep V x multiplier / 2).
    The ON log prints them, so a second step can write them if the camera shows they matter.
  - `0x635C9CE8` sends H x V x multiplier to SyncSeq `0xFC080038`; that product is unchanged for L and N.
- Every stock frame clock in ROM is exact (H x V = 600600 for 119.88 fps). Full 3:2 (+208, 1437 received lines +
  17 blank) has no exact pair with H between 391 and 419, so F 411 x 1461 (0.02% fast, odd V) was dropped. The
  exact pair 420 x 1430 is Sony's own 119.88 live-view timing (ROM rows 1 and 7, family V); it fits +180 rows with
  21 blank lines.
- DFE descriptors are 0xC8 bytes; the mode tables point at `D+0xC8`, a second part neither R726 nor a13u changes.
  The 60p descriptor (`0x646EF960`) and the 120p one (`0x646EFDD4`) differ only at `+0x48` (transfer list),
  `+0x5C`/`+0x6C` (ports), all 0 for 120p. The 120p lists are rcv0 `0x63E1E87C` (1229 lines), lnk0, img0, of0,
  mux0 and the two link-wait lists; the kit writes them all except D14, which stays at stock (a13t precedent).

## 3. The test pack (one camera session, three choices picked in Playback)

| choice | line | frame lines | rows | picture | blank | frame rate | what it proves |
|---|---|---|---|---|---|---|---|
| A (control) | 455 (Sony) | 1320 (Sony) | +64 | 1.684:1 | 27 | 119.880 | stripe edits + window at 120p, no timing change |
| L | 429 (-5.7%) | 1400 | +148 | 1.574:1 | 23 | 119.880 (exact) | family C below 455 |
| N | 420 (-7.7%) | 1430 | +180 | 1.536:1 | 21 | 119.880 (exact) | Sony's LV 120p timing on the HD readout |

- Blank = frame lines - received lines; Sony's smallest is 16 (LV 252 fps).
- A writes no timing unit (115 units). L and N (124 units) write ROM row 20 (H, V, H2, V2) and T14 row 20 pair 1
  and pair 2. Every boot-built T14 word is checked at 455 / 1320 before any store, by every choice (also A, whose
  check covers the other choices' segments): if one differs, nothing is written and the ON log shows the values.
- Sensor window: A start 275 / count 601 (triple `0x002C` 2, `0x002E` 19, `0x0012` 24); L 149 / 643; N 101 / 659;
  L and N triple 0 / 21 / 26. Full 3:2 would be 59 / 673 (= Open Gate HD 60p, camera-verified).
- V step: A 4327, L 4630, N 4745 (stock 4096).
- No 3:2 file tag in the test (aspect differs per choice); squeeze measured from clips.
- Face Track 120p OFF. Pro 422 Advanced HD 120p overlap to be checked by `og_footprints.py` at build time.

Reading the results:

- A, L, N all clean: N ships (1.536:1); full 3:2 would then need an inexact pair below 420 or the family-V set.
- A and L clean, N not: the limit lies between 420 and 429.
- A clean, L not: family C cannot go much below 455; next route is the family-V timing set (Sony runs it at 420).
- A not clean: fix the stripe/window edits before any timing work.

## 3b. Camera result of a14t (2026-12-23): all three choices fail

A +64 stuttered, L and N wrecked the live view, recording hung. Sony's log loops every ~48 ms through
`S-Ele Refresh!`, `AIF5/AIF1 pbl_aif_set_func error[-3]` and `CamCore ParamSetError 0x2206` (VPH AIF busy, as in
upstream E9317). Cause read from the numbers: Sony's 120p leaves 0.575 ms between the last received line and the
next frame; the kit left 0.12-0.17 ms. The binding limit at 120p is that end-of-frame time, not the blank-line count.
Side tables now known from the log: `rt_t10[20]` +0x12 = 923, +0x18 = 1, +0x24 = 24; `rt_t18[20]`/`rt_t40[20]`
+0x04 = 3236 (round(H x 64/9)), +0x10 = 659 (V/2 - 1), +0x18 = 660/660, +0x24 = 2135467 (frame clocks x 32/9).
A follow-up kit must keep (1229 + rows) x H <= 559,195 clocks. Built as a14u (`experimental/opengate_hd120b`, not
camera-tested): 429 x 1400 +72, 420 x 1430 +100, 390 x 1540 +204 (rows a multiple of 4), with `rt_t10[20]` +0x12
(round(H x 146 / 72); f = 146.0 at ROM `0x63E20630`), `rt_t18[20]`/`rt_t40[20]` +0x04 / +0x10 / +0x18 written to
match, each checked first at the value the camera showed.

## 4. Also found: Pro 422 Advanced v7h vs Open Gate HD 60p

Pro 422 Advanced's HD 60p default "194M+v7h" moves HD 60p onto the S35 4K drive (`0x63D42274` `movs r0,#0x32`
-> `#0x4C`, FE records 16/18, timing row 24). Open Gate HD edits the normal HD path (record 12, rows 18/19), so
with v7h on the picture would not be open gate, while Open Gate still tags the file 3:2 (stretched playback).
No byte is shared (og_footprints: write_write empty). Use "422 194M" with Open Gate HD 60p. A read-only v7h check
in Open Gate (refuse HD 60p while `0x63D42274` holds `0x204C`) is proposed for the next build.

## 3c. Camera result of a14u (2026-12-23)

All three choices (429 +72, 420 +100, 390 +204) failed with no usable live view. Applies and restores were clean.
Sony's log shows the a14t loop with no gaps (every 50.05 ms = 6 frames): `S-Ele Refresh!`, AIF5/AIF1
`pbl_aif_set_func error[-3]`, `CamCore ParamSetError 0x2206`.

- The end-of-frame-time rule is refuted: a14u kept Sony's readout end and blank time.
- No `Lost CAMOUT_V` in any 120p log. Every 24p failure had it (fhd, hdbisect, hdmargin, rowtest), so this is a
  different class: CamCore's per-frame parameter load to the AIF unit finds it busy.
- Working theory: post-sensor processing throughput per 8.34 ms frame. Rows add work; a shorter sensor line made it
  worse (continuous instead of intermittent).
- Open: what AIF1 (304 B) / AIF5 (256 B) are, what sets their busy time, and whether their input window can stay at
  Sony's height while the recorded picture grows.

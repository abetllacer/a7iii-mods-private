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

## 3d. Offline dig after a14u (2026-12-23): the stripe records were edited with the single-record rule

### What "AIF busy" is

- `pbl_aif_set_func` (`0x639DA608`) returns -3 when `0x639D90F4` finds bit 0 of the channel's control register
  still set. That bit is a start/pending flag: the channel's previous load has not run yet.
- The channel table at `0x63E33158` (12-byte entries) puts AIF channels 0-5 in block `0xF3002000` at
  `0xF3002200 + 0x80·n` (AIF1 = `0xF3002280`, AIF5 = `0xF3002480`). Channels 6-11 are the twin block
  `0xF3102000`.
- Each channel is a register loader: memory address (`+0x20`), size (`+0x24`), up to four destination segments
  (`+0x28..+0x44`, written by `0x639D8FF4`). The logged sizes are 304 B (AIF1) and 256 B (AIF5).
- The logging wrapper `0x6377D870` is called from the front-end module (`0x63CCA51C`, `0x63CCA55C`, `0x63CCD120`)
  and from `0x6377A660/0x6377A986/0x6377D34E`. So AIF1/AIF5 load front-end stage settings once per frame.
- Busy means a front-end stage had not finished its frame when the next frame's settings arrived.

### Not the same failure as the old 24p one

Every earlier failing Open Gate log (opengate_fhd, hdbisect, hdmargin, rowtest) has `Lost CAMOUT_V` next to each
`S-Ele Refresh!`: the picture stopped arriving. The three 120p logs have none: the picture arrives, but a front-end
stage runs out of step.

### The 26 fields

R726 raises 65 offsets in each 4K stripe record (10, 26). Open Gate HD raises 39 of them in record 12. The other 26
(`+0x3E/46/4E/82/8A/92`, `+0x218/220/228/22C/230`, `+0x242`, `+0x250/254` (quarter height), `+0x3B8/3C0/3C8/3CC`,
`+0x3E6`, `+0x3F4/3FC/404/408/40C`, `+0x426`, `+0x432`) are after the vertical scaler in record 12. Raising them
broke HD 24p (a12r-a12t); keeping them fixed it (a12u, `fe_class` via record 28).

Sony's own records show where those 26 stages sit in every record that scales vertically:

| Records | Kind (`+0x1E4` at half height = stripe) | Input → output | The 26 fields hold |
|---|---|---|---|
| 10, 26 (4K full) | stripe | 3426 → 2388 | 3392 family: **before** the scaler |
| 2, 20 (4K crop) | stripe | 2852 → 2384 | 2828 family: **before** the scaler |
| 4, 7, 22, 24 (6K → HD) | single | 4064/4056 → 1126 | 1126 family: after |
| 28 (HD, scaled) | single | 1350 → 1196 | 1196 family: after |
| 15, 27, 29 | single-like | 2976/2822 → 1130 | 1130 family: after |

120p's records 6 and 1 are a stripe pair (1248 px each, `+0x1E4` = 583 = half). a14t and a14u used record 12's
single-record rule and kept the 26 stages per stripe at 1136 rows while 1136 + X rows arrived. That fits both a
front-end stage running out of step and the plan's own rule: "A not clean: fix the stripe/window edits before any
timing work."

Caveat: every scaled stripe record outputs 4K and every scaled single record outputs HD, so the records alone can't
separate "stripe vs single" from "4K vs HD output". The stripe explanation is the likelier one: the half-height
fields show the stripe path is laid out differently, while output size is decided downstream. A camera test decides.

### Next kit (a14v, built 2026-12-23 as `experimental/opengate_hd120c`, not camera-tested)

- Stripe records 6 and 1: R726's full 65-offset set, as R726 does for 4K. Full-height fields +X, `+0x1E4/+0x1EC`
  +X/2, `+0x250/+0x254` +X/4, V step `+0x20E` = round(4096 × (1136 + X) / 1136). After-scaler fields (`+0x20A`
  1136 and the rest of the 1136 family R726 leaves alone) stay.
- Choices: +64 at Sony's 455 × 1320 (same as a14t A, which only stuttered), then two near-3:2 choices with shorter
  lines (420 × 1430 +100, 390 × 1540 +204) with the a14u side-table writes.
- Drop the readout-end rule (refuted by a14u); keep blank lines ≥ 17.

## 3e. Camera result of a14v (2026-12-23): the stripe fix works at Sony's line time

- 455 +64 (R726 stripe set, Sony timing): clean, smooth, no repeated frames (C0003, 1020 frames at 119.88 fps).
  First working 120p Open Gate: 1.684:1, squeeze 1.056 by construction (not yet measured on a tripod pair).
- 420 +100 and 390 +204: fail. Sony's log: AIF5 only busy, `ParamSetError 0x2606` (0x2206 in a14t/a14u went with
  AIF1, now gone), refresh every 66.7 ms, no `Lost CAMOUT_V`.
- Every choice with H < 455 has failed in all three tests. Two explanations remain for AIF5:
  1. the line time: family C (HD) never runs below 455 in Sony's tables, and something in the 120p path (sensor
     readout or a front-end stage) needs it;
  2. the line count: 1329 / 1433 receiver lines overflow a 120p limit that 1293 still fits (for example a raw
     buffer or a stage sized for Sony's 1229 plus a margin).
- Splitting test (a14w, not built): 429 +64 and 420 +64 (shorter line, same rows as the clean choice) and 455 +72
  (the most rows Sony's timing allows with 19 blank lines; 1301 receiver lines). If the +64 short-line choices fail,
  the line time is the limit and 455 +72 is the 120p ceiling on this route (1.673:1). If they pass, the rows are,
  and the next step finds the line count where AIF5 starts to fail.

**Keeper (owner, 2026-12-23): 455 +64 = the working 120p Open Gate.** Saved at local tag `og-hd120-455p64-works`
(pack `experimental/opengate_hd120c`, spec `0x400:64qs:F455`). Next: tripod pair to measure the squeeze, then fold
F455 into the one HD Open Gate mode next to 24/30/60p. a14w (more rows) only if the owner asks.

**Tripod result (C0004 / C0005):** vertical 0.948 (height ×1.055, as designed) but **horizontal 1.122** (width
×0.891, a side crop; 60p measured horizontal 1.000). Desqueeze 1.18, picture 1.50:1, area 94% of stock 120p. Next:
find what narrows the horizontal input (suspects: the 26 newly raised stripe fields; 1.122 ≈ (1200/1136)²) before
folding F455 into the HD mode.

## 3f. Why 455 +64 loses width: the CalcRC 3:2 byte (offline, 2026-12-23)

- Open Gate turns Sony's recording crop (CalcRC, av-cam `0x635D642E`: `tbb [pc, r3]`, r3 = `[cfg+0x80]`,
  table `0x635D6432` = `14 1b 0e 24 2d 33 3c 00`) from the 16:9 case (index 0 → `0x635D645A`: 16:9, class 1) to the
  **3:2 case** (`tbb[0] = 0x0E` → `0x635D644E`: 3:2, class 2). Other cases: `0x1b` 4:3, `0x24` 16:6, **`0x33` 15:9
  (class 6, `0x635D6498`: `movs r7,#15; movs r1,#9`)**.
- The crop is `ClampToSmaller(FitAspect(num:den, input rect), FitAspect(num:den, class rect))`
  (upstream `static/rcgeom.md`), with the PAR from the front-end steps. With the 3:2 or 15:9 case the class rect is
  taller than the input, so the input-derived rect wins: **the largest num:den window of the FE output, measured in
  true scene shape**.
- 120p 455 +64: the FE squeezes 1200 rows into 1136, so its output holds a true 1.683:1 scene
  ((16/9)·1136/1200). FitAspect(3:2) keeps the full height and cuts the width to 1.5/1.683 = **0.8913**. The tripod
  measured 0.891 (horizontal 1.122). **Exact match.**
- 60p (+208 rows, 1.503:1 input): FitAspect(3:2) keeps 0.998 of the width, matching the measured horizontal 1.000.
  So 3:2 is right for 60p, 24p, 30p and 4K, whose inputs are about 3:2. Only 120p, with its much smaller extra
  height, gets cut.
- **Fix (data only, no code bytes):** for 120p use the shared **15:9 case byte `0x33`** instead of `0x0E`. Upstream's
  A3 modes use the same byte on the camera (data, like `0x0E`). FitAspect(15:9) on the 1.683 input keeps the full
  height and 0.990 of the width (0.5% per side):
  - 455 +64 → 1.056× stock height, 0.990× width, desqueeze 1.0667 (Premiere Scale Height 106.67%);
  - 455 +72 (19 blank lines, untested) → 1.063× height, 0.997× width, same desqueeze.
- An exact ratio (for example 69:41 for +64) would need the 15:9 case's two `movs` immediates (`0x635D649A/C`, the
  class-6 units A3rL17 uses), which are RTOS code bytes. Not worth it for 0.5% per side.
- Next kit (a14w, built 2026-12-23 as `experimental/opengate_hd120d`, not camera-tested): +64 and +72, both with the 15:9 byte, plus a14v's +64 3:2 as a fallback. Generator: a spec flag that puts the
  variant's bit on the `0x33` class-5 unit instead of the `0x0E` one.

## 3g. Camera result of a14w (2026-12-23): 15:9 fixes the width; +72 rows works

Measured against 3:2 photos taken from the same tripod position (6000×4000, 18 mm), by fitting each clip's width and
height scale to the photo (edge profiles, correlation ≥ 0.98):

| Mode | Width of the 3:2 sensor | Height | Picture | Desqueeze | Frames |
|---|---|---|---|---|---|
| stock 120p (C0008, C0017) | 100% | 84.2-84.3% | 16:9 | 1.00 | — |
| +64 rows 3:2 (a14v, C0005) | 89.1% (side crop) | 89% | 3:2 | 1.18 | 0 repeats |
| +64 rows 15:9 (W64, C0010) | 99.1% | 89.1% | 1.668:1 | 1.066 | 0 repeats |
| **+72 rows 15:9 (W72, C0014-C0016)** | **99.6%** | **89.6%** | **1.667:1 (= 15:9)** | **1.066** | **0 repeats in 3 clips** |
| 60p Open Gate (final v3, C0007) | 99.9% | 99.7% | 3:2 | 1.183 | — |

- Both 15:9 choices match the 3f prediction (W64 0.990 × 1.056, W72 0.997 × 1.063 of stock).
- W72 logs: `st=ok`, 168 units / 180 bytes, `tbb=14->33`, restored 168 err=0; Sony's log clean (no refresh / AIF).
- **W72 is the 120p keeper**: the most rows Sony's 455 × 1320 timing allows. Shorter lines (420, 390) failed in
  a14u and a14v, so a near-3:2 120p would need a new route.
- Premiere for 120p: Scale Height 106.6% (or PAR 1.0667), Width 100.

## 3h. What limits 120p beyond +72, and the test that tells (offline, 2026-12-23; kit a14x)

At Sony's 455 × 1320 the frame holds at most ~1301 received lines (W72). More rows need a shorter sensor line, and
every shorter line has failed (a14u, a14v: AIF busy). Two explanations fit every result so far:

1. **Sensor timing class (fixable).** HD readout (column 17, mode byte 29) is in the slower register family
   (cols 1/4/16/17/18). Sony never runs that family below 455. The fast family (cols 5-12/14/15: live view, 4K) runs
   at 420. Sony's drive 0x44 (column 5, 3:2 full-height live view, 1/3 × 1/3) reads the full 3:2 height through a
   descriptor with the **same line format as HD 120p** (rcv 382 words / Htot 432, OF 520 words = 2080 px), 1438
   receiver lines, at 420 × 2860 (59.94). Its window is `0x0022/23` start = 65 (sensor rows) and `0x0024/25` count =
   672 line pairs (1344 lines; col 7: 404 pairs = 808 lines = its FE height). If this is the limit, a 120p readout on
   a copy of column 5 (unused column 19, window cut to ~659 pairs) at 420 × 1430 could reach ~1413 received lines:
   **about 98% of the 3:2 height (1.53:1)**.
2. **Front-end pace (not fixable).** 120p has no frame memory (no ports, no transfer list): the two FE stripes take
   lines straight from the sensor. If the FE needs about 455 clocks per line, it must finish (1229 + rows) lines
   within the 600,600-clock frame: max ~1320 lines, about where W72 is. A shorter sensor line would not help.
   Fits too: 455 +64 / +72 pass (588k / 592k), 420 +100 fails (1329 × 455 = 605k), 390 +204 fails.

Sony's tables can't separate them: no Sony mode runs the HD family below 455, and none streams FE stripes without
frame memory below 455.

**Test (a14x, `experimental/opengate_hd120e`):** +64 rows (the rows of the clean W64) at **420 × 1430** and at
**429 × 1400**, plus the W72 keeper. Model 1 says the shorter lines fail even at +64; model 2 says they pass
(1293 × 455 = 588k < 600.6k).

- 420 +64 fails → sensor timing class. Next kit: 120p on the live-view sensor family (column-5 copy), toward 98% 3:2.
- 420 +64 passes → front-end pace. W72 (99.6% × 89.6%) is about the 120p ceiling; fold W72 into the HD mode.

## 3i. a14x camera result and the live-view route (2026-12-23)

a14x: 420 +64 and 429 +64 black ("CamCore Start Error 0x820a" + "S-Ele Refresh!" loop, no AIF error); W72 clean.
Same rows as the clean W64 → the shorter line fails by itself → **model 1 (sensor timing class)**.

Sensor register columns (reglist `0x646F0320`, register = u16 at pointer − 2; column per driver mode = u32 at
`0x63E20220 + 8n`; driver mode n uses timing row n of `0x63E20F58`):
- mode 16 = column 5 (3:2 full-height live view, 420 × 2860, 59.94); mode 7 = column 7 (live view **420 × 1430,
  119.88**); mode 20 = column 17 (HD 120p, 455 × 1320). Column 19: no mode uses it, all zero.
- **Column 5 vs column 7 differ in only 6 registers:** `0x0001` mode 4/10, `0x0005`/`0x000b` 3/1, window `0x0022`
  start 65/61, `0x0024/25` count 672/404. All ~110 internal timing registers are identical: the live-view family runs
  a 420 line at 120 fps (mode 7), so column 5's geometry at 420 × 1430 is within what the sensor does.
- **Column 5 vs column 17: 123 registers differ** (the families). The HD family's internal timing values are 5-40%
  longer, which is why it can't go below 455.

Route: drive 0x46 (mode 20) on a copy of column 5 placed in the free column 19, with the window count cut so the
received frame fits 1430 lines, at timing 420 × 1430 (the S420 timing writes). Column 5 reads 1438 receiver lines for
the full height (window 1344 lines + 94); fitting 1430 − 19 blank = 1411 lines means cutting ~27 lines → **about 98%
of the 3:2 height** (W72: 89.6%).

### 3i-kit. a14y design (not built yet)

DFE descriptors (upstream `descriptors.md` §3): mode 16 = desc 0 (`0x646eed1c`) rcv 1438/382/432 → OF 520×1354;
mode 20 = desc 19 (`0x646efdd4`) rcv 1229/382/432 → img 1153 → OF 520×1148; mode 7 = desc 23 rcv 894 → OF 810. Same
line format in all three (382 words, Htot 432, OF 520 words = 2080 px). Both HD 120p and column 5 read 1/3 of the
rows (HD: 3414 rows → 1146 lines; column 5: 4032 rows → 1344 window lines), so the line counts map 1:1: full 3:2
height ≈ 1352 FE lines = HD +206 (60p full = +208, camera-verified).

Column 5 receiver lines = 2 × count + 94 (`0x0024/25` count 672 → 1438; column 7: + 86). Kit choices (all at
420 × 1430 with the S420 timing writes, desc 19 / FE stripes / CalcRC 15:9 by the existing +rows recipe):
- **LV +181**: column 19 := column 5 with count 658 (rcv 1410, blank 20) → FE 1327 lines ≈ **98% of 3:2**;
- **LV +73**: count 604 (rcv 1302) = the rows of W72 on the live-view readout (tests the readout switch alone);
- **462 × 1300 +32** on the HD readout (timing-write sanity: a longer line than Sony's, exact 119.88).
Column 19 writes: the 112 non-zero bytes of column 5 (count bytes changed) + mode 20's column word 17 → 19
(`0x63E20220 + 8·20`). HD 24/30/60p keep column 17.

Risks: (1) column 5 has 94 overhead lines vs HD's 81, so ~13 non-picture lines may show at the top or bottom (measure,
then shift); (2) black level / OB rows may differ (tint or level shift); (3) unknown code may read mode 20's window
registers (`0x0724/0x0728/0x072a`, zero in column 5); (4) the FE pace limit (model 2) is not ruled out: LV +73 passes
it, LV +181 does not (1410 × 455 > 600,600). Failure mode so far has always been a black live view, cleared by OFF.

### 3i-built. a14y built (2026-12-23, `experimental/opengate_hd120f`, not camera-tested)

Generator spec `l` (`gen_og_fhd.py`, `plan_hd120(lv=True)`): column 19 := column 5 (count 658 / 604), column word of
mode 20 17 → 19 (new 4-byte segment; the register list is inside upstream's two reglist segments), the R726 stripe set,
timing 420 × 1430 with the S420 writes. Variants `180qslh420v1430` (3:2 byte), `72qswlh420v1430` (15:9),
`32qswh462v1300` (HD readout, 15:9). Sony's copy routine `0x637B280C` also copies the same column of a second,
boot-built list (`0x641FECD0`) when the sensor object's `+0x244` flag is set; a14y logs its first row (`lst2=`) and
never writes it. The re-init check `0x637B39E0` compares the old and new modes' column words, so moving between HD
60p (column 17) and 120p (column 19) makes Sony reprogram the sensor fully.

## 3j. a14y camera result: 120p 3:2 Open Gate works (2026-12-23)

LV +180 (live-view readout, column 5 copy, 420 × 1430, 3:2 byte): **clean, 97.8% × 97.7% of the 3:2 photo, picture
1.502:1, desqueeze 1.183**, 119.88 fps, no repeats, clean edges, stock colour. Picture full at the top, ~2.6% short at
the bottom (window cut at the bottom; start `0x0022` = 65 kept). H462 +32: clean, 96.5% × 86.7%. LV +72: black
(CamCore Start Error / S-Ele Refresh). `lst2` first pointer 0: Sony's second sensor list is empty.

Rule (fits all 10 stripe-fixed 120p tests): **readout end (receiver lines × H) ≥ Sony's 1229 × 455 = 559,195
clocks**; equivalently the vertical blank must not exceed Sony's 41,405 clocks. Clean: F455/W64 588,315, W72 591,955,
LV180 591,780, H462 582,582. Failed: F420 558,180, F390 558,870 (−325), S420 543,060, S429 554,697, LV72 546,420.
The a14u rule (readout end ≤ Sony's) had the sign backwards; a14x's "HD family can't go below 455" is not shown (its
two tests broke this rule). At 420 the receiver needs ≥ 1332 lines (≥ +103 rows); +180 leaves 21 blank lines.
Keeper for 120p: **LV180** (W72 superseded). Possible later tweak: move the window start down by half the cut to
centre the picture (start units unknown).

## 3k. a14z: 120p in the public Open Gate build, final pack v4 (2026-12-23)

`gen_og_fhd.py` with no `--variants` now writes the public `og_avcam_sites.h` with two modes: FHD (bit 0x40, the a13u
"Full P800" table, 93 units, unit for unit v3's) and FHD120 (bit 0x400, `--spec120 180qslh420v1430` = a14y's LV +180,
291 units, unit for unit the camera-verified a14y ones). The new blocks are the union of both site sets (shared drive /
list blocks once; no overlaps): 78 segments. Every segment is checked stock by every mode before a write ("xsegs"), so
the 4K / HD 24-60p applies now also check timing row 20 and its side tables (boot-built, the values every 120p log
showed) and the 120p apply checks rows 18 / 19: a different value refuses with nothing written.
Mod a7mods-a14z (`f54662da…`): XAVC S HD 120p at ON picks FHD120 (gate `setting=hd120`, 6K and Face Track 120p
lockouts), 3:2 file tag at HD 120p (1920 x 1280), LCD desqueeze and power-on repair as the other 3:2 modes.
`gen_og_coord.py` treats 0x400 as selectable (same 36 coordinated Pro 422 bytes). `og_footprints.py`: FHD120 has no
write/write with any mod, no forbidden address. Tests: public 103 OK (7 new FHD120), hd120 13, hd60 11, rowtest 10.
Pack `experimental/final_update_v4` (`--final4`): hud_redframe (v3 mods + Cinema HUD red-frame clean-up) with Open Gate
a14w -> a14z, MLV2 `5f8d5b7c…`. Not yet run on the camera as a combined module: README section 7 first-use check.

## 3l. a15: auto switch at Playback entries (2026-12-23, owner: "Yes, add it")

The owner turned Open Gate ON at 120p and changed to 60p: Open Gate stayed on the 120p tables and 60p recorded 16:9
(by design up to a14z, and on that run the camera was in fact still on the a14y test pack, which refuses HD 60p).
a15 (public build only, `OG_AUTO`): the PRH1 slot-6 tick (Sony's UI thread, the MODS menu's thread) compares, at each
Playback entry, a signature = Record Setting format + frame rate + 6K state + Face Track 120p state with the one saved
at the last manual ON or switch. On a change, once per change, it runs `og_run_body(1, OG_RSN_AUTO)`: the same gate,
restore (every unit target-or-stock checked) and apply (stock / xseg / lockout checks, readback) as a manual ON, never
short-circuited by "already applied". HD 24p / 30p / 60p (same FHD tables, same lockouts) log `same_tables` and write
nothing. A setting or lockout refusal (nothing written, nothing held) leaves Open Gate idle with the tick still live;
any other failure sets `auto_stop` (no switch until the next manual ON). Module `d1faec1f…` (70,364 B), public tests
112 OK (9 new in TestOpenGateAuto; the two 6K-change tests and the lockout test now expect a switch / idle), test
builds hd120 13, hd60 11, rowtest 10 OK, no write/write overlap. Pack `final_update_v4` rebuilt: MLV2 `f93262b9…`.

## 3m. a15b: switch while Playback stays open (2026-12-23 camera result of a15)

Camera, final_update_v4 with a15 (logs `final_update_v4/camera_logs/20261223_124027`): ON at HD 60p in photo mode
(FHD, 93 units, final_rb ok); Record Setting changed to HD 120p; at the next Playback entry `OG_AUTO ... held=FHD
switch->FHD120`: FHD restored 93/93, FHD120 applied 291 units / 449 bytes, final_rb ok, row-20 values identical to the
clean a14y LV +180 run; OFF from photo mode restored 291, err 0. The owner saw the 120p live view half broken. Sony's
log, copied at that same Playback entry (n=1, mode=FHD120), repeats `AIF1/AIF5 pbl_aif_set_func error[-3]`,
`Last frame is not started`, `CamCore ParamSetError 0x2206` (the a14u faster-line failure signature), i.e. from before
the switch: the 120p change was made in movie mode, so the 120p drive ran on FHD's shared units until Playback. The
owner confirmed: changing from MENU in movie mode glitches; Playback → MENU → change → OFF → ON is clean.
a15b: while Playback stays open the tick also runs the Record Setting check every `OG_AUTO_POLL_MS` (1 s), so a
change made from MENU in Playback switches before movie mode whether or not leaving MENU counts as a Playback entry;
the repair stays at entries only. Module `9ea6da28…` (70,428 B), public tests 113 OK, test builds 13/11/10 OK.
v4 rebuilt: MLV2 `00d7ae6c…`. The guide now says: change the Record Setting only from Playback.

## 3n. Camera result of a15b + Cinema HUD HD detection (2026-12-23)

Logs `final_update_v4/camera_logs/20261223_130345` (a7mods-a15b, MLV2 00d7ae6c). Owner steps and log lines:
ON at HD 60p (FHD) → movie-mode MENU → 120p: glitch → Playback: `OG_AUTO ... was=80000001 held=FHD switch->FHD120`
(final_rb ok) → in Playback MENU → 24p: `OG_AUTO fps=03 ... switch->FHD` with `stills_views=3` (menu still open,
the a15b once-a-second check) → recorded → movie-mode MENU 24p → 60p (same FHD tables, nothing to switch, recorded)
→ movie-mode MENU → 120p: glitch → Playback: `was=80000301 held=FHD switch->FHD120` (final_rb ok) → recorded.
Sony's log copy (n=2, at that Playback entry) again shows the AIF / "Last frame is not started" errors from the
movie-mode window. FHD and FHD120 cannot share one table: 34 shared front-end words take different values (DFE
heights 0x540 = +208 rows for the 60p/24p drives vs 0x524 = +180 for 120p) and FHD's 58 fe_rec12 units are not in
FHD120, so a movie-mode rate change between HD 24/30/60p and 120p always runs one drive on the other's values until
Playback.
Grid: `hud_og 01620c60` (class 1, R726 rows stock) for the whole session: Cinema HUD's Guide Area Auto only knew the
4K rows, so HD Open Gate got the 16:9 video geometry. Cinema HUD 2eda7b20 (from ad1b887d's source, the parked
render-paced blink compiled out with HUD_BLINK_RENDERS=0, which rebuilds ad1b887d byte for byte) also reads two
fhd_dfe_drv words (0x03E157D0 / 0x03E15810, FHD 0x80540 / 0x60540, FHD120 0x80524 / 0x60524, written by no other
mod) when the R726 rows are stock. HUD tests 28 + 1 skipped OK. v4 rebuilt: MLV2 70f15195….

## 3o. v4 (MLV2 70f15195) camera check, 2026-12-23 14:41 (owner: "all working")

Logs `final_update_v4/camera_logs/20261223_144115`, bundle 70f15195 confirmed. ON at HD 60p (FHD, final_rb ok) →
30p: `OG_AUTO ... st=same_tables (nothing to rewrite)` → 120p: `switch->FHD120`, FHD restored 93/93, FHD120 291
units final_rb ok → LV Desqueeze Centred picked in movie mode: `OG_CFG ... refused_not_stills nothing_written`, then
at the next Playback `OG_FIX playback_check=2 ... repair stored=0 dsq=written(centred) final_rb=ok`. Cinema HUD
2eda7b20: `hud_og 01620c60` (stock) → `05080540` (FHD) → `hud_area 3` (Top) → `06080524` (FHD120) → `hud_area 2`
(Centred): guides and grid follow HD Open Gate. Not in this log: 4K 24p, 6K path, Pro 422, power-on repairs,
unsupported setting.

## 3p. a15c: Face Track 120p allowed with Open Gate (2026-12-23, owner: "we gotta patch the face tracking in opengate 120p")

The `refused_face120p_on` lockout came from the first port (fff7ad7, 2026-12-20) as a precaution, in every mode. Face
Track 120p (Face120p.mod 9af3f91d) writes 5 av-cam code sites (GetPrcRequest 0x03B2F67E / 0x03B2F690, byte_1598
0x03934EEC / 0x03934F0A / 0x03934F38: PRC_ON_FOPD in Sequence_HfrMovie) plus im.elf tables; og_footprints: no byte
written or checked by both, no shared page. a15c (`636dce7f…`, public build only: `OG_F120_OK = OG_AUTO`, the test
builds keep refusing): f120=on is logged and allowed, a map error still refuses (`refused_face120p_unreadable`), and
og_auto's same-tables test ignores Face Track toggles (only the 6K bits and a Face Track map error count). Tests:
public 113 OK (test_face120p_on_is_allowed, test_hd120_lockouts F120 now applies, test_face_track_120p_on_switches_
and_toggles_write_nothing), test builds 13/11/10 OK. Unknowns for the camera: detection in the taller picture, face
box / AF position near the top and bottom (the rows Open Gate adds), 120p smoothness with the detector running.
Test pack `experimental/opengate_f120` = final_update_v4 (protected) + a15c: MLV2 03abe2cb….
Camera 2026-12-23 15:00 (a15c, logs opengate_f120/20261223_150044): owner "its working i think". FHD120 applied with
f120=on (final_rb=ok); f120_rtos 01010001, canvas 2016x1136; C0019 119.88p 1920 frames, 0 repeats; 3:2 tag. Sony
log full of `Open: ERR_DMM_RET_CODE!: -5, 0x1747, 0x0` + `FATAL! Sequence_HfrMovieSplit.cpp:422` (0x639454aa: if
+0x305/306/307 = 0 and +0x640 == 1 -> log, +0x640 = 0; DMM Open at 0x6396b5e4, 0x1747 = its first argument).
Absent from all 14 earlier FHD120/120p-test camlogs. Face Track alone not yet logged. Face box position with LV
Desqueeze not yet reported.
Owner 2026-12-23: "Yes, boxes on faces" (top and bottom of frame, 120p Open Gate + LV Desqueeze). Open: DMM error cause.

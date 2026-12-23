# Open Gate HD 120p test 3 — TEST pack (Open Gate a14v)

**Working 120p setting: HD120 Test = 455 +64 rows** (owner-verified clean 2026-12-23: smooth, no repeated frames,
tripod-measured: 1.055× stock height but only 0.891× stock width, desqueeze 1.18 → 3:2 with a side crop). 420 +100 and 390 +204 fail. Keep this pack and its
tables (`src/opengate_7m3/og_avcam_sites_hd120.h` at local tag `og-hd120-455p64-works`) as the reference for adding
120p to the HD Open Gate mode.

Never the final pack. Base: final pack 2026-12-22b (`experimental/final_update_v2`) with one change:
`OpenGate7M3.mod` a10 → a7mods-a14v. The other 11 mods are byte-identical to the final build 2026-12-23
(`experimental/final_update_v3`). This build does **not** have HD 24p / 30p / 60p Open Gate; for those, keep using
final v3.

## Why this test

Tests 1 (a14t) and 2 (a14u) failed with Sony's loop: `S-Ele Refresh!`, AIF1/AIF5 `pbl_aif_set_func` busy,
`CamCore ParamSetError 0x2206`. The offline dig (`docs/OPENGATE_HD120_PLAN.md` section 3d) found:

- AIF1 and AIF5 load front-end stage settings once per frame. "Busy" means a front-end stage was out of step with
  the picture. Unlike every failed 24p test, the 120p logs never show `Lost CAMOUT_V`: the picture arrives.
- 120p's front end is two stripes (records 6 + 1), like 4K. R726 raises 65 height fields in each 4K stripe. For
  single-stripe 1080p we learned in December to leave 26 of them alone (they sit after the scaler there).
- In every Sony stripe record that scales height (4K full 10/26, 4K crop 2/20), those 26 fields sit **before** the
  scaler; in every single record, after it. Tests 1 and 2 used the single-record rule on 120p's stripes, so 26
  stages per stripe were still set for Sony's height while the taller picture arrived.

Test 3 edits 120p's stripes the way R726 edits 4K's: all 65 fields (full height +rows, half height +rows/2,
quarter height +rows/4, V step scaled). The after-scaler fields stay, so the recorded output keeps 1920×1080.

Caveat: the scaled stripe records are all 4K and the scaled single records all 1080p, so the records can't fully
rule out "4K vs 1080p" as the real rule. This test decides.

| HD120 Test | Line × frame lines | Extra rows | Picture | Expected squeeze | What it tells |
|---|---|---|---|---|---|
| 455 +64 rows | Sony's 455 × 1320 | +64 | 1.684:1 | 1.056 | Test 1's A (stuttered) with the stripe fix: clean = cause found |
| 420 +100 rows | 420 × 1430 | +100 | 1.635:1 | 1.088 | shorter line with the fix |
| 390 +204 rows | 390 × 1540 | +204 | 1.509:1 (almost 3:2) | 1.180 | the target |

The two shorter-line choices also write timing row 20 and its side tables (as in test 2), each value checked first
against what your camera showed. 455 +64 writes no timing. If any checked value differs, every choice refuses and
writes nothing. OFF restores every byte. No 3:2 file tag. 4K 24p = R726.

## Camera steps

Before you start: **pull the battery** for about 10 seconds, put it back, power on, and connect USB. Use a
**tripod** and a still scene.

1. On the camera: **MENU → File Format: XAVC S HD**, **Record Setting: 120p 100M**.
2. On the Mac, load the pack:

   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/opengate_hd120c
   ```

   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```

3. Unplug USB. Press **MENU** once, then close it. Set **MODS → Open Gate 3:2 → LV Desqueeze: Off**. Check that
   **6K 24p/30p** and **Face Track 120p** are OFF.
4. Mode dial to **Movie**. Record a **10-second stock clip** with Open Gate OFF. Move your hand in part of the frame.
5. Press **Playback**. **MENU → MODS → Open Gate 3:2 → HD120 Test: 455 +64 rows**, then **Open Gate 3:2 → ON**.
   Leave the menu.
6. Back to movie live view. Note whether it is smooth, stuttery or broken. If it looks smooth, record a
   **10-second clip** with your hand moving in part of the frame. Then press **Playback** and wait 2 seconds.
7. In Playback: **Open Gate OFF → HD120 Test: 420 +100 rows → Open Gate ON**. Repeat step 6.
8. In Playback: **Open Gate OFF → HD120 Test: 390 +204 rows → Open Gate ON**. Repeat step 6.
9. In Playback: **Open Gate OFF**.
10. Plug USB back in and fetch the logs:

    ```bash
    sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
    ```

    Then put the card in the Mac.

If a choice looks broken, don't record: go to Playback and move on to the next choice. If the camera hangs, fetch the
logs if USB still answers, then pull the battery. A battery pull puts everything back to stock.

What I check afterwards:
- the ON/OFF lines in the Open Gate log;
- Sony's camera log, for the refresh / AIF busy loop;
- frame rate, repeated frames and bottom rows of each clip;
- the vertical scale against the stock clip.

## Files

- `MLV2.TAR` 409600 B `188d0c8675e9b246a8c7b98aacf1d58c72e787472275c0cbb1edd73cb9fc02bb`
- `libJit.so` 17116 B `28bc1ef68ec66d4e0a608d86877be6766ae7003cc365952ea2e7834af61d98cb`
- `OpenGate7M3.mod` a7mods-a14v 69892 B `076adc55901d5849c75281281649eb76d2930b97d144d4f4aeb2c7d897974fcc`

How it was built:
- Module: `src/opengate_7m3/build_opengate_7m3.py --hd120` (output `build_hd120/`). The public build (`d99df769…`, in
  final v3), the a12u test build (`c64b12da…`) and the a13t build (`89bd5516…`) rebuild unchanged.
- Tables: `src/opengate_7m3/og_avcam_sites_hd120.h`, from
  `tools/opengate/gen_og_fhd.py --variants 0x400:64qs:F455,0x40:100qsh420v1430:F420,0x1000:204qsh390v1540:F390 --out og_avcam_sites_hd120.h`.
  - Spec suffix `qs` = R726's full stripe set (`plan_hd120(..., stripe_full=True)`): 65 units per stripe record
    instead of 39.
  - Log names: `mode=F455`, `mode=F420`, `mode=F390`.
  - The a14u tables still regenerate identically from the `q` spec.
- Pack: `tools/cinema/build_ogrowtest_pack.py --hd120c`.
- Overlap check (`tools/opengate/og_footprints.py` on the 120p table): no byte shared with Pro 422 Advanced, 6K,
  Face Track 120p, Film Sims 3D or Arri Curves; no forbidden address.
- Emulator tests: `src/opengate_7m3/test_opengate_hd120_unicorn.py` (12 tests; now also checks the 26 raised
  fields, the quarter fields at +rows/4 and that the after-scaler fields stay). Also run:
  - `test_opengate_hd60_unicorn.py` (11 tests);
  - `test_opengate_rowtest_unicorn.py` (10 tests);
  - `test_opengate_7m3_unicorn.py` (96 tests).

## Camera result (2026-12-23, logs `camera_logs/20261223_095854`, clips C0002 stock / C0003 455 +64)

**455 +64 rows: clean.** Owner: "455 +64 rows was clean". **420 +100 and 390 +204: not clean.**

- Every ON was `final_rb=ok st=ok` (168 / 184 / 184 units) and every OFF `restored=… err=0`. 455 +64 was turned
  ON twice; both times clean. LV Desqueeze was Top (`dsq=top`), not Off.
- Sony's camera log holds one error burst, 2.5 s long, from the last failing choice (390 +204): 38 cycles every
  66.7 ms of `S-Ele Refresh!` → **AIF5 only** `pbl_aif_set_func error[-3]` → `CamCore ParamSetError 0x2606`.
  There is no AIF1 error and no `0x2206` (tests 1 and 2 had both), no `Lost CAMOUT_V`, and nothing at all after
  the burst (the final 455 +64 run).
- C0003 (455 +64): 1920×1080 at 119.88 fps, 1020 frames, no repeated or frozen frame, normal bottom rows (same as
  the stock clip C0002).
- Squeeze not measured: the framing moved between C0002 and C0003 (the right monitor's slope changed and the fan
  oscillates). By construction it is 1.056 (V step 4096 → 4327).

Reading:
- **The stripe fix was right.** The AIF1 stage that broke tests 1 and 2 now runs clean, and +64 at Sony's line time
  is smooth.
- What's left fails on AIF5 only, in both choices that have a shorter line *and* more rows (+100 / +204, 1329 /
  1433 receiver lines). Every choice with a line shorter than 455 has failed in all three tests. These results
  can't yet tell "line shorter than 455" from "more than ~1300 lines".

## Tripod pair (2026-12-23, C0004 stock / C0005 455 +64)

- Both 1920×1080 at 119.88 fps; C0005 has 1260 frames with no repeated frame and normal bottom rows.
- 2-D fit on edges (moving hand masked), checked with an overlay where every static object lines up:
  **vertical scale 0.948** (the picture holds 1.055× the stock height, the +64 rows as designed) and **horizontal
  scale 1.122** (the picture holds only 0.891× the stock width). The 60p tripod pair measured horizontal 1.000.
- So 455 +64 records a picture that is **5.5% taller but 11% narrower** than stock 120p: about 5% lost on each
  side, about 2.7% gained at top and bottom, 94% of the stock area.
- Desqueeze factor 1.122 / 0.948 = **1.18** (same as 60p): in Premiere, Scale Height 118% with Width 100%, or
  Pixel Aspect Ratio 0.846. The desqueezed picture is **1.50:1 (3:2)**.
- Cause of the side crop not known yet. Something in the 120p path narrows the horizontal input when the stripes
  get taller; 1.122 is close to (1200/1136)² = 1.116. Likely candidates are among the 26 stripe fields that a14v
  newly raises (the a14t single-record +64 run stuttered and was never measured).

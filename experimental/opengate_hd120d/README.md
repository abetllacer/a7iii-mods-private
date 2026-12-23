# Open Gate HD 120p test 4 — TEST pack (Open Gate a14w, NOT camera-tested)

Never the final pack. Base: final pack 2026-12-22b (`experimental/final_update_v2`) with one change:
`OpenGate7M3.mod` a10 → a7mods-a14w. The other 11 mods are byte-identical to the final build 2026-12-23
(`experimental/final_update_v3`). This build does **not** have HD 24p / 30p / 60p Open Gate; for those, use final
v3.

## Why this test

Test 3 (a14v) made 120p Open Gate work at Sony's line time (455 +64: smooth, no repeated frames). On the tripod it was
5.5% taller but **11% narrower** than stock 120p. The cause (`docs/OPENGATE_HD120_PLAN.md` section 3f):

- Open Gate sets Sony's recording crop (CalcRC) to its **3:2** case, so Sony keeps the largest 3:2 window of the
  front-end picture.
- That's right for 4K, 24p, 30p and 60p: their pictures are about 3:2.
- At 120p, +64 rows makes a 1.683:1 picture, so the 3:2 window cuts the width to 1.5 / 1.683 = 0.891. The tripod
  measured exactly 0.891.

Fix: for 120p, use Sony's own **15:9** case (byte `0x33`, data only; upstream's A3 modes use the same byte on the
camera). Sony then keeps the full height and 99% of the width.

| HD120 Test | Rows | Crop case | Height vs stock 120p | Width vs stock 120p | Premiere |
|---|---|---|---|---|---|
| **+64 rows 15:9** | +64 (a14v's clean rows) | 15:9 | 105.6% | 99.0% | Scale Height 106.67%, Width 100 |
| +72 rows 15:9 | +72 (19 blank lines, untested) | 15:9 | 106.3% | 99.7% | Scale Height 106.67%, Width 100 |
| +64 rows 3:2 | +64 (= a14v, camera-verified) | 3:2 | 105.5% | 89.1% | Scale Height 118%, Width 100 |

All three use Sony's 455 × 1320 timing (no timing write). The two 15:9 choices differ from a14v only in that one
byte (plus 8 more rows for +72). Every boot-built row-20 value is still checked first; if one differs, every choice
refuses and writes nothing. OFF restores every byte. No 3:2 file tag. 4K 24p = R726.

## Camera steps

Before you start: **pull the battery** for about 10 seconds, put it back, power on, and connect USB. Use a **tripod**
and a still scene with straight lines. **Don't move the camera or zoom** during the test.

1. On the camera: **MENU → File Format: XAVC S HD**, **Record Setting: 120p 100M**.
2. On the Mac, load the pack:

   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/opengate_hd120d
   ```

   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```

3. Unplug USB. Press **MENU** once, then close it. Check that **6K 24p/30p** and **Face Track 120p** are OFF.
4. Mode dial to **Movie**. Record a **5-second stock clip** with Open Gate OFF.
5. Press **Playback**. **MENU → MODS → Open Gate 3:2 → HD120 Test: +64 rows 15:9**, then **Open Gate 3:2 → ON**.
   Leave the menu.
6. Back to movie live view. If it looks smooth, record a **5-second clip**. Then press **Playback**.
7. In Playback: **Open Gate OFF → HD120 Test: +72 rows 15:9 → Open Gate ON**. Repeat step 6. If it's broken or
   stuttery, don't record; just go to Playback.
8. In Playback: **Open Gate OFF**.
9. Plug USB back in and fetch the logs:

   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```

   Then put the card in the Mac.

What I check afterwards:
- the ON/OFF lines;
- Sony's log, for the refresh / AIF busy loop;
- repeated frames;
- the width and height scale of each clip against the stock clip.

The "+64 rows 3:2" choice is there only as a fallback; no need to test it again.

## Files

- `MLV2.TAR` 409600 B `bb54d95cec10199c91fba462ede929d7f2dc1631abef2d5a85783702f6630fbe`
- `libJit.so` 17116 B `e20933aa2983979dddddfed83ea241a4fbe61c9975f8ff1c12feafcb74237cd6`
- `OpenGate7M3.mod` a7mods-a14w 69252 B `7004a53785fa0560e9702711ccc468b87d8d855786dd26fd03cf3e55495f42d2`

How it was built:
- Module: `src/opengate_7m3/build_opengate_7m3.py --hd120` (output `build_hd120/`). The public build (`d99df769…`, in
  final v3), the a12u test build (`c64b12da…`) and the a13t build (`89bd5516…`) rebuild unchanged.
- Tables: `src/opengate_7m3/og_avcam_sites_hd120.h`, from
  `tools/opengate/gen_og_fhd.py --variants 0x400:64qsw:W64,0x40:72qsw:W72,0x1000:64qs:F455 --out og_avcam_sites_hd120.h`.
  - Spec suffix `w`: the variant's bit goes on the shared CalcRC 15:9 unit (`0x635D6432`: `0x14` → `0x33`) instead
    of the 3:2 one (`0x0E`). Nothing else changes; checked by regenerating a14v with `w`, where only that unit's mode
    bits moved.
  - Log names: `mode=W64`, `mode=W72`, `mode=F455`.
- Pack: `tools/cinema/build_ogrowtest_pack.py --hd120d`.
- Overlap check (`tools/opengate/og_footprints.py`): no byte shared with Pro 422 Advanced, 6K, Face Track 120p,
  Film Sims 3D or Arri Curves; no forbidden address.
- Emulator tests: `src/opengate_7m3/test_opengate_hd120_unicorn.py` (12 tests; now also checks each choice's CalcRC
  byte). Also run:
  - `test_opengate_hd60_unicorn.py` (11 tests);
  - `test_opengate_rowtest_unicorn.py` (10 tests);
  - `test_opengate_7m3_unicorn.py` (96 tests).

## Camera result (2026-12-23, logs `camera_logs/20261223_103030`, clips C0008-C0010, photo ZYE00047)

Measured against a 3:2 photo (6000×4000, same tripod, 18 mm) by fitting each clip's width and height scale to the
photo (edge profiles; correlation 0.985-0.991):

| Clip | What it was | Width of the 3:2 photo | Height of the 3:2 photo | Desqueeze |
|---|---|---|---|---|
| C0008 | stock 120p | 100.0% | 84.2% | 1.00 |
| C0009 | Open Gate OFF (no TKHD lines while ON: recorded while OFF) | 100.0% | 84.3% | 1.00 |
| **C0010** | **+64 rows 15:9 (W64)** | **99.1%** | **89.1%** | **1.066** |

- W64 works as designed: the side crop is gone (99.1% width vs 89.1% with the 3:2 byte), +5.6% height, desqueeze
  1.066 (predicted 1.0667). Premiere: Scale Height 106.6%, Width 100.
- Both ONs were W64 (`mode=W64` twice): **+72 rows 15:9 was not run**.
- Sony's log is clean (no refresh / AIF errors).
- For comparison, the 60p Open Gate pair from final v3 (C0006 stock / C0007 Open Gate, photo ZYE00046) covers
  **99.9% × 99.7% of the 3:2 photo**: the full sensor, desqueeze 1.183.

# Open Gate HD 120p test 2 — TEST pack (Open Gate a14u, NOT camera-tested)

Never the final pack. Base: final pack 2026-12-22b (`experimental/final_update_v2`) with one change:
`OpenGate7M3.mod` a10 → a7mods-a14u. The other 11 mods are byte-identical to the final build 2026-12-23
(`experimental/final_update_v3`). This build does **not** have HD 24p / 30p / 60p Open Gate; for those, keep using
final v3.

## Why this test

Test 1 (a14t, `experimental/opengate_hd120`) failed on all three choices. Sony's log looped every ~48 ms through
`S-Ele Refresh!`, `pbl_aif_set_func error[-3]` (busy) and `CamCore ParamSetError 0x2206`. At 120p Sony leaves
0.575 ms between the last sensor line and the next frame. Test 1 left only 0.12–0.17 ms, so the camera was still busy
when the next frame's settings loaded, and it restarted the sensor each time.

Test 2 keeps that time: a shorter line, so the taller frame still finishes no later than Sony's
((1229 + rows) × line ≤ 1229 × 455 clocks):

| HD120 Test | Line × frame lines | Extra rows | Picture | Readout ends (Sony 559,195) | Expected squeeze |
|---|---|---|---|---|---|
| 429 +72 rows | 429 × 1400 | +72 | 1.673:1 | 558,129 | 1.063 |
| 420 +100 rows | 420 × 1430 | +100 | 1.635:1 | 558,180 | 1.088 |
| 390 +204 rows | 390 × 1540 | +204 | 1.509:1 (almost 3:2) | 558,870 | 1.180 |

All three keep the exact 119.88 fps frame. Sony never runs this sensor mode with a line shorter than 455, so each
choice also tests how fast the readout can go.

## What changed from test 1

- Choices: the line time now shrinks with the height (table above).
- The side tables of the 120p timing row are now written to match, with the values your camera showed in test 1
  checked before any write:
  - `rt_t10` +0x12: 923 → round(line × 146 / 72);
  - `rt_t18` and `rt_t40` +0x04: 3236 → round(line × 64 / 9); +0x10: 659 → frame lines / 2 − 1;
    +0x18: 660 / 660 → frame lines / 2.

  The camera-proven Pro 422 v7h kit rewrites the same fields for its own timing change. The frame-period fields stay
  (same frame rate).
- If any checked value differs, **all three choices refuse** and write nothing; the ON log shows what it found.
- Everything else is test 1's recipe:
  - the 120p front-end stripes, receiver lists and sensor window, raised by the extra rows;
  - no 3:2 file tag;
  - OFF restores every byte;
  - 4K 24p = R726.

## Camera steps

Before you start: **pull the battery** for about 10 seconds (test 1 left Open Gate ON when the camera hung).
Put it back, power on, and connect USB. Use a **tripod** and a still scene.

1. On the camera: **MENU → File Format: XAVC S HD**, **Record Setting: 120p 100M**.
2. On the Mac, load the pack:

   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/opengate_hd120b
   ```

   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```

3. Unplug USB. Press **MENU** once, then close it. Then set **MODS → Open Gate 3:2 → LV Desqueeze: Off** (test 1 ran
   with Top). Check that **6K 24p/30p** and **Face Track 120p** are OFF.
4. Mode dial to **Movie**. Record a **10-second stock clip** with Open Gate OFF. Move your hand in part of the frame.
5. Press **Playback**. **MENU → MODS → Open Gate 3:2 → HD120 Test: 429 +72 rows**, then **Open Gate 3:2 → ON**.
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

If a choice looks broken, don't record: go to Playback and move on to the next choice. If the camera hangs, fetch
the logs if USB still answers, then pull the battery. A battery pull puts everything back to stock.

What I check afterwards:
- the ON/OFF lines in the log (and whether Sony rewrote any side table, seen as a repair store or skipped restore);
- Sony's camera log, for the S-Ele Refresh loop;
- frame rate, repeated frames and bottom rows of each clip;
- the vertical scale against the stock clip.

## Files

- `MLV2.TAR` 399360 B `09795584bb9ea3c715c7ec094d618a0454ee713e48f88397a14857b6d5ce4ad2`
- `libJit.so` 17116 B `c843750b614e54d75711a8bd4daa1510ebe876eb9348d3289cdf76fdecef4a82`
- `OpenGate7M3.mod` a7mods-a14u 67072 B `c11a296453d00dfcea2ffd046a639acf296dda8f0b21225003ba7f9f498de7e4`

How it was built:
- Module: `src/opengate_7m3/build_opengate_7m3.py --hd120` (output `build_hd120/`). The public build (`d99df769…`, in
  final v3), the a12u test build (`c64b12da…`) and the a13t build (`89bd5516…`) rebuild unchanged.
- Tables: `src/opengate_7m3/og_avcam_sites_hd120.h`, from
  `tools/opengate/gen_og_fhd.py --variants 0x400:72qh429v1400:P429,0x40:100qh420v1430:P420,0x1000:204qh390v1540:P390 --out og_avcam_sites_hd120.h`.
  - The generator now refuses any 120p choice whose readout ends after Sony's.
  - Log names: `mode=P429`, `mode=P420`, `mode=P390`.
- Pack: `tools/cinema/build_ogrowtest_pack.py --hd120b`.
- Overlap check (`tools/opengate/og_footprints.py` on the 120p table): no byte shared with Pro 422 Advanced (all 198
  blocks, v7h's row-24 tables included), 6K, Face Track 120p, Film Sims 3D or Arri Curves; no forbidden address.
- Emulator tests: `src/opengate_7m3/test_opengate_hd120_unicorn.py` (12 tests). Also run:
  - `test_opengate_hd60_unicorn.py` (11 tests);
  - `test_opengate_rowtest_unicorn.py` (10 tests);
  - `test_opengate_7m3_unicorn.py` (96 tests).

## Camera result (2026-12-23, logs `camera_logs/20261223_093953`)

**All three choices fail: no usable live view.** Owner: "all got no good viewable image". No clips recorded.

- Open Gate itself behaved: every ON was `final_rb=ok st=ok` (131/132/132 units), and every OFF was
  `restored=131/132/132 err=0`. The checked row-20 values were exactly the camera values from test 1 (no refusal).
  Applied from photo mode (`gate=ok (photo)`); LV Desqueeze was Off.
- Sony's camera log (last ~1.6 s, choice 429 +72 on its second run) shows the same loop as test 1, every 50.05 ms
  (= 6 frames at 119.88 fps) with no gaps: `S-Ele Refresh!` → `AIF5 pbl_aif_set_func error[-3]` (busy) →
  `AIF1 ... error[-3]` → `CamCore ParamSetError 0x2206`. Test 1's +64 at 455 had the same loop with gaps, hence its
  stutter. The shorter line made the loop constant.
- **The end-of-frame-time theory is wrong.** Test 2 kept Sony's readout end and Sony's blank time
  (429 × 99 = 42,471 clocks vs 455 × 91 = 41,405) and still failed.
- **A different failure from the old 24p one.** Every earlier failing Open Gate test (FHD 24p, bisect, margin,
  row test) logged `Lost CAMOUT_V` with each refresh: the picture stopped arriving. The 120p tests log no
  `Lost CAMOUT_V` at all. Frames do arrive; the refresh is armed by CamCore's parameter error instead. CamCore can't
  load the next frame's AIF1 (304 B) / AIF5 (256 B) blocks because that unit is still busy with the current frame
  (upstream E9317: 0x2206 = VPH AIF busy).
- Reading: at 120p the image processing after the sensor, not the sensor readout, runs out of time per frame. More
  rows give it more work; a shorter line (data arriving faster) made it worse. 60p has twice the time, which is why
  the same recipe works there.

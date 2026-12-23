# Open Gate HD 120p test — TEST pack (Open Gate a14t, NOT camera-tested)

## Camera result (2026-12-23, logs `camera_logs/20261223_092027` and `_092152`) — ALL THREE FAIL

- Owner: A +64 showed a picture but stuttered; L and N wrecked the live view; recording hung the camera.
  No clip was recorded.
- Log: every ON was `setting=hd120 ... final_rb=ok ... st=ok` (N, then OFF `restored=125 ... err=0`, then A). The
  boot values were as predicted where the kit checks them: `row20 t14=46,0,455,1320,455,1320`. The read-only side
  tables: `rt10=923,1,24`, `rt18`/`rt40` = `3236, 0x293, 0x02940294, 2135467` (= round(455 x 64/9), V/2 - 1,
  V/2 pair, frame period x 32/9).
  LV Desqueeze was on (`dsq=top`).
- Sony's camera log, both copies: the last 1.6 s (the whole ring) is a loop every ~48 ms of `S-Ele Refresh!`,
  `AIF5`/`AIF1 pbl_aif_set_func error[-3]` (busy) and `CamCore ParamSetError 0x2206`. The A copy's timestamps all
  follow the N copy, so A produced the loop itself. The 60p tests had none of these lines.
- Reading: at 120p Sony leaves 91 line times (41,405 clocks, 0.575 ms) between the last sensor line and the next
  frame. A +64 at Sony's timing leaves 0.171 ms, L 0.137 ms, N 0.122 ms. The engine is then still busy when the
  next frame's parameters load (error -3), and the camera restarts the sensor each time. The "blank >= 16 lines"
  rule used for the kit came from the live-view pipeline and does not hold for recording at 120p.
- Next kit idea: keep the readout end at or before Sony's (rows x line <= 1229 x 455) with a faster line, and
  write the side tables to match: 429 x 1400 +74 (1.669:1), 420 x 1430 +102 (1.631:1), 390 x 1540 +204 (1.507:1).

Never the final pack. Base: final pack 2026-12-22b (`experimental/final_update_v2`) with one change:
`OpenGate7M3.mod` a10 → a7mods-a14t. The other 11 mods are byte-identical to the final build 2026-12-23
(`experimental/final_update_v3`).

This build does **not** have HD 24p / 30p / 60p Open Gate. For those, keep using the final build v3.

## Why this test

Open Gate HD 60p works (a13t/a13u, tripod squeeze 1.182). HD 120p (drive 0x46) uses the same receiver chain that
60p Open Gate already changes, and its front end is two stripes like 4K. The one unknown is the sensor line time.
At 119.88 fps a frame is 600,600 clocks. Sony's HD line is 455 clocks, so only 1320 lines fit, and full 3:2 needs
about 1454. So the test tries three heights:

| HD120 Test | Extra rows | Line × frame lines | Picture | Blank lines | Expected squeeze | What it proves |
|---|---|---|---|---|---|---|
| A +64 rows | +64 | 455 × 1320 (Sony's own) | 1.684:1 | 27 | 1.056 | the stripe and window edits at 120p, no timing change |
| L +148 rows | +148 | 429 × 1400 | 1.574:1 | 23 | 1.130 | the HD readout can run below Sony's 455 |
| N +180 rows | +180 | 420 × 1430 | 1.536:1 | 21 | 1.158 | Sony's own live-view 120p timing works on the HD readout |

L and N keep the exact 119.88 fps frame. Full 3:2 (+208) has no exact timing pair, so it is not in this test.
Plan and numbers: `docs/OPENGATE_HD120_PLAN.md`.

## What the test build does

- Menu **Open Gate 3:2** gets a third item, **HD120 Test: A +64 rows | L +148 rows | N +180 rows**.
- **XAVC S HD 120p** at ON, with 6K 24p/30p **OFF** and Face Track 120p **OFF**: applies the picked test. With 6K
  or Face Track 120p ON it refuses and writes nothing.
- **XAVC S 4K 24p** at ON: R726, as in the final pack.
- Any other Record Setting is refused, and nothing is written.
- Every choice:
  - raises the 120p front-end stripes (records 6 and 1) the way a13u raised the HD record;
  - raises the 120p receiver lists and the sensor window.
- L and N also change Sony's 120p timing row (ROM row 20, plus the copy the camera builds at boot).
- Before any store, the boot copy is checked against Sony's 455 / 1320. If it differs, **all three choices refuse**
  and write nothing; the ON log then shows the real values (`row20 t14=…`), and I fix the kit from them.
- The ON log also prints three related timing tables read-only (`rt10=… rt18=… rt40=…`). They are never written.
- No 3:2 file tag (the shape differs per choice). The squeeze is measured from the clips.
- A new HD120 Test pick takes effect at the next ON. Turn Open Gate **OFF** first.
- OFF restores every byte. Stock bytes are checked before each write, and every write is read back.

## Camera steps

Before you start: **pull the battery**. This unloads the old pack.
Then put the battery back in, power on, and connect USB. Put the camera on a **tripod**, pointed at a still scene.

1. On the camera: **MENU → File Format: XAVC S HD**, **Record Setting: 120p 100M**.
2. On the Mac, load the pack:

   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/opengate_hd120
   ```

   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```

3. Unplug USB. Press **MENU** once, then close it. Check that **6K 24p/30p** and **Face Track 120p** are OFF, and
   **Open Gate 3:2 → LV Desqueeze: Off**.
4. Mode dial to **Movie**. Record a **10-second stock clip** with Open Gate OFF. Move your hand in part of the frame.
5. Press **Playback**. **MENU → MODS → Open Gate 3:2 → HD120 Test: A +64 rows**, then **Open Gate 3:2 → ON**.
   Leave the menu.
6. Back to movie live view. Note whether it is smooth or glitchy. Record a **10-second clip**, with your hand moving
   in part of the frame. Then press **Playback** and wait 2 seconds.
7. In Playback: **Open Gate OFF → HD120 Test: L +148 rows → Open Gate ON**. Repeat step 6.
8. In Playback: **Open Gate OFF → HD120 Test: N +180 rows → Open Gate ON**. Repeat step 6.
9. In Playback: **Open Gate OFF**.
10. Plug USB back in and fetch the logs:

    ```bash
    sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
    ```

    Then put the card in the Mac.

If choice A already refuses (nothing changes on screen), skip to step 10: the log shows why. If the picture breaks
badly or the camera restarts, stop and fetch the logs if you can. A battery pull puts everything back to stock.

What I check afterwards:
- the ON/OFF lines and the row-20 values in the log;
- frame rate, repeated frames and bottom rows of each clip;
- Sony's camera log, for Lost CAMOUT_V;
- the vertical scale of each clip against the stock clip.

## Files

- `MLV2.TAR` 399360 B `472222c3f9796a4455f616e2455a9d5dd24f206a6f6c19572ac176ac73b9911d`
- `libJit.so` 17116 B `32b76c69f96a09ecf0119e2abd6dcc3781ea6898ed6341594aa19f71d615bcab`
- `OpenGate7M3.mod` a7mods-a14t 66352 B `128b82978c186bf3659b4c7ac5839a27b8ca792bfffd4cfd09812d7304afe671`

How it was built:
- Module: `src/opengate_7m3/build_opengate_7m3.py --hd120` (output `build_hd120/`). The public build (`d99df769…`,
  the one in final v3), the a12u test build (`c64b12da…`) and the a13t build (`89bd5516…`) rebuild unchanged.
- Tables: `src/opengate_7m3/og_avcam_sites_hd120.h`, from
  `tools/opengate/gen_og_fhd.py --variants 0x400:64q:A64,0x40:148qh429v1400:L429,0x1000:180qh420v1430:N420 --out og_avcam_sites_hd120.h`.
  - Log names: `mode=A64`, `mode=L429`, `mode=N420`.
- Pack: `tools/cinema/build_ogrowtest_pack.py --hd120`.
- Overlap check (`tools/opengate/og_footprints.py` on the 120p table): no byte shared with Pro 422 Advanced (all 198
  blocks), 6K, Face Track 120p, Film Sims 3D or Arri Curves; no forbidden address.
- Emulator tests: `src/opengate_7m3/test_opengate_hd120_unicorn.py` (12 tests). Also run:
  - `test_opengate_hd60_unicorn.py` (11 tests);
  - `test_opengate_rowtest_unicorn.py` (10 tests);
  - `test_opengate_7m3_unicorn.py` (96 tests).

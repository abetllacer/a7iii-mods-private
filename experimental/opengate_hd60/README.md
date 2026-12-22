# Open Gate HD 60p test — TEST pack (Open Gate a13t, camera-tested 2026-12-23)

## Tripod result (2026-12-23, logs `camera_logs/20261223_003043`, clips C0006 stock / C0007 Full P800) — SQUEEZE CONFIRMED

- Log: ON `mode=60F800 setting=hd60 ... st=ok`; OFF `units restored=93 ... err=0`. C0007 is tagged 3:2
  (tkhd 1920x1280); C0005 and C0006 are untagged stock 60p.
- Squeeze: C0007 matches C0006 at **vertical scale 1.182** (expected 1344/1136 = 1.183), horizontal 1.000, and
  centred within about 6 rows. The match error by vertical scale:

  | Scale | 1.00 | 1.113 | 1.15 | 1.17 | **1.18-1.182** | 1.19 | 1.22 | 1.25 |
  |---|---|---|---|---|---|---|---|---|
  | Error | 165.5 | 135.6 | 120.2 | 112.0 | **110.1** | 111.1 | 121.0 | 131.7 |

- C0007: 480 frames at 59.94p, no duplicated frame (the scene was still: every frame differs only by sensor noise,
  min 0.23), clean bottom rows. The 60p cadence was checked with motion in the first test, below.
- Desqueeze in the editor: 1.185 (16:9 → 3:2), the same as 1080p 24p.

## Camera result (2026-12-23, logs `camera_logs/20261223_002348`, clips C0001-C0004) — ALL THREE WORK

The owner saw clean, smooth live view on all three choices.

- Log:
  - every ON was `setting=hd60 ... final_rb=ok ... st=ok`;
  - every OFF was `units restored=86/93 stock=0 skipped=0 err=0`;
  - the boot values matched the prediction, `fhd row19=910,1154 row18=910,1154 drv18,19=48,48`, so the row-18 twin
    and derived-byte addresses are right.
- The first ON, at HD 24p, refused with nothing written (`refused_hd24_needs_6k`), as designed.
- Sony's camera log has no Lost CAMOUT_V lines, only a lens power-sequence retry.
- Clips:

  | Clip | Test | Format | Frames | Repeated frames | Bottom rows | 3:2 tag |
  |---|---|---|---|---|---|---|
  | C0001 | stock (recorded at HD 24p) | High 1920x1080 23.976p | 120 | — | clean | 1080 |
  | C0002 | +128 rows | High 1920x1080 59.94p | 510 | 0 | clean | 1280 |
  | C0003 | Full P860 | High 1920x1080 59.94p | 660 | 0 | clean | 1280 |
  | C0004 | Full P800 | High 1920x1080 59.94p | 390 | 0 | clean | 1280 |

- Motion is spread evenly over even and odd frames, with no isolated motion frames: real 60p, not 30p doubled.
- C0003 and C0004 have the same vertical scale (1.00; the camera shifted a few pixels), so pace 860 and pace 800
  give the same picture.
- The squeeze against stock was not measured: C0001 is out of focus and framed differently. The front-end setting
  (step 4846) is the one that measured 1.184 at HD 24p (a12u tripod pair).


Never the final pack. Base: final pack 2026-12-22b (`experimental/final_update_v2`), with one change:
`OpenGate7M3.mod` a10 → a7mods-a13t. The other 11 mods are the final pack's own bytes.

## Why this test

1080p 24p Open Gate works on Sony's own HD drive. Test a12u "Full fixed" was tripod-checked: vertical squeeze 1.184,
0 repeated frames, clean bottom rows. HD 60p and HD 30p use drive 0x05, which shares every table that recipe changes
with HD 24p. The only difference is the timing row: row 18 instead of row 19. 60p has a shorter frame
(455 × 2640 clocks), and full 3:2 height at Sony's line pace would need 103 % of it. So this test tries:

| HD60 Test | Extra rows | Transfer pace | Frame busy | Picture | Expected squeeze |
|---|---|---|---|---|---|
| +128 rows | +128 | 910 (stock) | 97.1 % | about 1.58:1 | 1.113 |
| Full P860 | +208 | 860 | 97.5 % | 3:2 | 1.184 |
| Full P800 | +208 | 800 | 90.7 % | 3:2 | 1.184 |

Plan and numbers: `docs/OPENGATE_HD60_PLAN.md`.

## What the test build does

- Menu **Open Gate 3:2** gets a third item, **HD60 Test: +128 rows | Full P860 | Full P800**.
- **XAVC S HD 60p** at ON, 6K 24p/30p **OFF**: applies the picked test. With 6K ON it refuses and writes nothing.
- **XAVC S 4K 24p** at ON: R726, as in the final pack.
- Any other Record Setting (HD 24p included) is refused, and nothing is written.
- Every variant:
  - applies the a12u front-end recipe;
  - writes V2 for timing rows 18 and 19 (ROM, plus the boot-built twins);
  - writes the transfer lines.
- The two pace variants also change:
  - H2 for rows 18 and 19 (ROM and twins);
  - the transfer pace;
  - the two derived bytes, to 45 or 42 (stock is 48).
- The lead word stays at stock, as R726 does.
- Before any store, every boot-built value is checked against its expected stock value: row 18 and row 19 twins
  (910, 1154) and both derived bytes (48). If any differs, the build refuses and writes nothing. The ON log prints
  them: `fhd row19=910,1154 row18=910,1154 drv18,19=48,48`.
- A new HD60 Test pick takes effect at the next ON. Turn Open Gate **OFF** first.
- OFF restores every byte. Stock bytes are checked before each write, and every write is read back.
- The 3:2 file tag is written on HD 60p clips.

## Camera steps

Before you start: **pull the battery**. This unloads the old test pack.
Then put the battery back in, power on, and connect USB. The camera must be on a **tripod**, pointed at a still scene.

1. On the camera: **MENU → File Format: XAVC S HD**, **Record Setting: 60p 50M**. Check 6K 24p/30p is OFF.
2. On the Mac, load the pack:

   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/opengate_hd60
   ```

   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```

3. Unplug USB. Press **MENU** once, then close it.
4. Mode dial to **Movie**. Record a **10-second stock clip** with Open Gate OFF. Move your hand in part of the frame.
5. Press **Playback**. **MENU → MODS → Open Gate 3:2 → HD60 Test: +128 rows**, then **Open Gate 3:2 → ON**.
   Leave the menu.
6. Back to movie live view. Note whether it is smooth or glitchy. Record a **10-second clip**, with your hand
   moving in part of the frame. Then press **Playback** and wait 2 seconds.
7. In Playback: **Open Gate OFF → HD60 Test: Full P860 → Open Gate ON**. Repeat step 6.
8. In Playback: **Open Gate OFF → HD60 Test: Full P800 → Open Gate ON**. Repeat step 6.
9. In Playback: **Open Gate OFF**.
10. Plug USB back in and fetch the logs:

    ```bash
    sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
    ```

    Then put the card in the Mac.

If the picture breaks badly or the camera restarts, stop. Fetch the logs if you can. A battery pull puts
everything back to stock.

What I check afterwards:
- repeated frames and the bottom rows of each clip;
- Sony's camera log, for Lost CAMOUT_V;
- the vertical scale against the stock clip.

## Files

- `MLV2.TAR` 399360 B `5e808b59d87610fe53855e3964ef4698b17386cef2bc8af5ad23edd504d2f23c`
- `libJit.so` 17116 B `27d6b8fa78bc0b0347aa9e103c68e50f3c290ea3acd687e6722d1e9806ead3d9`
- `OpenGate7M3.mod` a7mods-a13t 64252 B `89bd5516847cb54c058029ea21a2f83d407b7a16c33cdbf91ab164c42752580d`

How it was built:
- Module: `src/opengate_7m3/build_opengate_7m3.py --hd60` (output `build_hd60/`). The public build (`bbe46690…`) and
  the a12u test build (`c64b12da…`) are unchanged.
- Tables: `src/opengate_7m3/og_avcam_sites_hd60.h`, from
  `tools/opengate/gen_og_fhd.py --variants 0x400:128dfp910:60p128,0x40:208fp860:60F860,0x1000:208fp800:60F800 --out og_avcam_sites_hd60.h`.
  - Log names: `mode=60p128`, `mode=60F860`, `mode=60F800`.
- Pack: `tools/cinema/build_ogrowtest_pack.py --hd60`.
- Emulator tests: `src/opengate_7m3/test_opengate_hd60_unicorn.py` (11 tests). Also run:
  - `test_opengate_rowtest_unicorn.py` (10 tests);
  - `test_opengate_7m3_unicorn.py` (90 tests).

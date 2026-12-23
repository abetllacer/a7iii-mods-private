# Open Gate HD 120p test pack 5 (a14x, 2026-12-23) — NOT camera-tested

= `experimental/hud_redframe` (a14w + the camera-verified Cinema HUD red-frame clean-up) with `OpenGate7M3.mod`
a14w → a14x (`92c5e526…`). MLV2.TAR `2d2f60df15a4795505a44543d92f77474ccbbaa2a1871276d456c005c0fb37fe`, libJit
`9d80738d…` (`BUILD_INFO.txt`, `SHA256SUMS`; `tools/cinema/build_ogrowtest_pack.py --hd120e`).

## Why this test

+72 rows is the most Sony's 120p timing allows. More rows need a shorter sensor line, and every shorter line has
failed. Either the HD sensor mode can't run faster (then Sony's live-view sensor mode could get ~98% of 3:2), or
the processing after the sensor can't keep up (then +72 is about the end). This test tells them apart: the same +64
rows that work, but with a shorter line. Details: `docs/OPENGATE_HD120_PLAN.md` 3h.

| Choice | Line × frame | Rows | Picture | What it tells |
|---|---|---|---|---|
| **420 +64 rows** | 420 × 1430 | +64 | 1.684:1 | fails = sensor mode limit (fixable); passes = processing limit |
| **429 +64 rows** | 429 × 1400 | +64 | 1.684:1 | the same, smaller step |
| +72 rows 15:9 | 455 × 1320 (Sony) | +72 | 1.667:1 | the keeper (camera-verified), for comparison |

All three use the CalcRC 15:9 byte (full width). The shorter-line choices write timing row 20 and its side tables
(as a14u / a14v, which applied and restored cleanly). Emulator: all 4 Open Gate suites OK (12 / 11 / 10 / 96).
og_footprints: no byte written by two mods, no forbidden address.

## Camera steps

1. Battery out ~10 s, back in, power on, USB in.
2. Load the pack:
   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/opengate_hd120e
   ```
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```
3. Unplug USB, press MENU once and close it. Set **XAVC S HD 120p**. 6K and Face Track 120p OFF.
4. Playback → MODS → Open Gate 3:2 → HD120 Test **420 +64 rows** → Open Gate ON → live view. Clean, stutter or
   broken? Record 5 s only if clean. Playback → Open Gate OFF.
5. Same for **429 +64 rows**.
6. Fetch logs:
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```

## Camera result (2026-12-23, logs `camera_logs/20261223_111916`)

- **420 +64 rows** and **429 +64 rows**: black live view. Both applied and restored cleanly (`st=ok`, 183 units,
  `restored=183 err=0`). Sony's log: **"CamCore Start Error 0x820a"** + **"S-Ele Refresh!"** 114 times (the sensor
  loses sync and Sony keeps restarting it), no AIF errors.
- **+72 rows 15:9** (W72): clean again.

Same rows as the clean W64, only a shorter line: so the shorter line fails by itself. The front-end pace model
predicted a pass (1293 × 455 < 600,600), so it is the sensor mode. Sony's register tables agree: the HD sensor setting
(column 17) uses 5-40% longer internal timing values than the live-view family (e.g. `0x042d` 126 vs 114, `0x0441`
125 vs 101, `0x0089` 238 vs 170), and Sony never runs it below 455. Plan doc 3i.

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

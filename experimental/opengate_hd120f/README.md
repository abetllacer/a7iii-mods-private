# Open Gate HD 120p test pack 6 (a14y, 2026-12-23) — NOT camera-tested

= `experimental/hud_redframe` (a14w + the camera-verified Cinema HUD red-frame clean-up) with `OpenGate7M3.mod`
a14w → a14y (`d95a928b…`). MLV2.TAR `fe5a4d19a25fdafcfe06cae55fab815443fa718d9271d19d9f9263b7de438e6f`, libJit
`59257c72…` (`BUILD_INFO.txt`, `SHA256SUMS`; `tools/cinema/build_ogrowtest_pack.py --hd120f`).

## Why this test

a14x showed the HD sensor readout can't run a shorter line (the sensor loses sync), so +72 rows is its limit. Sony's
live-view readout runs the shorter line at 120 fps (photo live view, mode 7), and its 3:2 full-height setting
(mode 16) differs from the 120 fps one in only 6 registers. This pack runs XAVC S HD 120p on a copy of that 3:2
live-view setting. Details: `docs/OPENGATE_HD120_PLAN.md` 3i.

| Choice | Sensor readout | Line × frame | Rows | Height of 3:2 | What it tells |
|---|---|---|---|---|---|
| **LV +180 rows** | live view (column 5 copy) | 420 × 1430 | +180 | **~98%** | the goal |
| **LV +72 rows** | live view (column 5 copy) | 420 × 1430 | +72 | ~90% | the readout switch alone (W72's rows) |
| **462 +32 rows** | HD (as W72) | 462 × 1300 | +32 | ~87% | my line-timing writes on a longer line |

- LV: the free sensor column 19 (no Sony mode uses it, all zero) gets column 5's values with the window count cut
  (658 / 604) so the sensor sends the receiver's lines + 1; HD 120p's column word goes 17 → 19. HD 24/30/60p keep
  column 17. LV +180 uses the CalcRC 3:2 byte (picture ~1.54:1), the others the 15:9 byte.
- Read-only addition to the ON log: `lst2=` (Sony's second sensor list, which the same copy routine uses under a flag).

Emulator: 13 / 11 / 10 / 96 OK (new test: column 19 = column 5 copy, column word, column 17 untouched). og_footprints:
no byte written by two mods, no forbidden address. Expected looks if it works: a few dark or odd lines at the top or
bottom edge, or a brightness / colour shift (the live-view readout has its own dark rows); these can be tuned after.

## Camera steps

1. Battery out ~10 s, back in, power on, USB in.
2. Load the pack:
   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/opengate_hd120f
   ```
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```
3. Unplug USB, press MENU once and close it. Set **XAVC S HD 120p**. 6K and Face Track 120p OFF.
4. Playback → MODS → Open Gate 3:2 → HD120 Test **LV +180 rows** → Open Gate ON → live view. Clean, stutter or
   broken? If clean, record 10 s on the tripod (same scene as the 3:2 reference photo). Playback → Open Gate OFF.
5. Same for **LV +72 rows**, then **462 +32 rows**.
6. Fetch logs:
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```

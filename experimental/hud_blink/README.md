# Cinema HUD blink test pack (2026-12-23) — NOT camera-tested

= the Open Gate HD 120p test pack 4 (`experimental/opengate_hd120d`, a14w) with **one change**: `CinemaHUD.mod`
a19 → red-frame clean-up + render-driven blink (`244a225b…`).

MLV2.TAR `aada346546a80e62c0502ccb53466cdcd0b9828049e96b7d939eea187ce9a543`, libJit `eb109f68…`
(see `BUILD_INFO.txt`, `SHA256SUMS`; built by `tools/cinema/build_ogrowtest_pack.py --hudblink`).

## What it fixes

- Red frame staying after a recording: fixed in `experimental/hud_redframe`, owner-verified 2026-12-23 ("yes its
  gone"). Kept as is.
- **Blink:** with Blink on, the frame blinked for a while, then stayed for the rest of the recording (sometimes it
  went away). The HUD can only change the LCD when Sony renders. While recording Sony renders in groups about once a
  second (log: 40 renders in 10 s), the same rhythm as the old blink (500 ms on / 500 ms off by the clock), so the
  renders kept landing in the same phase. Now the blink flips at a render once 450 ms have passed since the last
  flip: each group of renders shows the next phase (about 1 s on / 1 s off while recording). Each recording starts
  with the frame shown.

Emulator: `test_cinema_hud_unicorn.py` 28 tests OK (new 27: one render a second gives on/off/on/off).

## Camera steps

1. Battery out ~10 s, back in, power on, USB in.
2. Load the pack:
   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/hud_blink
   ```
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```
3. Unplug USB, press MENU once and close it. MODS → Cinema HUD → Red Frame on, **Blink on**.
4. Movie mode: record about 30 s, watching the frame. It should keep blinking the whole time (about once a second)
   and be gone after you stop. Do it 2 times. Then once with Blink off.
5. Fetch logs:
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```

## Camera result (2026-12-23)

Owner: "it just blinks 3 times and it stays". The render-driven blink does not fix it. Parked (owner: "lets go back
into that later"). The red-frame clean-up after a recording works (hud_redframe).

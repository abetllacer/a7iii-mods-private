# Cinema HUD red-frame test pack (2026-12-23) — NOT camera-tested

= the Open Gate HD 120p test pack 4 (`experimental/opengate_hd120d`, a14w) with **one change**: `CinemaHUD.mod`
a19 → the red-frame clean-up build (`ad1b887d…`). Every other mod is the a14w pack's own bytes, so the same load
can also run the untested **+72 rows 15:9**.

MLV2.TAR `524ea5ca7373170d3fa5e074ad3bdb13fdb3f57bca9dcb9d4c6befc376b0ff2d`, libJit `0dab9672…`
(see `BUILD_INFO.txt`, `SHA256SUMS`; built by `tools/cinema/build_ogrowtest_pack.py --hudfix`).

## The bug

Camera 2026-12-23, Open Gate OFF: after a recording the HUD's red frame stayed on the LCD. The HUD saw every stop
(`hud_rec 1 -> 0` in `cinema_hud.log`) and stopped drawing, but Sony's offscreen buffer is not cleared every frame
and Sony repaints only what changed (timecode, REC icon), so the old red lines stayed. With Open Gate ON the movie
layout makes Sony repaint more, which hid it.

## The fix

When the red frame goes off (recording ends, or a blink-off phase), the next 4 renders call Sony's full-redraw
request (libObj `+0x5e1320`, fingerprint-checked, the same call the Fn tiles use). It only marks the current entry
of Sony's dirty-region ring as the whole screen (`gfxeng+0x94`) and sets `gfxeng+0x224` (plain stores, no lock);
Sony repaints the union of the ring at its next renders. 4 calls cover every buffer in the ring.
Log line on each recording end: `hud_clr 00000001` (1 = the redraw request was found).

Emulator: `test_cinema_hud_unicorn.py` 27 tests OK (new 24-26: cleaned after recording, blink-off, no call when
the fingerprint does not match).

## Camera steps

1. Battery out ~10 s, back in, power on, USB in.
2. Load the pack:
   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/hud_redframe
   ```
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```
3. Unplug USB, press MENU once and close it. MODS → Cinema HUD → Red Frame on (any thickness), Blink off.
4. Movie mode, Open Gate OFF: record 5 s, stop. **The red frame should vanish within about a second.** Repeat
   2-3 times. Then try once with Blink on.
5. Optional, +72 rows 15:9: XAVC S HD 120p, Playback → Open Gate 3:2 → HD120 Test **+72 rows 15:9** → Open Gate
   ON → live view: smooth / stutter / broken? Record 5 s only if smooth. Playback → Open Gate OFF.
6. Fetch logs:
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```

## Camera result (2026-12-23, logs `camera_logs/20261223_105314`, clips C0011-C0017, photo ZYE00048)

- **Cinema HUD:** 6 recordings. The 3 with Blink off each logged `hud_clr 00000001` right after `hud_rec 0` (the
  whole-screen repaint ran, redraw request found). The 3 with Blink on logged none: they ended in a blink-off phase,
  whose clean-up already ran during the recording (blink phases are not logged by design). No crash, no restart.
  Owner's visual check of the LCD: pending.
- **Open Gate +72 rows 15:9 (W72):** `st=ok` (168 units / 180 bytes, `tbb=14->33`), 3 clips (C0014-C0016)
  119.88 fps, 0 repeated frames, normal bottom rows; OFF restored 168 err=0; Sony's log clean. Against the 3:2
  photo (same tripod): **99.6% width × 89.6% height of the sensor**, picture 1.667:1 (15:9), desqueeze 1.066
  (stock C0017: 100.3% × 84.3%). See `docs/OPENGATE_HD120_PLAN.md` 3g.
- C0011-C0013 are the red-frame test clips (a different scene, not measured).
- Owner 2026-12-23: "yes its gone" (frame gone after each recording). With Blink on the frame blinked for a while,
  then stayed for the rest of the recording, sometimes went away: fixed in `experimental/hud_blink`.

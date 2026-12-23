# Exposure Info test pack (2026-12-23): design D "micro line". NOT camera-tested, private

This is final pack v5 (`experimental/final_update_v5`, owner-verified) with one mod replaced:

- `CinemaHUD.mod` `2eda7b20…` → `597ee7ad…`. It is the hud_pendfix build (`experimental/hud_pendfix`, not
  camera-tested yet) plus the new **Exposure Info** option.
- `run_a7m3_ram_test.py` has the hud_pendfix receipt fix: `--run` shows the camera's receipt.

Pack hashes: MLV2.TAR `c18a749017b350fa8514b6ac8ac5d0eadabc43f4b32ade347aabf73d4b09311b`, libJit `8e9a3e4a…`. See
`BUILD_INFO.txt` and `SHA256SUMS`. Built by `tools/cinema/build_ogrowtest_pack.py --expo`. The other 11 mods are v5's
bytes. This is a private build only and nothing in it is pushed.

## What it does

**The menu option.** MODS → Cinema HUD → **Exposure Info: Off | On** is a new 5th item and defaults to Off.

**What appears when it's on.** A black strip covers the bottom of the LCD below the picture, where Sony's exposure
line is. It shows our own line in small white text with grey dots between the values:

`1/50 · F2.8 · ISO 800 · +0.3`

**Where it shows.** Only in movie mode live view. It hides under Sony's menus, the same way the guides do. The strip
follows the picture:

| Screen layout | Strip rows |
|---|---|
| 16:9 video, or Open Gate without desqueeze | 420–479 |
| Open Gate LV Top | 428–479 |
| Open Gate Centred | 454–479 |

**Font.** It is our own stroke font (`src/cinema_hud/expo_font.h`, from `tools/cinema/gen_expo_font.py`), so there
are no licence issues. The sample line takes 177 rectangles per draw. The False Color legend, which already works on
your camera, uses about 160.

**Where the values come from.** They come from Sony's own menu-library getters in viewUnified2.so. These are the same
calls Sony's screens use to show the current settings:

- shutter numerator and denominator
- ISO setting, plus Sony's code → ISO table
- aperture
- exposure comp. and its step

**Safety checks.**
- Each getter is used only if its first bytes match firmware 4.04.
- If the shutter or ISO getters don't match, nothing is drawn.
- If the aperture or exposure getters don't match, that value shows `F--` or is left out.
- The getters are called on Sony's UI thread inside its render, at most every 100 ms. Nothing is written to Sony's
  memory except the existing red-frame clean-up count.

**Turning it off.** When you switch it Off, the strip is removed through the same clean-up the red frame uses (Sony's
"full redraws pending" count).

### Still unknown, to confirm from the logs

| Value | What the strip shows now | What the log tells us |
|---|---|---|
| Aperture | `F2.8` assumes Sony gives F × 100 (`280`) | `hud_exp_ap` = first value << 16 \| second value, then `hud_exp_ap3` |
| Exposure comp. | assumes 1/3 EV steps (`1` = +0.3) | `hud_exp_ev` = value << 16 \| step |
| ISO in AUTO | `ISO AUTO`; the ISO the camera picks isn't read yet | `hud_exp_iso` = code << 16 \| ISO |
| Shutter | `1/50`, or `0.8"` for long exposures | `hud_exp_ss` = numerator << 16 \| denominator |

Also to confirm: that the strip covers Sony's own line, and that the live view stays smooth with it on.

**Emulator.** `test_cinema_hud_unicorn.py` has 40 tests, all OK:

- the 30 earlier tests
- 10 new ones:
  - off by default (no getter calls)
  - the exact rectangles for the sample line
  - 18 value formats
  - fingerprint mismatch stops all drawing
  - the three Open Gate layouts
  - the clean-up after Off
  - hidden under menus and outside movie mode
  - getters read at most every 100 ms, and value logging stops after 400 lines
  - the red frame stays on top
  - the cost log, with no threads or sleeps

## Camera steps

1. Full Cold Reset: power OFF → battery out → power switch ON 5 s → OFF → wait 10 s → battery in.
2. Power ON, set USB Connection to Mass Storage, plug in USB.
3. Load the pack:
   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/expo_info
   ```
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```
   The first lines should say `MLV2.TAR: 409600 B sha256=c18a7490…`. At the end it should print
   `--- Camera receipt ---`. If it says `CAMERA REFUSED`, stop there and send me the output.
4. Unplug USB. Press MENU once and close it. Go to MODS → Cinema HUD → **Exposure Info: On**.
5. In movie mode, check the strip at the bottom. Then change each setting and watch the line follow within about a
   tenth of a second:
   - Shutter: 1/50 → 1/100 → 1/25. If you can, also try a long one in M mode, e.g. 1".
   - Aperture: two or three stops, with a lens that reports aperture.
   - ISO: 100, 800, 3200, then AUTO.
   - Exposure comp.: +0.3, +1.0, −0.7, 0. This needs ISO AUTO or an auto mode.
6. Open and close the Fn menu and MENU: the strip should hide under them and come back.
7. Record about 15 s with Red Frame on. The line should stay and the frame should be on top.
8. Optional, if Open Gate is on: check LV Top and Centred. The strip should sit under the picture.
9. Switch Exposure Info **Off**. The strip should be gone at once, with no black bar left behind.
10. Take a phone photo of the LCD with Exposure Info on, so we can compare it with Sony's own line.
11. Fetch the logs:
    ```bash
    sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
    ```

### What to look for in `cinema_hud.log`

- `hud_exp_fp 000000fe`: all seven getters match 4.04. Any other value means a getter didn't match.
- `hud_exp_ss`, `hud_exp_iso`, `hud_exp_ap`, `hud_exp_ap3` and `hud_exp_ev`: written each time a value changes. With
  these and your notes of what you set, the units can be fixed.
- `hud_exp_cost` every 10 s: rectangles << 16 | slowest strip in ms << 8 | strips drawn.
- `hud_exp_clr 00000002`: the clean-up ran when you switched it Off.

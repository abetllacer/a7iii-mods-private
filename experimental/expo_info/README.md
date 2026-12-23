# Exposure Info test pack (2026-12-23): layout H "EV scale". NOT camera-tested, private

This is final pack v5 (`experimental/final_update_v5`, owner-verified) with one mod replaced:

- `CinemaHUD.mod` `2eda7b20…` → `c20cf75a…`. It is the hud_pendfix build (`experimental/hud_pendfix`, not
  camera-tested yet) plus the new **Exposure Info** option.
- `run_a7m3_ram_test.py` has the hud_pendfix receipt fix: `--run` shows the camera's receipt.

Pack hashes: MLV2.TAR `87549c4427d87a21e91721a7d0521d171e9aa0d725c00d8ed7d68d434b1f4508`, libJit `1e540987…`. See
`BUILD_INFO.txt` and `SHA256SUMS`. Built by `tools/cinema/build_ogrowtest_pack.py --expo`. The other 11 mods are v5's
bytes. This is a private build only and nothing in it is pushed.

## What it does

**The menu option.** MODS → Cinema HUD → **Exposure Info: Off | On** is a new 5th item and defaults to Off.

**What appears when it's on.** A black strip covers the bottom of the LCD below the picture, where Sony's exposure
line is. It shows layout H, the one you picked from the mockups:

- left: shutter and aperture, `1/50  F2.8`, in 16 px white
- right: `ISO 800`, in 16 px white
- middle: a −3 to +3 EV scale with a tick every 1/3 EV and an amber marker, with the exposure comp. value in amber
  above it (`+0.3`)

WB and the mockup's top bar (format, picture profile, battery) aren't drawn yet; see "Probes" below.

In the Open Gate Centred layout the strip is only 26 rows, too short for the scale, so it shows the micro line
`1/50 · F2.8 · ISO 800 · +0.3` (14 px) there instead.

**Where it shows.** Only in movie mode live view. It hides under Sony's menus, the same way the guides do. The strip
follows the picture:

| Screen layout | Strip rows | Shows |
|---|---|---|
| 16:9 video, or Open Gate without desqueeze | 420–479 | EV scale |
| Open Gate LV Top | 428–479 | EV scale |
| Open Gate Centred | 454–479 | micro line |

**Font.** It is our own stroke font (`src/cinema_hud/expo_font.h`, from `tools/cinema/gen_expo_font.py`), so there
are no licence issues, in two sizes (14 and 16 px). The EV scale takes 223 rectangles per draw in 16:9 video (192 in
LV Top). The False Color legend, which already works on your camera, uses about 160.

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

**Probes (logged only, nothing drawn).** To fill in WB and the top bar next, the mod also reads seven more of Sony's
read-only getters, about once a second, and logs their raw values when they change. They have the same shape as the
shutter getter and the same 4.04 byte check. Sony's own picture-profile and frame-rate screen elements read some of
them; what each number means is what this test should tell us:

| Log line | Data IDs | Probably |
|---|---|---|
| `hud_exp_pp` | 0x1bd << 16 \| 0x1bc | picture profile (read by Sony's PP widget) |
| `hud_exp_fr` | 0x158 | frame rate (read by Sony's frame-rate widget) |
| `hud_exp_rs` | 0x154 << 16 \| 0x155 | record setting |
| `hud_exp_g6f` | 0x2fd | unknown (battery/power group) |
| `hud_exp_wb` | present << 24 \| 0x141 | white balance group |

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

**Emulator.** `test_cinema_hud_unicorn.py` has 42 tests, all OK:

- the 30 earlier tests
- 12 new ones:
  - off by default (no getter calls)
  - the exact rectangles of the EV scale
  - 18 value formats
  - fingerprint mismatch stops all drawing; a probe mismatch never changes the strip
  - the EV marker at 0, −0.7, +1.0, +3.0 and clamped at the ends beyond ±3
  - probes about once a second, logged only when they change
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
   The first lines should say `MLV2.TAR: 419840 B sha256=87549c44…`. At the end it should print
   `--- Camera receipt ---`. If it says `CAMERA REFUSED`, stop there and send me the output.
4. Unplug USB. Press MENU once and close it. Go to MODS → Cinema HUD → **Exposure Info: On**.
5. In movie mode, check the strip at the bottom. Then change each setting and watch the numbers and the amber
   marker follow within about a tenth of a second:
   - Shutter: 1/50 → 1/100 → 1/25. If you can, also try a long one in M mode, e.g. 1".
   - Aperture: two or three stops, with a lens that reports aperture.
   - ISO: 100, 800, 3200, then AUTO.
   - Exposure comp.: +0.3, +1.0, −0.7, 0, then +3 and −3 (the marker should stop at the ends). This needs ISO AUTO
     or an auto mode.
6. For the probes, change these slowly (wait about 2 s after each) and **note the order** you set them in:
   - WB: AWB → Daylight → C.Temp/Filter 5600K → C.Temp 3200K.
   - Picture Profile: Off → PP8 → PP10.
   - Record Setting: 24p → 30p → 60p (then back to what you use).
   - Note the battery % Sony shows at the start and the end.
7. Open and close the Fn menu and MENU: the strip should hide under them and come back.
8. Record about 15 s with Red Frame on. The strip should stay and the frame should be on top.
9. Optional, if Open Gate is on: check LV Top (EV scale under the picture) and Centred (micro line).
10. Take a phone photo of the LCD with Exposure Info on, so we can compare it with Sony's own line.
11. Switch Exposure Info **Off**. The strip should be gone at once, with no black bar left behind.
12. Fetch the logs:
    ```bash
    sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
    ```

### What to look for in `cinema_hud.log`

- `hud_exp_fp 00007ffe`: all 14 getters match 4.04 (the 7 drawn are `000000fe`). Any other value means a getter
  didn't match.
- `hud_exp_ss`, `hud_exp_iso`, `hud_exp_ap`, `hud_exp_ap3` and `hud_exp_ev`: written each time a value changes. With
  these and your notes of what you set, the units can be fixed.
- `hud_exp_pp`, `hud_exp_fr`, `hud_exp_rs`, `hud_exp_g6f` and `hud_exp_wb`: the probes, written when they change. With
  your notes from step 6 they tell us which number is WB, picture profile, frame rate and battery.
- `hud_exp_cost` every 10 s: rectangles << 16 | slowest strip in ms << 8 | strips drawn.
- `hud_exp_clr 00000002`: the clean-up ran when you switched it Off.

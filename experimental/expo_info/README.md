# Exposure Info test pack (2026-12-23): layout H "EV scale", build b. Private

This is final pack v5 (`experimental/final_update_v5`, owner-verified) with one mod replaced:

- `CinemaHUD.mod` `2eda7b20…` → `5bb5f06d…` (build b). It is the hud_pendfix build (`experimental/hud_pendfix`) plus
  the new **Exposure Info** option.
- `run_a7m3_ram_test.py` has the hud_pendfix receipt fix: `--run` shows the camera's receipt.

Pack hashes: MLV2.TAR `5a01e3efe7b536486f12fdc0e3df54da706421f5113cfe17b7734fc953e4717f`, libJit: see `SHA256SUMS`.
See also `BUILD_INFO.txt`. Built by `tools/cinema/build_ogrowtest_pack.py --expo`. The other 11 mods are v5's bytes.
This is a private build only and nothing in it is pushed.

## Camera test a (build `c20cf75a…`, 2026-12-23 18:58): what we learned

Logs: `camera_logs/20261223_185802/`.

| Check | Result |
|---|---|
| All 14 getters match 4.04 | yes (`hud_exp_fp 00007ffe`) |
| Shutter | correct: 1/15 … 1/80 read as numerator 1 / denominator (`00010032` = 1/50) |
| ISO | correct: code + ISO (`00170640` = ISO 1600), 800 … 5000 seen; AUTO = code 0 → shows `ISO AUTO` |
| Aperture | `0x1b5` = 280 → `F2.8` (owner left the lens at F2.8). `0x1b6`/`0x1b7` = 280/2200 are the lens's range (F2.8–F22); Sony's movie code reads them as a pair, and `0x1b5` alone as the current value |
| Exposure comp. | 1/3 EV steps, step value 2. In ISO AUTO the dial's ±3 showed **+2.0 / −2.0**: movie mode stops at ±2.0 EV. Sony's movie code (viewUnified2 `+0x5ed688`) limits the value to ±6 thirds |
| Red frame, recording, Off clean-up | worked (`hud_rec`, `hud_exp_clr 00000002`) |
| Draw cost | 209–229 rectangles; slowest strip draw 3–18 ms |
| Probes | **no data**: each change logged all five values (five lines), so the 400-line log was full at +1.0 EV, before the probe step |

## Build b changes

- **Scale −2..+2** (owner's choice) instead of −3..+3. It is the same width on screen (15 px per 1/3 EV), and the
  marker reaches the end at the camera's real movie limit.
- **One log line per changed value.** A shutter change now logs only `hud_exp_ss`, so 400 lines last the whole test.
  Each value is compared with the previous read; the five probe values with a 16-bit fingerprint each, because the
  mod's state block had only 4 bytes left.

## What it does

**The menu option.** MODS → Cinema HUD → **Exposure Info: Off | On** is the 5th item and defaults to Off.

**What appears when it's on.** A black strip covers the bottom of the LCD below the picture, where Sony's exposure
line is. It shows layout H:

- left: shutter and aperture, `1/50  F2.8`, in 16 px white
- right: `ISO 800`, in 16 px white
- middle: a −2 to +2 EV scale with a tick every 1/3 EV and an amber marker, with the exposure comp. value in amber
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
are no licence issues, in two sizes (14 and 16 px). The EV scale takes about 217 rectangles per draw in 16:9 video.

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
them; what each number means is what this test should tell us. In test a, at the start, all were 0 except
`hud_exp_wb 01000032`.

| Log line | Data IDs | Probably |
|---|---|---|
| `hud_exp_pp` | 0x1bd << 16 \| 0x1bc | picture profile (read by Sony's PP widget) |
| `hud_exp_fr` | 0x158 | frame rate (read by Sony's frame-rate widget) |
| `hud_exp_rs` | 0x154 << 16 \| 0x155 | record setting |
| `hud_exp_g6f` | 0x2fd | unknown (battery/power group) |
| `hud_exp_wb` | present << 24 \| 0x141 | white balance group |

**Turning it off.** When you switch it Off, the strip is removed through the same clean-up the red frame uses (Sony's
"full redraws pending" count).

**Emulator.** `test_cinema_hud_unicorn.py` has 42 tests, all OK:

- the 30 earlier tests
- 12 for Exposure Info:
  - off by default (no getter calls)
  - the exact rectangles of the EV scale
  - 18 value formats
  - fingerprint mismatch stops all drawing; a probe mismatch never changes the strip
  - the EV marker at 0, −0.7, +1.0, ±2.0, and stopped at the ends beyond ±2
  - probes about once a second, logged only when they change
  - the three Open Gate layouts
  - the clean-up after Off
  - hidden under menus and outside movie mode
  - getters read at most every 100 ms; one line per changed value; logging stops after 400 lines
  - the red frame stays on top
  - the cost log, with no threads or sleeps

## Camera steps (test b)

Shutter, ISO and exposure comp. are already confirmed, so this test is mainly for the probes (step 5).

1. Full Cold Reset: power OFF → battery out → power switch ON 5 s → OFF → wait 10 s → battery in.
2. Power ON, set USB Connection to Mass Storage, plug in USB.
3. Load the pack:
   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/expo_info
   ```
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```
   The first lines should say `MLV2.TAR: 419840 B sha256=5a01e3ef…`. At the end it should print
   `--- Camera receipt ---`. If it says `CAMERA REFUSED`, stop there and send me the output.
4. Unplug USB. Press MENU once and close it. Go to MODS → Cinema HUD → **Exposure Info: On**. In movie mode with ISO
   AUTO, turn exposure comp. to +3 and −3: the marker should now sit at the scale's ends, showing +2.0 and −2.0.
5. For the probes, change these slowly (wait about 2 s after each) and **note the order** you set them in:
   - WB: AWB → Daylight → C.Temp/Filter 5600K → C.Temp 3200K.
   - Picture Profile: Off → PP8 → PP10 (then back to what you use).
   - Record Setting: 24p → 30p → 60p (then back to what you use).
   - Note the battery % Sony shows at the start and the end.
6. If you can, turn the aperture two or three stops: the F number should follow.
7. Switch Exposure Info **Off**. The strip should be gone at once, with no black bar left behind.
8. Fetch the logs:
    ```bash
    sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
    ```

### What to look for in `cinema_hud.log`

- `hud_exp_fp 00007ffe`: all 14 getters match 4.04.
- `hud_exp_ss`, `hud_exp_iso`, `hud_exp_ap`, `hud_exp_ap3` and `hud_exp_ev`: one line each time that value changes.
- `hud_exp_pp`, `hud_exp_fr`, `hud_exp_rs`, `hud_exp_g6f` and `hud_exp_wb`: the probes, one line each time that value
  changes. With your notes from step 5 they tell us which number is WB, picture profile, frame rate and battery.
- `hud_exp_cost` every 10 s: rectangles << 16 | slowest strip in ms << 8 | strips drawn.
- `hud_exp_clr 00000002`: the clean-up ran when you switched it Off.

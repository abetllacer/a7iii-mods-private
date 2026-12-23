# Exposure Info test pack (2026-12-23): layout H "EV scale", test d. Private

This is final pack v5 (`experimental/final_update_v5`, owner-verified) with one mod replaced:

- `CinemaHUD.mod` `2eda7b20…` → `55c871f1…` (test d). It is the hud_pendfix build (`experimental/hud_pendfix`) plus
  the **Exposure Info** option.
- `run_a7m3_ram_test.py` has the hud_pendfix receipt fix (`--run` shows the camera's receipt), and `--fetch-logs` also
  fetches the scan files `cinema_sc0.log` … `cinema_sc15.log`.

Pack hashes: MLV2.TAR `32e0f44ba4174b379b0420206c5ae6ecc588fcde618c18a09e6ffaf69ac25bad`, libJit: see `SHA256SUMS`.
See also `BUILD_INFO.txt`. Built by `tools/cinema/build_ogrowtest_pack.py --expo`. The other 11 mods are v5's bytes.
This is a private build only and nothing in it is pushed.

## What test d adds

1. **Picture profile on the strip.** It shows `PP1` … `PP10`, or `PP OFF`, in small white text at the strip's
   top-left (layout H), and after WB on the Open Gate Centred micro line. It reads `"model/CAMERA"` group 0x4a, id
   0x275 (found in test c), every third strip read, together with WB. `hud_exp_pp` logs it.
2. **A faster settings scan,** to find **frame rate / record setting** and **battery**. It checks 16 groups per read
   instead of 6 (stopping early after 6 ms), so a full pass takes ~9 s instead of ~22 s. Each `pass` line now also
   carries the movie model name and the camera time.

Everything else is as in test c: the WB label, the 18 checked Sony parts, a scan that only reads (paused under
menus and while recording), muting of live values, and up to 16 files of ~15 kB in `/tmp_bt/mods/`.

## Camera steps (test d)

Do every step in **movie mode**, with **Open Gate OFF** (if it's on: Playback → MENU → MODS → Open Gate 3:2 → Off),
and **don't record** during the test (the scan pauses while recording). Change every setting from **live view with
MENU, not from Playback**, so the scan sees the camera between changes.

1. **Full Cold Reset:** power OFF → battery out → power switch ON 5 s → OFF → wait 10 s → battery in.
2. Power ON. Set **MENU → Setup → USB Connection → Mass Storage**. Plug in USB.
3. Load the pack:
   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/expo_info
   ```
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```
   The first lines should say `MLV2.TAR: 419840 B sha256=32e0f44b…`. At the end it should print
   `--- Camera receipt ---`. If it says `CAMERA REFUSED`, stop and send me the output.
4. Unplug USB. Mode dial to **Movie**. Press **MENU** once, then close it (the mods start after the first MENU).
5. **MENU → MODS → Cinema HUD → Exposure Info: On.** Press MENU until you are back in live view.
   - **Check:** your picture profile (e.g. `PP10`) is at the strip's top-left in small text, and WB is on the right.
6. **Note your battery %.** Leave the camera in live view **30 s without touching anything**.
7. **Picture profile check.** With your PP custom key, set **Off**, then **PP8**, then **PP10**, then your usual one.
   After each, go back to live view and wait about 5 s. The top-left label should follow: `PP OFF`, `PP8`, `PP10`.
8. **Record Setting (the main part).** For each value below: **MENU → Camera Settings2 (red camera tab 2) → Record
   Setting**, pick it, press MENU until you are back in live view, then **wait 30 s without touching anything**.
   Write the values down in order. File Format must be **XAVC S HD** (check at the top of the same page). Go:
   1. **24p 50M**
   2. **30p 50M**
   3. **60p 50M**
   4. **120p 100M**
   5. **24p 50M**
9. **File Format.** **MENU → Camera Settings2 → File Format → XAVC S 4K**, back to live view, **wait 30 s**. Then
   **File Format → XAVC S HD**, back to live view, **wait 30 s**.
10. Leave the camera in live view **2 more minutes**, then **note your battery %** again.
11. **MENU → MODS → Cinema HUD → Exposure Info: Off.** Back in live view, the strip should disappear at once.
12. Plug in USB and fetch the logs:
    ```bash
    sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
    ```
    The scan files that were never written show as "not read"; that's normal.

Send me: whether the PP label followed in step 7, the order you used in steps 8–9 (if it differs from the list), and
the two battery %.

### What I'll look for

- `cinema_hud.log`:
  - `hud_exp_fp 0007fffe`: all 18 parts match 4.04.
  - `hud_sc_walk 0001…`: the scan ran.
  - `hud_exp_pp`: one line per PP change (0 = Off, 1–10 = PP1–PP10).
  - `hud_exp_wb`: mode << 16 | temperature/100.
  - `hud_exp_cost` every 10 s: rectangles << 16 | slowest draw in ms << 8 | strips drawn (so the extra scan work
    shows up here).
  - `hud_exp_clr 00000002`: the clean-up ran at Off.
- `cinema_sc*.log`:
  - `== on …` and each `pass … movie <name> t…` line: the model names in use. If the movie model name changes with the
    Record Setting, that alone may give the frame rate.
  - The groups that change at the step 8 and step 9 times are record setting and file format, five times in a known
    order.
  - A slow drop of one value over the test, if any, is battery.

## Earlier results

### Camera test c (build `5875fae7…`, 2026-12-23 20:03)

Logs: `camera_logs/20261223_200310/`.
- All 18 parts matched (`hud_exp_fp 0007fffe`), and the layout check passed (`hud_sc_walk 00010010`).
- **WB labels are right.** Scrolling the WB menu logged Sony's codes in menu order. Flash never appears in movie mode.
- **Picture profile found:** `"model/CAMERA"` group 0x4a, id 0x275. It went 10 → 0 → 8 → 10 as you set
  PP10 → Off → PP8 → PP10.
- **Frame rate / record setting not found.** No movie setting changed the way a Record Setting change would.
- **The scan was slow.** Sony redraws only ~1.7 times a second in movie standby, so a pass took ~22 s instead of 4 s.
  Back-to-back changes landed on passes in a row, so the WB groups were muted.
- **Battery:** nothing changed.

### Camera test b (build `5bb5f06d…`, 2026-12-23 19:13)

Logs: `camera_logs/20261223_191322/`.
- Aperture followed the lens, F2.8–F11 (Sony's units are F × 100).
- Exposure comp. ran from −6 to +6 thirds (±2.0 EV).
- The WB probe (`0x141`) changed with WB.
- The picture profile, frame rate, record setting and `0x2fd` probes stayed 0 the whole test, though PP and Record
  Setting were changed. Offline: ids 0x151–0x158 are image size, not frame rate. Hence test c's scan.

### Camera test a (build `c20cf75a…`, 2026-12-23 18:58): what we learned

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

### Build b changes

- Scale −2..+2 (owner's choice) instead of −3..+3, same width on screen (15 px per 1/3 EV).
- One log line per changed value.

## What the option does

**The menu option.** MODS → Cinema HUD → **Exposure Info: Off | On** is the 5th item and defaults to Off.

**What appears when it's on.** A black strip covers the bottom of the LCD below the picture, where Sony's exposure
line is. It shows layout H:

- top-left: picture profile, `PP10`, in 14 px white
- left: shutter and aperture, `1/50  F2.8`, in 16 px white
- right: `ISO 800  AWB`, in 16 px white
- middle: a −2 to +2 EV scale with a tick every 1/3 EV and an amber marker, with the exposure comp. value in amber
  above it (`+0.3`)

The mockup's top bar (format, frame rate, battery) comes once the scan finds those values.

In the Open Gate Centred layout the strip is only 26 rows, too short for the scale, so it shows the micro line
`1/50 · F2.8 · ISO 800 · +0.3 · AWB · PP10` (14 px) instead.

**Where it shows.** Only in movie mode live view. It hides under Sony's menus, the same way the guides do. The strip
follows the picture:

| Screen layout | Strip rows | Shows |
|---|---|---|
| 16:9 video, or Open Gate without desqueeze | 420–479 | EV scale |
| Open Gate LV Top | 428–479 | EV scale |
| Open Gate Centred | 454–479 | micro line |

**Font.** Our own stroke font (`src/cinema_hud/expo_font.h`, from `tools/cinema/gen_expo_font.py`), so no licence
issues, in two sizes (14 and 16 px).

**Where the values come from.**
- Shutter, ISO, aperture and exposure comp.: Sony's own viewUnified2 getters, at most every 100 ms.
- WB and picture profile: Sony's settings query, every third read.
- Everything runs on Sony's UI thread inside its render.
- Nothing is written to Sony's memory except the existing red-frame clean-up count.

**Safety checks.**
- Each Sony part is used only if its bytes match firmware 4.04.
- If the shutter or ISO getters don't match, nothing is drawn.
- If the aperture or exposure getters don't match, that value shows `F--` or is left out.
- If the settings query doesn't match, there's no WB or PP label and no scan.

**Turning it off.** At Off the strip is removed through the same clean-up the red frame uses (Sony's "full redraws
pending" count).

**Emulator.** `src/cinema_hud/test_cinema_hud_unicorn.py` has 48 tests, all OK. The 18 Exposure Info tests cover:
- off by default; the exact rectangles of the EV scale; 18 value formats
- fingerprint mismatches stop drawing
- the EV marker and its clamp; the Open Gate layouts; the clean-up at Off
- hidden under menus and outside movie mode; read pacing and the log limit; the red frame on top; no threads
- test c:
  - all 17 WB labels, in both layouts
  - WB read every third read
  - each of the 5 model-reader parts failing closed
  - the first scan pass: all 217 groups in order, only Sony's own pairs asked for, every list freed
  - only changed groups written; muting after 3 changing passes in a row; the 12-write limit for spaced changes
  - no scan while recording
  - a fresh pass after OFF/ON
  - the element limit and file rotation
  - no scan when the layout check fails
- test d: the PP label (Off, PP1, PP8, PP10, out of range) in both layouts, following a change, and missing when
  the `"model/CAMERA"` name doesn't match; PP still read when the `"@M00B"` name doesn't match

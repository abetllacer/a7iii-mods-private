# Exposure Info test pack (2026-12-23): layout H "EV scale", test e. Private

This is final pack v5 (`experimental/final_update_v5`, owner-verified) with one mod replaced:

- `CinemaHUD.mod` `2eda7b20…` → `80b82f81…` (test e). It is the hud_pendfix build (`experimental/hud_pendfix`) plus
  the **Exposure Info** option.
- `run_a7m3_ram_test.py` has the hud_pendfix receipt fix (`--run` shows the camera's receipt), and `--fetch-logs` also
  fetches the scan files `cinema_sc0.log` … `cinema_sc15.log`.

Pack hashes: MLV2.TAR `ff86aae906a73412f771c2744124ecdb3b0efb801a3b104d843de011ea285e1e`, libJit: see `SHA256SUMS`.
See also `BUILD_INFO.txt`. Built by `tools/cinema/build_ogrowtest_pack.py --expo`. The other 11 mods are v5's bytes.
This is a private build only and nothing in it is pushed.

## What test e changes

1. **PP is no longer drawn on the strip.** The strip looks like the design H bottom bar again: shutter and aperture
   left, the EV scale in the middle, ISO and WB right. PP is still read and logged (`hud_exp_pp`). It comes back in
   the top bar, next to the recording format and battery, once those are found.
2. **The scan's change check is fixed.** It no longer counts memory addresses as changes (value types 2, 3 and 6), and
   reads single-byte values (type 5) by that byte only. The dumps still write every raw value.
3. **Muting is slower:** a group is muted after 5 changed passes in a row instead of 3.
4. **Menu marks:** each time the camera comes back to live view after 4 s or more away (menu, Playback, recording),
   the scan writes a `gap <ms> t<time>` line, so each of your setting changes has a time stamp in the files.

## Camera steps (test e)

Do every step in **movie mode**, with **Open Gate OFF** (if it's on: Playback → MENU → MODS → Open Gate 3:2 → Off),
and **don't record** during the test. Change every setting from **live view with MENU, not from Playback**.

1. **Full Cold Reset:** power OFF → battery out → power switch ON 5 s → OFF → wait 10 s → battery in.
2. Power ON. Set **MENU → Setup → USB Connection → Mass Storage**. Plug in USB.
3. Load the pack:
   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/expo_info
   ```
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```
   The first lines should say `MLV2.TAR: 419840 B sha256=ff86aae9…`. At the end it should print
   `--- Camera receipt ---`. If it says `CAMERA REFUSED`, stop and send me the output.
4. Unplug USB. Mode dial to **Movie**. Press **MENU** once, then close it (the mods start after the first MENU).
5. **MENU → MODS → Cinema HUD → Exposure Info: On.** Press MENU until you are back in live view.
   - **Check:** no PP text on the strip any more; WB is on the right, after ISO.
6. **Note your battery %.** Leave the camera in live view **30 s without touching anything**.
7. **Record Setting (the main part).** For each value below: **MENU → Camera Settings2 (red camera tab 2) → Record
   Setting**, pick it, press MENU until you are back in live view, then **wait 30 s without touching anything**.
   File Format must be **XAVC S HD** (check at the top of the same page). Go:
   1. **24p 50M**
   2. **30p 50M**
   3. **60p 50M**
   4. **120p 100M**
   5. **24p 50M**
8. **File Format.** **MENU → Camera Settings2 → File Format → XAVC S 4K**, back to live view, **wait 30 s**. Then
   **File Format → XAVC S HD**, back to live view, **wait 30 s**.
9. Leave the camera in live view **3 more minutes** (battery), then **note your battery %** again.
10. **MENU → MODS → Cinema HUD → Exposure Info: Off.** Back in live view, the strip should disappear at once.
11. Plug in USB and fetch the logs:
    ```bash
    sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
    ```
    The scan files that were never written show as "not read"; that's normal.

Send me: the order you used in steps 7–8 (if it differs from the list) and the two battery %.

### What I'll look for

- `cinema_sc*.log`:
  - Seven `gap` lines, one per setting change in steps 7–8, give each change's time.
  - The groups that change right after each `gap` are the record setting (five times, in a known order) and the
    file format (twice).
  - Fewer `zz` (muted) lines than in test d; group 0x6f (`scS6f`) not muted.
  - A slow drop of one value over the test, if any, is battery.
- `cinema_hud.log`: `hud_exp_fp 0007fffe` (all 18 parts match), `hud_sc_walk 0001…` (the scan ran), `hud_exp_wb`,
  `hud_exp_pp`, `hud_exp_cost` every 10 s, `hud_exp_clr 00000002` at Off.

## Earlier results

### Camera test d (build `55c871f1…`, 2026-12-23 20:17)

Logs: `camera_logs/20261223_201735/`.
- **PP read correctly:** `hud_exp_pp` went 10 → 0 → 10 → 9 → 8 with the PP key. But design H puts PP in the **top bar**
  (left of the battery), not at the strip's top-left, so test e takes it off the strip until the top bar can be drawn.
- **Frame rate not found, for a fixable reason.** The scan muted the group next to Sony's record-quality icon (still
  model group 0x6f) in its first 11 s. A few values inside it are memory addresses that change on every read, so the
  scan treated the whole group as a live value. The same happened to five more groups.
- **Battery 21 % → 20 %:** no watched value followed it.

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

- left: shutter and aperture, `1/50  F2.8`, in 16 px white
- right: `ISO 800  AWB`, in 16 px white
- middle: a −2 to +2 EV scale with a tick every 1/3 EV and an amber marker, with the exposure comp. value in amber
  above it (`+0.3`)

The mockup's top bar (format, frame rate, battery) comes once the scan finds those values.

In the Open Gate Centred layout the strip is only 26 rows, too short for the scale, so it shows the micro line
`1/50 · F2.8 · ISO 800 · +0.3 · AWB` (14 px) instead.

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
- If the settings query doesn't match, there's no WB label, no PP read and no scan.

**Turning it off.** At Off the strip is removed through the same clean-up the red frame uses (Sony's "full redraws
pending" count).

**Emulator.** `src/cinema_hud/test_cinema_hud_unicorn.py` has 49 tests, all OK. The 19 Exposure Info tests cover:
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
- test e: PP read and logged but not drawn (both layouts); PP still read when the `"@M00B"` name doesn't match;
  addresses and a byte's leftover bytes never count as a change, a real change does; `gap` marks after 4 s away,
  none for time spent OFF

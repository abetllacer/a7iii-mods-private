# Exposure Info test pack (2026-12-23): layout H "EV scale", test c. Private

This is final pack v5 (`experimental/final_update_v5`, owner-verified) with one mod replaced:

- `CinemaHUD.mod` `2eda7b20…` → `5875fae7…` (test c). It is the hud_pendfix build (`experimental/hud_pendfix`) plus
  the **Exposure Info** option.
- `run_a7m3_ram_test.py` has the hud_pendfix receipt fix (`--run` shows the camera's receipt), and `--fetch-logs` also
  fetches the scan files `cinema_sc0.log` … `cinema_sc15.log`.

Pack hashes: MLV2.TAR `0da51d7620719f551aa3c183bf10c5ec6e0684b53b0b605ce8028bd8676a2f93`, libJit: see `SHA256SUMS`.
See also `BUILD_INFO.txt`. Built by `tools/cinema/build_ogrowtest_pack.py --expo`. The other 11 mods are v5's bytes.
This is a private build only and nothing in it is pushed.

## What test c adds

1. **White balance on the strip.** It sits right of ISO in layout H, and at the end of the micro line in the Open Gate
   Centred layout. Labels: `AWB`, `DAY`, `SHADE`, `CLOUD`, `TUNG`, `FL-1` `FL0` `FL+1` `FL+2` (fluorescent), `FLASH`,
   `UW` (underwater), `5600K` (C.Temp./Filter, with its temperature), `C1` `C2` `C3` (custom). The labels after AWB
   follow Sony's own code order, which I read as the menu order. This test checks that.
2. **A settings scan (log only, nothing drawn).** It finds which of Sony's values follow **Picture Profile**,
   **Record Setting** (frame rate) and **battery**, for the top bar (test d). Test b's seven guessed getters never
   moved when you changed PP and Record Setting, so they are gone.

**How it reads Sony's settings.** It uses Sony's own settings query, the one Sony's screens use:
viewUnified2 `getModelInfo` plus libObj's `ParamList` (create, find, free). Each of the 18 parts is used only if its
first bytes (or name text) match firmware 4.04: `hud_exp_fp 0007fffe` means all match. It asks only for the 217
(model, group) pairs that Sony's own code asks for (`src/cinema_hud/expo_scan_slots.h`). Every list it creates, it
frees. It only reads.

**How the scan works.**
- **Pace:** 6 groups per strip read (reads at most every 100 ms), so a full pass takes about 4 s in live view.
- **Paused:** under menus, outside movie live view, and while recording.
- **Safety check:** first, on the camera, it checks that Sony's own find function returns an element of the list it
  walks (`hud_sc_walk 0001…`). If not (`0002…`), there is no scan, but WB still works.
- **What gets written:** a group is written when first seen and each time it changes, up to 12 times per ON, to
  `/tmp_bt/mods/cinema_sc0.log`, then `sc1` … `sc15` (about 15 kB each).
- **Live values are muted.** A group that changes on 3 passes in a row (metering, timers) gets one line ending `zz`
  and is muted, so it can't fill the files before your changes.
- **Order:** the movie, still and power models first, then the camera-settings models.

## Camera steps (test c)

Do every step in **movie mode**, with **Open Gate OFF** (if it's on: Playback → MENU → MODS → Open Gate 3:2 → Off),
and **don't record** during the test (the scan pauses while recording).

1. **Full Cold Reset:** power OFF → battery out → power switch ON 5 s → OFF → wait 10 s → battery in.
2. Power ON. Set **MENU → Setup → USB Connection → Mass Storage**. Plug in USB.
3. Load the pack:
   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/expo_info
   ```
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```
   The first lines should say `MLV2.TAR: 419840 B sha256=0da51d76…`. At the end it should print
   `--- Camera receipt ---`. If it says `CAMERA REFUSED`, stop and send me the output.
4. Unplug USB. Mode dial to **Movie**. Press **MENU** once, then close it (the mods start after the first MENU).
5. **MENU → MODS → Cinema HUD → Exposure Info: On.** Press MENU until you are back in live view.
   - **Check:** the strip shows shutter and F number left, then ISO and a WB label (for AWB: `AWB`) on the right.
6. **Note your battery %** (shown on Sony's screen). Leave the camera in live view **20 s without touching anything**.
7. **White balance.** For each value below: **MENU → Camera Settings1 (red camera tab 1) → White Balance**, pick it,
   press MENU until you are back in live view, check the strip's WB label, then **wait 15 s without touching anything**.
   Write each label down.
   1. Daylight → expect `DAY`
   2. Cloudy → expect `CLOUD`
   3. Incandescent → expect `TUNG`
   4. C.Temp./Filter: select it, press the control wheel **right**, set **5600K**, press the centre button → expect `5600K`
   5. C.Temp./Filter again, set **3200K** → expect `3200K`
   6. Auto WB → expect `AWB`
8. **Picture Profile.** Use **your PP custom key** (the same key as in test b). For each value: pick it, go back to
   live view, then **wait 15 s without touching anything**. Write down the order. Go: **Off → PP8 → PP10 → Off**.
9. **Record Setting.** For each value: **MENU → Camera Settings2 (red camera tab 2) → Record Setting**, pick it, press
   MENU until you are back in live view, then **wait 15 s without touching anything**. Write down the order and the file
   format (XAVC S HD or 4K) at the top of the list. In XAVC S HD go: **24p 50M → 30p 50M → 60p 50M → 120p 100M →
   back to your usual one.**
10. **Note your battery %** again.
11. **MENU → MODS → Cinema HUD → Exposure Info: Off.** Back in live view, the strip should disappear at once, with no
    black bar left behind.
12. Plug in USB and fetch the logs:
    ```bash
    sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
    ```
    The `cinema_sc1.log` … `cinema_sc15.log` files that were never written show as "not read"; that's normal.

Send me your notes: the WB labels you saw in step 7, the order of steps 8 and 9, and the two battery %.

### What I'll look for

- `cinema_hud.log`:
  - `hud_exp_fp 0007fffe`: all 18 parts match 4.04.
  - `hud_sc_walk 0001…`: the layout check passed, so the scan ran.
  - `hud_exp_wb`: mode << 16 | temperature/100, one line per WB change. It should match your step 7 labels.
  - `hud_exp_cost` every 10 s: rectangles << 16 | slowest draw in ms << 8 | strips drawn.
  - `hud_exp_clr 00000002`: the clean-up ran at Off.
- `cinema_sc*.log`:
  - `== on fp … movie … still …`: the two model names in use.
  - Per group: a header (`scS30 n02 ok1 d0 t…`, where n = element count, ok = group found, d = times written,
    t = camera ms), then one line per element (`scS30 01bc/01 00000008` = id / type / value).
  - `zz` = a live group that was muted.
  - `pass …` after each full pass.
  - The groups whose values change at your step 8 and step 9 times are picture profile and record setting.

## Earlier results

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

The mockup's top bar (format, picture profile, battery) comes in test d, once this test finds those values.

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
- WB: Sony's settings query, every third read.
- Everything runs on Sony's UI thread inside its render.
- Nothing is written to Sony's memory except the existing red-frame clean-up count.

**Safety checks.**
- Each Sony part is used only if its bytes match firmware 4.04.
- If the shutter or ISO getters don't match, nothing is drawn.
- If the aperture or exposure getters don't match, that value shows `F--` or is left out.
- If the settings query doesn't match, there's no WB label and no scan.

**Turning it off.** At Off the strip is removed through the same clean-up the red frame uses (Sony's "full redraws
pending" count).

**Emulator.** `src/cinema_hud/test_cinema_hud_unicorn.py` has 47 tests, all OK. The 17 Exposure Info tests cover:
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

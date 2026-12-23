# Exposure Info test pack (2026-12-23): layout H "EV scale", test f (top bar). Private

This is final pack v5 (`experimental/final_update_v5`, owner-verified) with one mod replaced:

- `CinemaHUD.mod` `2eda7b20…` → `be16c298…` (test f). It is the hud_pendfix build (`experimental/hud_pendfix`) plus
  the **Exposure Info** option.
- `run_a7m3_ram_test.py` has the hud_pendfix receipt fix (`--run` shows the camera's receipt), and `--fetch-logs` also
  fetches the scan files `cinema_sc0.log` … `cinema_sc15.log`.

Pack hashes: MLV2.TAR `bc7fe88a64db0983bd53db3c1e488095a81bae61d14e42da464e35197366cc2f`, libJit: see `SHA256SUMS`.
See also `BUILD_INFO.txt`. Built by `tools/cinema/build_ogrowtest_pack.py --expo`. The other 11 mods are v5's bytes.
This is a private build only and nothing in it is pushed.

## What test f changes

**The design H top bar.** In the black band above the 16:9 picture (rows 0–59), in small grey letters:

```
HD 24P                                                   PP8   [battery]  72%
```

- **Left:** file format + frame rate from Record Setting: `HD 24P`, `HD 30P`, `HD 60P`, `HD 120P`, `4K 24P`, `4K 30P`
  (`-- --` if the camera reports something else). No bitrate: Pro 422 changes the real one.
- **Right:** picture profile (`PP1`…`PP10`, `PP OFF`), a battery outline filled to the level, and the battery %.
- The bar is drawn **only while the battery % reads**. It is opaque, so **it covers Sony's own top icons**
  (battery, card, remaining time and so on). If the battery can't be read, there is no bar and Sony's icons stay.
- **Not drawn with Open Gate LV Desqueeze Top or Centred:** the picture starts at the top of the screen there, so
  there is no band above it. With Open Gate and LV Desqueeze Off (16:9 window) the bar is drawn.
- Hidden under Sony menus, like the bottom strip.
- How it's read: the record setting comes from the same settings model the scan found in test e (read with WB, about
  3 times a second). The battery % is read the way Sony's own battery icon reads it, every sixth read (about every
  3–4 s in live view). Three more Sony functions are checked against the 4.04 bytes first (`hud_exp_fp 003ffffe` =
  all 21 parts match).

## Camera steps (test f)

Do every step in **movie mode**. Change every setting from **live view with MENU, not from Playback**, unless a step
says Playback.

1. **Full Cold Reset:** power OFF → battery out → power switch ON 5 s → OFF → wait 10 s → battery in.
2. Power ON. Set **MENU → Setup → USB Connection → Mass Storage**. Plug in USB.
3. Load the pack:
   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/expo_info
   ```
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```
   The first lines should say `MLV2.TAR: 419840 B sha256=bc7fe88a…`. At the end it should print
   `--- Camera receipt ---`. If it says `CAMERA REFUSED`, stop and send me the output.
4. Unplug USB. Mode dial to **Movie**. Press **MENU** once, then close it (the mods start after the first MENU).
   **Open Gate must be OFF** for steps 5–14: if **MENU → MODS → Open Gate 3:2** shows ON, set it there through
   Playback (Playback → MENU → MODS → Open Gate 3:2 → OFF → press Playback again).
5. **Set File Format to XAVC S HD and Record Setting to 24p 50M:** **MENU → Camera Settings2 (red camera tab 2) →
   File Format → XAVC S HD**, then **Record Setting → 24p 50M**. Press MENU until you are back in live view.
6. **Look at Sony's battery % at the top right and note it.**
7. **MENU → MODS → Cinema HUD → Exposure Info: On.** Press MENU until you are back in live view.
   - **Check:** within about 4 s the top bar appears: `HD 24P` at the top left; your PP, a battery and a % at the
     top right. The % should be the one you noted in step 6 (±1).
   - The bottom strip is as in test e (shutter, aperture, EV scale, ISO, WB).
8. **Record Setting.** For each value: **MENU → Camera Settings2 → Record Setting**, pick it, press MENU until you
   are back in live view, then **check the top-left label** (it should change within about a second):
   1. **30p 50M** → `HD 30P`
   2. **60p 50M** → `HD 60P`
   3. **120p 100M** → `HD 120P`
   4. **24p 50M** → `HD 24P`
9. **File Format.** **MENU → Camera Settings2 → File Format → XAVC S 4K**, back to live view → the label should say
   `4K 24P` or `4K 30P` (whatever Record Setting shows). Then **File Format → XAVC S HD** and **Record Setting →
   24p 50M** again, back to live view → `HD 24P`.
10. **Picture profile.** Change PP **with your PP custom key** (or MENU → Camera Settings2 → Picture Profile) to
    **PP OFF**, then **PP8**, then **PP10**, going back to live view each time → the label should follow (`PP OFF`,
    `PP8`, `PP10`).
11. **Record 10 s** (press the red MOVIE button, wait 10 s, press it again).
    - **Check:** while recording, can you still see Sony's recording counter / REC sign anywhere? Note whether the top
      bar covered it.
12. Leave the camera in live view **3 minutes** without touching anything. **Note the % on the top bar.**
13. **MENU → MODS → Cinema HUD → Exposure Info: Off.** Back in live view: the bar and the strip disappear and Sony's
    top icons are back. **Note Sony's battery %** (it should match the top bar's last % ±1).
14. Plug in USB and fetch the logs:
    ```bash
    sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
    ```
    The scan files that were never written show as "not read"; that's normal.

**Optional (Open Gate):** Playback → MENU → MODS → Open Gate 3:2 → ON → press Playback to go back to movie (LV
Desqueeze is Top by default) → Exposure Info On → **no top bar** (the picture starts at the top). Then MODS → Open
Gate 3:2 → LV Desqueeze **Off** → back to live view → the top bar is back above the squeezed 16:9 view.

Send me: the battery % from steps 6, 7, 12 and 13; whether every label in steps 8–10 matched; whether Sony's REC
counter was hidden in step 11; and a photo of the top bar if you can.

### What I'll look for

- `cinema_hud.log`: `hud_exp_fp 003ffffe` (all 21 parts match); `hud_exp_rec` lines in the order of steps 8–9
  (`0000030a` = HD 24p 50M, `0000020a` 30p, `0000000a` 60p, `0000040e` 120p 100M, then 4K: `0004…`); `hud_exp_bat`
  `0001xxxx` with the % in hex (`00010048` = 72 %); no `hud_exp_bbad`; `hud_exp_pp` following step 10;
  `hud_exp_cost` every 10 s (rectangles per frame, slowest draw in ms).

## Earlier results

### Camera test f (build `be16c298…`, 2026-12-23 20:56)

Logs: `camera_logs/20261223_205608/`. Owner: the top bar showed `HD 24P`, `PP8` and the battery at 22 %, and the
battery % is exact (Sony also showed 22 %).
- `hud_exp_fp 003ffffe`: all 21 parts match 4.04. No `hud_exp_bbad`: the request list took the element every time.
- **Battery:** `hud_exp_bat` 22 % → 21 % → 20 % over the session.
- **Record setting** (`hud_exp_rec`, in the order logged): HD 24p 50M → HD 30p 50M → 4K 24p 100M → HD 60p 50M → 4K
  24p 100M. 120p wasn't in this run (test e already showed its value, 4). Once, right after the screen came back
  from the 4K → HD switch, one read gave frame rate 0xff (`00ffff0a`), so the label could show `HD --` for a moment.
- **PP** followed the key through 9, 10, OFF, 1, OFF, 10, 8, 9, 10, 8, 7, 6.
- **Recording:** the red frame (2 px) was cleaned up through Sony's "full redraws pending" count when recording
  stopped (`hud_clr 00000002`, `hud_clr_n 00000001`): the first camera run of the hud_pendfix clean-up. Exposure
  Info Off was cleaned up the same way (`hud_exp_clr 00000002`).
- **Cost:** 391–399 rectangles per frame (test e: 286); the slowest strip draw per 10 s was 4–8 ms, except 26 ms
  once in the 10 s after recording started (test e had one 16 ms spike without recording).
- Fn Tiles, False Color and the loader logged no errors.
- **Owner checks:** the red frame cleared when recording stopped, and Sony's REC counter stayed visible while
  recording (the top bar doesn't cover it).
- **Launcher receipt fix works on camera:** `--run` read the receipt (`receipt_read_ok`, 3-byte request). It got the
  first two lines only (`LAUNCH_START`, `PRE`): the camera installs the mods after USB is unplugged, so the rest is
  only in the `--fetch-logs` copy. A refusal is written before that point, so `--run` would still show it.

### Camera test e (build `80b82f81…`, 2026-12-23 20:30)

Logs: `camera_logs/20261223_203034/`. Battery 24 % → 22 %.
- **Record setting found:** movie model group 0x0a. Id 0x207 is the frame rate (0 = 60p, 2 = 30p, 3 = 24p,
  4 = 120p), id 0x206 the image size (0 = HD, 4 = 4K), id 0x200 the bitrate class (0x0a = 50M, 0x0e = 100M). At
  120p the slowest shutter value went from 4 to 125 at the same moment (1/125 is 120p's limit). Sony's own code tests
  exactly these ids (a 4K-or-120p timer and the 4K 30p crop check).
- **Battery found by reading Sony's battery icon code:** it asks the `model/POWER` model with a request for the
  battery index and gets the % back as id 0x10c (its icon steps at 20 / 40 / 60 / 80 %). No scanned value followed
  the battery because the % is only given out on request.
- Only one group was muted (probably the temperature) instead of six; the change check fix worked.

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

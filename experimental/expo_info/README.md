# Exposure Info test pack (2026-12-23): test h (Sony Info: Hide). Private

This is final pack v5 (`experimental/final_update_v5`, owner-verified) with one mod replaced:

- `CinemaHUD.mod` `2eda7b20…` → `f7124027…` (test h). It is the hud_pendfix build (`experimental/hud_pendfix`) plus
  the **Exposure Info** option (layout H, tests a–g) and the new **Sony Info** option.
- `run_a7m3_ram_test.py` has the hud_pendfix receipt fix (`--run` shows the camera's receipt), and `--fetch-logs` also
  fetches the scan files `cinema_sc0.log` … `cinema_sc15.log`.

Pack hashes: MLV2.TAR `2f17d55ef013174789e4db6d8783b798ff245e93d5ab407fc4f3a473ed44e485`, libJit: see `SHA256SUMS`.
See also `BUILD_INFO.txt`. Built by `tools/cinema/build_ogrowtest_pack.py --expo`. The other 11 mods are v5's bytes.
This is a private build only and nothing in it is pushed.

## What test h changes

New 6th item: **MENU → MODS → Cinema HUD → Sony Info: Show / Hide** (default **Show** = nothing changes).

**Hide** works only while **Exposure Info is On**. It hides Sony's own items in the **movie live view**, so only our
readout shows:

- the exposure line: shutter (`1/50`), aperture (`F2.8`), exposure comp. (`+0.0`), ISO (`ISO AUTO`);
- `STBY` / `REC` and the record timer (`0:00`);
- the movie exposure-mode icon (`M`), the battery icon and bars, the card icon, the audio level meter;
- the dial guides (the small wheel pictures next to the values).

How it works: Sony's screen code itself hides them. Every Sony screen item gets a "display mode", and one of Sony's
own modes is "hidden". For these 14 kinds of item only, and only while Sony's movie live view is open and Playback is
not, the mod hands Sony "hidden" instead. Nothing else on screen is touched. Photo mode and Playback stay normal.

Things to know:

- **No timer and no STBY/REC while hidden.** Our red frame is the only recording sign. (Our own timer can come later.)
- Other Sony icons are **not** in the list yet (for example the format / frame-rate icon, picture profile, SteadyShot,
  focus icons). Tell me which ones are still there and I'll look at them next.
- When you switch Hide on or back to Show, Sony may only update the items the next time it redraws its layout. If
  nothing changes when you close the menu, press **DISP** (top of the control wheel) once or twice.
- The viewfinder uses the same movie screen code, so items there may hide too. That's one of the things to check.
- If anything hangs or goes black: pull the battery. Everything goes back to stock (RAM only).

## Camera steps (test h)

Use the **buttons named here** (DISP = top of the control wheel, MENU, Playback, MOVIE). If you use one of your own
custom keys instead, that's fine, just tell me which.

1. **Full Cold Reset:** power OFF → battery out → power switch ON 5 s → OFF → wait 10 s → battery in.
2. Power ON. Set **MENU → Setup → USB Connection → Mass Storage**. Plug in USB.
3. Load the pack:
   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/expo_info
   ```
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```
   The first lines should say `MLV2.TAR: 430080 B sha256=2f17d55e…`. At the end it prints `--- Camera receipt ---`
   with two lines; that's normal. If it says `CAMERA REFUSED`, stop and send me the output.
4. Unplug USB. Mode dial to **Movie**. Press **MENU** once, then close it (the mods start after the first MENU).
5. In live view: **MENU → Camera Settings2 (red camera tab 2) → File Format → XAVC S HD**, then **Record Setting →
   24p 50M**. Check that **Open Gate 3:2 is OFF** and **6K 24p/30p is OFF** (MENU → MODS). Close the menu.
6. Press **DISP** until Sony shows **Display All Info.** (the busiest screen). Take a photo of the LCD: this is the
   "before".
7. **MENU → MODS → Cinema HUD → Exposure Info: On**, then **Sony Info: Hide**. Close the menu (MENU button).
   - **Check:** do Sony's items disappear right away? If not, press **DISP** once and see if they go then.
   - **Check:** our strip is there (shutter, F, ISO, EV scale, WB, and the top bar `HD 24P`, PP, battery, %).
   - Photo of the LCD.
8. Press **DISP** once at a time through all four screens (Display All Info., No Disp. Info., Histogram, Level).
   - **Check on each:** which Sony items are still there? Photo of each if you can.
9. **Record 5 s:** press **MOVIE**, wait 5 s, press **MOVIE** again.
   - **Check:** our red frame shows while recording and clears when you stop. No Sony `REC` / timer (expected).
10. **Viewfinder:** look through the EVF for a few seconds, then take your eye away.
    - **Check:** in the EVF, do you see Sony's info, our strip, both, or neither? Back on the LCD, is it still hidden?
11. **Photo mode:** turn the mode dial to **P**. Wait 2 s.
    - **Check:** Sony's normal photo screen with all its info (shutter, F, ISO, battery…). Nothing hidden.
    - Turn the dial back to **Movie**. Wait 2 s. **Check:** Sony's movie items hidden again (press **DISP** once if
      not, and tell me).
12. **Playback:** press **Playback**.
    - **Check:** Playback looks normal, with the battery and card icons. Press **Playback** again to leave.
13. **Open Gate:** **Playback → MENU → MODS → Open Gate 3:2 → ON** → close the menu → wait 2 s → press Playback to
    leave (LV Desqueeze is **Top**).
    - **Check:** picture at the top, our strip under it, Sony's items hidden. Photo.
    - **Playback → MENU → MODS → Open Gate 3:2 → LV Desqueeze → Centred** → close → wait 2 s → leave Playback.
      **Check** the same. Photo.
    - **Playback → MENU → MODS → Open Gate 3:2 → LV Desqueeze → Top**, then **Open Gate 3:2 → OFF** → close → wait
      2 s → leave Playback.
14. **Show again:** **MENU → MODS → Cinema HUD → Sony Info: Show.** Close the menu.
    - **Check:** do Sony's items come back right away, or only after a **DISP** press?
15. **MENU → MODS → Cinema HUD → Exposure Info: Off.** Close the menu. Everything of ours is gone, Sony's items are
    all there (press **DISP** once if any are missing).
16. Plug in USB and fetch the logs:
    ```bash
    sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
    ```

Send me: the photos (steps 6, 7, 8, 13), what you saw in the EVF (step 10), whether DISP was needed in steps 7, 11
and 14, and anything that looked wrong.

### What I'll look for

- `cinema_hud.log`: `hud_si_fp 00000003` (both checks passed), `hud_cfg` with the Sony Info bit, `hud_si` lines
  (class, mode, decision: 1 = hidden, 2 = kept because not the movie screen, 3 = kept because Playback, 5 = kept
  because our strip can't draw) with `hud_si_w` / `hud_si_a` Sony widget IDs, and `hud_si_n` totals (hidden << 16 |
  kept). The IDs tell me which screen (LCD or EVF) each item belongs to, for a later EVF fix if needed.
- `opengate_7m3.log`: the Open Gate switches (ON, Centred, OFF).

## Earlier results

### Camera test g (build `9f0933d8…`, 2026-12-23 21:13)

Logs: `camera_logs/20261223_211324/`. Owner photos: 120p with Desqueeze Off, normal HD 24p, Open Gate Top, Open Gate
Centred.
- **Placements work:** `hud_area` went 3 (Top) → 2 (Centred) → 3 → 1 (Off), then 120p (`hud_og 06…`) with Desqueeze
  Off, then back to HD 24p and Open Gate off (`hud_area 0`). The photos show the info row inside the strip for Top,
  in the band above for Centred, and the top bar for Off / normal video. Nothing of ours on the picture.
- `hud_exp_rec` read `00ffff0a` once after every Open Gate switch (the live view restarting), so the label can show
  `HD --` for a moment each time. Fix for the next build: keep the last good label while the frame rate reads 0xff.
- Battery 16 % → 13 %. No recording in this run (no `hud_rec`).
- **Seen in the photos:** Sony's own icons are still there: `STBY` and `0:00` over the picture, the AF frame, the
  card icon, and in Centred, Sony's own exposure line sticks out above our one-line readout (Sony's line sits higher
  than our 26-row band). The owner wants Sony's icons hidden so only our readout shows (research started, see
  `docs/EXPOSURE_READOUT_RESEARCH.md`).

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

**Sony Info: Show | Hide** (6th item, test h, default Show). With Hide and Exposure Info On, one loader hook on Sony's
`Widget::setMode` (libObj 4.04 +0x5e255c; the loader checks its 12 stock bytes and restores them at OFF) hands Sony's
own "hidden" mode to 14 movie-rec item classes, only while Sony's movie rec view is open (`getMovieModeStatus`) and
no Playback is (`getCurrentViewPbBase`). Both getters are used only if their bytes match 4.04 (`hud_si_fp`); every
other widget, mode 3, and every call with Show / Exposure Info Off / the HUD OFF goes to Sony unchanged. No system
call runs inside setMode: events are stored in the BSS (40 per ON, 6 parent IDs each) and logged from `hud_step`.
Details: `src/cinema_hud/cinema_sonyinfo.inc.h`, `docs/EXPOSURE_READOUT_RESEARCH.md`.

**Emulator.** `src/cinema_hud/test_cinema_hud_unicorn.py` has 64 tests, all OK (test h: 10 Sony Info tests: the hook
bytes, stub and all 14 vtables' setMode slot against the real 4.04 libraries; hides only the 14 classes in the movie
view; kept in photo mode and Playback; passthrough with Show, Exposure Info Off, the HUD OFF, failed fingerprints;
no system call inside setMode; the event log, parent IDs and its limits; the strip still draws).
Earlier: 49 tests, all OK. The 19 Exposure Info tests cover:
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

# Exposure Info test pack (2026-12-24): test h8, camera-tested 02:57: Sony UI gone, our timer runs. Private

This is final pack v5 (`experimental/final_update_v5`, owner-verified) with one mod replaced:

- `CinemaHUD.mod` `2eda7b20…` → `76967393…` (test h8). It is the hud_pendfix build (`experimental/hud_pendfix`) plus
  the **Exposure Info** option (layout H, tests a–g), the **Sony Info** option (tests h–h8) and our own **rec timer**.
- `run_a7m3_ram_test.py` has the hud_pendfix receipt fix (`--run` shows the camera's receipt), and `--fetch-logs` also
  fetches the scan files `cinema_sc0.log` … `cinema_sc15.log`.
- New (after the 02:26 run): `--run` first checks whether the camera still holds the receipt of an earlier load,
  which happens only when the battery hasn't come out since. If it does, it uploads nothing and says
  `STOPPED, nothing uploaded` with the Full Cold Reset steps (exit code 3). Read-only check, nothing else changes
  (`tools/cinema/launcher_stale_check.py`, tests in `tools/cinema/test_launcher_stale_check.py`).

Pack hashes: MLV2.TAR `4b068a6579f156b4c8d600659a8403e919f1861f6b9da35f579e7504b21d9ee3`, libJit: see `SHA256SUMS`.
See also `BUILD_INFO.txt`. Built by `tools/cinema/build_ogrowtest_pack.py --expo`. The other 11 mods are v5's bytes.
This is a private build only and nothing in it is pushed.

## What test h8 changes

The menu is the same: **MENU → MODS → Cinema HUD → Sony Info: Show / Hide** (default **Show** = nothing changes).
**Hide** works only while **Exposure Info is On**, in the **movie live view** only.

What test h7 showed (log of 12-24 01:50):

- **Our timer did count** (11 draws in an 11 s recording), but you saw `STBY 0:00:00` the whole time. Sony puts on
  the LCD only the parts of its own screen that changed. With all of Sony's items hidden, almost nothing of Sony's
  changes, so Sony skipped most frames: twice it went 9 s and 29 s without showing anything new. Our drawing went
  to the screen only on those rare frames.
- **The 0:00:** h7 hid the label it aimed at (it sits in Sony's STBY / recording-time group), but a 0:00 stayed.
  The one Sony label still drawn after that is a different kind of label (PAS_LabelCustom), in the same kind of place.

What h8 does:

- **A third hook, on Sony's screen drawing routine** (RAM only; its 12 original bytes are checked before the jump is
  written and run unchanged afterwards, like the other two hooks). Before each frame it tells Sony to redraw the
  whole screen when:
  - what the HUD draws has changed (a new value, the timer's second, the red frame on or off, a blink step);
  - the recording timer's second has changed;
  - Hide is on and Sony hasn't drawn anything for half a second (so the HUD keeps up with recording start and stop,
    values and battery).
  At most one such redraw every 0.15 s. Sony's own "redraw everything" counter is the same one the red-frame
  clean-up already uses.
- **Our timer only with Hide.** With **Sony Info: Show**, Sony's own STBY / time is on screen, so ours is not drawn.
- **The other 0:00 is hidden** with the same rules as h7's (only when it is the only one, after about a quarter of a
  second, never while a Sony menu is open).
- **Positions in the log:** each item of Sony's still on screen, and each 0:00 we hide, is logged with where it is
  on the screen and its size. If something is still left, the log and a photo together tell me exactly which item.

Things to know:

- The new redraws might also fix the **Frame Blink** problem (it blinked 3 times, then stayed on). Step 12 checks it.
- If anything hangs, restarts or goes black: pull the battery. Everything goes back to stock (RAM only).

## Camera steps (test h8)

Use the **buttons named here** (DISP = top of the control wheel, MENU, Fn, Playback, MOVIE). If you use one of your
own custom keys instead (for example for Picture Profile), that's fine, just tell me which.

1. **Full Cold Reset:** power OFF → **battery out** → power switch ON 5 s → OFF → wait 10 s → battery in.
   The battery must come out: the power switch alone keeps the old mods running.
2. Power ON. Press **MENU**: there must be **no MODS tab** (if there is one, do step 1 again). Set **MENU → Setup →
   USB Connection → Mass Storage**. Plug in USB.
3. Load the pack:
   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/expo_info
   ```
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```
   The first lines should say `MLV2.TAR: 440320 B sha256=4b068a65…`. At the end it prints `--- Camera receipt ---`
   with two lines; that's normal. If it says `CAMERA REFUSED`, stop and send me the output.
   **New:** if it says `STOPPED, nothing uploaded`, the camera is still running the old pack (the battery didn't
   come out). Nothing was sent. Do step 1 again (battery out), check there's no MODS tab, then run it again.
4. Unplug USB. Mode dial to **Movie**. Press **MENU** once, then close it (the mods start after the first MENU).
5. In live view: **MENU → Camera Settings2 (red camera tab 2) → File Format → XAVC S HD**, then **Record Setting →
   24p 50M**. Check that **Open Gate 3:2 is OFF** and **6K 24p/30p is OFF** (MENU → MODS). Close the menu.
6. Press **DISP** until Sony shows **Display All Info.** (the busiest screen).
7. **MENU → MODS → Cinema HUD → Exposure Info: On**, then **Sony Info: Hide**. Close the menu (MENU button).
   - **Check:** wait 3 s without pressing anything. Is **anything** of Sony's still there? If yes, take a photo
     that shows where it is.
   - **Check:** the top bar shows `HD 24P` left, grey **`STBY 0:00:00`** in the middle, PP, battery and % right.
8. **Values follow at once:** turn the **exposure compensation dial** (top right of the camera) to **+1**, then back
   to **0**. Then turn the dial that changes your **shutter speed** two clicks, and back.
   - **Check:** our EV value and its marker on the scale, and our shutter value, change **right away** (within half
     a second) at each click.
9. **Fn menu:** press **Fn**. Wait 2 s.
   - **Check:** every tile shows its name and value as usual (including your False Color, Guides and Grid tiles).
   - Press **Fn** again to close it. Wait 3 s. **Check:** Sony's items still hidden.
10. Press **DISP** once at a time through all four screens (Display All Info., No Disp. Info., Histogram, Level),
    waiting 3 s on each.
    - **Check on each:** after 3 s, anything of Sony's still there? If yes, a photo of that screen.
    - Go back to **Display All Info.**
11. **Record about 20 s:** press **MOVIE**. Watch our timer. Press **MOVIE** again after about 20 s.
    - **Check:** a red dot and `0:00:00`, then **one second at a time** (0:00:01, 0:00:02, …), ending near 20 s.
      If it jumps or freezes, note at which second.
    - **Check:** our red frame shows while recording and clears when you stop; the timer goes back to grey
      `STBY 0:00:00`.
12. **Frame Blink:** **MENU → MODS → Cinema HUD → Frame Blink: On.** Close the menu. **Record about 15 s.**
    - **Check:** does the red frame keep blinking **the whole recording**, or blink a few times and then stay on?
    - Stop recording. **MENU → MODS → Cinema HUD → Frame Blink: Off.** Close the menu.
13. **Viewfinder:** look through the EVF for a few seconds, then take your eye away. **Check:** still clean on the
    LCD.
14. **Photo mode:** mode dial to **P**, wait 2 s. **Check:** Sony's normal photo screen with all its info.
    Dial back to **Movie**, wait 3 s. **Check:** hidden again by themselves.
15. **Playback:** press **Playback**, play the clip from step 11 (centre button).
    **Check:** Playback looks normal, none of ours while the clip plays. Press **Playback** again to leave.
16. **Open Gate Top:** **Playback → MENU → MODS → Open Gate 3:2 → ON** (LV Desqueeze **Top**) → close the menu →
    wait 2 s → press **Playback** to leave.
    - **Check:** picture at the top, our strip under it; in the strip's top row: `HD 24P`, `STBY 0:00:00`, the EV
      value, PP, battery. **Anything of Sony's bottom left?** If yes, a photo.
    - **Record about 10 s** (MOVIE … MOVIE). **Check:** the red dot and time right after `HD 24P`, one second at a
      time.
17. **Open Gate Centred:** **Playback → MENU → MODS → Open Gate 3:2 → LV Desqueeze → Centred** → close the menu →
    wait 2 s → leave Playback.
    - **Check:** thin black bands above and below the picture; `STBY 0:00:00` centred in the band above. Anything of
      Sony's bottom left? If yes, a photo.
    - **Record about 10 s.** **Check:** red dot and time centred in the top band, one second at a time.
    - **Playback → MENU → MODS → Open Gate 3:2 → LV Desqueeze → Top**, then **Open Gate 3:2 → OFF** → close the
      menu → wait 2 s → leave Playback.
18. **Show again:** **MENU → MODS → Cinema HUD → Sony Info: Show.** Close the menu.
    **Check:** all of Sony's items come back right away (STBY, 0:00, shutter, ISO, …). Our timer is **gone** from
    the top bar (Sony's own shows instead); the rest of our top bar stays.
19. **MENU → MODS → Cinema HUD → Exposure Info: Off.** Close the menu. Everything of ours is gone, Sony's items are
    all there.
20. Plug in USB and fetch the logs:
    ```bash
    sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
    ```

Send me: any photos of something of Sony's still on screen, whether the timer went up one second at a time, whether
the values followed the dials at once (step 8), what Frame Blink did (step 12), whether the Fn menu looked complete,
and anything that looked wrong. If something hangs or goes black, pull the battery, then tell me at which step.

### What I'll look for

- `cinema_hud.log` starts fresh (`hud_qfp`, `hud_prfp`, `hud_si_fp` first); `hud_si_fp 00000007`; `hud_si_ob`.
- The render hook, every 10 s: `hud_rh` = hook calls << 16 | whole-screen redraws it asked << 8 | why (bit 0 our
  drawing changed, bit 1 the timer's second, bit 2 the half-second heartbeat). The calls show how often Sony's
  drawing routine runs (every frame or only on changes).
- The timer, per recording: `hud_tm`, `hud_tm_d` (draws << 16 | longest gap in ms, now expected about 1000 or less),
  `hud_tm_s` (seconds), `hud_tm_f` (redraws asked for the timer, about one per second).
- The labels: `hud_si_l` (h7 kind) / `hud_si_m` (PAS_LabelCustom) = walks << 16 | widget ID, each followed by `_lx` /
  `_mx` = x << 16 | y on screen and `_ls` / `_lt` / `_ms` / `_mt` = its width and height words; `hud_si_mp` /
  `hud_si_mq` = its parent's children (first one only); `hud_si_m2` = more than one candidate (none hidden then).
- Items still on screen after each census: `hud_sv` … `hud_svq` as before, plus `hud_svx` (x << 16 | y), `hud_svs`
  / `hud_svt` (width / height words).
- `hud_si_cs3` / `hud_si_ch3`: bit 6 of word 3 = the h7 label, bit 7 = PAS_LabelCustom.

## Earlier results

### Camera test h8 (build `76967393…`, 2026-12-24 02:57, after a battery pull): Sony's UI all gone, timer runs

- Owner: all of Sony's own items are gone, only our UI shows; our timer counted up one second at a time; pressing DISP
  still flashes Sony's screen for a moment (as in h6). Frame Blink not tested.
- New `--run` check, first time on the camera: before uploading it read no receipt (`old_receipt_none`, both path
  forms 0x10000006), then loaded normally; one start-up in the logs, so this run really was h8.
- Timer: 4 recordings (28 s, 9 s, 11 s, 9 s). `hud_tm_d` longest gaps 599 / 564 / 563 / 547 ms (h7: about 6 s), 64 /
  23 / 27 / 24 draws, and `hud_tm_f` = seconds every time (one repaint asked per second).
- Render hook (`hud_rh`): 46 to 411 calls and 0 to 20 repaints asked per log window; reasons seen: drawing changed,
  timer second, 500 ms heartbeat. No hang, no restart.
- Both 0:00 labels hidden every time: PAS_LabelFixedFont at (73, 391), 100 × 32 (the bottom-left 0:00) and
  PAS_LabelCustom at (489, 120), 90 × 36. h7 had already hidden the first one; its old pixels stayed only because Sony
  never repainted that area.
- Census still lists PAS_Icon at (491, 86) 12 × 24 and (444, 36) 75 × 40 as visible, but nothing shows there; also a
  70 × 60 icon at (0, 247) once (Fn menu open) and the histogram once (walk 107).
- Open Gate (FHD) applied Top, then Centred: drawn in both. Draw cost mostly 4 to 7 ms, once 29 ms.

### Run at 02:26 (test h8 upload): did not take, camera still on test h7

- The upload finished (MLV2.TAR `4b068a65…`, 22 chunks), but the receipt read back was the h7 one, and the logs
  fetched at 02:35 just carry on the h7 session: `cinema_hud.log` = the h7 log's 1099 lines plus 192 more in h7's
  format (no `hud_rh`, `hud_tm_f`, `hud_si_m` or `hud_svx`, one start-up), `mod_loader.log` = h7's plus 4 lines
  (one `core_init`). In those extra lines two more recordings: `hud_tm_d 000817b1` / `00081483` (8 draws in 7 s,
  gaps of 6 s), the same problem h8 fixes. Without a battery pull the camera never ran the new pack (as with test
  h2 at 22:52). Redo test h8 from step 1 with the battery out.

### Camera test h7 (build `2304fe79…`, 2026-12-24 01:50, after a battery pull): timer stuck on STBY, a 0:00 left

- Log `camera_logs/20261224_015053/cinema_hud.log` (1099 lines, fresh, `hud_si_fp 00000007`). Owner: a 0:00 still
  there; our timer stayed `STBY 0:00:00`, not counting; the rest stayed hidden through DISP. Steps not completed.
- The h7 label (`hud_si_l 00033eab`) was found and hidden: a PAS_LabelFixedFont in Sony's TC/UB group (its siblings:
  PAS_TcubCtrl, ACT_LabelMovieStanbyWithTCUB, ACT_LabelMovieRecTimeWithTCUB). After that, the censuses show no
  PAS_LabelFixedFont on screen, but one **PAS_LabelCustom** (3e09, later 4288 / 46bb) right on a libObj LayoutMaster
  under a WidgetNode, next to PAS_Icon / PAS_TouchPosition items. That label is now the likeliest 0:00.
- The timer counted: recording 1 `hud_tm_d 000b2452` (11 draws, longest gap 9298 ms), `hud_tm_s 0b`; recording 2
  `hud_tm_d 0008720d` (8 draws, longest gap 29197 ms), `hud_tm_s 1f`. But Sony rendered only 5–7 times in the first
  10 s (`hud_pr_rec`), and libObj's render (+0x5e8490) presents only its dirty area, or the whole screen when its
  "full redraws pending" count is set; with nothing of Sony's changing it presents nothing. The setMode-hook
  requests of h7 only set an unrelated ResourceUpdater state. → test h8: a hook on render's entry sets that count.

### Camera test h6 (build `94865143…`, 2026-12-24 01:16, after a battery pull): DISP fast, only the 0:00 left

- Log `camera_logs/20261224_011625/cinema_hud.log` (1250 lines, fresh). `hud_si_ob 0664f809`. 201 walks of 0x77–0x8d
  items (0x50–0x5d switched-off items skipped), longest 1 ms. Open Gate on (Top, then Centred, then Top); two
  recordings.
- Every one of the six censuses: exactly one **PAS_LabelFixedFont** still drawn, its parent a libObj **LayoutMaster**
  and grandparent a **WidgetNode** (the 0:00), plus PAS_Icon / PAS_LabelCustom / PAS_TouchPosition next to it (they
  draw nothing you see), the histogram or level on those screens. Widget IDs change with each screen, so the 0:00 is
  found by its place, not its ID.
- Owner: DISP now hides almost at once (Sony's screen only for a moment). The 0:00 stays bottom left in Open Gate Top
  and Centred, and goes away while recording. Owner wants our own recording time → test h7.
- While recording with everything hidden, Sony drew only **5 times in 10 s** (`hud_pr_rec 00050005`, both
  recordings), against 26–127 in 10 s with Sony's items shown (earlier logs): the HUD can draw only then.

### Camera test h5 (build `1ec5d88b…`, 2026-12-24 00:56, after a battery pull): only a 0:00 left

- Log `camera_logs/20261224_005658/cinema_hud.log` (609 lines, fresh). `hud_si_fp 00000007`, `hud_si_ob 0664f809`
  (libObj at 0x0606d000 this boot). Walks of 141–307 items with 93–127 switched-off items skipped, 0–1 ms, never cut
  short (no `hud_st_b`). Items added by walks: 0x46; hides 0xa6, none shown again by Sony.
- Census after the hide (walks 2, 3): none of the 70 kinds visible. Still on screen: containers (17 LayoutMaster,
  7 ManageShootingInfo, 6 PAS_ManageChild), 2 PAS_Icon, 2 libObj GEN_Icon, 2 libObj GEN_Label, 1 PAS_LabelCustom,
  1 PAS_LabelFixedFont, 1 GEN_Button, 1 PAS_TouchPosition. The 0:00 is one of these labels (no parent info → h6).
- Owner: only the 0:00 (recording time) stayed. After DISP, Sony's full screen sometimes showed, then went. Census 4
  (walk 4, right after a new screen) shows all of Sony's items visible again before the walk hid them: the once-a-
  second walk. → test h6.

### Camera test h4 (build `a1c22053…`, 2026-12-23 23:50, after a battery pull): most of the LCD hidden

- Log `camera_logs/20261223_235053/cinema_hud.log` (617 lines, fresh). `hud_si_fp 00000007`: the walk ran, 1–2 ms
  each (`hud_st_ms`, `hud_st_mx 2`), always 1024 items (`hud_st_b 5`: item limit and more than 96 kinds).
- Every item of the 48 kinds it met went off screen (census after the hide: none of them visible). Added by the
  walk: 27 items. Owner photo: Sony's shutter, F, ISO, EV, WB, STBY and the format text gone from the LCD.
- Still on the LCD: PP8 (`ACT_PictureProfile`), brush OFF (`ACT_IconArtFilter`), remote (`ACT_IconRemoteControl`),
  card icon (`ACT_IconMediaMovieDualRec`), `[face] AF ON` (likely `ACT_IconAfPoint`), SteadyShot icon (likely
  `ACT_IconCautionSteady`), a 0:00 (a second timer the walk didn't reach). The owner stopped after step 7.
- 572 of the 1024 items are one libObj class (address not nameable without this boot's libObj place → `hud_si_ob`).
  → test h5.

### Camera test h3 (build `104e3907…`, 2026-12-23 23:26, after a battery pull): EVF clean, LCD not

- Log `camera_logs/20261223_232632/cinema_hud.log` (227 lines, fresh). `hud_allow` toggled 3 / 0 / 1 as designed.
- Kinds seen: 0, 1, 2, 3, 5, 7, 8, 9, 10, 11, 13, 24, 25, 27, 29, 30, 31, 36, 39, 42, 45; hidden: 0, 1, 2, 3, 5, 7, 8,
  9, 10, 13, 24, 25, 39. Kinds 14–23 (WB, focus, AF area, metering, PP, DRO, card remaining, record format, frame
  rate, movie audio) were **never seen**. Only 18–19 items tracked per screen.
- Owner: the EVF shows no Sony icons. On the LCD, Sony's icons stay (only the audio meters went; STBY stays), and
  Sony's shutter value still follows the dial. P mode shows Sony's normal photo screen.
- Meaning: the LCD's items were set up before the mod loaded and Sony never calls setMode on them again, so Hide
  never learned about them. → test h4 walks Sony's widget tree to find them.

### Camera test h2 (build `4a3625b4…`, 2026-12-23 23:06, after a battery pull): the hiding works, list too short

- Fresh log (receipt changed, `hud_qfp` … `hud_on` first). Hides: `hud_si_n` reached 0x116 (278 hide calls over the
  session, each item rebuilt on every DISP / menu / mode change), shown-again 0, no reverts (`hud_si_r` never logged).
- Every hide event: Sony's mode 2 → 3, element visible bit 1 → 0 (`hud_si … 10 …`). Classes hidden: shutter, F, EV, ISO,
  tri-dial guide, rec time, rec time TC/UB, movie `M` icon, rec battery, audio meter. Never seen: STBY/REC control,
  battery level bars, movie card icon, jog-dial guide.
- Owner: in the EVF the whole display went; on the LCD the audio meters went, but WB, AF-C, focus area, AF ON, PP,
  D-R OFF, STD, card remaining and `XAVC S HD 24p 50M` stayed (also in Open Gate). In Playback, our strip and top bar
  were drawn over the playing clip.
- Why: those icons are other classes. Sony's shooting layouts (`master_camera.uxc`) use 98 widget classes; matched to
  the class IDs, the status ones were added in h3 (34 classes). Movie playback leaves the plane see-through, so the
  busy check let our drawing through; h3 asks Sony's view-status getters.

### Run at 22:52 (test h2 upload): did not take, camera still on test h

- The upload finished, but the camera's receipt was word for word the test h receipt, and `cinema_hud.log` (fetched
  22:55) just carried on the test h session: its first 257 lines are the test h log, there's no fresh start-up
  (`hud_qfp`, `hud_on`), and the hide counter kept counting from 136 in test h's format. So test h's build was still
  running. Without a battery pull the camera never ran the new pack. Redo test h2 with the battery out.

### Camera test h (build `f7124027…`, 2026-12-23 22:18): Hide had no effect on screen

- Log: `hud_si_fp 00000003`, Exposure Info on, then Hide on (`hud_cfg 11020200`). 40 events logged, all Sony mode 2
  turned into 3 ("hidden"); `hud_si_n` reached 136 hidden, 0 kept. Classes seen: 0–3, 5, 7–11, 13.
- Owner: after Hide all Sony items stayed; their values still changed with the dials; DISP changed nothing.
- So Sony was drawing the items live although its own record said hidden: the mode was changed while Sony was still
  building the screen. Test h2 hides the items later, once they're on screen.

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

**Sony Info: Show | Hide** (6th item, tests h2 / h3, default Show; h3: 48 classes, table 128, no strip over Playback). Two loader hooks, each checking its 12 stock bytes and
restored at OFF: Sony's `Widget::setMode` (libObj 4.04 +0x5e255c) only notes the 14 movie-rec item classes (widget,
Sony's widget ID, the mode Sony asked; table of 64) and passes Sony's mode through, except for an item we hid, which
stays hidden; Sony's `Widget::~Widget` (+0x5e25f8; its two PC-relative loads are replayed in the stub) drops deleted
items. From `hud_step` (Sony's UI thread, right after a screen update), with Hide, Exposure Info On, Sony's movie rec
view open (`getMovieModeStatus`) and no Playback (`getCurrentViewPbBase`), both getters only if their bytes match 4.04
(`hud_si_fp`): Sony's own `setMode(item, 3)`, at most 16 per step, then Sony's full-redraws-pending count. Otherwise,
and from `hud_cfg` / `hud_life` OFF: Sony's own `setMode(item, the mode Sony asked)`. Each item's vtable and widget ID
are checked before every call. No system call runs inside either hook; events (24 per ON, 4 parent IDs each) are
logged from `hud_step`. Details: `src/cinema_hud/cinema_sonyinfo.inc.h`, `docs/EXPOSURE_READOUT_RESEARCH.md`.

**Emulator.** `src/cinema_hud/test_cinema_hud_unicorn.py` has 68 tests, all OK (test h3: 48 classes tracked and hidden, the class masks, table 128, the Playback / movie-view gate) (test h2: 12 Sony Info tests: both hooks'
bytes, the stubs, Sony's two literals and libObj's GOT, all 14 vtables' setMode slot against the real 4.04 libraries;
the build left alone and the items hidden afterwards with Sony's setMode; 16 per step; other widgets untouched; shown
again in photo mode, Playback, with Show, Exposure Info Off and the HUD OFF; failed fingerprints; no system call or log
inside the hooks; parent IDs and table limits; deleted or reused items never called; items that come back logged).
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

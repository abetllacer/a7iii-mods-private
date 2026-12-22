# False Color (EXPERIMENTAL) — ILCE-7M3 FW 4.04

`FalseColor.mod`, menu name **False Color**. While ON, the **rear LCD** shows a black-and-white picture with exposure
bands in colour. It is display-only: recordings, HDMI and the EVF are not changed.

Status (2026-12-22): **v2.12** (Fn Tiles a6 pack, emulator-tested, not camera-tested): after a pick, the watcher runs
at every render and re-arms the request as soon as Sony took the last one (no 250 ms wait), up to 30 requests or 4 s
per pick. Fixes the owner's report with a5: "sometimes theres still lag" (about half the picks needed 2–4 requests,
0.4–3.9 s). One log line per pick: `fc_shown` = ms << 16 | requests << 8 | pick. 64 Unicorn tests.

Status (2026-12-22): **v2.11** (Fn Tiles a5 test pack, emulator-tested, not camera-tested): Palette gains **Off**
(the default; the mod switches itself ON when the pack loads and shows nothing until a palette is picked on the Fn
tile or in MODS). A palette change never blocks Sony's UI thread: tables written, one request, then the watcher repeats
the request every 250 ms (up to 12) until the panel's table registers equal the chosen palette, and Sony is asked for a
full-screen redraw. Fixes the owner's camera report with Fn Tiles a4: slow, sometimes needed OFF/ON. MODS OFF still
waits (up to ~2 s) for Sony's picture. 61 Unicorn tests.

Status (2026-12-20): **v2.10** = v2.9 without the **Legend: Test** option (owner's request; Legend is now Off / On,
and a stale Test setting draws the normal legend). Built and emulator-tested only (55 Unicorn tests); nothing
else changed. **v2.9 accepted by the owner** on the camera (pack a7: "our legend now accurate i think. i like
it. consider this done."; owner's visual check, no logs). Still in the Open Gate test pack; to be moved into the
main MODS pack later. v2.9 fixes a colour bug that every earlier version had: the
panel's three tables are red, green, blue, but the mod filled them as green, blue, red, so every palette colour
showed with its channels rotated (Rec709: 18 % grey red instead of green, skin light blue instead of pink, clipping
blue instead of red). Found with the v2.8 Legend: Test patches (below). v2.4 was camera-verified for ON / OFF /
palette changes / EVF on the LCD (camera test 5), not for its colours. The EVF stays stock (its tables come from elsewhere, not found). Only ever run alongside LV Probe; the code
doesn't need it (False Color sets up the shared render hub itself). Still in the separate test pack, not the main
pack. Not yet on the camera: v2.5 **Skin** palette (the default) and v2.6 **on-screen legend**. 54 Unicorn tests.
- Camera tests 2–4: false colour works on the LCD.
- Test 3: after the EVF the watcher gave up for the session (fixed in v2.3).
- Test 4: the first ON was slow, and Atomos needed OFF/ON. v2.4 makes ON and palette changes ask Sony directly.
- v2.3 changes the retry logic (below). v2.2 added the Atomos palette, v2.1 the OFF retries.
- v1 showed nothing: its writes worked, but Sony wiped them before the LCD used them (below).

## How it works

### The data

Sony's display processor (VPH panel pipe) colour-processes the LCD picture with data the RTOS copies from **Sony's own
stored per-mode tables in RTOS RAM**. The mod changes only that stored data:

| Stored data (per monitor-LUT mode 0..4) | Sony code that loads it | Mod sets it to |
|---|---|---|
| 3 × 33-knot table (struct `FC_RGB[m]`, ch R/G/B at +0/+0x50/+0xa0; v2.8 and older assumed G/B/R) | loader `0x63d7d1e4`, getters `0x63a68f8c..0x63a69150` | false-colour palette (grey knots keep Sony's curve) |
| Chroma corrector, 8 gains + 8 cross terms (struct `FC_MAT[m]` +4..+0x13) | programmer `0x63a7ee38`, getters `0x63a68368..0x63a68568` | all zero = no chroma |

- **Zero chroma gives an exact grey picture.** The chroma corrector works on Y/Cb/Cr before the RGB stage, so zero
  chroma turns every pixel into its own luma (R = G = B = Y) before the table. The table then colours luma bands.
- **Neutral values:** Sony's own fallback for missing data is gain 0x40 (= 1.0) and cross term 0.
- **Matrices untouched.** No code is patched, there are no hooks, and the mod writes no hardware registers.

### Why v1 showed nothing (camera test 1, 2026-12-19)

- The log showed the writes worked: `fc_on 000001a4` = 420 writes, all read back.
- At the palette change, every value was Sony's again: `fc_cfg_done 01c20000` = 450 rewrites.
- Cause: on every display switch, Sony re-reads **all** these tables from the settings store **and** programs the panel
  in the same step. The path is VPH task `0x63d7fb76` → init `0x63d7f9d8` → `0x63a55c44`, which runs fill `0x63a5fe38`,
  then the loader.
- So a change in RAM alone never reaches the LCD.

### How v2 gets it onto the LCD

Sony applies a Gamma Disp. Assist change **without** that re-read. Offline trace:
1. `vph_set_monitor_lut` (`0x63a53180`) writes into the pending display-command block `0x64394a24` (0x4a4 bytes): the
   mode at +0x448, then 1 at +0x444.
2. Sony then commits: `0x63728d04(0)` → `0x63728c74` → commit `0x63a53028`. The commit sends the block to the VPH task
   (msg `0x6605d9`) and clears the flags (`0x63d7992c`, includes +0x444).
3. If the commit has to wait, Sony sets byte `0x64653192` = 1, and `0x63728ce4` retries the commit later.
4. The VPH task receives the block into `0x643991d8` (`0x63a555a4`).
5. The consumer (`0x63a54e9c`) sees +0x444 == 1 and calls `0x63a7f290`, which **reprograms the panel from the RAM
   tables**.

The v2 watcher runs 10 times a second in Sony's render thread, in shared PRH1 hub slot 5:
- **Re-apply.** Every entry Sony re-read (it holds Sony's original again) gets the false-colour value back.
- **Look at the panel.** The watcher reads the panel's own chroma cross-term registers `0xF3445134/138`. These never
  get the display offset, so they identify exactly what the LCD shows:
  - all zero = **ours**
  - Sony's stored bytes of the active mode = **stock LCD**
  - anything else = **other** (EVF, a transition, unknown)
- **Ask Sony to reprogram.** This happens only if the panel shows stock LCD on two ticks in a row, and 150 ms after the
  last re-apply. The watcher then does exactly what Sony's own setter does: +0x448 = the active mode (word
  `0x6439c594`), then +0x444 = 1. If one of Sony's own changes is already waiting, it leaves both alone. Then it sets
  Sony's retry flag `0x64653192` = 1.
- **Limits:**
  - never while the panel shows anything else
  - one request in flight
  - 100 requests per session
  - after Sony takes a request, waits 1.5 s for the LCD to change before counting it as a miss. Sony's display task
    applies a taken request on its next run, which can come later.
  - after a miss, waits 1.5 s, then 3 s, before the next request
  - after 3 misses, pauses until Sony's next display set-up (the next re-read, e.g. an EVF↔LCD switch), then tries
    again. v2.2 stopped for the whole session instead.
- **ON and palette change (v2.4):** right after writing the tables, the mod asks Sony to redraw the LCD itself, from
  the menu's thread, and waits up to about 0.7 s, twice at most. This is the same direct request OFF has made since
  v2.1, which Sony answered in 20–60 ms in 4 of 5 camera runs. Without it, ON relied on the watcher, which runs only
  when Sony redraws its on-screen icons; in a still standby screen that is rare (test 4: 17 watcher runs in a whole
  session).
- **OFF:** the watcher goes out first (slot cleared, 20 ms drain), then Sony's originals go back. If the LCD shows
  false colour, a request puts Sony's picture back at once. v2.1 checks the panel after each request and asks again,
  up to 3 times (OFF blocks at most about 2 s). If the LCD is still in false colour, it logs `fc_off_stuck`: hold the
  camera to your eye once (or pull the battery) and Sony redraws its own picture.
- **Palette change:** the tables are rewritten, then one forced request.

Evidence:
- **Camera run 2** (`src/lv_probe/README.md`): in every LCD reading (modes 0, 1, 2), the live table **and** chroma
  registers equalled the stored data of the active mode. The EVF readings matched none of it. The chroma registers are
  the stored bytes packed big-endian.
- **Offline trace** (av-cam.bin 4.04), as above. Nothing writes this area back to the settings store, so every change
  lives in RAM only.

## Use

0. v2.11: False Color is ON after the pack loads, with Palette **Off**. Pick a palette on the Fn menu's False Color
   tile (Drive Mode's place in movie mode) or here.
1. MODS → **False Color** → Palette **Rec709** (standard picture profiles), **S-Log3** (PP8/PP9 S-Log3),
   **Atomos** (Ninja V style) or **Skin** (faces pink to orange, the default) → ON.
2. False Color should appear on the LCD within about half a second.
3. After an EVF↔LCD switch, it should come back within about half a second.
4. **Turn it off:** MODS → False Color OFF. If the LCD stays in false colour, hold the camera to your eye once.

A battery pull always brings Sony's display data back.

### Bands

Each knot is 1/16 of the signal range (about 6 % IRE). Colours blend linearly between knots, so each band is soft
across about ±3 %.

| Knot (input) | ≈ % (if 1024 = 100 %) | Rec709 | S-Log3 |
|---|---|---|---|
| 0 | 0 | purple | purple |
| 1 | 6 | blue | blue (noise floor; S-Log3 black is ≈ 3.5 %) |
| 6–7 | 37.5–43.75 | green (18 % grey ≈ 41–45 %) | green (18 % grey ≈ 41 %) |
| 8 | 50 | grey | pink (+1 stop, typical skin) |
| 9 | 56 | pink (skin) | grey |
| 13 | 81 | grey | yellow (≈ +4.5 stops) |
| 14 | 87.5 | grey | orange (≈ +5.3 stops) |
| 15 | 94 | yellow | red |
| 16–32 | 100 + | red (clipped) | red (S-Log3 clips ≈ 91–94 %) |

**Atomos** (v2.2) copies the AtomOS false colour scale (Ninja V / Shogun). The colours come from the
legend strip in the Ninja V manual. The IRE values come from the owner's Atomos legend (2026-12-19), which has the same
13 colours in the same order. The strip is linear from −7 to 109 IRE, which is the whole 10-bit video code range.
Like the Ninja, every band is a flat colour, greys included:

| Atomos band | IRE | This mod: knot (IRE) |
|---|---|---|
| purple | −7 to 2 | 0–1 (−7, 0) |
| dark blue | 2 to 8 | 2 (7) |
| blue | 8 to 15 | 3 (15) |
| light blue | 15 to 24 | 4 (22) |
| dark grey | 24 to 43 | 5–6 (29, 37) |
| green (18 % grey) | 43 to 47 | 7 (44) |
| grey | 47 to 54 | 8 (51) |
| pink (skin) | 54 to 58 | 9 (58, the nearest knot) |
| light grey | 58 to 77 | 10–11 (66, 73) |
| pale yellow | 77 to 84 | 12 (80) |
| yellow | 84 to 93 | 13 (88) |
| orange | 93 to 100 | 14 (95) |
| red | 100 to 109 | 15 + (102 +) |

- **Knot ↔ IRE:** the knots are linear in the 10-bit code (knot k = code 64k). With video levels (0 IRE = 64,
  100 IRE = 940), knot k ≈ (64k − 64) / 8.76 IRE, about 7.3 IRE per knot.
  - Evidence: Sony's own LCD curve reaches full white at knot 15 (102 IRE), just above 100 IRE.
  - Not yet confirmed on the camera.
- **Band fit:** at that mapping, 16 of the 17 knots land inside the right Atomos band. Pink (54–58) falls between
  knots 8 and 9, so it sits about 3 IRE high, and because neighbouring knots blend, it shows about 55–62. Green
  (43–47) shows about 40–47.
- **Signal read:** like a Ninja fed the camera's HDMI, the bands read the camera's own signal levels; with S-Log3 they
  read the log levels.
- `atomos_palette_preview.png`: the Atomos scale (top), a grey ramp, and this palette (bottom), −7 to 109 IRE left to
  right.

**Skin** (v2.5, the default since 2026-12-20). The owner wants faces to show orange / pink. In Atomos, pink sits on
one knot and blends into grey on both sides, so on the LCD it is a thin, faded line that faces rarely hit. Skin keeps
the Atomos shadows, green and clipping colours and replaces the mid-tones with a wide, saturated skin zone:

| Knot (IRE) | Skin |
|---|---|
| 0–7 (−7 to 44) | as Atomos: purple, dark blue, blue, light blue, dark grey, green (18 % grey at 44) |
| 8 (51) | pink |
| 9 (58) | peach |
| 10 (66) | orange |
| 11 (73) | light grey |
| 12 (80) | pale yellow |
| 13–14 (88, 95) | yellow (no orange in the highlights, so orange only means skin) |
| 15 + (102 +) | red |

Faces at about 48–70 IRE turn pink (darker) to orange (brighter). This is set for the standard picture (Picture
Profile off or a Rec709-like gamma): with S-Log3 the picture is flatter and faces sit lower (about 44–58 IRE), so they
show green to peach. False colour goes by brightness only; it can't pick out skin by its colour.
`skin_palette_preview.png`: grey ramp, Atomos and Skin, −7 to 109 IRE.

The knot↔IRE mapping is unverified. If the pipe uses video range, mid-tones barely move, but yellow and red shift up
by about one knot.

### On-screen legend (v2.6)

MODS → False Color → **Legend On** (the default) draws a 0–100 IRE bar at the bottom of the picture:
- a thin grey strip: the input level
- under it, the colours the LCD shows for that level with the active palette (computed from the same tables and
  knot blend as the panel, so it follows Rec709 / S-Log3 / Atomos / Skin and, for grey knots, Sony's curve)
- ticks every 10 IRE, numbers every 20
- `legend_preview.png`: what it looks like (rectangles exactly as the emulator recorded them; the scene is drawn)

**How it's drawn:** inside Sony's own GPU frame, through `GraphicsEngine::postRender` (the shared PRH1 hub slot 5)
and `GraphicsContext3DOGL::fillRect`, the way the Cinema HUD draws its red frame, which is steady on the camera
(2026-12-17). About 134 rectangles per Sony frame in a 440 × 42 px box (OSD x 100–540, y 398–440). Nothing is written
to the screen layer in memory: the movie plane is mapped **read-only**, only to see whether a Sony menu is up.

**When it shows:** only while the LCD shows false colour (not in the EVF, which stays normal), in movie mode (the
movie plane is in im.elf's maps; checked every 0.5 s) and with no Sony menu / Fn panel / playback over the picture
(the Cinema HUD's 48-point check, every 0.1 s). Changing only the Legend option re-applies nothing.

**Each GPU call is fingerprinted** (first 16 bytes in libObj.so 4.04); on a mismatch the legend stays off
(`fc_leg_fp`) and False Color itself still works.

**Not known yet:**
- whether the menus and icons pass through the panel table. If they do, the legend's own colours get changed too and
  the grey strip shows the palette instead; Sony's white icons would then also look red.
- how long the rectangles take on the camera: `fc_leg` logs the frame count and the slowest draw in ms.

## Safety

- **RAM-only.** The writes go to three places, nothing else:
  - Sony's stored table entries and chroma bytes (RTOS RAM window `0x0462b000 + 0x8000`)
  - two fields of Sony's pending display-command block (`0x64394e68` byte, `0x64394e6c` word)
  - Sony's commit-retry byte `0x64653192`

  The panel registers and the movie screen layer (legend) are mapped read-only. No code, no hardware registers, no
  settings store, no threads.
- **Fails closed** (error code in `fc_err`, no writes):

  | Code | Meaning |
  |---|---|
  | 1 | Fingerprint of the 16 av-cam code ranges in RTOS RAM, or of libObj's postRender, differs from 4.04 |
  | 2 | A `/dev/mem` map was refused |
  | 3 | Sony's valid flags (`0x6468bc88`, `0x6468b586`) are clear |
  | 4 | A matrix 1 is not identity (unknown data) |
  | 5 | The chroma gains are already all zero: left by an earlier run, battery pull needed |
  | 6 | A table is not a sane rising curve |
  | 7 | A write did not read back. Everything is restored. |
  | 8 | Some, but not all, chroma gains are zero (unknown data) |
  | 9 | Render hub unavailable (no GraphicsEngine). Everything is restored. |

- **Backup and restore:** all five modes are backed up before any write. OFF and the watcher touch only entries that
  hold Sony's original or one of the mod's values. Anything else is left alone and counted as foreign.
- **Display only:** the recorded picture is never touched. The pipe sits after the live-view frame and is separate
  from the encoder and HDMI.

## Camera test 2 (2026-12-19, v2)

- **It worked on the LCD.** The first request was taken in 242 ms and the panel showed our chroma (`fc_hw 2...`).
- **Back from the EVF:** first Sony's picture (`fc_hw 1`), then false colour again. One request was taken without a
  redraw (`fc_kick_noeff 1`); the retry worked.
- **EVF data in the same RAM slots:** while on the EVF, the slots held the EVF's data (`fc_reapply 010b0129`, 297
  foreign). The panel showed `fbfafafb 0b080b08`, last matrix `81000000`, and no request was made.
- **Re-reads with no redraw:** Sony re-read the tables several times (recording, menus) without redrawing the LCD,
  which stayed in false colour. The watcher put the RAM back each time.
- **Palette change:** the request was taken after 1070 ms (menu open).
- **Second session (after recording):** OFF's request was taken in 20 ms, but the LCD stayed in false colour
  (`fc_off_kick 01020014`). v2.1 retries and logs Sony's apply flag (`fc_app`).

## v2.9: colour order fixed, legend from grey steps (2026-12-20, not yet on the camera)

Camera, pack a6, Legend: Test, Rec709 (3 photos, log `20261220_191625`):
- **Row 2 (8 colour patches): all 8 match "table channel 0, 1, 2 = red, green, blue"**, with each OSD channel going
  through its own table: red patch showed mint (= Rec709 knot 0 purple, channels rotated), green dark blue, blue
  cyan, cyan blue, magenta cyan, yellow dark blue, half red light green, half green teal. The old (G, B, R) order
  predicts none of them.
- **Row 1 (16 greys): grey level v lands at knot ~1.17 v**, shown with the same rotation: v0 mint (knot 0), v1 green
  (knot 1 blue), v2-4 dark greys, v5-6 red (knots 6-7 green), v7 grey, v8 light blue (knot 9 pink), v9-11 light
  greys, v12-13 lavender / purple (knot 15 yellow), v14-15 blue (knot 16+ red).
- **Lens cap on: the whole picture showed mint = knot 0**, so video black is at knot 0 (100 % = knot 16, as the
  Rec709 / S-Log3 / Atomos comments say). The Skin comment's (64k - 64) / 8.76 IRE reading was wrong by up to a
  knot; fixed to k x 6.25 % (pink 50, peach 56, orange 62.5 %). The palettes' knots themselves are unchanged.
- So everything up to v2.8 showed rotated colours; that explains the owner's "red blue grey, not orange pink" and
  skin showing blue / purple. v2.9 stores the palette colours as (R, G, B).

Legend v2.9: since an OSD grey goes through all three tables at the same knot, it shows exactly the picture's colour
at that level. The legend now draws 15 grey steps (levels 0..14, about one knot = 6.25 % each, placed at
29.25 (v - 0.5) px) and lets the panel colour them: it matches the false colour by construction, for every palette
and mode. It has 16 steps, not a smooth gradient: the OSD plane has 16 greys. Placement relies on the 1.17 fit
(about ±3 IRE). 74 rectangles per frame (v2.7: 137-161). The v2.7 gradient code is gone; BSS back to 1280.
`legend_v29_preview.png`: the four palettes as grey-step legends (approximate: stock-fixture curves, raw table
values shown as RGB). Side effect, same as before but now in the intended colours: Sony's own black bars show the
palette's 0 % colour (purple) and its white text the above-100 % colour (red). Legend: Test was kept for checks
until v2.10 removed it.
55 Unicorn tests OK.

## v2.8 legend Test patches (2026-12-20)

Camera, pack a5 (owner's photos, no logs fetched): the v2.7 legend did not look like the preview at all. The photos
show why: **everything drawn on the OSD also passes the panel table**. Sony's black bars and our black legend box
show green, Sony's white text and our white digits show blue (Rec709 palette). So the legend's colours are
false-coloured a second time. Fitting simple models to the photo (RGB or YCbCr fed to the table, inverted or not,
channel swaps) found no match: phone photos of the LCD are too inaccurate to work the mapping out.
One of the two photos also shows video colours that fit no palette (maybe Sony's stock chroma back with our tables
still in); the logs of that run were not fetched.

v2.8 adds **Legend: Test**: the black box, then row 1 = the plane's 16 greys (level 0..15, left to right) and row 2 =
red, green, blue, cyan, magenta, yellow, half red, half green. One photo per palette (lens cap on, so the picture is
the palette's 0 IRE colour) shows where each drawn colour lands. If the greys land on the palette in order, the
next legend draws greys and lets the panel colour them, which matches the false colour by construction.

## v2.7 legend (2026-12-20, not yet on the camera)

Owner: the v2.6 legend looked stepped and did not match the false colour. v2.7 draws one smooth gradient instead of
the grey strip and the 2-IRE blocks: every pixel column (1/4 IRE) gets the colour the LCD shows for that level, with
the active palette and Sony's curve of the active mode, blended between knots like the panel table. The OSD plane
has 16 shades per channel (RGBA4444), so columns rounding to the same shade are merged into one rectangle with
their average colour: 78-102 runs per palette, 137-161 fillRect calls per frame (v2.6: 134). Runs are rebuilt only
when the palette or mode changes (`fc_leg_runs` log: runs | palette << 16 | mode << 24). Preview:
(preview removed in v2.9: it ignored the second pass through the table). BSS 1280 -> 2560. 54 Unicorn tests OK.
Still unknown: whether Sony's icons pass through the panel table (then the legend's colours would be changed too).

## Camera test 6 (2026-12-20, v2.6 Skin + legend)

From the logs (`camera_logs/20261220_140617`, not committed); the owner's visual check is still to come. Six ON
sessions; the owner also tried Rec709, S-Log3 and Atomos, and in the last session Gamma Disp. Assist S-Log3 (mode 2).
- **Legend drawn:** 594, 773 and 926 frames in the three sessions that left the menu; 0 in two sessions spent inside
  the menu. Hidden while a menu was up (`fc_leg_busy` 1/0 at every menu open/close), plane found every time, no
  fingerprint mismatch, no crash.
- **Draw time:** slowest legend draw 17–19 ms per Sony frame (`fc_leg` low half). Heavier than wanted: about
  0.14 ms per rectangle.
- **Skin and the other palettes** applied and switched as before. **Mode 2** (Gamma Disp. Assist S-Log3): false
  colour on the LCD at once (`fc_hw 22060001`), the first run in a non-zero mode.
- **Requests from inside the menu:** once ON's two direct requests were taken but not shown (700 ms each; the
  watcher fixed it 0.3 s after the menu closed). Once OFF's three requests were all taken but not shown, so the LCD
  stayed in false colour (`fc_off_stuck`; the eye sensor or the next ON clears it). The next session's OFF needed a
  second request.

## Camera test 5 (2026-12-20, v2.4)

From the logs (`camera_logs/20261220_132408`, not committed) and the owner's visual check: "all good".
- **ON:** false colour on the LCD 20 ms after ON in both sessions (`fc_on_kick 11020014`). The slow first ON of
  test 4 is gone.
- **Palette changes:** 6 changes (Atomos → Rec709 → S-Log3 → Atomos, twice). Sony took every direct request in
  about 120 ms (`fc_cfg_kick 11020078`).
- **Back from the EVF:** 3 returns. One came back with no request (Sony's own redraw used our values); two needed
  one request each and showed false colour 0.2 s and 0.6 s later.
- **OFF:** stock LCD 20 ms after OFF (`fc_off_kick 11010014`); 8 of 8 requests taken in session 1.
- **End of session 2:** Sony reloaded its stock values once more (most likely the USB screen for the fetch) and the
  log ends before the watcher asked again. False Color was still ON at the fetch.
- The probe's recording flag stayed 0 in its 20 samples (the first ~60 s only), so the logs don't show a recording.

## Camera test 4 (2026-12-19, v2.3)

- **Three ON sessions.** In each one the watcher's first request was taken without a redraw.
- **Session 1:** the colours appeared only after the palette was changed (`fc_cfg`), which forced more requests.
- **Session 3:** the second request, about 3 s later, worked.
- **Cause:** the watcher ran only 17 times in session 1 (`fc_stats2 00010011`). Sony calls postRender only when it
  redraws its OSD, so in a still standby screen the waits are measured in rare ticks.
- **Wake words:** `fc_wake 01010100` at every request, the working ones included, so Sony's commit never woke the
  display task at once.
- **OFF's direct requests** worked (20 ms). v2.4 makes ON and palette changes ask the same way.

## Camera test 3 (2026-12-19, v2.2 Atomos)

- **Start:** three requests were taken without a redraw. After Sony's next display set-up, the fourth worked.
- **Back from the EVF:** Sony's re-read, then the stock LCD (`fc_hw 1`). Three requests were taken within about 1 s,
  each judged a miss only 100 ms later. Then `fc_kick_giveup`: no more requests for the session, so False Color did
  not return. That's what the owner saw.
- **Offline trace:**
  - Sony's commit `0x63a53028` queues the command block for the display task. It wakes that task at once only when
    the words logged as `fc_wake` allow it.
  - The task (VPH init `0x63d7f9d8`) receives the queued blocks (`0x63a5554c`), applies a monitor-LUT change
    (`0x63a548a0` → `0x63a53fd8` → `0x63a7f290`, which is unconditional), then re-reads the store only if
    `0x63a6c32c()` is 0x11.
  - A full queue is handled cleanly: `0x63a58e68` drops the block and counts it.
- **v2.3:** waits for a late apply, backs off, and tries again after every re-read. It also logs `fc_wake` and the
  received-block flag, to show which case a miss is.

## Known limits

- **LCD only.** The EVF takes its colour data from somewhere else (not found), so it stays normal. The watcher never
  asks for a reprogram while the EVF is active.
- **Brief normal picture after a display switch.** Sony shows its own picture first; v2 brings False Color back within
  about 0.2–0.5 s, or longer if Sony's commit retry is slow.
- **Not verified on the camera:**
  - that Sony's retry loop `0x63728ce4` runs often enough (the log line `fc_kick_taken` gives the delay in ms)
  - whether menus and icons also pass through the table
  - the knot↔IRE mapping
- **Coarse bands:** about 6 % per knot.
- **Display colour offset:** a display-setting offset is added to the gains. If it is not 0, the grey picture may keep
  a trace of colour. Detection uses the cross terms, so it is not affected.
- **Reloading the pack while ON** without a battery pull: turning False Color ON again refuses with code 5. A battery
  pull clears it.

## Files

| File | Purpose |
|---|---|
| `false_color.c` | The mod (exports `fc_life`, `fc_cfg`, `fc_tick_cb`) |
| `false_color_api.S` | libObj table (RLC1): `GraphicsEngine::sys_getInstance`, postRender (fingerprint only) |
| `build_false_color.py` | Build (`--install` copies to `components/experimental/` only) |
| `test_false_color_unicorn.py` | 54 Unicorn tests |
| `atomos_palette_preview.png` | Atomos scale vs this palette, −7 to 109 IRE |
| `skin_palette_preview.png` | grey ramp, Atomos and Skin palettes, −7 to 109 IRE |
| `legend_preview.png` | the v2.6 legend (Skin), as the emulator recorded it (outdated: see v2.9) |
| `legend_v29_preview.png` | v2.9 grey-step legend for each palette, with the corrected colour order |
| `gen_stock_fixture.py`, `stock_fixture.json` | Stock tables and structs from LV Probe run 2 (ch2 knots 19–32 = ch1) |
| `../../tools/cinema/build_falsecolor_pack.py` | Test pack `experimental/false_color/` (False Color + read-only LV Probe) |

Log `/tmp_bt/mods/false_color.log` (the watcher writes at most 160 lines per session):

| Line | Fields |
|---|---|
| `fc_flags` | flags<<16 \| mode |
| `fc_on` | palette<<24 \| mode<<16 \| writes |
| `fc_hw` | panel class<<28 (0 other, 1 stock LCD, 2 ours) \| mode<<24 \| VPH state<<16 \| requests so far |
| `fc_hw_y2` / `fc_hw_y3` / `fc_hw_m2` | raw cross-term and last-matrix registers when the class is "other" |
| `fc_reapply` | entries re-applied<<16 \| foreign |
| `fc_kick` | request number<<16 \| Sony's change waiting<<12 \| panel class<<8 \| mode |
| `fc_kick_taken` | delay ms<<8 \| panel class |
| `fc_kick_slow` / `fc_kick_noeff` / `fc_kick_pause` | request not taken in 3 s / taken, LCD unchanged after 1.5 s / paused until the next re-read |
| `fc_wake` | words Sony's commit checks: `0x6439a510`<<24 \| `0x6439a4f8`<<16 \| `0x6439a504`<<8 \| `0x6439a4e0` (sends only if the last is 0; wakes the display task at once only if the first is 1 and one of the middle two is 0) |
| `fc_off` | restored<<16 \| foreign; then `fc_stats` (requests<<16 \| taken), `fc_stats2` (re-applies<<16 \| ticks) |
| `fc_on_kick` / `fc_cfg_kick` | direct request at ON / palette change: attempt<<28 \| Sony's change waiting<<26 \| taken<<24 \| panel class<<16 \| ms |
| `fc_off_kick` | attempt<<28 \| Sony's change waiting<<26 \| taken<<24 \| panel class<<16 \| ms |
| `fc_off_stuck` | VPH state<<24 \| mode: LCD still in false colour after 3 requests |
| `fc_app` | Sony's apply context: change still to apply (`0x643990f0`)<<24 \| its mode<<16 \| the display task's copy of the last received block: monitor-LUT flag (`0x6439961c`)<<8 \| its mode |
| `fc_cfg` / `fc_cfg_done` | after a palette change (a Legend-only change logs `fc_cfg` and nothing else) |
| `fc_leg` | at OFF: legend frames drawn<<16 \| slowest draw in ms |
| `fc_leg_plane` | movie plane found (PA) or gone (0) |
| `fc_leg_busy` | 1 = Sony menu / playback up (legend hidden), 0 = gone |
| `fc_leg_fp` | GPU call fingerprint mismatch (bit per call): legend off |
| `fc_err` | code (table above) |

## Test results (offline)

`python test_false_color_unicorn.py`: **54 / 54 pass** (2026-12-20).

The model is a physical-memory model whose pages are shared live between maps. It uses:
- real av-cam code bytes and run-2 stock data
- simulated Sony: a display switch re-reads every table and programs the panel, and a commit applies a waiting
  monitor-LUT change from RAM

The tests cover:
- the v1 behaviour, unchanged: values, write order, exact restore, both palettes, fingerprints (all 14 ranges), bad
  data refused, rollback, foreign values kept, cycles, only known pages mapped
- hub slot 5 set while ON and cleared at OFF, with all six maps closed
- first tick only observes, then one request in the order mode word, flag, retry flag; false colour, then no more
  requests
- display switch → re-apply → 150 ms settle → request
- no request while the EVF shows (even after 5 s), then one on return to the LCD
- a change of Sony's that is already waiting is left alone
- give-up after 3 requests that are never taken, or taken without effect
- OFF puts Sony's picture back (and makes no request if false colour is not on screen)
- a palette change forces a request
- unknown mode word → no request
- the watcher runs at most every 100 ms
- postRender fingerprint or GraphicsEngine missing → fail closed
- 10 switch cycles mixing LCD and EVF
- ON asks directly and false colour shows before the first watcher run; not answered → the watcher takes over; no
  direct request while the EVF shows; a palette change asks directly (no forced watcher request once taken)
- requests Sony takes but applies late: no second request while it may still apply (1 s late apply → one request)
- misses are spaced out; after 3 the watcher pauses, makes no request for 18 s, and tries again after the next re-read
- OFF asks again when Sony took a request without redrawing; gives up after 3 (about 2 s) and logs `fc_off_stuck`
- the Atomos palette (flat bands, green at knot 7, pink at knot 9, red from knot 15), and switching between all three

Emulation cannot show the picture, or that Sony's real retry loop runs: that needs the camera.

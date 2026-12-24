# A7 III MODS — Final build 2026-12-24 (v6)

Sony **ILCE-7M3 (A7 III), firmware 4.04 only**. Everything runs in RAM: nothing is written to the camera's flash or
settings. A **Full Cold Reset** (see below) always brings the camera back to stock.

**Private build: keep it local. Do not upload or push it anywhere.**

| File | SHA-256 |
|---|---|
| `MLV2.TAR` (440,320 B) | `feb16a0f358111e305b66a534c280d2d3aef2c4683ae534894d1f9b888898b00` |
| `libJit.so` (17,116 B) | `049696c9dacff5692f777614150f29653ed49cc4174ae193bf5b2d1fc08a5c1d` |

Built by `tools/cinema/build_ogrowtest_pack.py --final6` from `experimental/final_update_v5/` (unchanged). Compared with
v5 (the 2026-12-23c build you verified), **one mod and the launcher changed**:
- **Cinema HUD** `2eda7b20…` → `8ebde067…`: new **Exposure Info** (our own exposure readout, top bar and rec timer)
  and **Sony Info: Hide** (hides Sony's own live-view items), Frame Blink fixed, red-frame clean-up through Sony's
  own redraw count. Both new items are **off at load**, so until you turn them on Cinema HUD works like v5.
- **Launcher** (`run_a7m3_ram_test.py`): `--run` now shows the camera's receipt, and **stops before uploading** if the
  camera is still running a pack from before (the battery didn't come out).

`MLV2.TAR` and `libJit.so` are byte for byte the test pack `experimental/expo_info` that you ran on 2026-12-24 at 03:28
(camera test h9: no Sony flash at DISP, Frame Blink blinking the whole recording).

**Launcher update (2026-12-24, later the same day; PC side only).** Loading took about 37 s because `--run` kept
retrying the receipt read after the camera had stopped answering over USB. The launcher now reads the receipt once and
skips the final unmount when the camera no longer answers, so a load takes **about 8 s**. Camera-checked with test pack
`experimental/hud_hdmi4k` (7.76 s instead of 37.0 s, clean unmount); this launcher is the same apart from the pinned
checksums and v6's 16 scan-log names. `MLV2.TAR`, `libJit.so` and `manifest.json` did not change.

Every other mod is byte for byte the same as v5.

---

## 1. What's in the pack (12 mods)

| # | MODS menu name | What it does |
|---|---|---|
| 1 | **Pro 422 Advanced** | H.264 High 4:2:2 10-bit recording, selectable frame rates and bitrates |
| 2 | **Cinema HUD** | Red frame while recording, social / cinema guides, rule-of-thirds grid, **Exposure Info** (own exposure readout, top bar, rec timer) and **Sony Info: Hide**. **On at load** (Exposure Info Off, Sony Info Show) |
| 3 | **Face Track 120p** | Face tracking in 120p |
| 4 | **Film Sims 3D** | Film simulation looks |
| 5 | **Recipe Lab** | Picture recipes |
| 6 | **Arri Curves** | Tone curves: ARRI Classic or **S-Cinetone** |
| 7 | **Full Touch Menu** | Touch control in the menus |
| 8 | **6K 24p/30p** | 6K oversampled Full HD (XAVC S HD only, never with 4K or Pro 422) |
| 9 | **Mods Tab Look** | Look of the MODS tab |
| 10 | **Open Gate 3:2** | Full-sensor 3:2 recording in XAVC S 4K 24p and **XAVC S HD 24p / 30p / 60p / 120p**, desqueezed live view, 3:2 file tag |
| 11 | **False Color** | Exposure false colour on the LCD, five palettes and a legend. Display only. **On at load** |
| 12 | **Fn Tiles** | Three shortcut tiles in the Fn menu in movie mode: False Color, Guides, Grid. **On at load** |

---

## 2. What's new

### Since v5 (2026-12-23c)
- **Exposure Info (Cinema HUD).** Our own readout, drawn by the mod in an opaque black strip under the picture:
  shutter and aperture left, ISO and white balance right, and an **EV scale −2 … +2** between them with an amber
  marker and value. Above the picture, a **top bar**: record setting (`HD 24P`, `4K 30P`, `HD 120P`) left, picture
  profile (`PP8`), a battery outline and the exact battery % right. Values come from Sony's own settings and follow
  the dials at once. Layout picked by you (design H, original for the A7 III).
  - Open Gate **LV Desqueeze Top**: the top bar's items move into a row inside the strip under the picture.
    **Centred**: they sit in the thin band above the picture.
- **Sony Info: Hide (Cinema HUD).** Hides Sony's own movie live-view items (STBY, recording time, shutter, F, ISO,
  battery, card, format, AF and the rest), so only our readout is on screen. Works only with Exposure Info On, in
  movie live view only. The items are hidden with Sony's own "hidden" mode; Sony keeps running them as usual.
  - Pressing **DISP** no longer flashes Sony's screen: the new screen's items are hidden before Sony draws them.
  - Photo modes, menus and Playback show Sony's screens as normal.
- **Our own recording timer.** With Sony Info: Hide, the top bar shows grey `STBY 0:00:00` in standby and a red dot
  with the running time while recording, one second at a time.
- **Frame Blink fixed.** With Frame Blink On, the red frame now blinks for the whole recording (before: a few blinks,
  then it stayed on).
- **Red frame clean-up through Sony's own redraw count.** When the frame goes off, Sony repaints the whole screen once,
  so no frame lines stay on the LCD.
- **Launcher:** `--run` prints the camera's receipt at the end, and stops with `STOPPED, nothing uploaded` if the
  camera is still running an older pack (see section 3). A load takes about 8 s (it was about 37 s before the launcher
  update above).

### Since v4 (2026-12-23b)
- **Face Track 120p with Open Gate.** Turn Face Track 120p ON and use Open Gate in XAVC S HD 120p (or any other Open
  Gate mode). On the camera, 2026-12-23: the face box stayed on the face at the top and bottom of the frame with
  LV Desqueeze, and the 120p clip had no repeated frames.
  - Why it was blocked before: a precaution from the first Open Gate port. The two mods don't share any memory:
    Face Track changes 5 code spots in the camera core and some menu tables, Open Gate changes the sensor and
    picture tables, and neither writes or checks the other's.
  - Turning Face Track ON or OFF while Open Gate is ON changes nothing in Open Gate's memory.

### Since the 2026-12-23 final build (v3)
- **Open Gate 3:2 in XAVC S HD 120p.** Set XAVC S HD 120p, then turn Open Gate ON from Playback. Measured against a
  3:2 photo from the same tripod spot: the clip covers **97.8 % of the width and 97.7 % of the height**, picture
  1.50:1, squeeze 1.183 (the same as HD 60p). No repeated frames, clean edges, normal colour.
  - It runs 120p on Sony's live-view sensor readout (the one photo-mode live view uses), which can read the full
    3:2 height at 120 fps. Sony's 120p readout can't.
  - The 120p file is tagged 1920 × 1280 (3:2) like the other HD rates, and the LCD shows it desqueezed.
  - Small crop left: about 2.6 % of the height at the bottom and about 1 % at each side.
- **Cinema HUD red frame clears after recording.** When recording stops, the red frame is now wiped from the screen
  (before, its lines could stay on the LCD).
- **Guides and grid follow HD Open Gate.** In HD 24p / 30p / 60p / 120p Open Gate the guides and the rule-of-thirds
  grid now sit on the desqueezed picture (Top or Centred), like in 4K Open Gate.
- **Open Gate follows the Record Setting.** Change the Record Setting (for example 120p → 60p, or HD → 4K 24p),
  6K or Face Track 120p **from Playback** (Playback → MENU): within about a second Open Gate puts the old mode back
  and turns on the matching one, with the same checks as turning it OFF and ON by hand. No more Playback → OFF →
  change → ON.
  - On a setting Open Gate doesn't support (4K 30p, for example) it puts everything back to stock and waits. Pick a
    supported setting again and press Playback once.
  - If a switch ever fails, Open Gate stops switching until you turn it OFF and ON yourself (in Playback).
- Open Gate refuses with a clear message if 6K is ON when you pick HD 120p. (v4 also refused with Face Track 120p ON;
  v5 allows it.)

### Since the 2026-12-22 final build (v2)
- **Open Gate 3:2 in Full HD: XAVC S HD 24p, 30p and 60p**, on Sony's own HD recording modes (1920 × 1080 files
  tagged 1920 × 1280).
- **No 6K needed for HD 24p.** With 6K 24p/30p OFF, HD 24p uses the HD mode. With 6K ON, HD 24p still goes through the
  6K path.

### Since the 2026-12-20 final build
- **Fn Tiles (new mod):** in movie mode, Drive Mode → **False Color**, Flash Mode → **Guides**, Wireless Flash →
  **Grid**, with their own icons. No trip to the MODS menu needed.
- **14 guides** (1:1, 4:5, 9:16, 16:9 combos, 4:3 to 2.35:1) and a **rule-of-thirds grid** that works with any guide.
- **Open Gate live view desqueeze on the LCD:** LV Desqueeze **Top** (default) / **Centred** / **Off**.
- **Open Gate power-cycle repair:** after a power switch OFF/ON, opening Playback once fixes the black bottom bar
  (section 4).
- **S-Cinetone curve rebuilt** from Sony's published S-Cinetone graphs.
- Guides follow the Open Gate picture; solid thirds grid; quick False Color switching from the Fn tile.
- **Remove NTSC/PAL Banner removed** (its slot went to Fn Tiles; the loader holds at most 12 mods).

---

## 3. Install

### Prepare the camera (every time you load the pack)
1. **Full Cold Reset** if you come from an older pack or ever saw `ERR 25`: power OFF, remove the battery, flip the
   power switch **ON for 5 seconds**, flip **OFF**, wait **10 seconds**, put the battery back, power ON.
   The battery must come out: the power switch alone keeps the old mods running.
2. Press **MENU**: there must be **no MODS tab**. If there is one, do step 1 again.
3. **Setup → USB Connection → Mass Storage**, Bluetooth Off. Use a USB data cable.

### macOS
From this folder (`mods_menu_custom_opengate/experimental/final_update_v6`):
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
Type `YES` when asked. The first lines must show `MLV2.TAR: 440320 B sha256=feb16a0f…`.
- After the upload it finishes in a few seconds (about 8 s in all). At the end it prints `--- Camera receipt ---` with
  two lines and `NOTE: the camera's receipt was not read or not finished`: both are normal (the camera has not finished
  writing its receipt by then), followed by `SUCCESS`. `CAMERA REFUSED`: stop and fetch the logs.
- `STOPPED, nothing uploaded`: the camera is still running a pack from before (the battery didn't come out). Nothing
  was sent. Do the Full Cold Reset with the battery out, check there's no MODS tab, then run it again.

### After loading
1. Unplug USB. **Press MENU once, then close it.** The mods start at the first MENU opening; until then the Fn menu
   shows Sony's own tiles.
2. One-time Fn setup: **MENU → Camera Settings 2 → Function Menu Set**: make sure **Drive Mode**, **Flash Mode** and
   **Wireless Flash** each sit in a slot.
3. Movie mode → **Fn**: False Color, Guides and Grid tiles. Press the centre button on a tile to step through its
   choices.

### Logs (if something goes wrong)
Reconnect USB (Mass Storage), then:
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```

---

## 4. Open Gate 3:2

### Which recording settings work
| File Format / Record Setting | 6K 24p/30p | Face Track 120p | Open Gate |
|---|---|---|---|
| XAVC S 4K 24p | OFF | any | 4K 3:2 (3840 × 2160 file, tagged 3840 × 2560) |
| XAVC S HD 24p, 30p, 60p | OFF | any | HD 3:2 (1920 × 1080 file, tagged 1920 × 1280) |
| **XAVC S HD 120p** | OFF | **any** | **HD 120p 3:2** (1920 × 1080 file, tagged 1920 × 1280) |
| XAVC S HD 24p | ON | any | HD 3:2 through the 6K path |
| anything else (4K 30p, PAL…) | – | – | refused, nothing changed |

Open Gate picks the mode from the Record Setting when you turn it ON, and again **every time you press Playback**
after changing the Record Setting, 6K or Face Track 120p (see "Change the Record Setting" below).

### Turn it on
1. **MENU → File Format** and **Record Setting** from the table (e.g. XAVC S HD 120p 100M).
2. For 120p: **6K 24p/30p OFF**. Face Track 120p may be ON or OFF.
3. Press **Playback** (or turn the dial to a photo mode).
4. **MENU → MODS → Open Gate 3:2 → ON**. Options: LV Desqueeze (Top / Centred / Off), 3/2 File Tag (On / Off).
5. Half-press the shutter to leave Playback (or turn the dial back to Movie). Record.

Open Gate turns ON or OFF **only from Playback or a photo mode**, never in movie mode or while recording.

### Change the Record Setting (Open Gate stays ON)
1. Press **Playback**.
2. **MENU → Record Setting** (or 6K 24p/30p, or Face Track 120p) → pick the new one.
3. Close the menu, stay in Playback for **about 2 seconds** (Open Gate switches during this time).
4. Leave Playback. The live view shows the 3:2 picture for the new setting. Record.

**Don't change the Record Setting, 6K or Face Track 120p in movie mode while Open Gate is ON.** The camera starts the
new mode at once while memory still holds the old mode's Open Gate values, so the live view glitches (half the screen
broken; camera 2026-12-23, 60p → 120p, with Sony's "AIF busy" errors in its log) until the next Playback press. If
it happens: press **Playback once** (Open Gate switches), then go back to movie mode. Never record in that state.
(Why it can't simply hold values that suit every rate: the front end has one picture height for all HD drives, and
60p needs +208 rows while 120p needs +180, so each rate needs its own values in memory.)
HD 24p, 30p and 60p use the same Open Gate tables, so moving between those changes nothing in memory.
On an unsupported setting Open Gate puts everything back to stock and waits (MENU still shows ON).

### Turn it off
Press **Playback** → **MENU → MODS → Open Gate 3:2 → OFF** → leave Playback.

### Fix the black bar at the bottom after power OFF/ON
**Why it happens:** the power switch OFF/ON is only standby, so the mods stay in RAM. But the camera puts a few sensor
values back to stock at power-on while the rest of Open Gate stays, so the picture gets a **black strip at the
bottom**, sometimes with banding, and **it is recorded into the clip**. This applies to every Open Gate mode, 120p
included.

**Fix (every time after you switch the camera OFF and ON with Open Gate ON):**
1. Switch the camera ON.
2. **Press Playback once.** Open Gate checks its values when Playback opens and writes back only the ones the
   power-on reset.
3. **Half-press the shutter** to go back to shooting. The black strip is gone. Then record.

**If the strip is still there:**
1. Press **Playback** → **MENU → MODS → Open Gate 3:2 → OFF**.
2. Still in Playback: **Open Gate 3:2 → ON**.
3. Half-press the shutter to go back. Record a short test clip.

**If it is still there after that:** do a **Full Cold Reset** (section 3), load the pack again and turn Open Gate on
from Playback.

Tip: do the Playback step before every recording after a power OFF/ON. A battery pull removes all mods instead (the
camera is stock until you load the pack again).

**HD 120p: switch off from a photo mode.** At power-on the camera rebuilds its sensor register list (in the 4K logs,
every Open Gate value in that list was back at stock after a power OFF/ON). 4K and HD 24p / 30p / 60p change only 6–7
values there (the black strip above). HD 120p Open Gate fills a spare column of that list (112 values, empty in stock)
and points 120p at it. After a power-on that column is expected to be empty again while 120p still points at it, so
120p would start with blank sensor settings until Playback repairs them. That has never been tried, so avoid it:
1. Before you switch the camera OFF with 120p Open Gate ON, turn the dial to a **photo mode** (P / A / S / M), or turn
   Open Gate OFF first.
2. Switch ON (the camera starts in the photo mode), **press Playback once**, then turn the dial back to **Movie**.

If the 120p picture is ever black or broken: press **Playback** once, go back to Movie; if it is still wrong,
**Playback → Open Gate OFF**, and fetch the logs.

### In your editor
The file holds **the full 3:2 sensor picture squeezed into 16:9**, tagged as 3:2: **3840 × 2160 → 3840 × 2560** (4K)
or **1920 × 1080 → 1920 × 1280** (HD, 120p included). Apps that read the tag show the right shape. Otherwise stretch
the height by 1.185:
- **Premiere Pro, 4K:** 3840 × 2560 sequence (square pixels, 23.976), clip **Scale Height 118.52**, Width 100
  (Uniform Scale off).
- **Premiere Pro, HD:** 1920 × 1280 sequence (square pixels, the clip's frame rate: 23.976, 29.97, 59.94 or 119.88),
  clip **Scale Height 118.52**, Width 100 (Uniform Scale off).
- **Premiere frame errors** ("Error retrieving frame"): Settings → Media → untick **Enable hardware accelerated
  decoding**, then restart Premiere.

---

## 5. Exposure Info and Sony Info (Cinema HUD)

### Turn them on
1. Mode dial to **Movie**, live view (no menu open).
2. **MENU → MODS → Cinema HUD → Exposure Info: On.** Close the menu. Our strip appears under the picture, the top bar
   above it.
3. To hide Sony's own items: **MENU → MODS → Cinema HUD → Sony Info: Hide.** Close the menu. Within about a second only
   our readout is left, and the top bar shows the timer (`STBY 0:00:00`).

Turn them off the same way (**Sony Info: Show**, **Exposure Info: Off**); Sony's items come back at once.

### What it shows
- **Strip under the picture:** shutter (`1/50`), aperture (`F2.8`), the EV scale with the amber marker and value
  (`+0.3`), ISO (`ISO 800`, `ISO AUTO`), white balance (`AWB`, `DAY`, `5600K`, …).
- **Top bar:** `HD 24P` left; with Sony Info: Hide the timer in the middle; `PP8`, battery and `72%` right.
- **Open Gate:** with LV Desqueeze **Top** the top bar's items move into a row inside the strip under the picture;
  with **Centred** they sit in the thin band above the picture, and the strip is one line
  (`1/50 · F2.8 · ISO 800 · +0.3`).

### Things to know
- **LCD, movie live view only.** In photo modes, menus, the Fn menu and Playback, Sony's own screens show as normal.
  Our readout is drawn on the LCD only. With Sony Info: Hide, Sony's items are hidden in the viewfinder too (seen in
  test h3), so the viewfinder shows just the picture.
- **EV scale is −2 … +2:** Sony's own movie-mode limit for exposure compensation (the dial's ±3 reads ±2.0).
- **Sony Info: Hide needs Exposure Info On.** With Exposure Info Off, Hide does nothing.
- **Our timer shows only with Sony Info: Hide.** With Show, Sony's own STBY / time is on screen instead.
- **Settings scan (diagnostic):** while Exposure Info is On and you're not recording, the mod also reads Sony's setting
  groups and writes changes to small log files in the camera's RAM (`cinema_sc0` … `cinema_sc15`, about 15 kB each,
  at most 16 files, then it stops). `--fetch-logs` collects them. It was on in every Exposure Info camera test.
- If anything looks wrong: **Sony Info: Show** and **Exposure Info: Off** put Sony's screen back at once; a Full Cold
  Reset brings everything back to stock.

---

## 6. Known limits

- **Sony Info: Hide, coming back from MENU / Fn / Playback / photo mode:** not yet watched for a short flash of Sony's
  screen (DISP is checked: no flash).
- **Exposure Info in HD 120p Open Gate (Centred), 4K Open Gate and with 6K ON:** not camera-tested yet.
- **120p crop:** about 2.6 % of the height (bottom) and about 1 % each side are not recorded.
- **120p Open Gate needs 6K OFF.** Pro 422 Advanced at 120p together with Open Gate is not tested.
- **Sony's log with Face Track 120p + Open Gate 120p:** it repeats a memory error
  (`Open: ERR_DMM_RET_CODE!: -5` and `FATAL! Sequence_HfrMovieSplit.cpp:422`). Nothing visible on the camera: the face
  boxes, the live view and the recording were fine. Not checked whether Face Track 120p alone (Open Gate OFF) does
  the same.
- **Desqueeze is LCD only.** In the viewfinder and on HDMI the Open Gate picture stays squeezed.
- **Strip under the picture with LV Desqueeze Top:** the picture is 3:2 and the rear screen is 4:3, so 52 rows are
  left over (photo mode has the same strip).
- **False Color is LCD only.** The viewfinder and the recording stay normal.
- **Mods start at the first MENU opening** after loading.
- **6K 24p/30p** never with XAVC S 4K or Pro 422. With Open Gate, 6K is allowed only for HD 24p.
- **In-camera playback** of Pro 422 (4:2:2 10-bit) clips glitches; the files are fine on a computer.

## 7. Camera test status

| Feature | Status |
|---|---|
| Sony Info: Hide, no flash at DISP (this exact Cinema HUD) | camera-verified 2026-12-24 03:28 (test h9, same `MLV2.TAR`): no flash on any DISP screen, twice round; 195 of 224 hides done before Sony drew |
| Frame Blink blinks the whole recording | camera-verified 2026-12-24 (h9): about one frame-off clean-up per second in 11–12 s recordings |
| Sony Info: Hide (all items gone), own rec timer | camera-verified 2026-12-24 02:57 (test h8): only our UI; timer one second at a time, longest gap 0.75 s |
| Exposure Info strip (layout H), WB, top bar (format, PP, battery %) | camera-verified 2026-12-23 (tests a–f): values follow the dials, battery % exact |
| Exposure Info in Open Gate (Top row / Centred band) | camera-verified 2026-12-23 (test g) |
| Red frame clean-up through Sony's redraw count | camera-verified 2026-12-24 (owner: red frame cleared, REC counter stayed visible) |
| Launcher old-pack check | used on the camera 2026-12-24 (h8, h9): found no old pack, load went ahead; the stop itself tested offline only |
| Face Track 120p with Open Gate 120p (a15c, this exact pack) | camera-verified 2026-12-23 (test pack `opengate_f120`, same `MLV2.TAR`): face boxes on faces at top and bottom, 120p clip with no repeated frames, `f120=on` allowed; Sony's log repeats a memory error (see Known limits) |
| Open Gate HD 120p 3:2 (LV +180) | camera-verified 2026-12-23 in test pack `opengate_hd120f` (a14y module, tripod: 97.8 % × 97.7 %, squeeze 1.183); the same 291 units are in this build |
| Cinema HUD red frame clears after recording | camera-verified 2026-12-23 (`hud_redframe`, same Cinema HUD bytes as this pack) |
| The v4 Open Gate module (HD + 120p in one table, auto switch at Playback) | camera-verified with v4 (owner: "all working"); a15c changes only the Face Track check |
| Open Gate auto switch at a Playback press (60p → 120p) | camera 2026-12-23 (a15): switched, `final_rb=ok`, 291 units, same values as the clean LV +180 test |
| Open Gate auto switch while Playback stays open (a15b) | camera 2026-12-23: 120p → 24p changed from MENU in Playback, switched with the menu still open, recorded fine |
| Open Gate auto switch at a Playback press after a movie-mode change (60p/24p → 120p) | camera 2026-12-23: glitch until Playback (expected), then switched (`final_rb=ok`) and recorded fine |
| Unsupported settings (idle), failed switch stops | tested in the emulator only |
| Guides / grid in HD Open Gate (Top / Centred / Off) | camera-verified 2026-12-23 with this pack (owner: "all working"; HUD log: FHD detected → Top, FHD120 detected → Centred) |
| HD 24/30/60p rate change, LV Desqueeze changed in movie mode | camera 2026-12-23 with this pack: 60p → 30p `same_tables` (nothing rewritten); Centred picked in movie mode applied at the next Playback press |
| Open Gate 120p 3:2 file tag, 120p power-on repair (photo-mode route) | tested in the emulator only |
| Photo-mode live view while 120p Open Gate is ON | not yet checked |
| Open Gate R726 4K, HD 24p / 30p / 60p | camera-verified (same tables as v3) |
| Everything else (Open Gate, Face Track 120p, Fn Tiles, False Color, guides, …) | as in v5: unchanged bytes |
| Fn Tiles, False Color, 14 guides + grid, LV Desqueeze, S-Cinetone | camera-verified, unchanged bytes from v3 |

## 8. First-use check for this build (once, about 5 minutes)

1. Load the pack (section 3), press **MENU** once and close it. **MENU → MODS**: all 12 mods are listed.
2. Movie mode, **XAVC S HD 24p**, Open Gate OFF. Record about 5 s: the red frame shows, then clears when you stop.
3. **MENU → MODS → Cinema HUD → Exposure Info: On**, then **Sony Info: Hide**. Close the menu. **Check:** only our
   readout after about a second; turn the shutter dial: our value follows.
4. Press **DISP** through the screens: no flash of Sony's screen. Record about 10 s: the timer counts each second.
5. **MENU → MODS → Cinema HUD → Sony Info: Show**, then **Exposure Info: Off**. Sony's screen is back.
6. Plug USB and fetch the logs (section 3). If any step looked wrong, stop there and fetch the logs.

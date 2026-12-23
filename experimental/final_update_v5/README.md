# A7 III MODS — Final build 2026-12-23c (v5)

Sony **ILCE-7M3 (A7 III), firmware 4.04 only**. Everything runs in RAM: nothing is written to the camera's flash or
settings. A **Full Cold Reset** (see below) always brings the camera back to stock.

**Private build: keep it local. Do not upload or push it anywhere.**

| File | SHA-256 |
|---|---|
| `MLV2.TAR` (409,600 B) | `03abe2cbae3dd8e9b42f07ebbee8a16cd2c7261ccb65d3e59472d71e2d5a956b` |
| `libJit.so` (17,116 B) | `97950f59e0c17d021b99cce8b795a115cf3bf855b044dfad254ad3963def292e` |

Built by `tools/cinema/build_ogrowtest_pack.py --final5` from `experimental/final_update_v4/` (unchanged). Compared with
v4 (the 2026-12-23b build you verified), **one mod changed**:
- **Open Gate 3:2 a15b → a15c** (`636dce7f…`): **Face Track 120p can stay ON** with Open Gate, in every mode,
  HD 120p included. Before, Open Gate refused to turn on while Face Track 120p was ON.

`MLV2.TAR` is byte for byte the test pack `experimental/opengate_f120` that you ran on 2026-12-23 (face boxes on
faces in 120p Open Gate, smooth 120p clip).

Every other mod is byte for byte the same as v4.

### What v4 changed (compared with v3)
- **Open Gate 3:2 a13u → a15b**: added **XAVC S HD 120p** and **switches mode by itself** when you change the
  Record Setting from Playback. The 4K and HD 24p / 30p / 60p tables are unit for unit the same as v3.
- **Cinema HUD → red-frame clean-up + HD Open Gate guides** (`2eda7b20…`): the red frame clears after recording, and
  Guide Area **Auto** also recognises **HD Open Gate** (24p / 30p / 60p / 120p), so guides and the grid follow LV
  Desqueeze Top / Centred / Off there too.


---

## 1. What's in the pack (12 mods)

| # | MODS menu name | What it does |
|---|---|---|
| 1 | **Pro 422 Advanced** | H.264 High 4:2:2 10-bit recording, selectable frame rates and bitrates |
| 2 | **Cinema HUD** | Red frame while recording, social / cinema guides, rule-of-thirds grid. **On at load** |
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
2. **Setup → USB Connection → Mass Storage**, Bluetooth Off. Use a USB data cable.

### macOS
From this folder (`mods_menu_custom_opengate/experimental/final_update_v5`):
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
Type `YES` when asked.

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

## 5. Known limits

- **Cinema HUD Blink:** with Blink on, the red frame blinks a few times, then stays on. Parked for a later fix.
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

## 6. Camera test status

| Feature | Status |
|---|---|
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
| Fn Tiles, False Color, 14 guides + grid, LV Desqueeze, S-Cinetone | camera-verified, unchanged bytes from v3 |

## 7. First-use check for this build (once, about 5 minutes)

New in this module: before writing, each Open Gate mode also checks the other modes' memory (now including 120p's)
for stock values. If a value differs, Open Gate refuses with `refused_not_stock` and changes nothing. The checks below
confirm every mode still turns on:

1. Load the pack, press MENU once and close it.
2. **XAVC S 4K 24p**, 6K OFF → Playback → Open Gate **ON** → leave Playback → record ~5 s.
3. **Playback → MENU → XAVC S HD 60p** → close the menu, wait 2 s → leave Playback → 3:2 picture → record ~5 s.
4. **Playback → MENU → XAVC S HD 120p** (Face Track 120p ON or OFF) → close the menu, wait 2 s → leave Playback → record
   ~5 s.
5. Playback → Open Gate **OFF**.
6. Plug USB and fetch the logs (section 3). If any step showed a squashed or broken picture, stop there and fetch the
   logs.

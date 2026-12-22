# A7 III MODS — Final build 2026-12-23

Sony **ILCE-7M3 (A7 III), firmware 4.04 only**. Everything runs in RAM: nothing is written to the camera's flash or
settings. A **Full Cold Reset** (see below) always brings the camera back to stock.

| File | SHA-256 |
|---|---|
| `MLV2.TAR` (399,360 B) | `a7eae8b672e75c056115e5915b3f58393a8337a3b2d5007f6bad145b0dc02bb5` |
| `libJit.so` (17,116 B) | `bbba4c27a9d9adb76c141e509e84120c3e1bcfba75d62977fb599ed9de9ccf6a` |

Built by `tools/cinema/build_ogrowtest_pack.py --final` from the 2026-12-22b final build (`experimental/final_update_v2/`,
unchanged): the only change is **Open Gate 3:2 a10 → a13u**. The same bytes as the Open Gate HD test pack
(`experimental/opengate_hd/`) that ran on the camera on 2026-12-23.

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
| 10 | **Open Gate 3:2** | Full-sensor 3:2 recording in XAVC S 4K 24p and **XAVC S HD 24p / 30p / 60p**, desqueezed live view, 3:2 file tag |
| 11 | **False Color** | Exposure false colour on the LCD, five palettes and a legend. Display only. **On at load** |
| 12 | **Fn Tiles** | Three shortcut tiles in the Fn menu in movie mode: False Color, Guides, Grid. **On at load** |

---

## 2. What's new

### Since the 2026-12-22 final build
- **Open Gate 3:2 in Full HD: XAVC S HD 24p, 30p and 60p.** The full 3:2 sensor picture in 1920 × 1080 files
  (tagged 1920 × 1280), on Sony's own HD recording modes.
- **No 6K needed for HD 24p any more.** With 6K 24p/30p OFF, HD 24p uses the same new HD mode. With 6K ON, HD 24p
  still goes through the 6K path as before.
- If you turn 6K ON while Open Gate HD is ON, the next Playback press stops the 3:2 tag and changes nothing
  (turn Open Gate OFF and ON again in Playback).
- Everything else is byte for byte the 2026-12-22 final build.

### Since the 2026-12-20 final build

#### New features
- **Fn Tiles (new mod).** In movie mode the Fn menu gets three tiles with their own icons:
  - **Drive Mode → False Color:** Off / Rec709 / S-Log3 / Atomos / Skin
  - **Flash Mode → Guides:** Off / 1:1 / 4:5 / 9:16 / 16:9+9:16 / 16:9+4:5 / 16:9+1:1 / 4:3 / 13:9 / 14:9 / 15:9 /
    1.66:1 / 1.85:1 / 2.35:1
  - **Wireless Flash → Grid:** Off / Thirds (shows together with any guide)

  In photo modes these Fn items stay Sony's own. No trip to the MODS menu needed: Fn Tiles, False Color and Cinema HUD
  turn on by themselves when the pack loads.
- **14 guides instead of 3.** Combined guides (16:9 with 9:16, 4:5 or 1:1) and Sony's cinema aspect markers (4:3 to
  2.35:1).
- **Rule-of-thirds grid** that works with any guide.
- **Open Gate live view desqueeze on the LCD.** The Open Gate picture is no longer squashed on the rear screen. New
  option **LV Desqueeze: Top | Centred | Off**:
  - **Top** (default): the picture sits at the top like in photo mode; shutter, aperture and ISO sit in the strip below.
  - **Centred**: thin black bars above and below.
  - **Off**: squeezed picture as before.

  A pick takes effect without turning Open Gate OFF and ON (update 2026-12-22b): picked with MENU opened from
  **Playback or a photo mode**, it shows as soon as you go back to movie; picked in **movie mode**, it is applied the
  next time you press **Playback**.
- **Open Gate power-cycle repair.** After a power switch OFF/ON, opening Playback once fixes the black bottom bar by
  itself (section 4).
- **S-Cinetone curve rebuilt** from Sony's published S-Cinetone graphs (Arri Curves → Curve → S-Cinetone). Highlights
  above 100 % reach the file. ARRI Classic is unchanged.

#### Improvements
- **Guides and grid follow the Open Gate picture:** squeezed, desqueezed centred or desqueezed top (Cinema HUD →
  Guide Area → Auto).
- **No blinking grid:** the thirds lines are drawn solid.
- **False Color switches quickly from the Fn tile** (it keeps asking the screen to redraw until the new palette shows).
  New **Off** choice in Palette.
- Guides drawn for the real 4:3 rear screen (the 16:9 picture is 640 × 360 from row 60).

#### Removed
- **Remove NTSC/PAL Banner.** After the pack loads the banner does not come back even with that mod OFF, and the
  banner at a cold start shows before any mod can load, so the mod did nothing you could see. Its slot went to Fn
  Tiles (the loader holds at most 12 mods). The source stays in `src/tv_nag/`.

---

## 3. Install

### Prepare the camera (every time you load the pack)
1. **Full Cold Reset** if you come from an older pack or ever saw `ERR 25`: power OFF, remove the battery, flip the
   power switch **ON for 5 seconds**, flip **OFF**, wait **10 seconds**, put the battery back, power ON.
2. **Setup → USB Connection → Mass Storage**, Bluetooth Off. Use a USB data cable.

### macOS (from the repository folder)
```bash
cd experimental/final_update_v3
../../.venv/bin/python run_a7m3_ram_test.py --check
sudo ../../.venv/bin/python run_a7m3_ram_test.py --run
```
`--check` must report the camera (`054C:0C02`) before you `--run`.

### After loading
1. Unplug USB. **Press MENU once, then close it.** The mods start at the first MENU opening; until then the Fn menu
   shows Sony's own tiles.
2. One-time Fn setup: **MENU → Camera Settings 2 → Function Menu Set**: make sure **Drive Mode**, **Flash Mode** and
   **Wireless Flash** each sit in a slot (Wireless Flash is not there by default; put it in place of e.g. Flash Comp.).
3. Movie mode → **Fn**: False Color, Guides and Grid tiles. Press the centre button on a tile to step through its
   choices.

### Logs (if something goes wrong)
Reconnect USB (Mass Storage), then:
```bash
sudo ../../.venv/bin/python run_a7m3_ram_test.py --fetch-logs
```

---

## 4. Open Gate 3:2

### Which recording settings work
| File Format / Record Setting | 6K 24p/30p | Open Gate |
|---|---|---|
| XAVC S 4K 24p | OFF | 4K 3:2 (3840 × 2160 file, tagged 3840 × 2560) |
| XAVC S HD 24p, 30p, 60p | OFF | HD 3:2 (1920 × 1080 file, tagged 1920 × 1280) |
| XAVC S HD 24p | ON | HD 3:2 through the 6K path |
| anything else (4K 30p, HD 120p, PAL…) | – | refused, nothing changed |

Open Gate picks the mode from the Record Setting **at the moment you turn it ON**. To change the Record Setting or
6K later: **Playback → Open Gate OFF**, change it, then **Open Gate ON** again.

### Turn it on
1. **MENU → File Format** and **Record Setting** from the table above (e.g. XAVC S 4K 24p 100M, or XAVC S HD 60p
   50M).
2. Set **6K 24p/30p** as in the table (OFF unless you want HD 24p through 6K). Pro 422 Advanced 4K 24p 200M works
   together with Open Gate.
3. Press **Playback** (or turn the dial to a photo mode).
4. **MENU → MODS → Open Gate 3:2 → ON**. Options: LV Desqueeze (Top / Centred / Off), 3/2 File Tag (On / Off).
   LV Desqueeze can be changed any time while Open Gate is ON: at once from Playback or a photo mode, otherwise at
   the next Playback press.
5. Half-press the shutter to leave Playback (or turn the dial back to Movie). Record.

Open Gate turns ON or OFF **only from Playback or a photo mode**, never in movie mode or while recording.

### Turn it off
Press **Playback** → **MENU → MODS → Open Gate 3:2 → OFF** → leave Playback.

### Fix the black bar at the bottom after power OFF/ON
**Why it happens:** the power switch OFF/ON is only standby, so the mods stay in RAM. But the camera puts a few sensor
values (7 in 4K, 6 in HD) back to stock at power-on while the rest of Open Gate stays, so the picture gets a **black strip at the
bottom**, sometimes with banding, and **it is recorded into the clip**.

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

### In your editor
The file holds **the full 3:2 sensor picture squeezed into 16:9**, tagged as 3:2: **3840 × 2160 → 3840 × 2560** (4K)
or **1920 × 1080 → 1920 × 1280** (HD). Apps that read the tag show the right shape. Otherwise stretch the height by
1.185:
- **Premiere Pro, 4K:** 3840 × 2560 sequence (square pixels, 23.976), clip **Scale Height 118.52**, Width 100
  (Uniform Scale off).
- **Premiere Pro, HD:** 1920 × 1280 sequence (square pixels, the clip's frame rate: 23.976, 29.97 or 59.94), clip
  **Scale Height 118.52**, Width 100 (Uniform Scale off).
- **Premiere frame errors** ("Error retrieving frame"): Settings → Media → untick **Enable hardware accelerated
  decoding**, then restart Premiere.

---

## 5. Known limits

- **Desqueeze is LCD only.** In the viewfinder and on HDMI the Open Gate picture stays squeezed.
- **Strip under the picture with LV Desqueeze Top:** the picture is 3:2 and the rear screen is 4:3, so 52 rows are
  left over (photo mode has the same strip).
- **False Color is LCD only.** The viewfinder and the recording stay normal.
- **Mods start at the first MENU opening** after loading.
- **6K 24p/30p** never with XAVC S 4K or Pro 422. With Open Gate, 6K is allowed only for HD 24p (Open Gate refuses
  4K and HD 30p / 60p while 6K is active).
- **In-camera playback** of Pro 422 (4:2:2 10-bit) clips glitches; the files are fine on a computer.
- The camera restarted once during testing (Guides tile pressed with Open Gate desqueeze, 2026-12-22 a17). It did
  not happen again in the next two runs with the same steps; if it happens, fetch the logs.

## 6. Camera test status

| Feature | Status |
|---|---|
| Fn Tiles (icons, picks, auto-on) | camera-verified |
| Cinema HUD 14 guides, grid, Open Gate geometry, no blinking | camera-verified |
| False Color v2.12 quick switching | camera-verified |
| Open Gate R726, 3:2 file tag, Pro 422 200M together | camera-verified |
| Open Gate HD 24p / 30p / 60p (6K OFF) | camera-verified by the owner (2026-12-23); 60p tripod squeeze 1.182 |
| Open Gate HD power-cycle repair at Playback | tested in the emulator; not yet seen on the camera |
| Open Gate power-cycle repair at Playback | camera-verified |
| Open Gate LV Desqueeze Top | camera-verified |
| LV Desqueeze changed from the menu (Top / Centred / Off, at once or at the next Playback) | camera-verified (2026-12-22b) |
| Open Gate OFF with LV Desqueeze Top (both changes put back) | the put-back is camera-verified (LV Desqueeze Off pick); the OFF switch itself with Top not yet seen |
| S-Cinetone curve | camera-verified (black, grey and the 109 % top not measured) |
| Other mods | unchanged bytes from the 2026-12-20 final build |

# A7 III MODS — Final build 2026-12-22b (Open Gate a10 hotfix)

Sony **ILCE-7M3 (A7 III), firmware 4.04 only**. This experimental pack is designed for RAM-only operation without flashing the camera firmware. A **Full Cold Reset** (see below) is the documented stock-recovery procedure; this does not guarantee safety or recovery. See the [main safety disclaimer](../../README.md#️-disclaimer--use-at-your-own-risk).

| File | SHA-256 |
|---|---|
| `MLV2.TAR` (389,120 B) | `86d2715f3efd6ccf465101c3d7dd47c860bbeb8d3ae8a3a7dc9e8297dec99e14` |
| `libJit.so` (17,116 B) | `909dea6a106f90506c5612eafa931643c4cfbfd15741c24311560832786fad30` |

Built by `tools/cinema/build_final_pack.py` from the 2026-12-20 final build (`experimental/final_update/`, unchanged).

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
| 10 | **Open Gate 3:2** | Full-sensor 3:2 recording in XAVC S 4K 24p, desqueezed live view, 3:2 file tag |
| 11 | **False Color** | Exposure false colour on the LCD, five palettes and a legend. Display only. **On at load** |
| 12 | **Fn Tiles** | Three shortcut tiles in the Fn menu in movie mode: False Color, Guides, Grid. **On at load** |

---

## 2. What's new since the 2026-12-20 final build

### New features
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

### Improvements
- **Guides and grid follow the Open Gate picture:** squeezed, desqueezed centred or desqueezed top (Cinema HUD →
  Guide Area → Auto).
- **No blinking grid:** the thirds lines are drawn solid.
- **False Color switches quickly from the Fn tile** (it keeps asking the screen to redraw until the new palette shows).
  New **Off** choice in Palette.
- Guides drawn for the real 4:3 rear screen (the 16:9 picture is 640 × 360 from row 60).

### Removed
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
cd experimental/final_update_v2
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

### Turn it on
1. **MENU → File Format: XAVC S 4K**, **Record Setting: 24p 100M** (Open Gate only works in 4K 24p).
2. Make sure **6K 24p/30p is OFF**. Pro 422 Advanced 4K 24p 200M works together with Open Gate.
3. Press **Playback** (or turn the dial to a photo mode).
4. **MENU → MODS → Open Gate 3:2 → ON**. Options: LV Desqueeze (Top / Centred / Off), 3/2 File Tag (On / Off).
   LV Desqueeze can be changed any time while Open Gate is ON: at once from Playback or a photo mode, otherwise at
   the next Playback press.
5. Half-press the shutter to leave Playback (or turn the dial back to Movie). Record.

Open Gate turns ON or OFF **only from Playback or a photo mode**, never in movie mode or while recording.

### Turn it off
Press **Playback** → **MENU → MODS → Open Gate 3:2 → OFF** → leave Playback.

### Fix the black bar at the bottom after power OFF/ON
**Why it happens:** the power switch OFF/ON is only standby, so the mods stay in RAM. But the camera puts 7 sensor
values back to stock at power-on while the rest of Open Gate stays, so the picture gets a **black strip at the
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
The file is **3840 × 2160 with the full 3:2 sensor picture squeezed into it**, tagged as 3:2 (display 3840 × 2560).
Apps that read the tag show the right shape. Otherwise:
- **Premiere Pro:** 3840 × 2560 sequence (square pixels, 23.976), clip **Scale Height 118.52**, Width 100 (Uniform
  Scale off).
- **Premiere frame errors** ("Error retrieving frame"): Settings → Media → untick **Enable hardware accelerated
  decoding**, then restart Premiere.

---

## 5. Known limits

- **Desqueeze is LCD only.** In the viewfinder and on HDMI the Open Gate picture stays squeezed.
- **Strip under the picture with LV Desqueeze Top:** the picture is 3:2 and the rear screen is 4:3, so 52 rows are
  left over (photo mode has the same strip).
- **False Color is LCD only.** The viewfinder and the recording stay normal.
- **Mods start at the first MENU opening** after loading.
- **6K 24p/30p** never with XAVC S 4K, Open Gate or Pro 422 (Open Gate refuses to turn on while 6K is active).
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
| Open Gate power-cycle repair at Playback | camera-verified |
| Open Gate LV Desqueeze Top | camera-verified |
| LV Desqueeze changed from the menu (Top / Centred / Off, at once or at the next Playback) | camera-verified (2026-12-22b) |
| Open Gate OFF with LV Desqueeze Top (both changes put back) | the put-back is camera-verified (LV Desqueeze Off pick); the OFF switch itself with Top not yet seen |
| S-Cinetone curve | camera-verified (black, grey and the 109 % top not measured) |
| Other mods | unchanged bytes from the 2026-12-20 final build |

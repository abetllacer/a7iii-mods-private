# Test pack: our own audio meter (Cinema HUD h14, 2026-12-24)

Private. Never pushed. This is test pack **hud_hdmi4k** with Cinema HUD h14.

## What's new

**Sony Info: Hide** hides Sony's own CH1 / CH2 audio meter along with Sony's other items. Cinema HUD now draws its own
meter instead, in our top bar, just left of PP.

You approved all three designs, so each one is a Hide option:

**MENU → MODS → Cinema HUD → Sony Info:** Show | **Hide: Segments** | **Hide: Lines** | **Hide: Butterfly**
(default **Show**).

- **Hide: Segments:** two rows of 15 small blocks, CH1 above CH2.
- **Hide: Lines:** two thin lines with a peak tick and a red end.
- **Hide: Butterfly:** one row. CH1 grows left from a grey centre tick, CH2 grows right. It is a bit narrower in the
  Open Gate Top layout, so it stays clear of the amber EV value.
- **Colours:** white, then amber for steps 12–13, red for steps 14–15. The loudest step of the moment (the peak) stays
  lit above the bar.
- **When it shows:** whenever Hide is on, in standby and while recording. Each Hide option still hides Sony's items
  exactly like h11's Hide did.
- **Show** = Sony's own meter, and nothing of ours.

### Where the values come from
The meter reads exactly what Sony's own meter reads (worked out offline from viewUnified2 4.04):
- Sony's two level values per channel (model `AUDIO_LEVEL_METER`);
- the 15 step limits Sony's meter loads from the camera's settings store (`Bkup_Read`, read-only);
- Sony's rule for the 15th step (built-in mic type).

So the same sound should light the same number of steps as Sony's meter did.

**Safety:**
- read-only calls to Sony's own functions;
- every part is checked against Sony's 4.04 bytes first. Any mismatch: no meter, and none of these calls;
- nothing is written to camera memory or settings.

**If the meter never moves:** Sony may only measure sound while its own audio settings are on. Keep **Audio Recording:
On** and **Audio Level Display: On** (step 2 below). We don't force anything.

| | hud_hdmi4k | this pack |
|---|---|---|
| Cinema HUD | `d307ef5b…` (h12) | `1077b651…` (h14) |
| `MLV2.TAR` | `964c0775…` | `5d54b59d…` (450560 B) |
| Launcher (PC side) | hud_hdmi4k's | the same, with this pack's checksums |

- **Also in this Cinema HUD:**
  - h13b's **Focus Frame** item (Stock | Yellow, default Stock; on camera it still stayed grey);
  - h12's **HDMI 4K Info+Face** (default Off).
- Every other mod is hud_hdmi4k's.
- **Emulator:** 105 Cinema HUD tests pass, 6 of them new for the meter: Sony's step rule, all three styles in all four
  layouts, Show / Off / bad parts read nothing, repaint timing, log limits.
- **Not camera-tested yet.**

## Camera steps (about 10 minutes)

### 1. Prepare: battery out first
1. **Full Cold Reset:**
   - power OFF and remove the battery;
   - flip the power switch **ON for 5 seconds**, then flip it **OFF**;
   - wait **10 seconds**, put the battery back, power ON.
2. Press **MENU**: there must be **no MODS tab**. If there is one, do step 1 again. Close the menu.
3. **MENU → Setup → USB Connection → Mass Storage.** Connect the USB data cable.

### 2. Load
```bash
cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/hud_audio
```
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
Type `YES`. The first lines must show `MLV2.TAR: 450560 B sha256=5d54b59d…`.
- `STOPPED, nothing uploaded`: an older pack is still running. Do step 1 again (battery out), then load again.
- `CAMERA REFUSED`: stop here and fetch the logs (step 4).

### 3. On the camera
Unplug USB. Mode dial to **Movie**. Open **MENU** once and close it (this starts the mods). Use the built-in mic (no
external mic plugged in).

**A. Settings**
1. **MENU → MODS → Open Gate 3:2: Off.** In **MODS → Cinema HUD**: **Exposure Info: On**, **Sony Info: Show**,
   **HDMI 4K Info+Face: Off**, **Focus Frame: Stock**.
2. **MENU → Camera Settings2 → Audio Recording → On.** Then **MENU → Camera Settings2 → Audio Level Display → On.**
   Close the menu.
3. **MENU → Camera Settings2 → File Format → XAVC S HD**, then **Record Setting → 24p 50M**. Close the menu.
4. **Sony's meter first:** talk at a normal voice about 30 cm from the camera, then clap once.
   - **Note:** how many of Sony's steps light when you talk, and whether a clap reaches the top (red).

**B. Hide: Segments**
5. **MENU → MODS → Cinema HUD → Sony Info → Hide: Segments.** Close the menu.
   - **Check:** Sony's items are gone, and our two rows of small blocks sit in the top bar, left of PP8.
6. Stay quiet for 3 s, then talk the same way as in step 4, then clap once.
   - **Check:** silence = all blocks dim? Talking: about as many steps as Sony showed? Clap: up to amber / red?
   - **Check:** do the blocks follow your voice smoothly, or lag or jump?
7. **Record about 10 s** (**MOVIE** … **MOVIE**) while talking.
   - **Check:** the meter keeps moving while recording; the red dot and timer count as before.

**C. Hide: Lines**
8. **MENU → MODS → Cinema HUD → Sony Info → Hide: Lines.** Close the menu. Quiet for 3 s, talk, clap.
   - **Check:** two thin lines that grow with your voice, with a small tick at the peak.

**D. Hide: Butterfly**
9. **MENU → MODS → Cinema HUD → Sony Info → Hide: Butterfly.** Close the menu. Quiet for 3 s, talk, clap.
   - **Check:** CH1 grows left, CH2 grows right, from the grey centre tick.
10. **Left / right check (stereo):** tap the camera body gently on the **left** side near the mic holes, then on the
    **right** side.
    - **Check:** does one side jump more than the other? Note which.

**E. Open Gate layouts** (Hide: Butterfly still on)
11. **Open Gate Top:** **Playback → MENU → MODS → Open Gate 3:2 → On** (LV Desqueeze **Top**) → close the menu →
    wait 2 s → press **Playback** to leave. Talk.
    - **Check:** the small meter sits in the row under the picture, between the amber EV value and PP8. Nothing
      overlaps?
12. **Hide: Segments** in this layout: **MENU → MODS → Cinema HUD → Sony Info → Hide: Segments.** Close the menu.
    Talk. **Check:** no overlap.
13. **Open Gate Centred:** **Playback → MENU → MODS → Open Gate 3:2 → LV Desqueeze → Centred** → close the menu →
    wait 2 s → leave Playback. Talk.
    - **Check:** the meter sits in the black band above the picture, right of the timer.
    - Then **Playback → MENU → MODS → Open Gate 3:2 → LV Desqueeze → Top**, then **Open Gate 3:2 → Off** → close the
      menu → wait 2 s → leave Playback.

**F. Sony's audio off** (to learn what happens)
14. **MENU → Camera Settings2 → Audio Recording → Off.** Close the menu. Talk.
    - **Check:** does our meter still move, or does it stay dim?
    - Then **Audio Recording → On** again.
15. **MENU → MODS → Cinema HUD → Sony Info → Show.** Close the menu.
    - **Check:** Sony's own meter is back right away, and ours is gone.

### 4. Fetch the logs
Plug USB back in (Mass Storage), then:
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
If the camera doesn't show up over USB:
- power switch OFF, wait 5 s, ON (the switch only, **not** the battery: a battery pull removes the mods and their
  logs);
- set Mass Storage again, then fetch again.

Then tell me:
- step 6: about the same as Sony's meter (step 4), or more / fewer steps; smooth or laggy;
- steps 8–9: Lines and Butterfly OK;
- step 10: which side jumped more;
- steps 11–13: any overlap in the Open Gate layouts;
- step 14: moving or dim with Audio Recording Off;
- which of the three designs you like best on the camera;
- anything odd (flicker, Sony items coming back, a restart).

**What I'll check in the logs:**
- `hud_am_fp 0000000f`: all three parts are Sony's 4.04 bytes;
- `hud_am_thr` × 15: Sony's step limits;
- `hud_am_rule`, `hud_am_mic`: Sony's show rule and mic type;
- `hud_am_s` / `hud_am_p`: the first raw values with sound;
- every 10 s, `hud_am_n` (reads / reads with values) and `hud_am_mx` / `hud_am_pmx` (loudest raw values);
- `hud_rh`: whether reason bit 4 (0x10, meter repaints) shows up while you talk.

If anything looks wrong: set **Sony Info: Show**. A Full Cold Reset brings everything back to stock. hud_hdmi4k,
hud_focus_b, hud_meter and v6 stay untouched.

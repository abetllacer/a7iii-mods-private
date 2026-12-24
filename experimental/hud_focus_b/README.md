# Test pack: Focus Frame colour, second try (Cinema HUD h13b, 2026-12-24)

Private. Never pushed. This is test pack **hud_hdmi4k** with Cinema HUD h13b. Same menu item as hud_focus:
**MODS → Cinema HUD → Focus Frame** (Stock | Yellow, default **Stock**).

## Why a second try

**hud_focus (h13) on the camera** (log `../hud_focus/camera_logs/20261224_160417`):
- `hud_ffc_on 0000000a` three times: all 28 colour values were written and read back as yellow;
- `hud_ffc_off 00000005` each time: Sony's grey went back;
- but the frame on screen stayed grey ("nope. still stock").

Your earlier stock photo shows the idle frame as four light corner marks, which matches the two corner pictures this
mod changes.

**Most likely cause:**
- h13 wrote through a cached view of the memory (Open Gate's way). Its readback only proved that the Linux side saw its
  own copy; the new values may never have reached the memory the camera core reads.
- Open Gate gets away with this because the camera core reads Open Gate's values seconds later, at a mode change.
- Film Sims 3D, whose changes show live, writes the same area of camera memory **straight to memory** (O_SYNC).

**What h13b changes:**
- writes straight to memory, like Film Sims 3D;
- only when `/sys/module/mmap/parameters/debug` reads `0`, the same check Open Gate does before using that route
  (`mmdbg=0` in all 224 Open Gate log lines so far). Otherwise it writes nothing and logs `hud_ffc_mmdbg`;
- a full memory barrier (dsb) after the writes, then the readback comes from memory itself;
- `hud_ffc_off` now also shows whether the yellow was still in memory just before Stock put the grey back.

Everything else is h13: same 28 values, same stock check of both whole tables, readback, rollback, and Stock /
Cinema HUD OFF put back only this mod's yellow.

**If this isn't the cause:** the other possibility is that the camera draws the frame picture once and keeps reusing
it. Part C below goes through actions that make it draw the frame again, so this one test tells us which.

| | hud_focus | this pack |
|---|---|---|
| Cinema HUD | `338e8537…` (h13) | `727f5513…` (h13b) |
| `MLV2.TAR` | `aee55da9…` | `cdaf23dc…` (440320 B) |
| Launcher (PC side) | hud_hdmi4k's | the same, with this pack's checksums |

Every other mod is hud_hdmi4k's. Emulator: 99 Cinema HUD tests pass (10 Focus Frame, 1 new: the `mmap.debug` check).
**Camera test 2026-12-24 (log `camera_logs/20261224_161727`, not in git): still grey.** Owner: "still stock grey".
Log: `hud_ffc_on 0000000a` (O_SYNC write and readback from memory OK), no refusal; no Stock step, so no
`hud_ffc_off` line. The write route was not the problem. See `docs/FOCUS_FRAME_COLOR_RESEARCH.md`.

## Camera steps (about 10 minutes)

### 1. Prepare: battery out first
The battery pull matters this time: it clears anything the first try may have left in the Linux side's cached copy.
1. **Full Cold Reset:**
   - power OFF and remove the battery;
   - flip the power switch **ON for 5 seconds**, then flip it **OFF**;
   - wait **10 seconds**, put the battery back, power ON.
2. Press **MENU**: there must be **no MODS tab**. If there is one, do step 1 again. Close the menu.
3. **MENU → Setup → USB Connection → Mass Storage.** Connect the USB data cable.

### 2. Load
```bash
cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/hud_focus_b
```
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
Type `YES`. The first lines must show `MLV2.TAR: 440320 B sha256=cdaf23dc…`.
- `STOPPED, nothing uploaded`: an older pack is still running. Do step 1 again (battery out), then load again.
- `CAMERA REFUSED`: stop here and fetch the logs (step 4).

### 3. On the camera
Unplug USB. Mode dial to **Movie**. Open **MENU** once and close it (this starts the mods).

**A. Settings**
1. **MENU → MODS → Open Gate 3:2: Off.** In **MODS → Cinema HUD**: **Sony Info: Show**, **HDMI 4K Info+Face: Off**.
2. **MENU → Camera Settings 1 → Focus Mode → Continuous AF.**
3. **MENU → Camera Settings 1 → Focus Area → Flexible Spot → M.** Close the menu.

**B. Yellow**
4. **MENU → MODS → Cinema HUD → Focus Frame → Yellow.** Close the menu. Wait **5 seconds** and look at the frame.
   - **Yellow:** good. Go on with step 5, then go to **D**.
   - **Still grey:** go to **C**.
5. Move the frame with the **multi-selector** (joystick). Expect orange while moving, then yellow again.

**C. Only if it is still grey.** Do these in order. After each one, look at the frame, and **stop at the first one
that makes it yellow** (note which one):
6. Move the frame with the multi-selector (left, then right).
7. **MENU → Camera Settings 1 → Focus Area → Zone**, close the menu; then set **Flexible Spot → M** again.
8. Press **Playback**, then press the shutter button halfway to go back to the live view.
9. Mode dial to **P**, wait 2 seconds, back to **Movie**.
10. Look into the **EVF**, then back to the LCD.
11. Power switch **OFF**, wait **5 seconds**, **ON** (the switch only, battery stays in: the mods stay loaded). Open
    **MENU** once and close it.

**D. Checks** (only once the frame is yellow)
12. Look into the **EVF**: yellow there too?
13. Press **REC**, record about **5 s**, press **REC** again. Yellow while recording?
14. Mode dial to **P**, half-press the shutter on something close: **green** when in focus, then yellow again? Back
    to **Movie**.

**E. Putting Sony's grey back** (do this whatever happened above)
15. **MENU → MODS → Cinema HUD → Focus Frame → Stock.** Close the menu. Grey again?
16. **Focus Frame → Yellow** again. Close the menu. Yellow?
17. **MENU → MODS → Cinema HUD: Off.** Close the menu. Grey?
18. **MENU → MODS → Cinema HUD: On.** Close the menu. Yellow again (the menu still says Yellow)?
19. **Focus Frame → Stock.** Close the menu.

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
- step 4: yellow within 5 s, or still grey;
- if grey: which step of 6–11 first made it yellow (or none);
- steps 12–14: EVF, recording, green in focus;
- steps 15–18: grey / yellow as expected;
- anything odd (frame missing, wrong colours, flicker, a restart).

**What I'll check in the logs:**
- `hud_ffc_on 0000000a`, and `hud_ffc_off 00000a05` (yellow still in memory just before Stock, then both back to
  Sony's); `hud_ffc_off 00000505` would mean something put the grey back before we did;
- none of `hud_ffc_mmdbg`, `hud_ffc_fw`, `hud_ffc_bad`, `hud_ffc_other`, `hud_ffc_rollback`, `hud_ffc_map`,
  `hud_ffc_open` or `hud_ffc_left`.

If anything looks wrong: set **Focus Frame: Stock**. A Full Cold Reset brings everything back to stock. hud_focus,
hud_hdmi4k, hud_meter and v6 stay untouched.

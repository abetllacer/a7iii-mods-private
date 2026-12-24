# Test pack: Focus Frame colour in Cinema HUD (h13, 2026-12-24)

Private. Never pushed. This is test pack **hud_hdmi4k** with one change in Cinema HUD: an 8th menu item,
**MODS → Cinema HUD → Focus Frame** (Stock | Yellow, default **Stock**). Eight items is the loader's maximum.

**What Yellow does:** Sony's own grey/white **focus area frame** (the idle one, before or between focusing) is drawn
yellow instead. Its black outline stays. Sony's other frames stay Sony's: **orange** while you move the frame, **green**
when in focus, face and tracking frames.

**How:** av-cam (the camera's real-time side) draws that frame from two small tables in its RAM (a thick and a thin
version) and reads their colour every time it draws. Yellow changes 28 colour values in those two tables. It's data,
not code and not a hardware register, so it should change at once: no power switch cycle. Since av-cam draws the frame
for the LCD, the EVF and probably HDMI too, it should be yellow on all three (HDMI not checked yet).

**Rules it follows** (same write route as Open Gate):
- the four av-cam code spots that point at the tables must hold the 4.04 bytes (read only); otherwise nothing is
  opened for writing (`hud_ffc_fw`);
- every byte of both tables must be Sony's own before the first write; anything else → nothing written
  (`hud_ffc_bad`); yellow that this mod did not put there is left alone (`hud_ffc_other`);
- every value is read back; a mismatch puts Sony's grey back (`hud_ffc_rollback`);
- **Stock**, or **Cinema HUD: Off**, puts Sony's grey back, only where this mod put yellow.
- No byte is shared with any other mod or any Open Gate mode, and not even the same memory page
  (`tools/opengate/og_footprints.py`).

| | hud_hdmi4k | this pack |
|---|---|---|
| Cinema HUD | `d307ef5b…` (h12) | `338e8537…` (h13) |
| `MLV2.TAR` | `964c0775…` | `aee55da9…` (440320 B) |
| Launcher (PC side) | quiet-USB fix | the same, with this pack's checksums |

Every other mod is hud_hdmi4k's. Emulator, run on the real 4.04 av-cam bytes: 98 Cinema HUD tests pass, 9 of them new:
- menu item, default Stock;
- Stock never opens the page;
- Yellow changes exactly the 28 grey values;
- Stock and Cinema HUD OFF give back Sony's page byte for byte;
- changed tables → nothing written;
- someone else's yellow is left alone;
- a changed code spot → the page is never opened;
- a refused map → nothing written;
- a failed readback → rollback.

**Camera test 2026-12-24 (log `camera_logs/20261224_160417`, not in git): the frame stayed grey.** Owner: "nope.
still stock". The log shows `hud_ffc_on 0000000a` three times (all 28 values written and read back as yellow) and
`hud_ffc_off 00000005` each time; no refusal, no rollback. The write reached memory as the Linux side sees it, but
the camera core didn't draw yellow. Likely cause: the cached /dev/mem view (see `../hud_focus_b/README.md`). Next
try: **hud_focus_b** (h13b, O_SYNC write).

## Camera steps (about 10 minutes)

### 1. Prepare
1. **Full Cold Reset:**
   - power OFF and remove the battery;
   - flip the power switch **ON for 5 seconds**, then flip it **OFF**;
   - wait **10 seconds**, put the battery back, power ON.
2. Press **MENU**: there must be **no MODS tab**. If there is one, do step 1 again. Close the menu.
3. **MENU → Setup → USB Connection → Mass Storage.** Connect the USB data cable.

### 2. Load
```bash
cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/hud_focus
```
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
Type `YES`. The first lines must show `MLV2.TAR: 440320 B sha256=aee55da9…`.
- `STOPPED, nothing uploaded`: an older pack is still running. Do step 1 again (battery out), then load again.
- `CAMERA REFUSED`: stop here and fetch the logs (step 4).

### 3. On the camera
Unplug USB. Mode dial to **Movie**. Open **MENU** once and close it (this starts the mods).

**A. Settings**
1. **MENU → MODS → Open Gate 3:2: Off** for this test. In **MODS → Cinema HUD**: **Sony Info: Show**,
   **HDMI 4K Info+Face: Off**.
2. **MENU → Camera Settings 1 → Focus Mode → Continuous AF.**
3. **MENU → Camera Settings 1 → Focus Area → Flexible Spot → M.** Close the menu.

**B. Stock first**
4. Look at the focus area frame on the LCD. Note its colour (Sony's is light grey/white).

**C. Yellow**
5. **MENU → MODS → Cinema HUD → Focus Frame → Yellow.** Close the menu.
   - Expect: the frame is now **yellow** with a thin black edge.
   - If it's still grey, move the frame once (step 6) and look again.
6. Move the frame: press the **multi-selector** (joystick) left/right/up/down.
   - Expect: **orange** while you move it (Sony's), then **yellow** again when you stop.
7. Look into the **EVF**: is the frame yellow there too?
8. Press **REC**, record about **5 s**, press **REC** again. Is the frame yellow while recording?

**D. Other focus areas** (for each one: yellow, grey, or no idle frame shown)
9. **MENU → Camera Settings 1 → Focus Area**, then in turn:
   - **Flexible Spot → S**, then **Flexible Spot → L**;
   - **Expand Flexible Spot**;
   - **Center**;
   - **Zone**.
10. Set **Flexible Spot → M** again.

**E. In focus stays green** (stills)
11. Mode dial to **P** (photo). Half-press the shutter button on something close.
    - Expect: **green** when in focus (Sony's), **yellow** again when you let go.
12. Mode dial back to **Movie**.

**F. Putting Sony's grey back**
13. **MENU → MODS → Cinema HUD → Focus Frame → Stock.** Close the menu. Expect: grey again.
14. **Focus Frame → Yellow** again. Close the menu. Expect: yellow.
15. **MENU → MODS → Cinema HUD: Off.** Close the menu. Expect: grey (Cinema HUD's other drawing is gone too).
16. **MENU → MODS → Cinema HUD: On.** Close the menu. Expect: yellow again (the menu still says Yellow).
17. **Focus Frame → Stock.** Close the menu.

**G. Optional: HDMI monitor**
If you have the monitor at hand:
- set **Focus Frame → Yellow**;
- **MENU → Setup → HDMI Settings → HDMI Info. Display → On**;
- plug in HDMI and note the frame colour on the monitor;
- unplug HDMI, set **Focus Frame → Stock**.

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
- step 5: yellow at once, or only after moving the frame;
- steps 6–8: orange while moving, then yellow; EVF yellow yes/no; yellow while recording yes/no;
- steps 9–10: which focus areas showed a yellow frame;
- step 11: green when in focus yes/no;
- steps 13–17: grey / yellow as expected yes/no;
- HDMI (if tried): the frame's colour on the monitor;
- anything odd (frame missing, wrong colours, flicker, a restart).

**What I'll check in the logs:**
- `hud_ffc_on 0000000a` (both tables yellow) and `hud_ffc_off 00000005` (both back to Sony's);
- none of `hud_ffc_fw`, `hud_ffc_bad`, `hud_ffc_other`, `hud_ffc_rollback`, `hud_ffc_map`, `hud_ffc_open` or
  `hud_ffc_left`;
- the `hud_on` line: its top digit is the Focus Frame setting.

If anything looks wrong: set **Focus Frame: Stock**. A Full Cold Reset brings everything back to stock. hud_hdmi4k,
hud_meter and v6 stay untouched.

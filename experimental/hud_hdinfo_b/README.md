# Test pack hud_hdinfo_b: Both Screens fix (Cinema HUD h17b, 2026-12-24)

PRIVATE TEST PACK. Never push. 12 mods = test pack `hud_audio` with `CinemaHUD.mod` 1077b651 → **a3ec8e83** (h17b =
h17 Both Screens with the re-send fix, test build only). Everything else, and the launcher, are hud_audio's own bytes.

## What the first run showed (hud_hdinfo, log 20261224_200835)

- **Both screens worked:** camera screen on, Sony's info on the monitor (`hud_ds_send 1` → `hud_ds_ok`, 3.5 s after
  plugging in).
- **After DISP the info never came back.** Sony turns the monitor's info off by itself about 1.5 s after each DISP
  press. h17 asked again 2 s later, but you were still pressing DISP: the next press turned it off again before
  Cinema HUD saw it on. h17 counted that as "the request didn't work" (`hud_ds_fail`) and, by design, stopped asking
  until HDMI or a setting changed.
- The info sits in a **4:3 box** over the full 16:9 picture. Sony seems to draw one set of info for both screens, the
  camera screen's layout. h17b doesn't change that (see the end).

## What h17b changes

- Cinema HUD asks again whenever Sony has turned the monitor's info off: once it has read off for 1 s and Sony's
  screen has been still for 2 s. Sony's screen counts as changing on each DISP press, menu, recording start/stop and
  HDMI / Info / screen change. So after DISP the info should come back about 1–2 s after Sony removes it.
- A request undone by another DISP press or menu is logged `hud_ds_skip`, not counted as a fail.
- Guards:
  - at least 3 s between requests, at most 200 per HDMI connection;
  - a real fail (the info never comes on and nothing on Sony's screen changed) pauses 30 s, and 3 in a row stop it;
  - Sony turning the info off 3 times with no screen change pauses 30 s, and 3 such pauses stop it;
  - "stopped" lasts until HDMI, HDMI Info. Display, the camera screen or the option changes.
- Still no code patch, no `/dev/mem`, no backup (settings) write: only Sony's own display request. RAM only.
- 134 emulator tests pass on all four builds (11 Both Screens tests, 3 of them new: DISP resets, a reset undone by more
  DISP presses, a burst of presses, resets with no screen change). Not camera-tested.

**Change the HDMI 4K Info+Face option only with HDMI unplugged and not recording.** Its "On" value patches Sony code (the
4K patches), and stepping through the values can pass through On.

## Camera steps (about 10 minutes)

Start with the **HDMI cable unplugged**. Keep your other HDMI settings (HDMI Resolution 1080p, 24p/60p Output 60p, TC
Output, REC Control and CTRL FOR HDMI as they are).

### 1. Prepare: battery out first
1. **Full Cold Reset:**
   - power OFF and remove the battery;
   - flip the power switch **ON for 5 seconds**, then flip it **OFF**;
   - wait **10 seconds**, put the battery back, power ON.
2. Press **MENU**: there must be **no MODS tab**. If there is one, do step 1 again. Close the menu.
3. **MENU → Setup → USB Connection → Mass Storage.** Connect the USB data cable.

### 2. Load
```bash
cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/hud_hdinfo_b
```
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
Type `YES`. The first lines must show `MLV2.TAR: 450560 B sha256=f745e5c1…`.
- `STOPPED, nothing uploaded`: an older pack is still running. Do step 1 again (battery out), then load again.
- `CAMERA REFUSED`: stop here and fetch the logs (step 4).

### 3. On the camera
Unplug USB. Mode dial to **Movie**. Open **MENU** once and close it (this starts the mods).

**A. Settings (HDMI still unplugged)**
1. **MENU → Camera Settings 2 → File Format → XAVC S HD**, **Record Setting → 24p 50M**. Open Gate and Pro 422
   Advanced **Off**.
2. **MENU → Setup → HDMI Settings → HDMI Info. Display → Off.**
3. **MENU → MODS → Cinema HUD:** Sony Info **Show**, Exposure Info **Off**, HDMI 4K Info+Face **Both Screens**. Close
   the menu.

**B. Both screens and DISP**
4. Plug HDMI in. Wait **10 s**. Note: camera screen on? Sony's info on the monitor?
5. Press **DISP** (top of the control wheel) **once**. Wait **5 s**. Note: does the monitor's info go away and come back
   within about 3 s?
6. Repeat step 5 until you're back on your normal screen (each press, then 5 s). Note any screen where the monitor's
   info doesn't come back.
7. Press **DISP** quickly **3 times** in a row, then cycle to your normal screen and wait **5 s**. Info back?
8. Open **MENU**, close it, wait **10 s**. Info back on the monitor?

**C. Recording**
9. Press **MOVIE**, record **15 s**, stop. Note: info on the monitor while recording? After you stop, still there (or
   back within about 3 s)?

**D. Our own UI on the monitor? (new question)**
10. **MENU → MODS → Cinema HUD → Exposure Info → On**, **Sony Info → Hide.** Close the menu, wait **10 s**. Note what
    the monitor shows: our strip (shutter, F, ISO, EV scale), Sony's info, both, or neither? A photo helps.
11. Set **Exposure Info Off** and **Sony Info Show** again.

**E. Back to normal**
12. Unplug HDMI. **MENU → MODS → Cinema HUD → HDMI 4K Info+Face → Off.** Set HDMI Info. Display back as you like.

### 4. Fetch the logs
**MENU → Setup → USB Connection → Mass Storage**, connect USB, then:
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```

Send back: your notes for steps 4–10, a photo of the monitor at step 10 if you can, and the logs.

If anything looks wrong: unplug HDMI and set **HDMI 4K Info+Face: Off**. A battery pull brings everything back to
stock.

## Log lines (Cinema HUD log)

- `hud_ds_fp 0000071f`: all parts match (else nothing is ever sent).
- `hud_ds_st <line-out << 24 | camera screen << 16 | Info << 8 | Bkup 0x01070b63>` on change; Both Screens needs
  `04010001`.
- `hud_ds_ly <info layer << 8 | 4K Output Sel.>` on change: `00000000` = off, `00000100` = on.
- `hud_ds_send <n>`; then `hud_ds_ok` (seen on), `hud_ds_skip` (Sony's screen changed meanwhile), or `hud_ds_fail
  <fails in a row>`; `hud_ds_flap <pauses>`, `hud_ds_stop`, `hud_ds_max`, `hud_ds_undo 1/0`.
- `hud_si_t` changes mark DISP presses and menus (Sony Info's tracked items).

## The 4:3 box

In this mode Sony seems to draw one set of info for both screens, laid out for the camera screen, so the monitor gets
it in a 4:3 box over the 16:9 picture. Sony's own 16:9 monitor layout is the one it uses with HDMI Info. Display On
(monitor only). The Sony functions that switch between those layouts also write settings (backup), which our rules
don't allow. A 16:9 info layout in Both Screens would need a route that doesn't write settings. That's not researched
yet.

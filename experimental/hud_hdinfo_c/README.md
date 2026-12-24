# Test pack hud_hdinfo_c: faster Both Screens + see-through Exposure Info (Cinema HUD h17c + h18, 2026-12-24)

PRIVATE TEST PACK. Never push. 12 mods = test pack `hud_audio` with `CinemaHUD.mod` 1077b651 → **cd269820** (h17c + h18,
test build only). Everything else, and the launcher, are hud_audio's own bytes.

## What the last run showed (hud_hdinfo_b, log 20261224_203036)

- **The fix worked:** after every DISP press and menu the monitor's info came back. No fails, no stops.
- **But slowly:** about 4–5 s after each DISP press. Sony removes the info by itself about 1.1–1.5 s after DISP; then
  h17b waited for its 0.5 s check, 2 s of a still screen, 1 s more of "info off" and 3 s between requests.
- **Nothing while recording:** Sony removes the info 1.3–2.7 s after REC starts, and h17b never asked during a
  recording, so it only came back after you stopped.
- **Our own UI shows on the monitor** (your photos at step 10), but with our black bars over the 16:9 picture.

## What changes

**h17c, Both Screens faster and during recording**
- Cinema HUD now checks the monitor's info every 0.15 s while it waits, asks 0.3 s after Sony removes it, once Sony's
  screen has been still for 0.5 s, at most once a second. Expected: info back about 0.5 s after Sony removes it, so
  roughly 1.5–2 s after a DISP press (Sony's own delay is the rest).
- **Also while recording.** It's the same request Sony itself sends when you unplug HDMI. klauckter's camera-tested 4K
  patch makes Sony send it at REC start too.
- Same guards as before: a real fail pauses 30 s and 3 in a row stop it; Sony removing the info 3 times with no screen
  change pauses 30 s and 3 such pauses stop it; at most 200 requests per HDMI connection.

**h18, Exposure Info see-through**
- With **Sony Info: Hide** there is no black strip and no black top band any more. Every letter, line and icon is drawn
  on its own thin black edge, like Sony's own info, and the audio meter sits on a small dark backing. On the camera
  screen those rows are the black letterbox anyway, so it should look the same as before. On the monitor it now
  floats over the picture.
- With **Sony Info: Show** the black strip and band stay. Sony's own icons sit in those rows and would show through our
  text without them.
- It draws more rectangles than before (about 840 with the audio meter, was about 555). The log's `hud_exp_cost` line
  tells us how long a draw takes on the camera.

Still no code patch, no `/dev/mem`, no backup (settings) write. RAM only. 136 emulator tests pass on all four builds.
Not camera-tested.

**Change the HDMI 4K Info+Face option only with HDMI unplugged and not recording.** Its "On" value patches Sony code (the
4K patches), and stepping through the values can pass through On.

## Camera steps (about 10 minutes)

Start with the **HDMI cable unplugged**. Keep your other HDMI settings as they are.

### 1. Prepare: battery out first
1. **Full Cold Reset:**
   - power OFF and remove the battery;
   - flip the power switch **ON for 5 seconds**, then flip it **OFF**;
   - wait **10 seconds**, put the battery back, power ON.
2. Press **MENU**: there must be **no MODS tab**. If there is one, do step 1 again. Close the menu.
3. **MENU → Setup → USB Connection → Mass Storage.** Connect the USB data cable.

### 2. Load
```bash
cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/hud_hdinfo_c
```
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
Type `YES`. The first lines must show `MLV2.TAR: 450560 B sha256=9aa61586…`.
- `STOPPED, nothing uploaded`: an older pack is still running. Do step 1 again (battery out), then load again.
- `CAMERA REFUSED`: stop here and fetch the logs (step 4).

### 3. On the camera
Unplug USB. Mode dial to **Movie**. Open **MENU** once and close it (this starts the mods).

**A. Settings (HDMI still unplugged)**
1. **MENU → Camera Settings 2 → File Format → XAVC S HD**, **Record Setting → 24p 50M**. Open Gate and Pro 422
   Advanced **Off**.
2. **MENU → Setup → HDMI Settings → HDMI Info. Display → Off.**
3. **MENU → MODS → Cinema HUD:** Exposure Info **On**, Sony Info **Hide: Segments**, HDMI 4K Info+Face **Both
   Screens**. Close the menu.
4. On the **camera screen**: does our UI look the same as before (top bar, strip with shutter / F / EV scale / ISO / WB,
   audio meter)? Anything new or odd around the letters?

**B. Both screens**
5. Plug HDMI in. Wait **5 s**. Note: camera screen on? Our UI on the monitor **without black bars**, letters readable
   over the picture? A photo of the monitor helps.
6. Turn the **rear dial** (shutter) a few clicks and the **front dial** (aperture). On both screens: do the values
   change cleanly, or do you see doubled / smeared digits, even for a moment?

**C. DISP**
7. Press **DISP** once. Count roughly how long until our UI is back on the monitor (expected 1.5–2 s; was 4–5 s).
8. Repeat step 7 until you're back on your normal screen. Note any press where it doesn't come back.

**D. Recording**
9. Press **MOVIE**, record **20 s**, watch the monitor. Note: does our UI come back on the monitor **while recording**
   (Sony removes it 1–3 s after REC starts)? Does the red dot and timer count on the monitor? Stop. Still there after?

**E. Menu**
10. Open **MENU**, close it. Count roughly how long until our UI is back on the monitor.

**F. Show**
11. **MENU → MODS → Cinema HUD → Sony Info → Show.** Close the menu. Expected: the black strip and band are back (Sony's
    own icons are there too). Note what the monitor shows.

**G. Back to normal**
12. Unplug HDMI. **MENU → MODS → Cinema HUD → HDMI 4K Info+Face → Off.** Set Sony Info and HDMI Info. Display as you
    like.

### 4. Fetch the logs
**MENU → Setup → USB Connection → Mass Storage**, connect USB, then:
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```

Send back: your notes for steps 4–11, a photo of the monitor at steps 5 and 9 if you can, and the logs.

If anything looks wrong: unplug HDMI and set **HDMI 4K Info+Face: Off**. A battery pull brings everything back to
stock.

## Log lines (Cinema HUD log)

- `hud_ds_fp 0000071f`: all parts match (else nothing is ever sent).
- `hud_ds_st <line-out << 24 | camera screen << 16 | Info << 8 | Bkup 0x01070b63>` on change; Both Screens needs
  `04010001`.
- `hud_ds_ly <info layer << 8 | 4K Output Sel.>` on change: `00000000` = off, `00000100` = on.
- `hud_ds_send <n>`; then `hud_ds_ok` (seen on), `hud_ds_skip` (Sony's screen changed meanwhile), or `hud_ds_fail
  <fails in a row>`; `hud_ds_flap <pauses>`, `hud_ds_stop`, `hud_ds_max`, `hud_ds_undo 1/0`.
- `hud_ds_t <ms>` before each of those: the time from Sony's `hud_ds_ly 00000000` to our `hud_ds_send` is the delay.
- `hud_exp_cost <rectangles << 16 | slowest draw ms << 8 | draws>` per log window: the see-through draw cost.
- `hud_rh` / reason bit 5 (0x20) in the render hook's reasons: the quick steps while Both Screens waits.

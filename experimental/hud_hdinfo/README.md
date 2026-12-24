# Test pack hud_hdinfo: Both Screens (Cinema HUD h17, 2026-12-24)

PRIVATE TEST PACK. Never push. 12 mods = test pack `hud_audio` with `CinemaHUD.mod` 1077b651 → **c1702b9b** (h17 =
h14 + the h15b display probe + Both Screens, test build only). Everything else, and the launcher, are hud_audio's own
bytes. `MLV2.TAR` 450560 B, sha256 `0b4b69f9259f8290…`.

## What it does

Goal (owner): in **1080p** with an HDMI monitor, keep the **camera screen on** and show **Sony's info on the monitor**.

What Sony does (docs/HDMI_4K_OVERLAY_RESEARCH.md):
- HDMI Info. Display **On**: HDMI only, the camera screen goes black.
- HDMI Info. Display **Off**: camera screen + HDMI, and Sony sends "HDMI info layer off" ({0x12006010: 0}), so the
  monitor shows the picture only.
- The h16 run proved 0x12006010 is that HDMI info layer. klauckter's camera-tested 4K patch sends "info layer on" ({1})
  in the Info Off mode instead, which gives both screens in 4K (owner-verified, 2026-12-24).

Both Screens does the same in any format **without a code patch**: new third value of **MODS → Cinema HUD → HDMI 4K
Info+Face → Both Screens** (it leaves the HDMI 4K patches off). While all of these hold:
- HDMI connected (Sony's line-out type = 4);
- HDMI Info. Display **Off**, plus Sony's own send condition (Bkup 0x01070b63 = 1) and 4K Output Sel. normal (as
  klauckter's patch checks);
- Sony has the camera screen on and the HDMI info layer off for 2 s;
- not recording;

Cinema HUD calls Sony's own helper once: the same "info layer on" request Sony itself sends when HDMI is unplugged.
- Judged 3 s later: `hud_ds_ok` (layer on) or `hud_ds_fail`. After a fail: no more requests until HDMI or a setting
  changes (no blind retries).
- Sony turns the layer off again about 5 s after each menu closes; Cinema HUD then asks again after 2 s. At most 40
  requests per HDMI connection, at least 3 s apart.
- Undo (option set away from Both Screens, or Cinema HUD OFF): Sony's own "info layer off" request, only if ours is
  still in place.

## How safe is it

- No `/dev/mem`, no code patch, no backup (settings) write. Two of Sony's own display requests, through Sony's own
  code, queued on Sony's event queue. RAM only: a battery pull removes everything.
- Fail closed: both Sony helpers (80 bytes each), three literals, the display model name, the Bkup_Read stub and the
  model reader must hold the 4.04 bytes (`hud_ds_fp 0000071f`), else it never sends.
- **Change the HDMI 4K Info+Face option only with HDMI unplugged and not recording.** Its "On" value patches Sony code
  (the 4K patches), and stepping through the values can pass through On.
- 131 emulator tests pass on all four builds (normal, probe, Keep Screen, Both Screens; 8 new Both Screens tests). The
  normal, probe and Keep Screen builds are byte-identical to before. **Not camera-tested.**

## Camera steps (about 10 minutes)

Start with the **HDMI cable unplugged**. Don't change your other HDMI settings (HDMI Resolution 1080p, 24p/60p Output
60p, TC Output, REC Control and CTRL FOR HDMI stay as they are).

### 1. Prepare: battery out first
1. **Full Cold Reset:**
   - power OFF and remove the battery;
   - flip the power switch **ON for 5 seconds**, then flip it **OFF**;
   - wait **10 seconds**, put the battery back, power ON.
2. Press **MENU**: there must be **no MODS tab**. If there is one, do step 1 again. Close the menu.
3. **MENU → Setup → USB Connection → Mass Storage.** Connect the USB data cable.

### 2. Load
```bash
cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/hud_hdinfo
```
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
Type `YES`. The first lines must show `MLV2.TAR: 450560 B sha256=0b4b69f9…`.
- `STOPPED, nothing uploaded`: an older pack is still running. Do step 1 again (battery out), then load again.
- `CAMERA REFUSED`: stop here and fetch the logs (step 4).

### 3. On the camera
Unplug USB. Mode dial to **Movie**. Open **MENU** once and close it (this starts the mods).

**A. Settings (HDMI still unplugged)**
1. **MENU → Camera Settings 2 → File Format → XAVC S HD**, **Record Setting → 24p 50M**. Open Gate and Pro 422
   Advanced **Off**.
2. **MENU → Setup → HDMI Settings → HDMI Info. Display → Off.**
3. **MENU → MODS → Cinema HUD:** Sony Info **Show**, Exposure Info **Off**, HDMI 4K Info+Face **Off**. Close the menu.

**B. Stock with Info Off**
4. Plug HDMI in. Wait **10 s**. Note: camera screen on? Monitor: picture only, or with Sony's info?
5. Unplug HDMI. Wait 5 s.

**C. Both Screens**
6. **MENU → MODS → Cinema HUD → HDMI 4K Info+Face → Both Screens.** Close the menu.
7. Plug HDMI in. Wait **10 s**. Note:
   - camera screen on, with its normal info?
   - monitor shows Sony's info? Full width, or in a smaller 4:3 box?
8. Open **MENU** and close it again. Wait **10 s**. Note: does the monitor's info go away for a few seconds and come back?
9. Press **DISP** a few times on the camera, then back to your normal screen. Note anything odd on either screen.
10. Press **MOVIE**, record **15 s**, stop. Note: both screens during recording? Info on the monitor while recording?

**D. Back to normal**
11. Unplug HDMI. **MENU → MODS → Cinema HUD → HDMI 4K Info+Face → Off.** Set HDMI Info. Display back as you like.

### 4. Fetch the logs
**MENU → Setup → USB Connection → Mass Storage**, connect USB, then:
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```

What to send back: your notes for steps 4, 7, 8, 9 and 10, a photo of both screens at step 7 if you can, and the logs.

If anything looks wrong: unplug HDMI and set **HDMI 4K Info+Face: Off**. A battery pull brings everything back to
stock.

## Log lines (Cinema HUD log)

- `hud_ds_fp 0000071f`: all parts match (else nothing is ever sent).
- `hud_ds_st <line-out << 24 | camera screen << 16 | Info << 8 | Bkup 0x01070b63>` on change; Both Screens needs
  `04010001`.
- `hud_ds_ly <info layer << 8 | 4K Output Sel.>` on change: `00000000` = layer off, `00000100` = layer on.
- `hud_ds_send <n>`, then `hud_ds_ok 00000001` or `hud_ds_fail 00000000`; `hud_ds_max` at the cap;
  `hud_ds_undo 1/0`.
- The h15b probe lines (`hud_dp_*`) as before: Sony's display values over time.

# Test pack: Cinema HUD without the settings scan (h10, 2026-12-24)

Private. Never pushed. This is final pack **v6** with one change: Cinema HUD no longer runs the **settings scan**.

**What the scan was:** a diagnostic from Exposure Info tests c–f. While Exposure Info was On and you weren't recording,
it read Sony's setting groups and wrote what changed to up to 16 log files in the camera's RAM
(`cinema_sc0` … `cinema_sc15`). That's how we found the format, picture profile and battery values for the top bar.
The top bar now reads those values directly, so the scan isn't needed.

**What changes:** nothing you see. The strip, top bar, white balance, PP, battery %, Sony Info: Hide, the timer and the
red frame / blink are the same code as v6 (camera test h9). The HUD just does less work and writes no scan files.

| | v6 | this pack |
|---|---|---|
| Cinema HUD | `8ebde067…` (h9) | `572a0a51…` (h10 = h9 minus the scan) |
| Cinema HUD memory (BSS) | 7088 B | 5968 B |
| `MLV2.TAR` | `feb16a0f…` | `ebf2e2c7…` (440320 B) |
| Launcher | receipt fix + old-pack check | same, without the 16 scan-log fetch lines |

Every other mod is v6's own bytes. Emulator: 77 Cinema HUD tests pass, including a new one that fails if the HUD
opens any scan file, logs a scan line, or reads any Sony setting group other than the five it draws from.

## Result (2026-12-24 13:04, owner)

Camera-tested: "its good". Logs `camera_logs/20261224_130358`: this pack loaded (receipt MLV2 `ebf2e2c7…`, hooks stock
before load), no `cinema_sc` files and no `hud_sc` lines, the `hud_exp_*` values followed the owner's changes (shutter
1/40 → 1/160, EV +1.0 → 0.0, ISO 800, WB, PP8, battery 70%), Sony Info passes as in h9.
Owner's next request: the EV scale should follow the camera's **meter** (like Sony's M.M.), not only the exposure
compensation dial. That work is h11.

## Camera steps (about 5 minutes)

### 1. Prepare
1. **Full Cold Reset:** power OFF, remove the battery, flip the power switch **ON for 5 seconds**, flip **OFF**, wait
   **10 seconds**, put the battery back, power ON. (The power switch alone keeps the old mods running.)
2. Press **MENU**: there must be **no MODS tab**. If there is one, do step 1 again. Close the menu.
3. **MENU → Setup → USB Connection → Mass Storage.** Connect the USB data cable.

### 2. Load
From this folder (`mods_menu_custom_opengate/experimental/hud_noscan`):
```bash
cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/hud_noscan
```
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
Type `YES`. The first lines must show `MLV2.TAR: 440320 B sha256=ebf2e2c7…`.
- `STOPPED, nothing uploaded`: an older pack is still running. Do step 1 again (battery out), then load again.
- `CAMERA REFUSED`: stop here and fetch the logs (step 4).

### 3. Check on the camera
1. Unplug USB. Mode dial to **Movie**. **MENU → Camera Settings 2 → File Format: XAVC S HD**, **Record Setting:
   24p 50M**. Close the menu. (Opening MENU once also starts the mods.)
2. **MENU → MODS → Cinema HUD → Exposure Info: On.** Close the menu.
   Expect: the strip under the picture (shutter, F, EV scale, ISO, WB) and the top bar (`HD 24P`, `PP…`, battery %).
3. **MENU → MODS → Cinema HUD → Sony Info: Hide.** Close the menu.
   Expect: within about a second only our UI is left, with `STBY 0:00:00` in the middle of the top bar.
4. Turn the **rear dial** (shutter) a few clicks, change **ISO**, and change **white balance** (MENU or your own
   custom key). Expect: our values follow each change.
5. Change the **picture profile** with your custom key. Expect: `PP` in the top bar follows.
6. Press **DISP** (top of the control wheel) 4 times. Expect: no flash of Sony's screen.
7. Press **REC**, record about **10 seconds**, press **REC** again. Expect: the timer counts every second; the red frame
   clears after you stop.
8. **New check (not done in h9):** with Sony Info still on Hide, watch the screen closely each time you come back to
   live view:
   1. press **MENU**, then **MENU** again to close it;
   2. press **Fn**, then **Fn** again to close it;
   3. press **Playback** (▶), then **Playback** again to go back.
   Note for each one whether Sony's own screen flashes for a moment.

### 4. Fetch the logs
Plug USB back in (Mass Storage), then:
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```

Then tell me:
- whether steps 2–7 looked the same as v6;
- for step 8: **MENU**, **Fn**, **Playback**, each "flash" or "no flash".

**What I'll check in the logs:** `hud_exp_*` lines for each change you made, the Sony Info and timer lines as in h9, and
no `cinema_sc` files or `hud_sc` lines at all.

If anything looks wrong: **Sony Info: Show** and **Exposure Info: Off** put Sony's screen back at once; a Full Cold
Reset brings everything back to stock. v6 stays untouched in `experimental/final_update_v6`.

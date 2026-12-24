# Test pack: Exposure Info follows the camera's meter (h11, 2026-12-24)

Private. Never pushed. This is test pack **hud_noscan** (v6 + h10, camera-OK 12-24) with one change in Cinema HUD.

**What changes:** the amber marker and number on the EV scale now follow the camera's **meter** whenever Sony itself
shows its meter (Sony's "M.M." value, Metered Manual: in Manual exposure with a fixed ISO). They move with the light,
like Sony's own value: point at something bright and it goes towards +, something dark and it goes towards −.
- Past ±2.0 EV the marker sits at the end of the scale and **blinks**, the way Sony's own M.M. blinks when it's off the
  scale.
- When Sony doesn't show a meter (P / A / S, or ISO AUTO), the scale shows the **exposure compensation** as before.
- With **Sony Info: Hide**, the strip is refreshed 4 times a second while it shows the meter (Sony's own meter is hidden
  then, so nothing else would make the screen update).

**How:** Cinema HUD reads the same three values Sony's own live-view exposure icon reads (offline, from Sony's code):
meter shown yes/no, the meter in steps, and the step size (⅓ or ½ EV). Read-only, the same kind of read the HUD already
does for white balance and the top bar.

| | hud_noscan | this pack |
|---|---|---|
| Cinema HUD | `572a0a51…` (h10) | `cecd2dfd…` (h11) |
| `MLV2.TAR` | `ebf2e2c7…` | `fcd9f8a5…` (440320 B) |

Every other mod and the launcher are hud_noscan's. Emulator: 82 Cinema HUD tests pass (5 new: meter position in ⅓ and ½
EV steps, fallback to exposure comp, blink past ±2.0, log limit, faster refresh with Hide).
**Not camera-tested yet.**

## Result (2026-12-24, owner)

Camera-tested: "it worked". The owner could not fetch the logs this time, so there are no `hud_exp_mm` lines to check
(the meter-shown flag in P / A / S and ISO AUTO is confirmed only by what the owner saw).

## Camera steps (about 10 minutes)

### 1. Prepare
1. **Full Cold Reset:** power OFF, remove the battery, flip the power switch **ON for 5 seconds**, flip **OFF**, wait
   **10 seconds**, put the battery back, power ON.
2. Press **MENU**: there must be **no MODS tab**. If there is one, do step 1 again. Close the menu.
3. **MENU → Setup → USB Connection → Mass Storage.** Connect the USB data cable.

### 2. Load
```bash
cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/hud_meter
```
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
Type `YES`. The first lines must show `MLV2.TAR: 440320 B sha256=fcd9f8a5…`.
- `STOPPED, nothing uploaded`: an older pack is still running. Do step 1 again (battery out), then load again.
- `CAMERA REFUSED`: stop here and fetch the logs (step 4).

### 3. On the camera
Unplug USB. Mode dial to **Movie**. Open **MENU** once and close it (this starts the mods).

**A. Manual exposure, fixed ISO: Sony's meter**
1. **MENU → Camera Settings 2 → Exposure Mode → Manual Exposure.**
2. Set **ISO** to a fixed value, e.g. **800** (not AUTO): press the right side of the control wheel (ISO), or use your
   own ISO key.
3. **MENU → MODS → Cinema HUD:** check **Exposure Info: Off** and **Sony Info: Show**. Close the menu.
   Point the camera at one still scene and note Sony's **M.M.** value at the bottom (for example `M.M. +0.7`).
4. **MENU → MODS → Cinema HUD → Exposure Info: On.** Close the menu. Same scene, camera still.
   Expect: our amber number shows the **same value** as Sony's M.M. did.
5. Turn the **rear dial** (shutter) a few clicks slower, then faster. Expect: the marker moves + for slower, − for
   faster, by ⅓ stop per click.
6. Point at something **bright** (a window or a lamp), then at something **dark**. Expect: the marker follows within
   about a second.
7. Point straight at a lamp or the sky so it's very over-exposed, then cover the lens with your hand. Expect: the marker
   sits at the **+ end** and **blinks**, then at the **− end** and **blinks**.

**B. With Sony Info: Hide**
8. **MENU → MODS → Cinema HUD → Sony Info: Hide.** Close the menu.
9. Repeat step 6 (bright, then dark). Expect: the marker still follows, about as quickly as before.
10. Press **REC**, pan slowly between bright and dark for about **10 seconds**, press **REC** again. Expect: the marker
    keeps following while recording; the timer still counts every second.

**C. When Sony doesn't show a meter (exposure comp as before)**
11. Set **ISO** to **AUTO** (still Manual Exposure). Turn the **exposure compensation** dial to **+1**. Expect: the
    scale shows the exposure comp (**+1.0**) and doesn't move with the light (the camera's auto ISO does that).
12. **MENU → Camera Settings 2 → Exposure Mode → Program Auto.** Close the menu. Expect: the scale shows the exposure
    comp (**+1.0**). Turn the exposure comp dial back to **0**. Expect: **0.0**.

**D. Optional: ½-stop steps**
13. **MENU → Camera Settings 1 → Exposure step → 0.5EV.** Back to **Manual Exposure** with ISO **800**.
    Turn the rear dial a few clicks. Expect: the marker moves by ½ stop per click (values like `+0.5`, `+1.0`, `+1.5`).
    Then set **Exposure step** back to **0.3EV**.

### 4. Fetch the logs
Plug USB back in (Mass Storage), then:
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```

Then tell me:
- step 4: did our value match Sony's M.M.? (write both if they differ);
- steps 6, 7 and 9: did the marker follow, and did it blink at the ends?
- steps 11 and 12: did the scale show the exposure comp?
- anything that looked slow, jumpy or wrong.

**What I'll check in the logs:** `hud_exp_mm` lines (meter shown yes/no, step, value) against what you did, `hud_rh`
reason bit 8 (the faster refresh) with Hide, and `hud_exp_cost` (draw time).

If anything looks wrong: **Exposure Info: Off** brings Sony's own screen back at once; a Full Cold Reset brings
everything back to stock. hud_noscan and v6 stay untouched.

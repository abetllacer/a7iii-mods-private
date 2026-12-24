# Test pack: HDMI 4K Info+Face in Cinema HUD (h12, 2026-12-24)

Private. Never pushed. This is test pack **hud_meter** (v6 + h10 + h11, camera-OK 12-24) with one change in Cinema HUD:
a 7th menu item, **MODS → Cinema HUD → HDMI 4K Info+Face** (Off | On, default **Off**).

**What On does** (klauckter's mod from the private repo's issue #13, GPL-3.0, same three patches with the same bytes):
in **XAVC S 4K** with an HDMI monitor connected, Sony normally turns the info off on the monitor and greys out face
detection. With On:
- the monitor shows the picture **and** Sony's shooting info, in standby and while recording;
- face detection / tracking stays available with HDMI connected, and the face frame is drawn on the monitor too.

Only for XAVC S 4K with **4K Output Sel. = Memory Card+HDMI** (Sony's normal setting). Other formats are unchanged.

**Credit:** klauckter (issue #13): the patches, and the camera test on their A7 III 4.04 with a Feelworld F5 PROX
(XAVC S 4K 24p, standby and internal recording).

**What Cinema HUD adds on top** (the original only logs a readback error and leaves the code pages writable):
- all 118 bytes of the three sites are checked before anything is written; anything unexpected → nothing is written;
- a patch it didn't make (for example the original Hdmi4K8.mod in another pack) is never touched or restored;
- every site is read back; a mismatch writes the previous bytes back (rollback);
- the code pages go back to read-only afterwards;
- **Off**, or Cinema HUD OFF, puts Sony's original bytes back.

| | hud_meter | this pack |
|---|---|---|
| Cinema HUD | `cecd2dfd…` (h11) | `d307ef5b…` (h12) |
| `MLV2.TAR` | `fcd9f8a5…` | `964c0775…` (440320 B) |
| Launcher (PC side) | slow: about 37 s per load | quiet-USB fix: 7.8 s on the camera (12-24, see below) |

Every other mod is hud_meter's. Emulator: 89 Cinema HUD tests pass (7 new: menu item and relocations, only the three
sites change, Off and Cinema HUD OFF restore the exact bytes, unexpected bytes → nothing written, someone else's patch
left alone, refused page access → nothing written, failed readback → rollback).
**Not camera-tested in Cinema HUD yet.** Known limits from klauckter's test: the info area on the monitor is 4:3, not
the full 16:9 width, and the face frame can sit slightly beside the face. Face AF accuracy, long recordings and heat
were not tested by them: **start with short clips**.

**Launcher update (2026-12-24, PC side only).** Owner: "why installing the mods now takes too long?" Since the
receipt fix (issue #7), `--run` read the camera's receipt up to 3 times, 2 s apart. About 3 s after the upload the camera
stops answering over USB (it leaves service mode to start the mods), so the second and third reads and the final unmount
each waited for a USB timeout of about 5 s: about 29 s extra on every load since expo_info (receipt logs of expo_info,
hud_noscan, hud_meter and this pack). The launcher now reads once, as the launchers up to v4 did; a read with no answer
stops at once ("usb_gone" in the log) and the unmount is then skipped. Same uploads, writes and deletes; `MLV2.TAR`,
`libJit.so` and `manifest.json` are byte-for-byte the files loaded on 12-24 (`964c0775…`). Offline: 11 new launcher tests
(`tools/cinema/test_launcher_quiet_usb.py`) plus the receipt, old-pack and base launcher suites pass. On the next load
expect: about 8–10 s in all, the first receipt lines, then `NOTE: the camera's receipt was not read or not finished`
(normal: the camera has not finished writing it by then) and `SUCCESS`.
**Camera-checked 2026-12-24 (owner load after a Full Cold Reset):** 7.76 s from USB detect to service stop (was 37.0 s);
old-pack check found no receipt (0x10000006), upload 1.8 s, one receipt read at +3.0 s after usb_ready (first 2 lines),
unmount OK, exit code 0.

## Camera steps (about 15 minutes, needs your HDMI monitor)

### 1. Prepare
1. **Full Cold Reset:** power OFF, remove the battery, flip the power switch **ON for 5 seconds**, flip **OFF**, wait
   **10 seconds**, put the battery back, power ON.
2. Press **MENU**: there must be **no MODS tab**. If there is one, do step 1 again. Close the menu.
3. **HDMI cable unplugged.** **MENU → Setup → USB Connection → Mass Storage.** Connect the USB data cable.

### 2. Load
```bash
cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/hud_hdmi4k
```
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
Type `YES`. The first lines must show `MLV2.TAR: 440320 B sha256=964c0775…`.
- `STOPPED, nothing uploaded`: an older pack is still running. Do step 1 again (battery out), then load again.
- `CAMERA REFUSED`: stop here and fetch the logs (step 4).

### 3. On the camera
Unplug USB. Mode dial to **Movie**. Open **MENU** once and close it (this starts the mods).

**A. Settings (HDMI still unplugged)**
1. **MENU → Camera Settings 2 → File Format → XAVC S 4K.** Then **Record Setting → 24p 100M** (or 24p 60M).
2. **MENU → Setup → HDMI Settings → HDMI Info. Display → Off** (leave it **Off**: that's how klauckter tested it; the
   mod keeps the info on the monitor by itself).
3. **MENU → Setup → 4K Output Sel. → Memory Card+HDMI.**
4. **MENU → Camera Settings 1 → Face/Eye AF Set.:** **Face/Eye Prty in AF → On**, **Subject Detection → Human**,
   **Face/Eye Frame Disp. → On**. Then **MENU → Camera Settings 1 → Focus Mode → Continuous AF**.
5. **MENU → MODS → Open Gate 3:2: Off** for this test. In **MODS → Cinema HUD**: **Exposure Info: Off**, **Sony Info:
   Show**, **HDMI 4K Info+Face: Off**. Close the menu.

**B. Stock first (HDMI 4K Info+Face: Off)**
6. Plug in the HDMI monitor. Point the camera at a face (yours in a mirror, a photo of a face, or a person). Note what
   the monitor and the camera screen show: info yes/no, face frame yes/no.
7. Press **REC**, record about **5 s**, press **REC** again. Note the same things while recording.
8. **Unplug the HDMI cable.**

**C. HDMI 4K Info+Face: On**
9. **MENU → MODS → Cinema HUD → HDMI 4K Info+Face → On.** Close the menu. (Switch it only with HDMI unplugged and not
   recording.)
10. Plug the HDMI monitor back in, same face in view. Expect on the monitor: the picture **and** Sony's info; a face
    frame on the face.
11. Press **REC**, record about **10–20 s** while the face moves a little, press **REC** again. Expect: info and face
    frame stay on the monitor while recording, and the face frame follows the face.
12. Note how far the face frame sits from the face (on it, a bit beside it, far off), and whether the info is a 4:3
    box or full width.

**D. With our own UI**
13. **Unplug HDMI.** **MODS → Cinema HUD → Exposure Info: On**, then **Sony Info: Hide**. Close the menu. Plug HDMI
    back in. Note what the monitor shows now (Sony's info, our strip, both, or nothing).
14. **Unplug HDMI.** Set **Sony Info: Show** and **Exposure Info: Off** again.

**E. Off puts it back**
15. **MODS → Cinema HUD → HDMI 4K Info+Face → Off.** Close the menu. Plug HDMI back in. Expect: the same as step 6
    (stock).
16. Unplug HDMI.

### 4. Fetch the logs
Plug USB back in (Mass Storage), then:
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
If the camera doesn't show up over USB, you can try: power switch OFF, wait 5 s, ON (the switch only, **not** the
battery: a battery pull removes the mods and their logs), set Mass Storage again, then fetch again.

Then tell me:
- steps 6–7 (stock): what the monitor and the camera screen showed;
- steps 10–12 (On): info on the monitor yes/no, face frame yes/no, how close to the face, standby and recording;
- step 13: what the monitor showed with Exposure Info + Sony Info: Hide;
- step 15: back to stock yes/no;
- anything odd (black monitor, frozen picture, a restart, heat warning).

**What I'll check in the logs:** `hud_hdmi_on 0000002a` and `hud_hdmi_off 00000015` (all three sites patched / back to
stock), no `hud_hdmi_bad`, `hud_hdmi_rollback` or `hud_hdmi_mprot`, and the `hud_cfg` lines.

If anything looks wrong: unplug HDMI and set **HDMI 4K Info+Face: Off**. A Full Cold Reset brings everything back to
stock. hud_meter, hud_noscan and v6 stay untouched.

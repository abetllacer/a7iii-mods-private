# Test pack: display probe for "keep the camera screen on with HDMI" (Cinema HUD h15, 2026-12-24)

Private. Never pushed. This is test pack **hud_audio** with a probe build of Cinema HUD.

## What this is for

With **HDMI Info. Display: On**, Sony turns the camera's own screen off and sends the picture with all the info to the
monitor. You want the camera screen to stay on too.

Offline I found the rule Sony uses for this: a table that says, for each kind of camera screen (by its hardware ID),
whether HDMI output switches it off. The answers are:
- never;
- only at some HDMI resolutions;
- at all resolutions.

That table, and your screen's hardware ID, are stored in your camera, not in the firmware files I have. **This probe
reads them and writes them to the log.** It also logs Sony's display values every time one changes, so I can see
exactly what Sony switches when you plug in HDMI and when you turn Info On / Off.

**The probe changes nothing.** You'll see the camera behave exactly as with hud_audio: the screen still goes black
with Info On. This test only collects the facts for the next step.

## What it reads, and safety

- **Once, 3 seconds after the mods start:** Sony's screen rule table, your screen's and viewfinder's hardware IDs, and
  two on/off switches for the table, read from the camera's settings store.
  - Each read uses Sony's own two calls, the same pair Sony's display code uses: first "how big is this value", then
    "read it", and the second call only if it fits our 40-byte space.
- **All the time while the mods run:** Sony's display values ("model/DISPLAY", the query Sony's own screens use).
  Only values that appear, change or disappear are logged, each with the time since the mods started.
- **Checked first:** 11 parts (Sony's two read calls, Sony's own lists of the table's IDs, the display model's name)
  must be exactly Sony's 4.04 bytes. Any mismatch: the probe reads nothing at all.
- **Writes nothing** to camera memory, settings or the settings store. Never: those values are your camera's saved
  settings.
- At most 900 probe lines in the log per start.

| | hud_audio | this pack |
|---|---|---|
| Cinema HUD | `1077b651…` (h14) | `17a46e89…` (h14 + the probe) |
| `MLV2.TAR` | `5d54b59d…` | `05af1397…` (450560 B) |
| Launcher (PC side) | hud_audio's | the same, with this pack's checksums |

- Same menu and same features as hud_audio (audio meter, Exposure Info, Sony Info, everything).
- The normal Cinema HUD build is unchanged: it still builds to `1077b651…` byte for byte. The probe exists only in this
  test build.
- **Emulator:** 113 Cinema HUD tests pass on this build, 8 of them new for the probe:
  - the 11 parts are Sony's bytes, and Sony's own code calls the same read function for these IDs;
  - any part wrong: nothing read;
  - the read order matches Sony's, and only up to the table's own size;
  - a value bigger than 40 bytes: its size is logged, the value is never read;
  - new / changed / gone display values, the log limit;
  - no write anywhere but its log.
- **Not camera-tested yet.**

## Camera steps (about 10 minutes)

Have the **HDMI cable unplugged** at the start. Don't change any other HDMI setting during the test (your HDMI
Resolution 1080p, 24p/60p Output 60p, TC Output, REC Control and CTRL FOR HDMI stay as they are).

### 1. Prepare: battery out first
1. **Full Cold Reset:**
   - power OFF and remove the battery;
   - flip the power switch **ON for 5 seconds**, then flip it **OFF**;
   - wait **10 seconds**, put the battery back, power ON.
2. Press **MENU**: there must be **no MODS tab**. If there is one, do step 1 again. Close the menu.
3. **MENU → Setup → USB Connection → Mass Storage.** Connect the USB data cable.

### 2. Load
```bash
cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/hud_dispprobe
```
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
Type `YES`. The first lines must show `MLV2.TAR: 450560 B sha256=05af1397…`.
- `STOPPED, nothing uploaded`: an older pack is still running. Do step 1 again (battery out), then load again.
- `CAMERA REFUSED`: stop here and fetch the logs (step 4).

### 3. On the camera
Unplug USB. Mode dial to **Movie**. Open **MENU** once and close it (this starts the mods).

**A. Settings** (HDMI cable still unplugged)
1. **MENU → MODS → Open Gate 3:2: Off.** In **MODS → Cinema HUD**: **Exposure Info: On**, **Sony Info: Show**,
   **HDMI 4K Info+Face: Off**, **Focus Frame: Stock**.
2. **MENU → Camera Settings2 → File Format → XAVC S HD**, then **Record Setting → 24p 50M**.
3. **MENU → Setup → HDMI Settings → HDMI Info. Display → Off.** Close the menu.
4. Leave the camera in live view, touching nothing, for **15 seconds**.

**B. HDMI plugged, Info Off**
5. Turn the Desview monitor on and plug the HDMI cable into the camera. Touch nothing for **10 seconds**.
   - **Note:** the camera screen shows the picture? The monitor shows the picture?

**C. Info On**
6. **MENU → Setup → HDMI Settings → HDMI Info. Display → On.** Close the menu. (If the camera screen goes black while
   you're in the menu, use the monitor to see the menu.) Touch nothing for **10 seconds**.
   - **Note:** camera screen black? Monitor shows the info and our strip?
7. Press **MOVIE**, record about **5 seconds**, press **MOVIE** again. Then touch nothing for **5 seconds**.
   - **Note:** did the camera screen stay black while recording?

**D. Info Off again**
8. **MENU → Setup → HDMI Settings → HDMI Info. Display → Off.** Close the menu. Touch nothing for **10 seconds**.
   - **Note:** camera screen back on?

**E. HDMI unplugged**
9. Unplug the HDMI cable from the camera. Touch nothing for **10 seconds**.
10. If you normally use Info On, you can set **HDMI Info. Display → On** again now. The test is done.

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
- what you noted at steps 5, 6, 7 and 8 (camera screen on or black, what the monitor showed);
- whether you did every step in this order (if you skipped or repeated one, say which: I match the log to the steps by
  their order);
- anything odd (a restart, a freeze, the camera slow to respond).

**What I'll check in the logs:**
- `hud_dp_fp 000087ff`: all 11 parts are Sony's 4.04 bytes and Sony's settings query is usable;
- `hud_dp_id` / `hud_dp_sz` / `hud_dp_d`: the table, your screen's ID, and which entry it matches (= what Sony's rule
  says for your screen with HDMI);
- `hud_dp_g`, `hud_dp_m`, `hud_dp_v`, with `hud_dp_t` times: which display values change at each step;
- `hud_dp_full` should not appear (the log limit).

If anything looks wrong: a Full Cold Reset brings everything back to stock. hud_audio, hud_hdmi4k, hud_focus_b and v6
stay untouched.

## Camera result (2026-12-24)

Owner: "Step 6 camera is Off step 8 camera back on" (stock behaviour; the probe changes nothing). Log
`camera_logs/20261224_184612` (not committed):
- `hud_dp_fp 000087ff`: all 11 parts matched, the probe ran.
- Flags: 0x2a0003 = 01 (Sony's screen rule is on), 0x2a0040 = 00; 0x2a0006 (auto power-off rule) = 01.
- **Camera screen IDs** 0x5f0007 / 0x5f0023 = **0x10 / 0x02**; viewfinder 0x600000 / 0x60001c = 0x04 / 0x02.
- **Bug in h15:** 0x2a0023 returned 14 bytes (`01 01 02 01 01 01 01 02 01 01 01 01 01 01`) and 0x2a0024 one byte
  (0x0e = 14). Sony's lookup reads the size from 0x2a0024 (literal +0xcbba10, Read1Byte at +0xcbb804) and the type
  bytes from 0x2a0023 (+0xcbba14, ReadMultiByte at +0xcbb826). h15 had them swapped, took n = 1 and dumped entry 0
  only (`hud_dp_bk_end 0000000b`). Fixed in h15b (test pack hud_dispprobe_b).
- Entry 0: count 2, record `00 04 01 05 01` = camera screen (device 0), pairs (0x04, 0x01) and (0x05, 0x01), type 1.
  Not this camera's screen (0x10, 0x02). Entries 1-13 unread. Types: entries 2 and 7 = 2 (all resolutions), rest 1.
- model/DISPLAY: 56 groups answered (0x24, 0x34 and 0x3a.. none). Group 6 id 7 = Sony's **line-out type**
  (`CmnViewModelWrpDisplayLineOut::getLineOutType`, viewUnified2 +0x3f329c; `CmnViewDisplayDeviceControl::
  enterConcurrentHdmiMode` +0x2d2b10 tests it == 4 through +0x2d125c). It was 4 from the start, 0 from 55.7 s to
  64.5 s, 4 again, and 0 at 161 s (USB plugged in for the fetch: hud_plane 0, then the USB layout). Group 6 id 8
  followed it (5 / 0). Group 0x0c id 0x0b went 0 → 1 at 81.3 s and group 0x20 id 0x0b 1 → 0 at 82.3 s, both back at
  161-164 s. Not yet named; the h15 log has no time marks between changes, so these can't be tied to steps for sure.

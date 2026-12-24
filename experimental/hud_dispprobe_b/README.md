# Test pack: display probe, fixed (Cinema HUD h15b, 2026-12-24)

Private. Never pushed. This is test pack **hud_audio** with the fixed probe build of Cinema HUD.

## Why a second run

The first run (hud_dispprobe) worked and read your camera's values safely, but my probe had two IDs swapped:
- it took the list of the table's **rule types** for the table's **size**;
- so it read only **entry 1 of 14** (not yours).

Sony's own code reads the size from the other ID. Your camera says the table has **14 entries**.

**What the first run already found:**
- your **camera screen's hardware ID** is (0x10, 0x02), your **viewfinder's** is (0x04, 0x02);
- Sony's screen rule is **switched on** in your camera;
- the 14 entries: 12 are "only at some HDMI resolutions", 2 are "at all resolutions";
- entry 1 is a camera-screen rule for other screen IDs, so it isn't yours.

**What this run adds:**
- all 14 entries, so I can see which one is your screen's, and what it says;
- a time mark in the log at least every 2 seconds, so I can match each change to your steps.

Everything else is the same as the first probe: it only reads, through Sony's own calls, with the same checks. It
writes nothing anywhere. The camera behaves exactly like hud_audio (the screen still goes black with Info On).

| | hud_dispprobe | this pack |
|---|---|---|
| Cinema HUD | `17a46e89…` (h15) | `edcf5bde…` (h15b) |
| `MLV2.TAR` | `05af1397…` | `c0f8b357…` (450560 B) |
| Launcher (PC side) | hud_audio's | the same, with this pack's checksums |

- The normal Cinema HUD build is unchanged (`1077b651…` byte for byte).
- **Emulator:** 115 Cinema HUD tests pass, 10 of them for the probe (2 new: Sony reads the size from the right ID, and
  all 14 entries get read; the 2 s time marks).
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
cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/hud_dispprobe_b
```
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
Type `YES`. The first lines must show `MLV2.TAR: 450560 B sha256=c0f8b357…`.
- `STOPPED, nothing uploaded`: an older pack is still running. Do step 1 again (battery out), then load again.
- `CAMERA REFUSED`: stop here and fetch the logs (step 4).

### 3. On the camera
Unplug USB. Mode dial to **Movie**. Open **MENU** once and close it (this starts the mods).

**A. Settings** (HDMI cable still unplugged)
1. **MENU → MODS → Open Gate 3:2: Off.** In **MODS → Cinema HUD**: **Exposure Info: On**, **Sony Info: Show**,
   **HDMI 4K Info+Face: Off**, **Focus Frame: Stock**.
2. **MENU → Camera Settings2 → File Format → XAVC S HD**, then **Record Setting → 24p 50M**.
3. **MENU → Setup → HDMI Settings → HDMI Info. Display → Off.** Close the menu.
4. Leave the camera in live view, touching nothing, for **20 seconds**.

**B. HDMI plugged, Info Off**
5. Turn the Desview monitor on and plug the HDMI cable into the camera. Touch nothing for **20 seconds**.
   - **Note:** the camera screen shows the picture? The monitor shows the picture?

**C. Info On**
6. **MENU → Setup → HDMI Settings → HDMI Info. Display → On.** Close the menu. (If the camera screen goes black while
   you're in the menu, use the monitor to see the menu.) Touch nothing for **20 seconds**.
   - **Note:** camera screen black? Monitor shows the info and our strip?
7. Press **MOVIE**, record about **5 seconds**, press **MOVIE** again. Then touch nothing for **20 seconds**.
   - **Note:** did the camera screen stay black while recording?

**D. Info Off again**
8. **MENU → Setup → HDMI Settings → HDMI Info. Display → Off.** Close the menu. Touch nothing for **20 seconds**.
   - **Note:** camera screen back on?

**E. HDMI unplugged**
9. Unplug the HDMI cable from the camera. Touch nothing for **20 seconds**.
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
- whether the HDMI cable was unplugged from the camera at the very start (before loading);
- whether you did every step in this order (if you skipped or repeated one, say which: I match the log to the steps by
  their order);
- anything odd (a restart, a freeze, the camera slow to respond).

**What I'll check in the logs:**
- `hud_dp_fp 000087ff`: all 11 parts are Sony's 4.04 bytes and Sony's settings query is usable;
- `hud_dp_bk_end 00000025`: all 14 entries read;
- `hud_dp_id` / `hud_dp_sz` / `hud_dp_d`: which entry holds your screen's ID (0x10, 0x02), and its rule type;
- `hud_dp_g`, `hud_dp_m`, `hud_dp_v`, with `hud_dp_t` times: which display values change at each step;
- `hud_dp_full` should not appear (the log limit).

If anything looks wrong: a Full Cold Reset brings everything back to stock. hud_dispprobe, hud_audio, hud_hdmi4k,
hud_focus_b and v6 stay untouched.

## Camera result (2026-12-24)

Owner: step 5 (HDMI plugged, Info Off): camera screen on, picture on the monitor; step 6 (Info On): camera screen off,
monitor shows Sony's info display (stock behaviour). Log `camera_logs/20261224_185936` (not committed).
- `hud_dp_fp 000087ff`, `hud_dp_bk_end 00000025`: all 14 entries read.
- Head as run 1: rule on (0x2a0003 = 1), size 0x2a0024 = 14, camera screen IDs **0x10 / 0x02**, viewfinder 0x04 / 0x02.
- The table (device 0 = camera screen, 1 = viewfinder; pairs; type 1 = at D2/D4 resolutions, 2 = at all):

| # | device | pairs | type |
|---|---|---|---|
| 0 | screen | (04,01) (05,01) | 1 |
| 1 | screen | (06,01) | 1 |
| 2 | screen | (06,02) (02,02) (0a,02) | 2 |
| 3 | screen | (03,01) | 1 |
| 4 | screen | (03,02) | 1 |
| 5 | EVF | (01,02) | 1 |
| 6 | EVF | **(04,02)** = this viewfinder | 1 |
| 7 | EVF | (03,02) | 2 |
| 8 | EVF | (02,01) | 1 |
| 9 | EVF | (03,01) | 1 |
| 10 | screen | (02,01) | 1 |
| 11 | EVF | (08,01) | 1 |
| 12 | EVF | (06,02) | 1 |
| 13 | EVF | (09,01) | 1 |

- **No entry for this camera screen (0x10, 0x02)** (either byte order): Sony's lookup returns 0 ("Not MATCH
  deviceData" = EXCLUSION_LINE_NO_RESO), so Sony's own resource rule never makes HDMI turn this screen off. Only the
  viewfinder has a rule (entry 6, type 1). The black screen with Info On comes from somewhere else (below).
- Timed model/DISPLAY changes (2 s marks), matched to the steps:
  - start: group 6 id 7 (line-out type) = 0, group 0x0c id 0x0b = 0, group 0x20 id 0x0b = 1;
  - 46.0 s, step 5 (HDMI plugged): line-out type 0 → **4**, group 6 id 8 0 → 5;
  - 81.7 s / 84.4 s, step 6 (Info On, menu closed at 80.9 s): group 0x20 id 0x0b 1 → **0**, then group 0x0c id 0x0b
    0 → **1**;
  - 127.9-136.2 s: step 7 recording;
  - 152.0 s, step 8 (Info Off, menu closed at 151.3 s): group 0x20 id 0x0b 0 → **1**;
  - 155.9-162 s: line-out type → 0, group 0x0c id 0x0b → 0, HUD plane gone, USB layout: the USB cable for the fetch
    (load ended 10:56:45, USB seen 10:59:36). Step 9 (HDMI unplugged) is not separate in the log.
- So group 0x20 id 0x0b follows the camera screen (1 = on) and line-out type 4 = HDMI connected.

## Where Sony turns the screen off (offline, after this run)

viewUnified4 4.04 +0xfd3ac (ViewIroiroCon area): unless the current view is 0x10 / 0x20000000, Sony reads
`BackupManager::Bkup_Read(0x01070a47)` (literal +0xfd408) and, when model/DISPLAY group 6 id 0x12006007 == 4 (HDMI
connected, +0xfd1d4), calls `CmnViewDisplayDeviceControl::enterConcurrentHdmiMode(false)` for 0 and
`exitConcurrentHdmiMode()` for 1. In viewUnified2 4.04 the two send, through
`CmnViewModelIfWrapper::requestModelExecute` (veneer +0x15aa54):
- enter (+0x2d2b10, only when Bkup 0x01070a47 != 1 and Bkup 0x01070b63 == 1): ("model/DISPLAY", 0x13,
  {0x12006010: **0**}) (+0x2d1a0c) and ("@M00B", 0x78, {0x36f: 3}) (+0x2d19bc);
- exit (+0x2d2a88, when Bkup 0x01070b63 == 1): ("model/DISPLAY", 0x13, {0x12006010: **1**}) (+0x2d196c) and ("@M00B",
  0x78, {0x36f: 7}) (+0x2d1a5c).
`0x01070a47` is the Info check inside both (+0x2d193c: value == 1), so it is very likely HDMI Info. Display (not yet
read on the camera). The screen-off is Sony's view policy, not the resource table.

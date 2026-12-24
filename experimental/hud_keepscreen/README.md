# Test pack: Keep Screen with HDMI Info On (Cinema HUD h16, 2026-12-24)

Private. Never pushed. This is test pack **hud_audio** with a **test build** of Cinema HUD. It is never installed and
never goes into a final pack.

## What it does

Your problem: with **HDMI Info. Display On**, the camera screen goes black while the monitor is plugged in.

The two probe runs found that this is not a hardware limit. It is a choice Sony's own software makes:
- with HDMI connected, Sony reads your HDMI Info. Display setting;
- **Info Off:** Sony sends the display a request meaning "camera screen + HDMI";
- **Info On:** Sony sends "HDMI only", and the camera screen goes black.

This test adds a third value to one Cinema HUD menu item: **MODS → Cinema HUD → HDMI 4K Info+Face → Keep Screen**.

With Keep Screen, HDMI plugged in and Info On:
- Cinema HUD waits until Sony has had the camera screen black for **2 seconds**;
- then it sends Sony's own **"camera screen + HDMI"** request **once**, through Sony's own code (the same request Sony
  sends when you set Info Off);
- it checks **3 seconds** later whether the camera screen is on, and logs the answer;
- if the screen stayed black, it **stops**. It tries again only after you change HDMI or the Info setting (no blind
  retries);
- if Sony turns the screen off again later (for example after a menu), that counts as a new event. At most **10**
  requests per ON, at least 3 seconds apart.

**Undo:** set the item back to **Off** (or **On**), or switch Cinema HUD OFF. Cinema HUD then sends Sony's own
"HDMI only" request once, so the camera is back to Sony's normal Info On state. It only does this if it sent a request
itself and the camera screen is on.

Keep Screen leaves the **HDMI 4K patches off** (Off / On / Keep Screen are three values of one item).

## How safe is it

**What's different this time:** unlike the two probes, this test **changes something**.
- It sends a request to the camera. It is Sony's own request, sent through Sony's own code, in RAM only.
- It changes no camera code, opens no `/dev/mem` and writes no saved setting.
- I checked offline that Sony's request path saves no setting for this request, and that the display code that handles
  it has no call that saves settings.
- **Fail closed:** before it does anything, Cinema HUD checks that every Sony piece it uses holds the exact 4.04 bytes
  (both request helpers, 80 bytes each, three numbers, the model name, Sony's settings reader). If one doesn't match,
  it never sends anything (`hud_ds_fp` in the log shows which part failed).
- The two read-only probes stay in this build, so the log shows every display value change too.

**What I don't know yet:**
- whether the camera screen really comes on;
- whether the monitor keeps Sony's info and our strip. For Info Off, Sony sends a second request that I think changes
  the monitor's look; this test doesn't send it, so the monitor should stay as with Info On;
- whether Sony turns the screen off again by itself, and how often.

**Worst likely outcome:** a wrong or black screen. Ways back, in this order:
1. **HDMI Info. Display → Off**, or unplug the HDMI cable: Sony takes over its own screen choice again.
2. If the camera freezes: power switch **OFF**, wait **5 seconds**, **ON** (the switch only; this keeps the mods and
   their logs, so you can still fetch the logs).
3. If it is still stuck: **battery out** (Full Cold Reset): back to 100% stock (the logs are lost).

| | hud_audio | this pack |
|---|---|---|
| Cinema HUD | `1077b651…` (h14) | `9b617fe7…` (h16 test build) |
| `MLV2.TAR` | `5d54b59d…` | `24dbd1db…` (450560 B) |
| Launcher (PC side) | hud_audio's | the same, with this pack's checksums |

- The normal Cinema HUD build is unchanged (`1077b651…` byte for byte), and so is the probe build (`edcf5bde…`).
- **Emulator:** 123 Cinema HUD tests pass on all three builds. 8 tests are for Keep Screen:
  - Sony's pieces are the real 4.04 bytes;
  - any wrong piece means no request;
  - one request only after 2 s, then OK;
  - no blind retry after a fail;
  - nothing happens unless every condition holds;
  - undo only after our own request;
  - at most 10 requests, 3 s apart;
  - no file but its log, no memory writes, settings only read.
- **Not camera-tested yet.**

## Camera steps (about 12 minutes)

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
cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/hud_keepscreen
```
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
Type `YES`. The first lines must show `MLV2.TAR: 450560 B sha256=24dbd1db…`.
- `STOPPED, nothing uploaded`: an older pack is still running. Do step 1 again (battery out), then load again.
- `CAMERA REFUSED`: stop here and fetch the logs (step 4).

### 3. On the camera
Unplug USB. Mode dial to **Movie**. Open **MENU** once and close it (this starts the mods).

**A. Settings** (HDMI cable still unplugged)
1. **MENU → MODS → Open Gate 3:2: Off.** In **MODS → Cinema HUD**: **Exposure Info: On**, **Sony Info: Show**,
   **HDMI 4K Info+Face: Off**, **Focus Frame: Stock**.
2. **MENU → Camera Settings2 → File Format → XAVC S HD**, then **Record Setting → 24p 50M**.
3. **MENU → Setup → HDMI Settings → HDMI Info. Display → On.** Close the menu.
4. Leave the camera in live view, touching nothing, for **20 seconds**.

**B. HDMI plugged, stock behaviour** (Keep Screen still off)
5. Turn the Desview monitor on and plug the HDMI cable into the camera. Touch nothing for **20 seconds**.
   - **Note:** camera screen black (Sony's normal)? Monitor shows the picture with the info?

**C. Keep Screen on** (the test)
6. **MENU → MODS → Cinema HUD → HDMI 4K Info+Face → Keep Screen.** Close the menu. Use the monitor to see the menu if
   the camera screen is black. Then touch nothing for **20 seconds**, and watch the camera screen.
   - **Note:** did the camera screen come on? About how many seconds after you closed the menu?
   - **Note:** what does the monitor show now: the picture? Sony's info? Our strip?
   - **Note:** what does the camera screen show: the picture? Sony's info? Our strip?
7. Press **MOVIE**, record about **5 seconds**, press **MOVIE** again. Then touch nothing for **20 seconds**.
   - **Note:** did both screens stay as they were while recording? Did the clip record normally?
8. Press **MENU**, then press **MENU** again to close it. Touch nothing for **20 seconds**.
   - **Note:** after the menu, did the camera screen go black? If yes, did it come back by itself after a few seconds?

**D. Undo**
9. **MENU → MODS → Cinema HUD → HDMI 4K Info+Face → Off.** Close the menu. Touch nothing for **20 seconds**.
   - **Note:** camera screen black again (Sony's normal Info On)? Monitor as at step 5?

**E. HDMI unplugged**
10. Unplug the HDMI cable from the camera. Touch nothing for **20 seconds**.
    - **Note:** camera screen back on as normal?
11. The test is done. Leave HDMI Info. Display as you like it.

**If something goes wrong** at any step (both screens black, wrong picture, camera slow):
- write down the step number;
- set **HDMI Info. Display → Off** (use whichever screen shows the menu), or unplug HDMI;
- then go straight to step 4 and fetch the logs. Use the battery only if the power switch doesn't help (the battery
  pull loses the logs).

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
- what you noted at steps 5 to 10 (each screen: on or black, and what it showed);
- whether the HDMI cable was unplugged at the very start (before loading);
- whether you did every step in this order (if you skipped or repeated one, say which: I match the log to the steps by
  their order);
- anything odd (a restart, a freeze, the camera slow to respond).

**What I'll check in the logs:**
- `hud_ds_fp 0000071f`: every Sony piece is the 4.04 bytes;
- `hud_ds_st`: HDMI, camera screen, Info and Sony's second setting at each change. Before our request it should read
  `04000101` (HDMI connected, screen off, Info On, second setting 1). If the last two digits are `00`, Sony doesn't use
  this request path on your camera, and Keep Screen sends nothing;
- `hud_ds_send`, then `hud_ds_ok` (screen came on) or `hud_ds_fail` (it didn't);
- `hud_ds_undo 00000001` at step 9;
- the probe's `hud_dp_m` / `hud_dp_v` lines: which other display values moved with our request.

## Camera result (2026-12-24, log `camera_logs/20261224_192604`)

**Owner's notes:**
- step 5: camera screen black (stock);
- step 6: camera screen black;
- "9.": the monitor shows **no info, just the picture**; camera screen still black.

**Timeline from the log** (seconds since Cinema HUD ON):

| Time | What happened |
|---|---|
| 0 | `hud_ds_fp 0000071f`: every Sony piece is the 4.04 bytes |
| 67.6 | camera screen value (group 0x20) → 0, HDMI plugged with Info On (line-out type → 4 at 70.1) |
| 70.4 | group 0x0c id 0x1200600b → 1 |
| 101.9 | HDMI 4K Info+Face → **On** (the HDMI 4K patches, `hud_hdmi_on 0x2a` = all patched) |
| 142.7–157.0 | recording (with the HDMI 4K patches, not Keep Screen) |
| 180.5 | HDMI 4K Info+Face → **Keep Screen** (`hud_hdmi_off 0x15` = patches all back to stock) |
| 181.6 | `hud_ds_st 04000101`: HDMI connected, screen off, Info On, Bkup 0x01070b63 = 1 (every condition holds) |
| 185.5 | `hud_ds_send 1`: Sony's request {0x12006010: 0}, once |
| 186.1 | group 0x0c id 0x1200600b → **0** (Sony's display model took the request) |
| 188.8 | `hud_ds_fail 0`: camera screen still off. No retry (as designed) |
| 230.6 | HDMI unplugged (line-out type → 0 at 233.5); group 0x0c → 1 at 233.9; camera screen → 1 at 234.9 |

The item was never set back to Off, so no undo was sent (no `hud_ds_undo`).

**What it means:**
- The request worked as a request: Sony's display model processed it within 0.6 s.
- Its effect is the one you saw: Sony's **info left the monitor** (clean picture). The camera screen stayed off.
- So {0x12006010: 0/1} decides **where Sony's info goes** (monitor or not). It does **not** power the camera screen.
- In Sony's own Info Off sequence, another step runs just before this request (viewUnified2 +0x2d26bc, run only with
  HDMI connected). This test skipped it. It is the next candidate for what powers the camera screen.

**Fault in my design:** after `hud_ds_fail`, Keep Screen should put Sony's state back by itself. It only does that
when you set the item back to Off, so the monitor stayed without info until you unplugged HDMI. Nothing was saved:
- unplugging HDMI brought everything back (screen value 1 at 234.9 s);
- the next HDMI plug with Info On gets Sony's own request again;
- a battery pull resets everything.

Next build: undo by itself after a fail.

## 4K face AF re-test (2026-12-24)

Owner report: XAVC S 4K 24p (stock), HDMI plugged, HDMI 4K Info+Face **On** → no face frame at all. In that run HDMI
Info. Display was **On** and the item was switched On with HDMI already plugged in. klauckter tested only with Info.
Display **Off**, switching with HDMI unplugged: with Info On, Sony's policy (vu4 +0xfd3ac) calls
exitConcurrentHdmiMode, not enterConcurrentHdmiMode, so patch sites 1/2 never run; and the face rule (site 3) may
only be re-checked when HDMI is plugged. This re-test follows klauckter's order first, then tries Info On.

Same pack, no new build. The log shows the patch state (`hud_hdmi_on 0x2a`), HDMI plug/unplug and the camera screen
(display probe), and recording. It can't see the face frame: the owner's notes for steps 6, 9, 10, 11 are the result.

Load: steps 1–2 above (Full Cold Reset, then load). Then, HDMI cable unplugged:
1. Mode dial **Movie**. Open MENU once and close it.
2. **MENU → Camera Settings 2 → File Format → XAVC S 4K**; **Record Setting → 24p 100M**. Pro 422 Advanced and Open
   Gate **Off**.
3. **MENU → Setup → HDMI Settings → HDMI Info. Display → Off.**
4. **MENU → Camera Settings 1 → Face/Eye AF Set.:** Face/Eye Prty in AF **On**, Subject Detection **Human**,
   Face/Eye Frame Disp. **On**. **Focus Mode → Continuous AF**, **Focus Area → Wide**.
5. **MENU → MODS → Cinema HUD:** Sony Info **Show**, Exposure Info **Off**, HDMI 4K Info+Face **Off**. Close the menu.
6. **Stock:** plug HDMI, wait 5 s, aim at a face. Note: face frame on the camera screen / on the monitor; is the
   camera screen on; then **MENU → Camera Settings 1 → Face/Eye AF Set.**: is Face/Eye Prty in AF greyed out? Close.
7. Unplug HDMI, wait 5 s.
8. **MENU → MODS → Cinema HUD → HDMI 4K Info+Face → On.** Close the menu, wait 3 s.
9. Plug HDMI, wait 5 s, aim at a face. Note the same as step 6, plus: does focus follow the face (move near/far)?
10. Record **15 s** with the face in frame, stop. Note the same.
11. Unplug HDMI. **MENU → Setup → HDMI Settings → HDMI Info. Display → On.** Close. Plug HDMI, wait 5 s, face: note
    the same.
12. Unplug HDMI. **MODS → Cinema HUD → HDMI 4K Info+Face → Off.** Set HDMI Info. Display back as you like.
13. **MENU → Setup → USB Connection → Mass Storage**, connect USB, fetch the logs (step 4 above).

### Re-test result (log `camera_logs/20261224_194311`, not committed)

Owner: no face AF in 4K; in 1080p the face is detected. The log:
- line-out type (group 6 id 7) = **4 from 4.7 s to the end**: HDMI stayed plugged the whole session, so steps 7–9
  (unplug, item On, plug) did not happen;
- 50.2 s item On (`hud_hdmi_on 0x2a`), 55.4 s group 0x0c id 0x0b 0 → 1; 108.2 s Keep Screen (stock bytes back),
  115.9 s → 0; 118.0 s Off → On, 123.7 s → 1; 140.8 s camera screen off (step 11, Info On). So Sony re-runs
  enterConcurrentHdmiMode about 5 s after each menu close, and patch site 1 (info layer 1) takes effect even with HDMI
  plugged. Info Off kept the camera screen on (group 0x20 = 1) until step 11.

Offline (libObj 4.04, value-name switch +0xb1e32c emulated): `0x23d9` 4K_MOVIE_BODYREC_RECOGNITION_RSRC_ACQUIRE,
`0x23da` ..._RSRC_RELEASE (values of `0xc0a0`); `0xc0a1` values `0x23db` FACTOR_4K, `0x23dc` 4K_MOVIE, `0x23dd`
4K_MOVIE_BODYREC, `0x23de` 4K_MOVIE_BODYREC_RSRC_RELEASE, `0x23df` 4K_MOVIE_BODYREC_PROXY. klauckter's site 3 rule is
"resource RELEASE → factor = RSRC_RELEASE". Other rules also set `0xc0a1` (triggers `0x573`, `0x575`, `0x4cb` and two
more near +0xb50cba / +0xb50e38, not named yet). Sony sends the ACQUIRE / RELEASE pair at +0xa98ea4 (message
0x7500 / 0x761c). A forced value set while HDMI was already plugged most likely stays until Sony checks again (HDMI
plugged, mode change), which fits "switch only with HDMI unplugged". Next: re-test with the unplug / On / plug order and
a 4K check without HDMI; if face AF still fails, a read-only build that logs `0xc0a0` / `0xc0a1`.

### Short check result: works (log `camera_logs/20261224_195432`, same session, not committed)

Owner: **face AF works in 4K with HDMI** when the item is switched On with HDMI unplugged and HDMI is plugged in
afterwards. The log: 230.2 s HDMI unplugged (line-out 4 → 0); 280.7 s item set On (`hud_hdmi_on 0x2a`, HDMI out);
337.7 s HDMI plugged (line-out → 4), 341.1 s camera screen on (Info Off, concurrent mode), 351.7 s group 0x0c id 0x0b
→ 1 (patched enterConcurrentHdmiMode, info layer 1). So the order matters: Sony settles the 4K face block when HDMI is
plugged in, and klauckter's rule change (site 3) must already be in place then. **Use: HDMI unplugged → HDMI 4K
Info+Face On → plug HDMI.** Camera-verified on the owner's A7 III, 2026-12-24 (XAVC S 4K 24p, Info Off).

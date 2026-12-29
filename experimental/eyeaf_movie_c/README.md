# Eye AF Movie: test c (EXPERIMENTAL, private, 2026-12-29)

**Result (camera, 2026-12-29): inconclusive.** The core got eye AF ON in movie (`ea_ceye` 0 → 1), still face box only.
The lock turned out to be shared with face detection (taker 63dad89b every frame), so "last taker" never showed the
eye detector, not even in photo. Details: `docs/EYE_AF_MOVIE_RESEARCH.md` §7.

**Where we are:** test b showed Sony's Linux side now sends "eye AF on" in movie mode, but the camera core still
shows the face box only. Offline (av-cam 4.04): the core stores the setting (`PID_SET_EYE_AF_MODE`, settings block
+0x878), and it has an eye detector (`Camera::FC::Drv::ProcessEdt::StartEdt`, `fc_drv_edt.cpp`). Before each start the
detector takes a lock (`fc_lib_resource`, bit 0x20), and the lock **remembers which code took it last**
(0x63dad781 / 0x63dad89b / 0x63dadd45 = the eye detector; 0 = never since power-on).

**Test c** = test b + a **read-only** look into the camera core at every switch: the core's stored eye-AF value, the
lock's "last taker" and held bits. It opens `/dev/mem` read-only (no write access at all), maps one page at a time
read-only and unmaps it, and only reads after checking the core's header and three code fingerprints (any mismatch:
`ea_core_bad`, nothing else read). The libObj switch is the same as tests a/b.

What it answers:
- **Movie with "eye on" sent, lock never taken** → the core never runs its eye detector in movie: the gate sits
  before the detector (a decision in the core's face control). That could be patchable like Face Track 120p.
- **Lock taken by the eye detector in movie** → eyes are detected in movie, but AF/display ignores them: harder.
- **Photo** must show the eye detector as the taker. That proves the probe sees it.

Files: `MLV2.TAR` 92160 B `929b36fe…`, `libJit.so` 17116 B `1f0a26f9…`, `EyeAFMovie.mod` 2312 B `efb76320…`.
Check: `shasum -a 256 -c SHA256SUMS` (5 × OK). 16/16 emulator tests (`src/eyeaf_movie/test_eyeaf_movie_unicorn.py`).

**Order matters:** the lock remembers the last taker since power-on, so **movie comes first, and no face may be seen
in photo mode until step 9**.

## Camera steps

### A. Load (in Movie mode)
1. Turn the mode dial to **Movie** first. Then **battery out** for 10 s, battery back, power ON. Press **MENU**: there
   must be **no MODS tab**.
2. **MENU → Setup → USB Connection → Mass Storage**. Plug in the USB data cable. On the Mac:
```bash
cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/eyeaf_movie_c
```
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
   Type `YES`. The first lines must show `MLV2.TAR: 92160 B sha256=929b36fe…`. It ends with `SUCCESS`.
3. Unplug USB. **Press MENU once, then close it.** Check: **Face/Eye Prty in AF: On**, **Subject Detection: Human**,
   **Focus Mode: AF-C**, **Focus Area: Wide**.

### B. Movie, stock
4. Point at a face for **10 s** (face box).
5. **MENU → MODS → Eye AF Movie test → ON**. Close the menu.

### C. Movie with "eye on" sent
6. **Put the lens cap on** (or point at a blank wall: no face may be seen in P). Mode dial **P**, wait 2 s, back to
   **Movie**, wait 2 s. Cap off.
7. Point at a face for **10 s**. Eye box or face box?
8. **MENU → MODS → Eye AF Movie test → OFF**. Close the menu.

### D. Photo (proves the probe sees the eye detector)
9. Mode dial **P**. Point at the face and **half-press for 3 s** (eye box should show).
10. **MENU → MODS → Eye AF Movie test → ON**, then straight away **→ OFF**. Close the menu.

### E. Logs, then stock
11. **MENU → Setup → USB Connection → Mass Storage**, plug in USB, then:
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
12. Unplug, **battery out** for 10 s (back to stock).

### Tell me
- Step 7: eye box or face box?
- Did you keep the cap on (or no face in view) during step 6?

## Log (`eyeaf_movie.log`), per switch, all read before anything changes
`ea_guard`, `ea_last`, `ea_c13f` (libObj, as test b); `ea_ceye` (core: eye-AF value received, 1 = on), `ea_ctgt`
(detection target), `ea_cown20` (last taker of the eye-detector lock), `ea_cown10`, `ea_cmask`; then `ea_on 2` /
`ea_off 1`. Expected: step 5 `ea_ceye 0`; step 8 `ea_last 0`, `ea_ceye 1`, and `ea_cown20` is the answer; step 10
`ea_cown20` = 63dad781 / 63dad89b / 63dadd45.

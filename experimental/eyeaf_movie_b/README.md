# Eye AF Movie: test b (EXPERIMENTAL, private, 2026-12-29)

**Result (camera, 2026-12-29):** step 7 `ea_last 1` (movie, stock: OFF sent), step 8 `ea_last 0` (ON sent in movie
with the patch), but still **face box only**. Sony's Linux side now sends "eye AF on"; the camera core ignores it in
movie mode. Details: `docs/EYE_AF_MOVIE_RESEARCH.md` §5.

**Test a result (camera, 12-29):** the patch went in and came out cleanly (`ea_on 2`, `ea_off 1`), but movie mode
still showed only the face box (eye box in photo on the same face). What we don't know yet: whether Sony actually
re-ran its eye-AF decision and sent "on" to the camera core.

**Test b** is the same switch, plus a **read-only** log. Each time you flip it, it first writes down the value Sony
stored right after it last sent the eye-AF setting (libObj status object +0x13294c4, field +0x18a4):
`ea_last 00000000` = Sony last sent **ON**, `ea_last 00000001` = last sent **OFF**. Nothing else is new.
- `0` in step 8 with still no eye box → "on" reached the camera core and it ignores it in movie mode: the block is in
  the camera core.
- `1` in step 8 → Sony never sent "on": the block is still on the Linux side, which is fixable.

Files: `MLV2.TAR` 92160 B `ca820007…`, `libJit.so` 17116 B `0900f354…`, `EyeAFMovie.mod` 1600 B `038c08fd…`.
Check: `shasum -a 256 -c SHA256SUMS` (5 × OK). Safety as in test a: RAM only, checked, read back, undone on a
mismatch, never writes while recording, OFF restores, battery pull = stock.

## Camera steps

### A. Load
1. **Battery out** for 10 s, battery back, power ON. Press **MENU**: there must be **no MODS tab**.
2. **MENU → Setup → USB Connection → Mass Storage**. Plug in the USB data cable.
3. On the Mac:
```bash
cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/eyeaf_movie_b
```
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
   Type `YES`. The first lines must show `MLV2.TAR: 92160 B sha256=ca820007…`. It ends with `SUCCESS`.
4. Unplug USB. **Press MENU once, then close it.**
5. Check the settings from last time are still set: **Face/Eye Prty in AF: On**, **Subject Detection: Human**,
   **Focus Mode: AF-C**, **Focus Area: Wide**.

### B. Four switches (do them in this order)
6. Mode dial **P** (photo). **MENU → MODS → Eye AF Movie test → ON**, then straight away **→ OFF**. Close the menu.
7. Mode dial **Movie**, wait 2 s. **MENU → MODS → Eye AF Movie test → ON**. Close the menu.
8. Mode dial **P**, wait 2 s, back to **Movie**, wait 2 s. Point at a face for 10 s: **eye box or face box?**
   Then **MENU → MODS → Eye AF Movie test → OFF**. Close the menu.

### C. Logs, then stock
9. **MENU → Setup → USB Connection → Mass Storage**, plug in USB, then:
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
10. Unplug, **battery out** for 10 s (back to stock).

### Tell me
- Step 8: eye box or face box?

## Log (`eyeaf_movie.log`)
Every switch writes `ea_guard` (1 = Sony's object exists), `ea_last` and `ea_c13f` (read-only, before any change),
then `ea_on 00000002` (patched) or `ea_off 00000001` (stock). Expected: step 6 photo `ea_last 0`; step 7 movie
`ea_last 1`; the step 8 OFF line is the answer.

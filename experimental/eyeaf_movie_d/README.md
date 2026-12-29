# Eye AF Movie: test d (EXPERIMENTAL, private, 2026-12-29)

Test c plus **read-only** dumps from the camera core: the 0x100-byte block that holds the eye detector's on/off byte
(+0xa1, copied each frame into the face sequence), its twin block, the face/eye settings and Sony's debug bytes.
Question: **is the eye detector's on/off byte 1 in photo and 0 in movie?**
- 1 in photo, 0 in movie: that byte is the movie gate; what fills it is the next target.
- 1 in movie too: the eye detector likely runs in movie and only the eye frame is missing.

What it writes: only test a's 4-byte libObj switch (ON / OFF, as before). The new reads are fixed addresses inside the
camera core's memory area, one read-only page at a time, after 4 code fingerprints match. Battery pull = stock.

Pack: `MLV2.TAR` 92160 B `4acd9180…`, `libJit.so` 17116 B `65d97c82…`, `EyeAFMovie.mod` 2940 B `9988cdfb…`, 0 hooks.
17 emulator tests pass (`src/eyeaf_movie/test_eyeaf_movie_unicorn.py`).

## Camera steps

### A. Load (in Movie mode)
1. Turn the mode dial to **Movie** first. Then **battery out** for 10 s, battery back, power ON. Press **MENU**: there
   must be **no MODS tab**.
2. **MENU → Setup → USB Connection → Mass Storage**. Plug in the USB data cable. On the Mac:
```bash
cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/eyeaf_movie_d
```
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
   Type `YES`. The first lines must show `MLV2.TAR: 92160 B sha256=4acd9180…`. It ends with `SUCCESS`.
3. Unplug USB. **Press MENU once, then close it.** Check: **Face/Eye Prty in AF: On**, **Subject Detection: Human**,
   **Face Frame Disp.: On** (if your menu has it), **Focus Mode: AF-C**, **Focus Area: Wide**.

Use the same face for every step, **large in the frame: about a third of the frame height** (close up).

### B. Movie, stock
4. Point at the face for **10 s** (face box).
5. **MENU → MODS → Eye AF Movie test → ON**. Close the menu.

### C. Movie with "eye on" sent
6. **Put the lens cap on** (or point at a blank wall: no face may be seen in P). Mode dial **P**, wait 2 s, back to
   **Movie**, wait 2 s. Cap off.
7. Point at the face for **10 s**. Eye box or face box?
8. **MENU → MODS → Eye AF Movie test → OFF**. Close the menu.

### D. Photo, eye AF on
9. Mode dial **P**. Point at the face and **half-press for 3 s** (eye box should show). Let go.
10. **MENU → MODS → Eye AF Movie test → ON**, then straight away **→ OFF**. Close the menu.

### E. Photo, eye AF off
11. **MENU → Face/Eye AF Set. → Face/Eye Prty in AF → Off**. Close the menu.
12. Point at the face and **half-press for 3 s**. Let go.
13. **MENU → MODS → Eye AF Movie test → ON**, then straight away **→ OFF**. Close the menu.
14. **MENU → Face/Eye AF Set. → Face/Eye Prty in AF → On** (back as it was).

### F. Logs, then stock
15. **MENU → Setup → USB Connection → Mass Storage**, plug in USB, then:
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
16. Unplug, **battery out** for 10 s (back to stock).

### Tell me
- Step 7: eye box or face box?
- Step 9: did the eye box show?
- Did you skip or change any step?

## Log (`eyeaf_movie.log`), per switch, all read before anything changes
As test c (`ea_guard`, `ea_last`, `ea_c13f`, `ea_ceye`, `ea_ctgt`, `ea_cown20`, `ea_cown10`, `ea_cmask`), then:
`ea_gotblk` (expect 645cc630), `ea_bA <off> <32 bytes>` × 8 and `ea_bB` × 8 (the two blocks; byte +0xa1 of each is the
answer), `ea_s544` (AF mode), `ea_set <off>` × 3 (settings +0x830..+0x87f), `ea_dbg` (debug bytes, expect zeros);
then `ea_on 2` / `ea_off 1`. Six snapshots: step 5 (movie stock), step 8 (movie, eye on sent), step 10 × 2 (photo,
eye on), step 13 × 2 (photo, eye off). `ea_core_bad 6` = copier fingerprint mismatch, no block reads.

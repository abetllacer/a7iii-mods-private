# Eye AF Movie: test a (EXPERIMENTAL, private, 2026-12-29)

One question for the camera: **if Linux tells the camera core "eye AF on" in movie mode, does it track eyes?**

- Stock A7 III: in movie mode, Face/Eye Prty in AF finds **faces only**.
- This pack holds **only** the loader and one test mod, **Eye AF Movie test** (the v6 pack already has 12 mods, the
  loader's limit). Your other mods aren't loaded during this test.
- What the mod changes: one 4-byte step in Sony's libObj (+0xa83f1c) where Sony decides the eye-AF setting it sends to
  the camera core. With the mod ON that step always says "allowed", so Sony sends "eye AF on" the next time it
  re-checks its settings (mode dial, menu change). Nothing in the camera core, menus or display is changed.
  Details: `docs/EYE_AF_MOVIE_RESEARCH.md`.
- Safety: RAM only. 12 bytes are checked first (anything unexpected: nothing written), the write is read back and
  undone on a mismatch, it never writes while recording, OFF puts the stock bytes back. A battery pull returns the
  camera to stock.
- **Possible outcome:** the camera core may ignore the setting in movie mode (Sony never shipped movie Eye AF on the
  A7 III). Then nothing changes on screen, and the block is inside the camera core, which is a much bigger job.

Files: `MLV2.TAR` 92160 B `4e00dd5c…`, `libJit.so` 17116 B `2b572b07…`, `EyeAFMovie.mod` 1504 B `2876f6f8…`.
Check: `shasum -a 256 -c SHA256SUMS` (5 × OK).

## Camera steps

### A. Load
1. **Battery out** for 10 s, battery back, power ON. Press **MENU**: there must be **no MODS tab**.
2. **MENU → Setup → USB Connection → Mass Storage**. Plug in the USB data cable.
3. On the Mac, from this folder (`mods_menu_custom_opengate/experimental/eyeaf_movie`):
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
   Type `YES`. The first lines must show `MLV2.TAR: 92160 B sha256=4e00dd5c…`. It ends with `SUCCESS`.
4. Unplug USB. **Press MENU once, then close it** (the mods start at the first MENU opening).

### B. Set up the stock comparison (mod still OFF)
5. Mode dial to **Movie**.
6. **MENU → Camera Settings 1 (red) → Face/Eye AF Set.**: **Face/Eye Prty in AF: On**, **Subject Detection: Human**,
   **Face Frame Disp.: On**.
7. **Focus Mode: Continuous AF (AF-C)**, **Focus Area: Wide**.
8. Point the camera at a face 1–2 m away (yours in a mirror, or a person) for 5 s. Note what you see: stock shows a
   **box around the face**.

### C. Turn the test on
9. **MENU → MODS → Eye AF Movie test → ON**. Close the menu.
10. Turn the mode dial to **P** (photo), wait 2 s, then back to **Movie**. (Sony re-checks its eye-AF setting here.)
11. Point at the same face for 10 s. **Look for a small box on the eye** instead of the face box. If the person turns
    the head, does it follow the eye?
12. Still in Movie, **record a 10 s clip** of the face. Watch the box while recording. Stop.
13. Mode dial to **P**: half-press on the face. Eye AF should work as usual in photo.

### D. Turn it off again
14. **MENU → MODS → Eye AF Movie test → OFF**. Mode dial **P**, wait 2 s, back to **Movie**. Point at the face: it
    should be back to the stock face box.

### E. Logs, then stock
15. **MENU → Setup → USB Connection → Mass Storage**, plug in USB, then:
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
16. Unplug, **battery out** for 10 s (back to stock).

### Tell me
- Step 8 (stock): face box only?
- Step 11 (mod ON): box on the eye, or still the face box?
- Step 12 (recording): did it stay on the eye?
- Step 13 (photo): Eye AF normal?
- Step 14 (OFF): back to the face box?

## Log (`eyeaf_movie.log`)
`ea_on 00000002` = patched, `ea_off 00000001` = stock again. `ea_bad …` = unexpected bytes, nothing written.
`ea_rec_skip` = switched while recording, nothing written. `ea_other` = already patched by someone else, left alone.
`ea_rollback` = the write didn't read back, stock bytes put back.

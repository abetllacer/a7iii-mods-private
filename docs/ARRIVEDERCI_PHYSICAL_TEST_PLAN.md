# Arrivederci Cinema — Physical Camera Validation Plan (`ILCE-7M3` FW `4.04`)

**DO NOT execute any step below without explicit owner approval.**

## Pre-Test Requirements
- **Camera:** Sony A7 III (`ILCE-7M3`), Firmware `4.04` ONLY, **fully charged battery**, Bluetooth OFF, USB Connection = Mass Storage.
- **Media:** Disposable or backed-up SD card (no valuable footage).
- **Scene:** Tripod-mounted, fixed manual exposure, fixed manual WB (5600 K), controlled lighting, ColorChecker (or reference chart), neutral gray ramp, skin-tone target, highlight & shadow targets.
- **Pack:** Isolated pack `experimental/arrivederci_cinema/` (`MLV2.TAR` `e1fe7874…`, `libJit.so` `77b22574…`) — excludes `FilmSims3D`, `RecipeLab`, `ArriCurves`. Keep `Pro422Advanced` and `Sixk2430` OFF during Steps 1–10.

## Gated Test Order
1. **Read-only preflight:** Cold battery pull (15 s), power ON in Movie Mode **PP8 (S-Log3 / S-Gamut3.Cine)**, `XAVC S HD 24p 50M`. Run `../../.venv/bin/python run_a7m3_ram_test.py --check` and confirm `PREFLIGHT READY: detected 054C:0C02`.
2. **RAM load & stock baseline clip:** Load `experimental/arrivederci_cinema/MLV2.TAR` via `sudo ../../.venv/bin/python run_a7m3_ram_test.py --run`. Before enabling Arrivederci Cinema, record a 5 s **stock PP8 baseline clip**.
3. **First activation & UI verification:** Open **MENU → MODS → Arrivederci Cinema → ON**. Verify:
   - Zero-blink bottom GPU carousel dock appears cleanly in live view (LCD & EVF).
   - No `ERR` indicator; `NEUTRAL 709` visibly transforms live view from flat S-Log3 to Rec.709.
4. **Preset cycling & STOCK restoration:** Press `LEFT`/`RIGHT` across all 8 presets (`0..7`). Select **`0: STOCK (OFF)`** and verify live view immediately returns to flat S-Log3.
5. **Recording lockout check:** Press `ENTER` to lock `NEUTRAL 709`, start `REC`, confirm stable recording with no dropped frames or freezes. Re-open dock check if attempted during REC: preset changes must be refused (`AC_ERR_REC_ACTIVE`).
6. **All presets recorded MP4 comparison:** Record 5 s clips for `STOCK (OFF)`, `NEUTRAL 709`, `ARRI CLASSIC`, and `S-CINETONE` (1080p 24p, then 4K 24p). Compare decoded MP4 frames against `fit_cube_a7m3.py` reference output; verify whether MP4 pixels are transformed (not just live-view monitoring) and note container color metadata tags.
7. **Repeated switching stress test:** Cycle presets 20+ times, toggle `Arrivederci Cinema` ON/OFF 5 times, enter/exit MENU and Playback, switch LCD ↔ EVF.
8. **Normal shutdown persistence check (CRITICAL):** Leave an active preset ON (do **not** select STOCK), power OFF normally with the switch, wait 10 s, power ON (without loading mods). Record a 5 s PP8 clip and verify it is **100% identical to the Step 2 stock PP8 baseline** (proving zero `Backup.bin` persistence).
9. **Cold battery reset check:** Pull battery 15 s, reinsert, confirm stock PP8.
10. **Extended recording & thermal stability:** Record 5–10 min clip in 4K 24p with `ARRI CLASSIC` active; verify zero abnormal heat, zero dropped frames, clean file close.
11. **Integration with non-conflicting mods:** Enable `Cinema HUD`, `Face Track 120p`, and `Pro 422 Advanced` one by one and verify coexistence.

## Immediate Stop Criteria
Stop immediately and pull battery (15 s) on: any unexpected restart, black frame, corrupted MP4, abnormal heat, failed stock restoration, `ERR` code in dock, or any persistent change after normal shutdown. Fetch RAM logs via `sudo ./.venv/bin/python fetch_camera_logs.py` before battery pull if the camera is still responsive.

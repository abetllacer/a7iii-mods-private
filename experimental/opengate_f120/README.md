# Face Track 120p + Open Gate — TEST pack (Open Gate a15c)

**NOT camera-tested.** RAM-only, like every pack. A battery pull puts the camera back to stock.

| File | SHA-256 |
|---|---|
| `MLV2.TAR` (409,600 B) | `03abe2cbae3dd8e9b42f07ebbee8a16cd2c7261ccb65d3e59472d71e2d5a956b` |
| `libJit.so` (17,116 B) | `97950f59e0c17d021b99cce8b795a115cf3bf855b044dfad254ad3963def292e` |

Built by `tools/cinema/build_ogrowtest_pack.py --f120test` from `experimental/final_update_v4/` (the final pack you
verified on 2026-12-23, left unchanged). **One change:** Open Gate a15b → **a15c** (`636dce7f…`).

## What changed
- Before: with **Face Track 120p ON**, Open Gate refused to turn on in every mode (`refused_face120p_on`).
- Now: Face Track 120p may stay ON, in every Open Gate mode, HD 120p included.
- Why that was a refusal: a precaution from the first Open Gate port (2026-12-20). The two mods share no memory byte:
  Face Track changes 5 code spots in the camera's real-time core plus menu tables in Linux, and Open Gate changes
  the sensor / front-end tables. Neither writes or checks the other's bytes (overlap tool `og_footprints.py`).
- Open Gate still reads Face Track's 5 spots and logs `f120=on`. If they can't be read, it still refuses.
- Turning Face Track OFF or ON while Open Gate is ON rewrites nothing (`same_tables` in the log).
- Everything else is exactly v4.

## What we don't know yet (that's what the test is for)
- Whether face detection finds faces in the taller 120p Open Gate picture.
- Whether the face box (and the focus) sits **on the face** everywhere in the frame, especially near the top and
  bottom, which are the parts Open Gate adds.
- Whether 120p still records smoothly with the face detector running on the bigger picture.

## Camera steps (about 5 minutes, NTSC)
1. **Full Cold Reset** (battery out, wait, battery in), because v4 is still loaded.
2. Load this pack:
   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/opengate_f120
   ```
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```
   The bundle line must show `MLV2.TAR: 409600 B  sha256=03abe2cb…`.
3. Unplug USB. **Press MENU once, then close it.**
4. MENU → focus settings: **Face/Eye Prty in AF ON** (and the Focus Area you normally use for face tracking).
5. Press **Playback** → MENU → Record Setting **XAVC S HD 60p** → MODS → **Face Track 120p ON** → MODS →
   **Open Gate 3:2 ON** → close the menu → leave Playback. Quick look: 60p Open Gate, face box on a face.
6. Press **Playback** → MENU → Record Setting **XAVC S HD 120p** → close the menu, wait 2 s → leave Playback.
   (Starting at 60p and switching to 120p is also how Face Track 120p likes to start.)
7. Check the live view:
   - clean 3:2 picture, no half-screen glitch;
   - a face box appears on a face;
   - frame the face near the **top**, the **middle** and the **bottom** of the picture: the box should stay on the
     face each time, and focus should follow it.
8. Record **10 s** while the face moves around the frame (clip 1).
9. Reference: **Playback** → MODS → **Open Gate OFF** → leave Playback → record **5 s** of the same, stock 120p with
   Face Track (clip 2).
10. Plug USB and fetch the logs:
    ```bash
    sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
    ```
    Then mount the card so the clips can be checked.

**If something goes wrong:** a glitchy or frozen live view → press Playback once, then fetch the logs. If the camera
hangs or restarts → battery out and in (back to stock), then tell me what you were doing.

## Tell me
- Did the face box show in 120p Open Gate? Did it stay on the face at the top, middle and bottom?
- Was the live view clean, and did the clip look smooth?

## Camera result 1 (2026-12-23 15:00, logs `camera_logs/20261223_150044`, pack `03abe2cb…`)
Owner: "its working i think".
- Open Gate a15c: ON at HD 120p with `f120=on`, all checks passed (`final_rb=ok units=291 st=ok`), 3:2 tag written.
- Face Track 120p: its 5 camera-core spots patched, face detection enabled (`f120_rtos 01010001`), detector picture
  2016 × 1136 (`f120_csz 047007e0`).
- Cinema HUD: detected HD 120p Open Gate (Centred).
- Clip C0019: 1920 × 1080, 119.88p, 1920 frames, 16 s, ~99 Mb/s, **no repeated frames**.
- **Sony's log** (copied at the Playback press): the whole 6.9 KB buffer is one error pair, repeating:
  `Open: ERR_DMM_RET_CODE!: -5, 0x1747, 0x0` then `FATAL! Sequence_HfrMovieSplit.cpp:422`. The 120p sequence
  asks the memory manager to open something (id 0x1747), gets -5, and line 422 resets its state (`+0x640` 1 → 0)
  and carries on. Not in any of the 14 earlier 120p Open Gate logs (Face Track OFF). Not known yet whether Face
  Track 120p on its own (Open Gate OFF) does the same: no Sony log was captured in the 12-18 Face Track tests, and
  Open Gate only copies the log while a 3:2 mode is on.
- **Face boxes: owner-verified** ("Yes, boxes on faces"): the box stayed on the face at the top and bottom of the
  frame in 120p Open Gate with LV Desqueeze.
- Still open: the cause of the repeating Sony memory error above (whether Face Track 120p alone does it too).

## Check 2: does Face Track 120p alone cause the memory error? (no new build, same pack)
Sony's log is an 8 KB ring (0x031A20E4, "RBUF") that old lines stay in until new ones push them out. Open Gate copies
it at the first Playback press after it is ON (oldest line first, file overwritten each copy). So: run Face Track
alone at 120p, then switch to 60p, turn Open Gate ON and press Playback once. The copy still holds the Face
Track-alone lines, followed by the 60p lines. Face Track does nothing at 60p, so any error pairs in the older part
come from Face Track alone.

1. If the camera still has this pack (MODS tab, Open Gate build a15c), carry on; otherwise load it as above.
2. **Playback** → MODS → **Open Gate OFF** → MENU → Record Setting **HD 60p** → MODS → **Face Track 120p ON** →
   MENU → Record Setting **HD 120p** → close the menu → leave Playback.
3. Normal 120p live view with a face in frame for about **30 s**, then record **10 s**.
4. **Playback** → MENU → Record Setting **HD 60p** → MODS → **Open Gate ON** → close the menu → leave Playback.
5. Wait 2 s, press **Playback once**, then plug USB and fetch the logs (don't press Playback again before the fetch).

Reading it: the error pair in the older part of `og_camlog.txt` means Face Track alone causes it (it's Sony's own
behaviour with Face Track, not Open Gate). No error pair means it comes only from the combination.

### Check 2, run 1 (15:11, logs `camera_logs/20261223_151104`): inconclusive
- C0020 (15:09, 120p, 1080 tag) = Face Track alone, as planned.
- Then Open Gate ON at 60p (`OG_ON mode=FHD`), but two more clips were recorded before the Playback press: C0021
  (60p, 3:2 tag) and C0022 (120p, 3:2 tag; 60p tables at 120p until the next Playback switched to FHD120).
- Sony's copy (8 KB, newest last) is all error pairs again (handle now 0x19d6), but it only reaches back into the
  C0022 period (Open Gate + Face Track at 120p). The Face Track-alone part was pushed out.

### Check 2, run 2 (redo, shorter): the pack is still loaded, start from where you are
1. **Playback** → MODS → **Open Gate OFF** → leave Playback (Record Setting stays HD 120p, Face Track stays ON).
2. About **30 s** of live view with a face, then record **10 s**.
3. **Playback** → MENU → Record Setting **HD 60p** → MODS → **Open Gate ON** → close the menu → leave Playback.
4. **Don't record, don't change anything.** Wait 3 s, press **Playback once**, then fetch the logs.

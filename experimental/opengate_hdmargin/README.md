# Open Gate HD 24p margin test — TEST pack (Open Gate a12t, camera-tested 2026-12-22)

## Camera result (2026-12-22, logs `camera_logs/20261222_230916`)

All three applied (106 units, 108 bytes) and restored cleanly (err=0). All three fail the same way:

| HD Test | Clip | Frames | Repeated frames |
|---|---|---|---|
| +4 | C0058 | 180 | **50 %** |
| +12 | C0059 | 396 | **48 %** |
| +16 spare | C0060 | 108 | **50 %** |

Sony's log: `Lost CAMOUT_V` + `S-Ele Refresh` every 4 frames, as before. So the limit is not the height
(even 4 rows fail) and spare core lines don't help.

**New clue:** every taller HD clip (C0045 +208, C0056 +16, C0058-C0060) has the **same 5 damaged rows at the
bottom** (chroma ringing, then 2 dark green-tinted rows blended with zeros), whatever the height. The smooth
clips (+0, 3:2 only, stock) and the working 4K / 6K-path Open Gate clips (C0014-C0020, C0047, C0048) are clean.
The frame is always a couple of rows short at the bottom.

**Likely cause:** on 4K, Sony's front end already scales vertically (6K → 4K, step 5818) and R726 only changes
the ratio (6888). On HD the front end copies rows 1:1 (step 4096, scaling off) and the recipe switches scaling
on. The HD front-end record lacks the 4K record's scaler set-up: e.g. `+0x1F0` is 1 on 4K and 0 on HD, and
about 25 other fields are set on one record and zero on the other. Upstream needed many camera rounds to get the
4K scaler right; on HD it was never used.


Test pack only, never the final pack. It is the final pack 2026-12-22b with one change: `OpenGate7M3.mod`
a10 → **a7mods-a12t**, the HD test build.

## Why this test

The bisect test (a12s, `../opengate_hdbisect/`) showed:
- the defect-mask origin guess and the CalcRC 3:2 byte are fine (0 % repeated frames);
- **+16 rows** repeats every second frame, like every taller picture before (+16 to +208).

So the extra rows themselves break Sony's HD 24p drive. Sony's log says `Lost CAMOUT_V`: the bottom of the
picture does not arrive before the next frame starts. Two simple ideas are left:

1. **The limit is very small.** Maybe a few extra rows fit and 16 is already too many.
2. **The camera core needs more spare lines.** The recipe makes the core frame exactly as tall as the
   picture plus Sony's 8 spare lines. If the taller picture arrives a little late, the core frame ends before
   it. This test gives the core 48 more spare lines (core frame 1218 lines instead of 1170; still inside the
   sensor's frame time).

| HD Test | Picture | Core frame | If it's smooth | If it stutters |
|---|---|---|---|---|
| **+4** | +4 rows | 1158 lines | a small height works | even 4 rows break it |
| **+12** | +12 rows | 1166 lines | the limit is 12 to 16 | the limit is under 12 |
| **+16 spare** | +16 rows | 1218 lines (+48 spare) | spare lines fix it: the way to 60p | spare lines don't help |

The defect-mask origin stays at stock in all three. The picture looks almost stock (a few extra rows), and
the 3:2 file tag still says 1920 × 1280, so clips look stretched on a computer. Ignore that; only smoothness
matters.

## What the test build does

- Menu **Open Gate 3:2** gets a third item, **HD Test: +4 | +12 | +16 spare**.
- **XAVC S HD 24p** at ON, 6K 24p/30p **OFF**: applies the picked test. With 6K ON it refuses and writes nothing.
- **XAVC S 4K 24p** at ON: R726, as in the final pack.
- Any other Record Setting: refused, nothing written.
- A new HD Test pick takes effect at the next ON. Turn Open Gate **OFF** first.
- OFF restores every byte. Stock bytes are checked before each write, and every write is read back.

## Camera steps

Before you start: **pull the battery**. This unloads the old test pack and switches 6K OFF.
Then put the battery back in, power on, and connect USB.

1. On the camera: **MENU → File Format: XAVC S HD**, **Record Setting: 24p 50M**.
2. On the Mac, load the pack:

   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/opengate_hdmargin
   ```

   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```

3. Unplug USB. Press **MENU** once, then close it.
4. Press **Playback**. **MENU → MODS → Open Gate 3:2 → HD Test: +4**, then **Open Gate 3:2 → ON**.
   Leave the menu.
5. Mode dial to **Movie**. Note whether the live view is smooth or stutters.
6. Record a **10-second clip** of something moving (your hand, or a fan). Then press **Playback** and
   wait 2 seconds.
7. In Playback: **Open Gate OFF → HD Test: +12 → Open Gate ON**. Repeat steps 5 and 6.
8. In Playback: **Open Gate OFF → HD Test: +16 spare → Open Gate ON**. Repeat steps 5 and 6.
9. In Playback: **Open Gate OFF**.
10. Plug USB back in and fetch the logs:

    ```bash
    sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
    ```

    Then put the card in the Mac.

If the picture breaks badly or the camera restarts, stop. Fetch the logs if you can. A battery pull puts
everything back to stock.

## Files

- `MLV2.TAR` 399360 B `95f75f4526dddd14947882acbe48d76bc6547312d32cf42ea07cc04eab08a690`
- `libJit.so` 17116 B `1b957e155390a4372f6ade195c3d38887ab1387d29a5eee9fc610eb30ad02903`
- `OpenGate7M3.mod` a7mods-a12t 64672 B `76466874702169601657d07f2dddfae114680932cc804e00c5d299a6ea60cea2`

How it was built:
- Module: `src/opengate_7m3/build_opengate_7m3.py --rowtest` (output `build_rowtest/`).
- Tables: `src/opengate_7m3/og_avcam_sites_rowtest.h`, from
  `tools/opengate/gen_og_fhd.py --variants 0x400:4d:HD4,0x40:12d:HD12,0x1000:16dv48:HD16v --out og_avcam_sites_rowtest.h`.
  - Log names: `mode=HD4` (+4), `mode=HD12` (+12), `mode=HD16v` (+16 spare).
  - Spare lines (`v48`) raise timing row 19 V2 (ROM copy and boot-built copy) and the DFE transfer pair
    `0xFC0A1520` lo / `0xFC0A1564` hi (R726 moves those two together on 4K). The sensor window, FE and DFE
    picture heights get only the extra rows.
  - The public table `og_avcam_sites.h` is unchanged.
- Pack: `tools/cinema/build_ogrowtest_pack.py`. It checks that the production pack and the cinema_update,
  final_update, final_update_v2, fntiles_update, opengate_fhd, opengate_rowtest and opengate_hdbisect folders
  are unchanged.

Emulator: `test_opengate_rowtest_unicorn.py` passes 10 tests:
- the table checks (same sites in all three; core frame, transfer pair and FE height per test; origin at stock);
- apply and exact restore for each test;
- switching tests;
- a leftover test is refused;
- 4K 24p gives R726;
- 6K ON is refused;
- other Record Settings are refused;
- the tag.

The public suite still passes all 90 tests.

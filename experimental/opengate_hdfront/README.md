# Open Gate HD 24p front-end test — TEST pack (Open Gate a12u, camera-tested 2026-12-22)

## Tripod result (2026-12-22, clips C0067 stock / C0068 Full fixed) — SQUEEZE WORKS

**Correction to the handheld verdict below: Full fixed IS squeezed.** On a tripod, the Full fixed clip matches
the stock clip at a vertical scale of **1.184** (expected 1344/1136 = 1.183), horizontal 1.000, centre offset
8 rows; match error 3.3 against 158 with no scaling. That is the full sensor height (about 4038 of 4000 sensor
rows) in a 1080p frame, desqueeze 1.185 = 16:9 -> 3:2. The handheld TV measurement was thrown off by
perspective.

- C0068: High, 1920x1080, 23.976p, 216 frames, **0 repeated frames**, bottom rows clean.
- Logs could not be fetched (USB did not answer); the clips are the evidence.
- So **1080p 24p Open Gate works on Sony's own HD 24p drive**, without the 6K mode.

## Camera result (2026-12-22, logs `camera_logs/20261222_232428`) — SMOOTH (handheld squeeze check was wrong)

All three applied and restored cleanly (HD16f 80 units / 82 bytes, HD208f 85 / 163, FEstk 41 / 43; every restore
err=0). You saw a clean live view in all three.

| HD Test | Clip | Frames | Repeated frames | Bottom rows |
|---|---|---|---|---|
| +16 fixed | C0061 | 168 | **0 %** | clean |
| Full fixed | C0062 | 180 | **0 %** | clean |
| FE stock | C0063 | 120 | **0 %** | clean |

Sony's log copy has **no** `Lost CAMOUT_V` line, the first clean log on the HD drive with extra rows.

**The front-end fix works:** the 26 after-scaler fields were the cause of every repeated frame and the damaged
bottom rows in a11-a12t.

**(Wrong, see the tripod result above.) Handheld, Full fixed looked not squeezed.** The 16:9 TV in the shot (handheld) measures width/height about 1.86 in C0062
and 1.89 in C0063; a 0.845 vertical squeeze would give about 2.2. The front end most likely kept rows 1:1 and
dropped the extra rows: its vertical step (4846) is not applied on the HD drive. Record 28 shows that this
record class can scale vertically, so something else on the HD path (another field, the drive descriptor or the
code that programs the front end) leaves the vertical scaler off. Not yet found.

### Offline trace after the test (2026-12-22)

- Each mode set, `0x63ccb740` -> `0x63cccbc8` picks the record (`0x637872C4`) and `0x63ccca90` copies it into the
  front-end setup struct. Then `0x63ccb252` -> `0x635c96e8` -> `0x63783510` writes 13 registers straight from that
  copy (record `+0x1E4..+0x214`): `0x820, 0x828, 0x82C, 0x804, 0x808, 0x884`, and the scaler block
  `0x11200` (phase), `0x11204` (input), `0x11208` (crop), `0x1120C` (output), **`0x11210` (V/H step)**,
  `0x11218`, `0x1121C`.
- No check sits between the record's step and the register, and no record field separates the vertically
  scaled records (4, 7, 15, 22, 24, 27, 28, 29) from the 1:1 ones other than the step itself. So the 4846 step
  should have reached the scaler.
- A second, rougher measurement of the lit TV screen agrees: width/height 2.19 (Full fixed) vs 2.11 (FE stock),
  a 4 % difference against the 18 % a squeeze would give.
- Still unknown: does the HD front end ignore the step and keep the top 1136 of 1344 rows (picture shifted up
  about 9 %, same scale), or does a later stage undo the squeeze? A tripod pair (stock vs Full fixed, same
  spot) tells these apart without a new build.


Test pack only, never the final pack. It is the final pack 2026-12-22b with one change: `OpenGate7M3.mod`
a10 → **a7mods-a12u**, the HD test build.

## Why this test

Every taller HD picture so far (a11, a12r, a12s, a12t: +4 to +208 rows) repeated every second frame, and every
one had the **same 5 damaged rows at the bottom**. The working 4K Open Gate clips don't.

The cause found offline: the camera's front end shrinks the extra rows back to the normal 1136 rows. The fields
**before** its vertical scaler must grow with the extra rows; the fields **after** it must stay at 1136.
- The HD recipe copied R726's changes by position from the 4K front-end record. The 4K record places its scaler
  at a different point, so on HD the recipe also raised **26 fields that sit after the scaler**. Those stages then
  wait for rows that never come. That explains the short frame, the damaged bottom rows, and the repeats.
- Sony's own record 28 shows the right split. It is the same kind of record as HD's, with vertical scaling on
  (1340 rows in, 1196 out): before-scaler fields follow 1340, after-scaler fields follow 1196.

a12u raises only the 39 fields before the scaler (and the scaling step). The 26 after-scaler fields stay stock.

| HD Test | What it does | If it's smooth |
|---|---|---|
| **+16 fixed** | +16 rows, fixed front end | the fix works |
| **Full fixed** | full 3:2 height (+208 rows), fixed front end | 1080p Open Gate on Sony's HD 24p mode, the base for 60p |
| **FE stock** | +16 rows from the sensor, front end left stock (control) | the sensor side is fine with extra rows |

Expected look:
- **+16 fixed** and **FE stock** look almost stock.
- **Full fixed** looks squeezed, like 4K Open Gate: more picture at the top and bottom. It may show faint
  yellow/blue horizontal lines. That's the defect-mask guess, cosmetic only.
- The 3:2 file tag says 1920 × 1280 in every test. **Full fixed** clips should look right on a computer; the
  other two look stretched. Ignore that; check smoothness and the bottom rows.

## What the test build does

- Menu **Open Gate 3:2** gets a third item, **HD Test: +16 fixed | Full fixed | FE stock**.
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
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/opengate_hdfront
   ```

   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```

3. Unplug USB. Press **MENU** once, then close it.
4. Press **Playback**. **MENU → MODS → Open Gate 3:2 → HD Test: +16 fixed**, then **Open Gate 3:2 → ON**.
   Leave the menu.
5. Mode dial to **Movie**. Note whether the live view is smooth or stutters.
6. Record a **10-second clip** of something moving (your hand, or a fan). Then press **Playback** and
   wait 2 seconds.
7. In Playback: **Open Gate OFF → HD Test: Full fixed → Open Gate ON**. Repeat steps 5 and 6.
8. In Playback: **Open Gate OFF → HD Test: FE stock → Open Gate ON**. Repeat steps 5 and 6.
9. In Playback: **Open Gate OFF**.
10. Plug USB back in and fetch the logs:

    ```bash
    sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
    ```

    Then put the card in the Mac.

If the picture breaks badly or the camera restarts, stop. Fetch the logs if you can. A battery pull puts
everything back to stock.

## Files

- `MLV2.TAR` 399360 B `fe40f64a59d6d38db0e4426fc615b654e09400e350184aa609b987f656a738d7`
- `libJit.so` 17116 B `ae07e863773b03a0ce9fa328e32148b630d6e917407a14bbb6b72fd5c8b7bf2f`
- `OpenGate7M3.mod` a7mods-a12u 62436 B `c64b12da3dc831fcc2241716cfcc27464b10f94910b6a97f7538f996c6e89cee`

How it was built:
- Module: `src/opengate_7m3/build_opengate_7m3.py --rowtest` (output `build_rowtest/`).
- Tables: `src/opengate_7m3/og_avcam_sites_rowtest.h`, from
  `tools/opengate/gen_og_fhd.py --variants 0x400:16df:HD16f,0x40:208f:HD208f,0x1000:16ds:FEstk --out og_avcam_sites_rowtest.h`.
  - Log names: `mode=HD16f` (+16 fixed), `mode=HD208f` (Full fixed), `mode=FEstk` (FE stock).
  - `f` = FE before-scaler fields only (`gen_og_fhd.fe_class`, record 28 rule); `s` = FE record 12 untouched;
    `d` = defect-mask origin left stock (Full fixed uses the a11 origin guess).
  - Units per test: 79 / 84 / 40, plus the shared CalcRC 3:2 byte.
  - The public table `og_avcam_sites.h` is unchanged.
- Pack: `tools/cinema/build_ogrowtest_pack.py`. It checks that the production pack and the cinema_update,
  final_update, final_update_v2, fntiles_update, opengate_fhd, opengate_rowtest, opengate_hdbisect and
  opengate_hdmargin folders are unchanged.

Emulator: `test_opengate_rowtest_unicorn.py` passes 10 tests:
- the table checks (no after-scaler FE word written; raw/used input heights and V step per test; FE stock
  writes no FE word; core frame and transfer pair per test; origin per test);
- apply and exact restore for each test;
- switching tests;
- a leftover test is refused;
- 4K 24p gives R726;
- 6K ON is refused;
- other Record Settings are refused;
- the tag.

The public suite still passes all 90 tests.

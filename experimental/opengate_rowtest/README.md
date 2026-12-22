# Open Gate HD 24p row-size test — TEST pack (Open Gate a12r, camera-tested: all heights fail)

Test pack only. It is never the final pack. It is the final pack 2026-12-22b with one change: `OpenGate7M3.mod`
is a10 → **a7mods-a12r**, the row-test build.

## Camera result (2026-12-22 22:29, logs `camera_logs/20261222_222955`, clips C0051–C0053)

**Every height fails the same way.**
- Applied and restored cleanly each time: units 107 / 110 / 111, `st=ok`, OFF `err=0`.
- All three clips (XAVC S HD 24p 50M, 4:2:0 8-bit) repeat every second frame from the first frame. Owner:
  the live view glitches, mixing the current picture with an older one. Same as a11 at +208.

  | Clip | HD Rows | Repeated frames (YDIF < 1) |
  |---|---|---|
  | C0051 | +16 | 99 of 156 (63%) |
  | C0052 | +64 | 74 of 144 (51%) |
  | C0053 | +128 | 82 of 156 (53%) |

- Sony's log copy (taken after the +128 clip) shows `Lost CAMOUT_V` + `S-Ele Refresh` every 4–8 frames,
  `sgc2 vq:0x004b`. That is the same value as a11b. The working 6K-path run (a12) has none.

What it means:
- It is **not a size limit**. Any change to the HD drive's height breaks it.
- It is **not frame timing**. The camera timing table holds sensor (h1, v1) and core (h2, v2), with frame clocks
  = h1 × v1 × 2 at 72 MHz. HD 24p (row 19: 455 × 3300 sensor, 910 × 1154 core) uses 70% of the frame for the
  core. +16 makes that 71%. For comparison, 4K 24p uses 96%, and R726 shortens its line period to stay at 98%.
- The recipe has only one row-independent change: DFE register `0xFC0A1D14`, the "defect-mask origin", set
  106 → 0. That value is a guess. The other non-height change is the CalcRC 3:2 byte shared with R726. Either
  those are the cause, or a height-chain unit was missed. A missed unit would break any non-zero height in the
  same way.
- Proposed next test, on 24p: three options.
  - +0: the D14 guess and the CalcRC byte only.
  - +16 with D14 left at stock.
  - CalcRC byte only.

  These separate the possible causes.



Every attempt to make the **1080p** picture taller has failed the same way. Sony's camera log says
`Lost CAMOUT_V`: the camera core misses its frame deadline.
- December, drive 0x44 at full 3:2 height: broken live view.
- a11 FHD24 (the 1080p 24p mode plus 208 rows): every second frame repeated.

Routes built on the 4K mode never show this (4K Open Gate, and 1080p 24p through the 6K path in a12). For
1080p 60p Open Gate we need to know why. This pack tries three small heights on the normal 1080p 24p mode:

| HD Rows | Extra sensor rows | Picture height read |
|---|---|---|
| +16 | 16 | stock + 16 rows (sensor window 347–577) |
| +64 | 64 | stock + 64 rows (275–601) |
| +128 | 128 | stock + 128 rows (179–633) |

How to read the result:
- **Small steps smooth, big steps break:** something has a size limit (most likely a memory buffer
  sized for 1146–1149 lines). That is what 60p would then have to get past.
- **Even +16 breaks:** the cause is in *how* the 1080p mode is changed, not how much. That is where to look next.
- **All three smooth:** the limit sits between +128 and +208. A finer test follows.

Each variant is the a11 FHD24 recipe with a different row count: the same units, only the sensor window, the
image-stage heights and the squeeze step change. The output is still squeezed to the stock 1080p size, so
everything after the camera core sees normal HD.

## What the row-test build does

- Menu **Open Gate 3:2** gets a third item, **HD Rows: +16 | +64 | +128**.
- **XAVC S HD 24p** at ON, 6K 24p/30p **OFF**: applies the picked variant.
  - With 6K ON it refuses and writes nothing (`refused_6k_on`).
- **XAVC S 4K 24p** at ON: R726, as in the final pack.
- Any other Record Setting: refused, nothing written.
- To switch variants, turn Open Gate **OFF** first. A new HD Rows pick only takes effect at the next ON.
  - Switching straight from one variant to another also restores the first variant before writing (emulator-tested).
- OFF restores every byte. Stock bytes are checked before each write, and every write is read back.
- The 3:2 file tag still says 1920 × 1280, so these clips will look stretched on a computer. Ignore that:
  this test is only about **smooth motion**.
- The LCD desqueeze is tuned for the full 3:2 squeeze, so the live view shape will look off. Ignore that too.

## Camera steps

Before you start: **pull the battery**. This unloads the old test pack and switches 6K OFF.
Then put the battery back in, power on, and connect USB.

1. On the camera: **MENU → File Format: XAVC S HD**, **Record Setting: 24p 50M**.
2. On the Mac, load the pack:

   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/opengate_rowtest
   ```

   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```

3. Unplug USB. Press **MENU** once, then close it.
4. Press **Playback**. **MENU → MODS → Open Gate 3:2 → HD Rows: +16**, then **Open Gate 3:2 → ON**. Leave the menu.
5. Mode dial to **Movie**. Note whether the live view is smooth or stutters.
6. Record a **10-second clip** of something moving (wave your hand, or a fan). Then press **Playback** and
   wait 2 seconds.
7. In Playback: **Open Gate OFF → HD Rows: +64 → Open Gate ON**. Then repeat steps 5 and 6.
8. In Playback: **Open Gate OFF → HD Rows: +128 → Open Gate ON**. Then repeat steps 5 and 6.
9. In Playback: **Open Gate OFF**.
10. Plug USB back in and fetch the logs (your Fn shortcut, or `--fetch-logs`). Then put the card in the Mac.

Tell me for each of +16, +64 and +128: was the live view smooth or stuttery?

If the picture breaks badly or the camera restarts, stop. Fetch the logs if you can. A battery pull puts
everything back to stock.

## Files

- `MLV2.TAR` 399360 B `d5dec9f15f41a2a757684052792fcad4a5c8813ff77ec5ee902cce3132e577a3`
- `libJit.so` 17116 B `edb87d558d979964d344b0288a5dea863dbf1f47e52e4b9ccb4c6364de4bf4a3`
- `OpenGate7M3.mod` a7mods-a12r 65180 B `e8801b252f0465971dd61e8c9fb949f01f87d0d279793ce2b244c2bca262edc4`

How it was built:
- Module: `src/opengate_7m3/build_opengate_7m3.py --rowtest` (`-DOG_ROWTEST=1`, output `build_rowtest/`).
- Tables: `src/opengate_7m3/og_avcam_sites_rowtest.h`, from
  `tools/opengate/gen_og_fhd.py --variants 0x400:16,0x1000:64,0x40:128 --out og_avcam_sites_rowtest.h`.
  - Unit counts: 106 / 109 / 110, each plus the shared CalcRC byte.
  - The variants share the HD sites. Only one is ever applied.
  - The public table `og_avcam_sites.h` is unchanged (`--check` passes).
- Pack: `tools/cinema/build_ogrowtest_pack.py`. It checks that the production pack and the cinema_update,
  final_update, final_update_v2, fntiles_update and opengate_fhd folders are unchanged.

Emulator: `test_opengate_rowtest_unicorn.py` passes 10 tests:
- the table checks;
- apply and exact restore for each variant;
- switching variants;
- a leftover variant is refused;
- 4K 24p gives R726;
- 6K ON is refused;
- other Record Settings are refused;
- the tag.

The public suite still passes all 90 tests.

The public module rebuilt from this source is 59856 B, sha `87d7915c…`. It differs from the a12 one in the
opengate_fhd pack only by the two extra mode names and the shared FHD check. Same behaviour: the 90 tests
pass on it.

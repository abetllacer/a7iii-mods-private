# Open Gate HD 24p bisect test — TEST pack (Open Gate a12s, camera-tested 2026-12-22)

## Camera result (2026-12-22, logs `camera_logs/20261222_225530`)

All three applied and restored cleanly (HD0 2 bytes, HD16s 108 bytes, RC32 1 byte, every restore err=0).

| HD Test | Clip | Frames | Repeated frames | You saw |
|---|---|---|---|---|
| +0 | C0055 | 216 | 0 % | fine |
| +16 D14 | C0056 | 396 | **50 %** (every second frame) | — |
| 3:2 only | C0057 | 156 | 0 % | fine in live view and recording |

(C0054, 24 frames, is a short extra clip, 0 % repeats. Repeats are counted as frame-to-frame changes near zero.)

**Verdict:** the defect-mask origin guess and the CalcRC 3:2 byte are both innocent. The break comes from the
height changes themselves: any extra rows on the HD 24p drive repeat every second frame, with the defect-mask
origin at stock too. Follow-up: the margin test `../opengate_hdmargin/` (a12t).


Test pack only, never the final pack. It is the final pack 2026-12-22b with one change: `OpenGate7M3.mod`
a10 → **a7mods-a12s**, the HD test build.

## Why this test

The row-size test (a12r, `../opengate_rowtest/`) showed that **every** taller 1080p picture on Sony's HD 24p
drive repeats every second frame: +16, +64, +128 and +208 rows alike. Sony's log says `Lost CAMOUT_V`.
It is not a size limit and not frame timing. The 1080p recipe has three possible culprits:

1. **The defect-mask origin guess.** DFE register `0xFC0A1D14` set 106 → 0 in every variant. It is the only
   change that does not depend on the row count. Upstream says a wrong origin gives yellow/blue row lines, but
   on the HD path that has never been checked.
2. **The CalcRC 3:2 byte** (`0x635D6432` 0x14 → 0x0E). It is shared with R726, and R726 works on 4K. On the HD
   path it may act differently.
3. **A height setting the recipe misses.** Any non-zero height would then break the same way.

| HD Test | Writes | If it stutters | If it's smooth |
|---|---|---|---|
| **+0** | origin guess + 3:2 byte (2 values) | culprit 1 or 2 | not 1 or 2 alone |
| **+16 D14** | +16 rows, origin left at stock (105 values + 3:2 byte) | culprit 2 or 3 | culprit 1 |
| **3:2 only** | the 3:2 byte alone | culprit 2 | not 2 |

Expected look:
- **+0** and **3:2 only** crop the picture's sides and stretch it, like upstream's first 3:2 test. That is
  expected; only smoothness matters.
- **+16 D14** looks almost stock.
- The 3:2 file tag still says 1920 × 1280, so the clips look stretched on a computer. Ignore that.

## What the test build does

- Menu **Open Gate 3:2** gets a third item, **HD Test: +0 | +16 D14 | 3:2 only**.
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
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/opengate_hdbisect
   ```

   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```

3. Unplug USB. Press **MENU** once, then close it.
4. Press **Playback**. **MENU → MODS → Open Gate 3:2 → HD Test: +0**, then **Open Gate 3:2 → ON**.
   Leave the menu.
5. Mode dial to **Movie**. Note whether the live view is smooth or stutters.
6. Record a **10-second clip** of something moving (your hand, or a fan). Then press **Playback** and
   wait 2 seconds.
7. In Playback: **Open Gate OFF → HD Test: +16 D14 → Open Gate ON**. Then repeat steps 5 and 6.
8. In Playback: **Open Gate OFF → HD Test: 3:2 only → Open Gate ON**. Then repeat steps 5 and 6.
9. In Playback: **Open Gate OFF**.
10. Plug USB back in and run `--fetch-logs` on the Mac. Then put the card in the Mac.

Tell me for each test: was the live view smooth or stuttery?

If the picture breaks badly or the camera restarts, stop. Fetch the logs if you can. A battery pull puts
everything back to stock.

## Files

- `MLV2.TAR` 399360 B `e89369caace1a9b59f6016d4e6eb66b59e10c672daa781fc2cacba019375ea9f`
- `libJit.so` 17116 B `95d0b7332cc63a500b23c8c2b871b6456065284935feb0f39aea8b333cd4aabf`
- `OpenGate7M3.mod` a7mods-a12s 60492 B `c821eba8c8388b0a613f82fe0dc979c52ce8d226a01975ba30ed6ecb6fadd445`

How it was built:
- Module: `src/opengate_7m3/build_opengate_7m3.py --rowtest` (output `build_rowtest/`).
- Tables: `src/opengate_7m3/og_avcam_sites_rowtest.h`, from
  `tools/opengate/gen_og_fhd.py --variants 0x400:0:HD0,0x40:16d:HD16s,0x1000:tbb:RC32 --out og_avcam_sites_rowtest.h`.
  - Log names: `mode=HD0` (+0), `mode=HD16s` (+16 D14), `mode=RC32` (3:2 only).
  - The public table `og_avcam_sites.h` is unchanged.
- Pack: `tools/cinema/build_ogrowtest_pack.py`. It checks that the production pack and the cinema_update,
  final_update, final_update_v2, fntiles_update, opengate_fhd and opengate_rowtest folders are unchanged.

Emulator: `test_opengate_rowtest_unicorn.py` passes 11 tests:
- the table checks (+0 writes only the origin word; +16 D14 lacks it; 3:2 only has no own unit);
- apply and exact restore for each test;
- switching tests;
- 3:2 only writes exactly one byte;
- a leftover test is refused;
- 4K 24p gives R726;
- 6K ON is refused;
- other Record Settings are refused;
- the tag.

The public suite still passes all 90 tests.

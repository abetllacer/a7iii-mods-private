# Open Gate 1080p 24p — TEST pack (Open Gate a11)

**Not camera-tested yet.** Test pack, not the final pack. It is the final pack 2026-12-22b with one change:
Open Gate a10 → a11. All other 11 mods are byte-for-byte the final pack's.

## What a11 adds

Open Gate now looks at the **Record Setting** when you turn it ON:

| Record Setting at ON | What Open Gate applies |
|---|---|
| XAVC S 4K, 24p | R726, exactly as in a10 (camera-tested) |
| XAVC S HD, 24p | **FHD24 (new):** 1080p 3:2 |
| anything else | refused, nothing written |

FHD24 uses the same method as R726, on the HD 24p path:
- the sensor reads 208 more rows (the full 3:2 height, binned like stock HD);
- the front end squeezes them into the normal 1920 × 1080 picture, so every later stage keeps its stock size;
- the readout pace (transfer period 910) stays stock, so the timing has room (about 83 % busy);
- the file is tagged 1920 × 1280 (3:2), like the 4K clips are tagged 3840 × 2560.

Some of it is estimated (the start row of one front-end register, and a boot-made timing copy that the mod checks
before writing). The recording may show problems, for example a band at the bottom of the frame. That is
what this test is for.

## Rules while FHD24 is ON

- **Stay in XAVC S HD 24p.** HD 30p, 60p and 120p share some of the changed settings and are **not safe** while
  FHD24 is ON. Before you change the Record Setting: Playback → Open Gate **OFF**.
- Turn Open Gate ON/OFF only in Playback (or a photo mode), as before.
- Cinema HUD guides: set **MODS → Cinema HUD → Guide Area: Open Gate 3:2**. "Auto" only recognises the 4K Open Gate
  for now.

## Camera steps

Before you start: battery in, USB cable connected, Pro 422 Advanced **OFF** for this first test. NTSC.

1. On the camera: **MENU → Record Setting → XAVC S HD 24p 50M**.
2. On the Mac, load the pack:

   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/opengate_fhd
   ```

   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```

3. Press **MENU** once, then close it.
4. Press **Playback**. **MENU → MODS → Open Gate 3:2 → ON**. Leave Playback.
5. Mode dial to **Movie**. Look at the live view: it should look squeezed (shorter, wider), with more picture
   at the top and bottom than stock.
6. Record a **10-second clip**. Use a tripod if you can, aimed at something with straight lines.
7. Fetch the logs (your Fn shortcut, or `--fetch-logs`).
8. Press **Playback** → **Open Gate OFF**. Then record a **10-second stock HD 24p clip** of the same scene.
9. Fetch the logs again. Put the card in the Mac and tell me.

If the live view or the clip looks broken, or the camera restarts, stop there and fetch the logs if you can.
A battery pull puts everything back to stock.

## Files

`MLV2.TAR` 399360 B `382d11d000d99f2f98b5b459a98aca4af7d91ef14d769b02c759c912725a15ea`;
`OpenGate7M3.mod` a7mods-a11 58380 B `08e3bb4fe210db2feeec8a8ed348eaac9bb5a1f2b9c8dda2889dd1a78fcf2622`.
Built by `tools/cinema/build_ogfhd_pack.py` (checks the production pack and the cinema_update, final_update,
final_update_v2 and fntiles_update folders are unchanged). Tables: `tools/opengate/gen_og_fhd.py`
(110 FHD24 units + the shared CalcRC byte, table sha 8047a5b64a069848). Emulator: 80 tests OK
(70 earlier + 10 FHD24).

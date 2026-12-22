# Open Gate 1080p 24p — TEST pack (Open Gate a12, 6K path, camera-tested)

Test pack, not the final pack. It is the final pack 2026-12-22b with one change: Open Gate a10 → a12. All other
11 mods are byte-for-byte the final pack's (6K 24p/30p included).

## What a12 does

a11's own 1080p tables (FHD24) repeated every second frame on the camera. a12 drops them from the menu and uses
the camera-tested 4K Open Gate (R726) instead:

- The **6K 24p/30p** mod makes XAVC S HD 24p read the sensor through the **4K 24p drive (mode 0x1f)** and scale
  it down to 1080p (camera-verified oversampled HD).
- R726 changes exactly that drive: full sensor height, squeezed into the same output.
- So with 6K ON and **XAVC S HD 24p**, Open Gate ON applies R726, and the HD clip is tagged **1920 × 1280** (3:2).
  The two mods share no memory (checked byte by byte).

| Record Setting at ON | 6K 24p/30p | Open Gate does |
|---|---|---|
| XAVC S HD 24p | ON | **R726 on the 6K path (camera-tested 2026-12-22)** |
| XAVC S HD 24p | OFF | refuses ("6K 24p/30p ON first") |
| XAVC S 4K 24p | OFF | R726, exactly as a10 (camera-tested) |
| XAVC S 4K 24p | ON | refuses (never 4K with 6K) |
| anything else | – | refuses |

While Open Gate is ON on the 6K path: stay in XAVC S HD 24p, and keep 6K ON. Before turning 6K OFF or changing the
Record Setting: Playback → Open Gate **OFF**. Cinema HUD guides: set **Guide Area: Open Gate 3:2**.

## Camera result of a12 (2026-12-22, clips C0047–C0049, logs 20261222_215946) — WORKS

- Open Gate ON on the 6K path: all 209 R726 units written and read back (`lockout sixk=on path=hd24_via_6k`,
  `st=ok`). OFF restored all 209. LV Desqueeze top / centred / off all wrote OK.
- **Smooth:** every frame is new in C0047 and C0048 (no repeated frames), unlike a11.
- **No green line:** the last rows are normal picture.
- **Sony's log is clean:** no "Lost CAMOUT_V", only the start-up lines of the power switch OFF/ON.
- **Squeeze:** the fan's rim (handheld, oscillating fan) measures width/height **1.18** in C0048 where it faces
  the camera vs **1.00** in stock C0049 → vertical 0.845, the same as 4K Open Gate. Files are 1920 × 1080
  23.976p, High 4:2:2 10-bit (same bitrate as the stock 6K clip), tagged **1920 × 1280**; stock C0049 stays 1080.

## Camera result of a11b (2026-12-22, clips C0044–C0046, logs 20261222_213433 / 213614)

- Same as a11: every second frame repeats in C0044 and C0045, last 2 rows green; stock C0046 is clean.
- Sony's own log (og_camlog.txt): **"Lost CAMOUT_V"** followed by **"S-Ele Refresh!"** every 8 frames, with the
  camera core's line counter at ~75 at each loss. The camera core output never finishes a frame on time.

## Camera steps (a12)

Before you start: **pull the battery** (unloads the old test pack). Battery back in, USB connected,
Pro 422 Advanced **OFF**. NTSC.

1. On the camera: **MENU → File Format: XAVC S HD**, **Record Setting: 24p 50M**.
2. On the Mac, load the pack:

   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/opengate_fhd
   ```

   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```

3. Press **MENU** once, then close it.
4. **MENU → MODS → 6K 24p/30p → ON**.
5. Unplug USB. Power switch **OFF, wait 5 seconds, ON** (6K needs this; no battery pull).
6. Press **Playback**. **MENU → MODS → Open Gate 3:2 → ON**. Leave Playback.
7. Mode dial to **Movie**. The live view should look squeezed, with more picture at the top and bottom.
8. Record a **10-second clip**, in focus, of something with straight lines (tripod if you can).
9. Press **Playback** and wait 2 seconds.
10. Plug USB back in and fetch the logs (your Fn shortcut, or `--fetch-logs`).
11. In Playback: **Open Gate OFF** (6K stays ON). Record a **10-second clip of the same scene** from the same spot.
12. Put the card in the Mac and tell me.

If the picture looks broken or the camera restarts, stop and fetch the logs if you can. A battery pull puts
everything back to stock.

## What a11 added (FHD24, now developer menu only)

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

## Files

`MLV2.TAR` 399360 B `345f3db4774d75534d9b18fcc48ccdb3516f6ef831b3e2d7cee8036a4b090b71`;
`OpenGate7M3.mod` a7mods-a12 59860 B `43d8063bccf2d04efc30e4f727cdbe3515ed707b528585f34ffe0dc499a5840b`.
Built by `tools/cinema/build_ogfhd_pack.py` (checks the production pack and the cinema_update, final_update,
final_update_v2 and fntiles_update folders are unchanged). Tables: `tools/opengate/gen_og_fhd.py`
(110 FHD24 units + the shared CalcRC byte, table sha 8047a5b64a069848). Emulator: 90 tests OK
(a12: 15 tests for the 6K path, 4 camera-log copy, FHD24 table checks kept).

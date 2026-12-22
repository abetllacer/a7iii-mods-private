# Open Gate 1080p 24p — TEST pack (Open Gate a11b)

Test pack, not the final pack. It is the final pack 2026-12-22b with one change: Open Gate a10 → a11b. All other
11 mods are byte-for-byte the final pack's.

## Camera result of a11 (2026-12-22, clip C0043, log 20261222_211155)

- ON from Playback applied FHD24 cleanly: 111 units, 213 bytes, every readback OK, T14 slot 19 read (910, 1154).
- The clip records: 1920 × 1080, 23.976p, 50 Mb/s, tagged **1920 × 1280** (3:2), shutter 1/125 throughout.
- **Every second frame is a repeat** (all 77 frame pairs; frame-to-frame change alternates large / almost zero),
  so motion runs at about 12 new pictures per second: the "laggy" live view and clip. The pictures themselves are
  whole, with no tearing.
- The **last 2 rows** of every frame are green (no picture data).
- Upstream reports that this camera model keeps the "no forced restart" bit 0x40 set (our log: `guard_ro=40`), so
  a lost frame sync (`Lost CAMOUT_V`) stutters instead of restarting. Our December 4K full-gate test had the same
  pattern (new picture every few frames, bottom cut off) with `Lost CAMOUT_V` in the camera's own log.
- a11b adds a **read-only copy of the camera's own log** (Sony's lines, e.g. Lost CAMOUT_V, frame timing) at each
  Playback entry while FHD24 is held, saved as `og_camlog.txt` and fetched with the other logs. Nothing else changed.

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

## Camera steps (a11b)

Before you start: if a11 is still loaded, press **Playback → MODS → Open Gate 3:2 → OFF**, then **pull the
battery** (that unloads the old pack). Battery back in, USB connected, Pro 422 Advanced **OFF**. NTSC.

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
6. Record a **10-second clip**. Use a tripod if you can, aimed at something with straight lines and in focus.
7. Press **Playback** and wait 2 seconds (this is when the camera log is copied).
8. Fetch the logs (your Fn shortcut, or `--fetch-logs`).
9. In Playback: **Open Gate OFF**. Then record a **10-second stock HD 24p clip** of the same scene.
10. Put the card in the Mac and tell me.

If the live view or the clip looks broken, or the camera restarts, stop there and fetch the logs if you can.
A battery pull puts everything back to stock.

## Files

`MLV2.TAR` 399360 B `5ba158dc025db1995c83a9059d97c329cda971358aa1167536af40fa4d6e45b5`;
`OpenGate7M3.mod` a7mods-a11b 59532 B `daeb83798e8ed618506335fe8f3b3d06613bf8c205117da58933bfc5bf5bb5db`.
Built by `tools/cinema/build_ogfhd_pack.py` (checks the production pack and the cinema_update, final_update,
final_update_v2 and fntiles_update folders are unchanged). Tables: `tools/opengate/gen_og_fhd.py`
(110 FHD24 units + the shared CalcRC byte, table sha 8047a5b64a069848). Emulator: 84 tests OK
(70 earlier + 10 FHD24 + 4 camera-log copy).

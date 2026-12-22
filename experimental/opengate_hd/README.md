# Open Gate HD test pack (a13u) — 1080p 3:2 at 24p, 30p and 60p

**EXPERIMENTAL, RAM-only. Not the stable pack.** This is the final pack 2026-12-22b (12 mods) with one change:
`OpenGate7M3.mod` a10 → **a7mods-a13u** (61,224 B, sha256 `d99df769…`). The menu is unchanged (Open Gate,
LV Desqueeze, 3/2 File Tag).

## What a13u does

Open Gate ON (from Playback) picks the table from the Record Setting:

| Record Setting | 6K 24p/30p | Open Gate uses | Camera status |
|---|---|---|---|
| XAVC S 4K 24p | OFF | R726 (4K 3:2) | camera-verified (a10) |
| XAVC S HD 60p | OFF | **FHD**: Sony's HD drive, +208 rows, front-end fix, pace 800 | camera-verified as a13t "Full P800" (tripod squeeze 1.182) |
| XAVC S HD 30p | OFF | **FHD** (same table) | **not yet tested: this pack's test** |
| XAVC S HD 24p | OFF | **FHD** (same table) | **not yet tested at pace 800: this pack's test** (a12u at pace 910 worked, squeeze 1.184) |
| XAVC S HD 24p | ON | R726 through the 6K path | camera-verified (a12) |
| anything else (120p, PAL, 4K 30p…) | – | refused, nothing written | – |

- One table covers all three HD rates: rows 18 (HD 60p/30p) and 19 (HD 24p) of Sony's sensor timing table get the
  same +208 rows and line pace 800 (90.7 % of the 59.94 Hz frame; at 24p and 30p the camera fills the rest of the
  frame with blank time).
- 6K turned ON while the HD table is held: at the next Playback entry the 3:2 file tag stops and nothing is written
  (log `6k=on_while_held`). Turn Open Gate OFF and ON again in Playback.
- Every byte is checked as stock before writing, read back, and put back on OFF; the same safety rules as a10.

## Offline checks (done)

- Main Open Gate suite 96/96, a12u suite 10/10, a13t suite 11/11, host sim (both builds).
- The FHD table is unit-for-unit the a13t "Full P800" table; the a12u and a13t test builds are still byte-identical.
- Overlap report: no byte written by two mods; the only shared check ranges are the Pro 422 Advanced ones already
  coordinated for 4K.

## Camera test (owner runs it)

Card in, battery charged. No tripod needed (squeeze was measured in a13t). A scene with some movement helps.

1. Load the pack:
   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/opengate_hd
   ```
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```
   Unplug USB. Press **MENU** once, then close it.
2. Check **6K 24p/30p is OFF**. Set **File Format: XAVC S HD**, **Record Setting: 24p 50M**.
3. **Playback → MENU → MODS → Open Gate 3:2 → Open Gate ON.** Go to movie mode, check the live view, record **5 s**.
4. **Playback → MENU → Open Gate OFF.** Set **Record Setting: 30p 50M**. **Open Gate ON.** Movie mode, record **5 s**.
5. **Playback → MENU → Open Gate OFF.** Set **Record Setting: 60p 50M**. **Open Gate ON.** Movie mode, record **5 s**.
6. **Playback → MENU → Open Gate OFF.**
7. Fetch logs:
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```
8. Put the card in the Mac.

If the live view glitches, the camera restarts, or a step is refused: stop, fetch logs, and send them.

What to look for in the logs: `mode=FHD setting=hd24 / hd30 / hd60`, `fhd row19=910,1154 row18=910,1154
drv18,19=48,48`, `st=ok`, and on every OFF `err=0`.

## Camera result

2026-12-23: the owner ran this pack on the camera: "i tested it and its all working" (HD 24p, 30p and 60p with
6K OFF). No logs or clips were handed over for this run. The same bytes became the final build 2026-12-23
(`experimental/final_update_v3/`). Not yet seen on the camera: the power-on repair with the HD table.

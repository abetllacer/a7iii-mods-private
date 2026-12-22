# LCD Check (experimental, read-only)

**Status:** built and emulator-tested (12/12) on 2026-12-22. **Camera run OK** (2026-12-22 16:58, 5 snapshots,
photo → movie with Open Gate on; results in `src/opengate_7m3/README.md`, "LCD Check result"). Only in the Fn Tiles
test pack a16 (`experimental/fntiles_update`), never in a stable pack.

## Why

With Open Gate on, movie mode shows the picture on the LCD as a 16:9 window with black bars, while photo mode shows
the full 3:2 picture. Offline work ruled out Sony's live-view layout messages and the aspect branch (see
`src/opengate_7m3/README.md`, "Movie LCD bars: what is ruled out"). The next question is which display (VPH)
registers differ between photo and movie live view. LCD Check records exactly that.

## What it does

- Reads 388 display registers (`lcd_regs.h`, made by `gen_lcd_check_regs.py` from av-cam.bin 4.04):
  - 355 that av-cam's own display driver reads and writes back (control registers Sony itself reads at run time);
  - 33 more that LV Probe already read on the camera without trouble.
  - Pages: 0xF3440000–0xF3443000 (input side) and 0xF3445000 (LCD panel). The viewfinder page 0xF3446000 is not
    read: it may be powered down while the LCD is in use.
- Every 500 ms it reads them twice, one frame apart. Registers that move between the two reads (counters, rotating
  buffer addresses) are marked volatile and ignored.
- When the other registers settle on new values for about 1 s, it writes a snapshot: the first in full, then only
  the registers that changed. Each snapshot also notes whether the movie screen layer is up and whether recording.
- Stops after 40 snapshots or 6 log files (each under 16 KiB).

## Safety

- Read-only: register pages are opened `/dev/mem` O_RDONLY|O_SYNC and mapped PROT_READ, so no write can reach them.
  The emulator maps them read-only too, so any write would fail the tests.
- No hooks, no threads. Runs inside Sony's postRender through the shared PRH1 hub (slot 7). OFF clears the slot
  and unmaps every page; it never puts postRender back to NULL.
- Fails closed: if postRender's first 16 bytes are not the 4.04 bytes, it does nothing.
- Writes only its own logs in RAM: `/tmp_bt/mods/lcd_check.log` and `lcd_check1.log`..`lcd_check6.log`.

## Camera test (a16)

Use the LCD only; keep your eye away from the viewfinder. Don't open menus during the waits.

1. Take the battery out and put it back. Turn the camera on. Record Setting XAVC S 4K 24p. Open Gate is off.
2. Dial on **P** (photo). Load the pack from `experimental/fntiles_update`:
   `sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom`
3. Press **MENU** once, then close it. LCD Check turns itself on.
4. Photo live view: wait **5 s**.
5. Dial to **Movie**: wait 5 s. Record for about 5 s, stop, wait 5 s.
6. Dial back to **P**. MENU → MODS → **Open Gate → ON**. Close MENU, wait 5 s.
7. Dial to **Movie** (bars expected): wait 5 s. Record about 5 s, stop, wait 5 s.
8. Fetch the logs:
   `sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom`

## Reading the result (Mac)

`research/tools/re_venv/bin/python -I src/lcd_check/decode_lcd_check.py experimental/fntiles_update/camera_logs/<time>`

It prints each snapshot with the registers that changed (by address) and marks values that look like LCD geometry
(60, 360, 480, 640, 26..28, 426..428 …). Registers that differ between photo and movie live view, and match the
16:9 window, are the candidates; their writers in av-cam are found offline afterwards.

## Files

- `gen_lcd_check_regs.py` → `lcd_regs.h`, `lcd_regs.json` (register list; checks the av-cam.bin sha256)
- `lcd_check.c`, `lcd_check_trampoline.S` (API table: isMovieRecording, GraphicsEngine), `build_lcd_check.py`
- `test_lcd_check_unicorn.py` (12 tests), `decode_lcd_check.py`

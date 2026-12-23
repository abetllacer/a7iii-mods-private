# Cinema HUD clean-up + launcher receipt test pack (2026-12-23) — partly camera-tested, private

**Camera result (2026-12-23 20:56, same Cinema HUD code inside the Exposure Info test f pack,
`experimental/expo_info`):** after a recording with the 2 px red frame (Blink off), the frame was cleaned up through
Sony's pending count (`hud_clr 00000002`, `hud_clr_n 00000001`) and the owner confirmed it cleared. `--run` read the
camera's receipt (`receipt_read_ok`; the first two lines, since the mods install after USB is unplugged). **Not tested
yet: Blink On** (the blink that stayed on, issue #12).

= final pack v5 (`experimental/final_update_v5`, owner-verified) with **two changes**:

1. `CinemaHUD.mod` `2eda7b20…` → `3a4a16db…`: the red frame is cleaned up through Sony's own "full redraws pending"
   count, and the blink flips at Sony's renders.
2. `run_a7m3_ram_test.py`: `--run` now reads and shows the camera's receipt, and says so if the camera refused.

MLV2.TAR `24cf8005a8f7509d1f08cbaacde1a565c5019ecaa74da8d64123390204f3c3d9`, libJit `d5a279e8…`
(see `BUILD_INFO.txt`, `SHA256SUMS`; built by `tools/cinema/build_ogrowtest_pack.py --hudpend`). The other 11 mods
are v5's bytes. Private build only: nothing of this is pushed.

## 1. Cinema HUD: blink that stays on

- **Seen on camera:** with Blink on, the frame blinked a few times, then stayed for the rest of the recording. With
  the render-paced blink (`experimental/hud_blink`): "it just blinks 3 times and it stays".
- **Cause** (from the private repo's issue #12, checked in libObj 4.04): when the frame goes off, the HUD asked Sony
  for a whole-screen repaint from inside Sony's render. Sony clears that request when it advances its dirty list right
  after the frame is shown, so the off phases were never repainted. Only Sony's own big repaints (around REC start and
  stop) removed the lines, which is why the clean-up after a recording worked but the blink didn't.
- **Fix:** Sony's render checks a one-byte "full redraws pending" count (libObj `+0x12f3430`) at the start of every
  render: not 0 = repaint the whole screen, then count down. Sony sets it itself (OSD gain change). When the frame goes
  off, the HUD sets it to 1 if it is 0, so the next render repaints everything. The HUD uses it only if Sony's reader,
  count-down and render code match the 4.04 bytes; otherwise it falls back to the v5 clean-up.
- **Blink rhythm:** Sony draws only about 1.6–4.5 times a second while recording, so the blink now flips at a render
  once 450 ms have passed (expect about 1 s on, 1 s off), instead of v5's 500 ms clock.
- Emulator: `test_cinema_hud_unicorn.py` 30 tests OK. New: a screen model that keeps the red pixels until Sony
  repaints. The frame is gone at the render after each off phase, never stuck, and Sony's count is written only when it
  is 0. Fallback when the fingerprints don't match.

## 2. Launcher: `--run` never showed the camera's result

- **Seen:** every `--run` log has `receipt_read_skipped: … 0x10000201` (also v4 and the Face Track test). The read
  used a 1-byte request the camera always rejects; `--fetch-logs` uses the correct 3-byte one. So `--run` printed
  SUCCESS even when the camera refused to load (issue #7).
- **Fix:** the same 3-byte request and paths as `--fetch-logs`, up to 3 reads (2 s apart) until the receipt has a
  final line. If the camera refused, it prints **CAMERA REFUSED** and exits with an error. Reads only, no new writes.
- Tests: `tools/cinema/test_launcher_receipt_fix.py` 10 OK (fake camera; reproduces the v5 error too).

## Camera steps

1. Full Cold Reset: power OFF → battery out → power switch ON 5 s → OFF → wait 10 s → battery in.
2. Power ON, USB Connection = Mass Storage, plug in USB.
3. Load the pack:
   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/hud_pendfix
   ```
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```
   First lines: `MLV2.TAR: 409600 B sha256=24cf8005…`. **New:** at the end it should print `--- Camera receipt ---`
   with the camera's lines (ending in `A7M3_RAM_PERSISTENT_UNCHANGED` or `A7M3_RAM_USB_DONE`), then SUCCESS. If it says
   `CAMERA REFUSED`, stop there and send me the output.
4. Unplug USB, press MENU once and close it. MODS → Cinema HUD → Red Frame on, **Frame Blink on**.
5. Movie mode: record about 30 s, watching the frame. It should keep blinking until you stop (about 1 s on, 1 s off)
   and be gone about a second after you stop. Do it 2 times. Then once with Blink off: steady frame, gone after stop.
6. Fetch logs:
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```

In `cinema_hud.log`: `hud_pendfp 00000001` = Sony's count is used; `hud_clr 00000002` at each stop;
`hud_clr_n` = clean-ups in that recording (with Blink on, about one per 2 s).

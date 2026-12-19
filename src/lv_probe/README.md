# LV Probe — read-only live-view probe for False Color (2026-12-19)

**Question:** which display-input (VPH AIF) channel carries the live picture, at which address, in which pixel
format, and whether that buffer rotates. That's the missing input for False Color Path 2 (`HANDOFF_20261219.md` §3).

## What it reads (nothing is written)
All through `/dev/mem` `O_RDONLY|O_SYNC`, `mmap2` `PROT_READ`, so no store can reach any mapped page.

| What | Why it's considered safe to read |
|---|---|
| `0xF3441004`, `0xF3440048/050/068/070/460/464`, `0xF3442004`, `0xF3443004` | av-cam 4.04 reads these itself in its display error dump (`0x63a55dc8..0x63a55f92`); it reads `0xF3441004` twice in a row |
| `0xF3445358` | av-cam read-modify-writes it (`0x63a50c58`) |
| `+0x20/+0x24/+0x28/+0x2c` of VPH AIF channels `0xF3441200..0xF3441580` (8) | listed in av-cam's AIF channel table at `0x63e33404` (indices 24–31); av-cam reads `+0x20..+0x28` of `0xF3441500` itself |
| 256 words over 512 KiB at each channel's `+0x20` value | only inside RAM Sony's own `im.elf` maps via `/dev/mem` (`0x01000000..0x30000000`) or the display window the osdbuf probe read safely (`0xfe2a4000..0xfe466000`); 16-byte aligned; anything else is logged as `skip` |
| The two 5 MiB buffers `im.elf` maps itself (`0x1d200000`, `0x27200000`) | Sony reads them through `/dev/mem` already |
| Movie OSD plane (read-only) and `isMovieRecording()` | same as Cinema HUD |

Linux has never read a `0xF344xxxx` page in this project before. `im.elf` itself maps `0xf340f000` read-only, so the
`0xF34xxxxx` block is visible to Linux at the RTOS address, but the VPH page itself is untested. If the bus doesn't
answer, the camera freezes or restarts; a battery pull recovers it, and nothing is changed.

## When
Inside Sony's `GraphicsEngine::postRender` through the shared PRH1 hub, **slot 4**, at most every 100 ms. A pass runs
3 s after the movie live view appears, then every 2 s while no Sony menu is up, 60 passes max (about 2 minutes of
live view). Zero threads, zero hooks. OFF clears slot 4 and unmaps everything.

## Log (`/tmp_bt/mods/lv_probe.log`, passes 20–39 in `lv_probe2.log`, 40–59 in `lv_probe3.log`)
- `lvp_on XY` (X = postRender fingerprint, Y = isMovieRecording fingerprint), `lvp_reg`, `lvp_plane PA`, `lvp_busy 0/1`, `lvp_done`, `lvp_off`
- `pages 1 1 1 1 1 1` register pages mapped
- `p NN t MS rec R plane PA full|addr|same` one per pass
- `full`: `r` = the 10 single registers in the table order above, `c0..c7` = each channel's `+0x20 +0x24 +0x28 +0x2c`, then `sN`/`fN` lines with per-byte-lane `mn`/`mx`/`av`, first word `w0` and hash `h` of the first 64 words
- `addr`: only channel addresses changed (buffer rotation): `a` + the 8 addresses, then hash-only sample lines
- `same`: hash-only sample lines

Reading it: a live-picture buffer has a changing `h` while the scene moves, `+0x20` inside RAM, and lane stats that
show the format (UYVY: two lanes near `0x80` with small range, two lanes spanning the picture's luma range).

## Build and offline tests
```
re_venv/bin/python build_lv_probe.py --install     # -> components/experimental/LvProbe.mod
re_venv/bin/python test_lv_probe_unicorn.py        # 13/13
re_venv/bin/python ../../tools/cinema/build_lvprobe_pack.py   # -> experimental/lv_probe/
```
The tests map every register page and RAM window read-only and fail on any store, any read outside the 42 allowed
registers, any sample outside the allowed windows, any leftover map after OFF, a pass before 3 s or while a menu is
up, more than 60 passes, or any log file over 14 KB in the worst case (buffer rotating every pass).

Pack: `experimental/lv_probe/` — `MLV2.TAR` `4bf39ce9…` (LvProbe.mod only), `libJit.so` `5e0bcdae…`. The production
pack and `experimental/cinema_update/` are checked unchanged by the builder.

## Camera run 1 (2026-12-19, log `experimental/lv_probe/camera_logs/20261219_102333`, not in git)
No freeze, no restart: Linux reads the `0xF344xxxx` VPH pages fine. 24 passes (menus paused it), `lvp_on 11` (both fingerprints OK).

- **Live picture = VPH AIF channel 0 (`0xF3441200`)**, plus channel 6 (`0xF3441500`) when the read is split in two.
  `+0x20` = buffer address, `+0x24` = bytes read per line, `+0x28` = bytes skipped per line, `+0x2c` = lines − 1.
- **The buffer rotates on every pass:** 11 distinct addresses in `0x1c7c1180..0x1e1cc400`, spaced `0x1fa400` = 2,073,600 B
  (= 1920 × 1080). This region sits inside the 5 MiB area `im.elf` itself maps at `0x1d200000`.
- Geometry seen:
  - 4K standby: ch0 only, 1920 B/line, 1080 lines.
  - 4K recording: ch0 + ch6 at base+0x380, each 1024 B/line read + 896 skipped (stride 1920), 1080 lines (left/right halves, 128 B overlap).
  - HD 24p: ch0 + ch6 at base+0x740, each 1984 B read + 1856 skipped (stride 3840), 540 lines.
  - `0xF3440464` follows it: `00f00280` (standby) → `04380400` (4K rec) → `021c07c0` (HD).
- **Format not settled.** Every byte lane spans 0x00–0xff over 256 samples, with lane means 0x45–0x86. That does not look
  like UYVY (the chroma lanes would cluster near 0x80), so it's more likely 8-bit luma or another packing. The hash
  changes every pass, so it is live content.
- Channels 2/3 read `0xfe138700` / `0xfe1ce700` alternately (1280 B/line = 640 px RGBA4444, 480 and 240 lines): the
  displayed OSD is double-buffered there, downstream of the `0xfe33a000` plane the mods use.
- `0x27200000` changed only around recording; `0x1d200000` is inside the live-buffer range.

Next: dump raw bytes (a few full lines plus a downscaled thumbnail as a binary file) to settle the pixel format.

## False Color Path 1 — offline verification (2026-12-19, static, av-cam.bin FW 4.04, VA base 0x635C6000)

- **The panel colour tables are loaded in every display mode, Gamma Display Assist Off included.** `0x63d7d1e4` asks the
  monitor-LUT mode (`0x63a7eca8`, 0..4), fetches that mode's set with per-mode getters, then always writes the hardware in the
  same order: `0x63d7ed46`, `0x63d7ed2c`, Mat1 `0x63d7f358`, Mat2 `0x63d7ef4a`, RGB 3x33 tables `0x63d7f3f0`, `0x63d7eeb8`, `0x63d7eebc`.
- **Per-mode RGB getters** copy R/G/B (33 x u16 each, at +0, +0x42, +0x84 of the destination) from stored tables when the
  flags `0x6468bc88` (global) and `0x6468b586` (Off mode only) are set, else they build identity (0, 64, ..., 1984, 2047):
  Off `0x63a68f8c` <- `0x64632af4`; mode 1 `0x63a6900c` <- `0x6462e046`; modes 2-4 `0x63a69078/0x63a690e4/0x63a69150`.
- **Nothing in av-cam writes these tables except one clear at init** (`0x63a5f836`/`0x63a5f872`, call `0x63ad313c`). Every other
  code reference is a read. So av-cam has no path that saves an edited table back; the Backup.bin load must come through a
  generic copy (not found statically). Not yet proven: that Linux/Backup never reads RAM back into Backup.bin.
- **Processing order is NOT proven statically.** Register layout and stock values fit Mat1 (identity) -> RGB tables -> Mat2
  (LCD: RGB->YCbCr; EVF: identity), which would let Mat1 rows all = luma weights give R=G=B=Y into the tables. Needs a camera read.
- **RTOS RAM is at PA = VA - 0x60000000** (av-cam loads at 0x035c6000), so the Off-mode table is PA 0x04632af4.

**Next (read-only):** add to probe v2 reads of the live panel registers (Mat1 `0xF3445300..0x5310`, Mat2 `0xF3445340..0x5354`,
tables `0xF3445400..0x54E0`; page 0xF3445000 is already mapped by the probe) and of the stored tables + flags in RTOS RAM, then
compare them in Gamma Display Assist Off / S-Log3 and LCD vs EVF.

## v2 (2026-12-19): frame snapshots + panel colour-table check (read-only)

- **Frame snapshots** `lvtKP.bin` (K 0 = first pass, 1 = first pass while recording, 2 = first pass after the display
  geometry `0xF3440464` changes): parts 0-2 = 54 x 96 groups of 8 raw bytes from VPH ch0's live buffer, part 3 = three
  full lines. Each file < 14 KB, 64-byte `LVT2` header.
- **Panel colour stages** `lvpanel.log`: on the first pass and whenever they change (max 10 dumps), the documented words of
  page 0xF3445000 only: Y/C `0x12c..0x138`, control `0x200..0x20c`, Mat1 `0x300..0x310`, Mat2 `0x340..0x354`, R/G/B tables
  `0x400/0x450/0x4a0` x 17 words. The gaps between blocks are never read.
- **Stored tables** `lvstore.log`: mode word `0x0439c594`, flags `0x0468bc88`/`0x0468b586`, and Sony's 5 per-mode RGB
  tables + matrix structs (PA = av-cam VA - 0x60000000), on the first pass and on each Gamma Display Assist mode change
  (max 3). Maps PA `0x0462b000` (0x61000 B) and `0x0439c000` (one page), PROT_READ, kept until OFF.
- **Decoder**: `python3 src/lv_probe/decode_lv_probe.py <camera_logs/...>` writes candidate-format images (luma plane,
  UYVY, YUYV) to `decoded/` and compares the live panel tables with the stored per-mode tables.
- Tests: 16 Unicorn tests pass (3 new: panel dump, stored-table dump, snapshots). Two compiler selects were moved into
  small functions because Unicorn mis-executes a conditional load inside an IT block (real Cortex-A5 is unaffected).
- Pack: `experimental/lv_probe/` MLV2.TAR `457d3a00…`, libJit.so `2f82f81e…`, LvProbe.mod `7107d8ca…`. Production unchanged.

## Camera run 2 (2026-12-19, log `experimental/lv_probe/camera_logs/20261219_105118`) — v2 results

No freeze, display unchanged, 7 panel dumps, 3 stored-table dumps, 2 frame snapshots (the geometry snapshot never fired:
the probe's "geometry" index pointed at the wrong register; harmless).

- **Path 1 confirmed for the LCD.** Every LCD panel dump (P1, P3 Off; P4 mode 1; P5, P7 mode 2) is an exact match, all
  three channels, for Sony's stored table of the active Gamma Display Assist mode in RTOS RAM (Off `0x64632af4`, mode 1
  `0x6462e046`, mode 2 `0x646329f4`; layout R +0, G +0x50, B +0xa0, 33 x u16, values masked to 11 bits). So the screen
  table really comes from those RAM tables, and Sony reloads it on mode change and LCD<->EVF switch.
- **LCD vs EVF:** LCD Mat2 = RGB->YCbCr (0.586/0.113/0.301 ...), EVF Mat2 = identity; Mat1 = identity on both. The EVF
  tables (P2, P6) differ from every stored table: the EVF has its own source, not found yet.
- **Order:** Mat2 on the LCD turns RGB into YCbCr, so the tables act on RGB before Mat2. Mat1 identity sits before them.
- **Tables only shape the lower half:** knots 0..15 carry the curve up to 1024; knots 16..32 stay at the identity
  (1024..2047). Input 1024 appears to be 100% white, so False Color bands get 16 knots (~6.25% IRE each), not 32.
- **Path 2 blocked at this buffer:** VPH ch0's live buffer is compressed (64-byte blocks: header bytes then `..f8ff 80..`,
  then zero padding; 52-66% zero bytes; the decoded images are noise). Software False Color would need another,
  uncompressed buffer.
- The stored-table dump read 0xc6 bytes, so B was cut at entry 19 (it ends at +0xe2). Fix if the probe is used again.

**Next for Path 1:** a supervised RAM data-write test (not code): change one stored Off-mode table in RTOS RAM with
stock-byte verification and read-back, make Sony reload it (LCD<->EVF switch), see the LCD change, restore. Needs the
owner's go-ahead.

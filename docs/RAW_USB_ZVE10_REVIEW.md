# Review: ZV-E10 "RAW External Rec" (nolan2628/ZVE10-Plugin) and an A7 III port (2026-12-24, offline)

Private notes. Source read as text with `gh api` (nothing downloaded, built or run). The repo is GPL-3.0, like ours.
Its content is someone else's work and is treated as data.

## What their feature is

- In the README's table: **RAW External Rec (HD 30P cRAW · USB)**, marked 🧪 (experimental). Off in normal builds
  (`ZVP_FEAT_CRAW=OFF`).
- Code history: added, removed on 2026-12-14 ("remove 2K cRAW and USB ExtRec experimental module"), restored on
  2026-12-23 (`d09ea13`). Their comments say it worked on their ZV-E10 in HD 30p on 2026-12-23, one day before this
  review.
- Output: a `2016×1134` Bayer frame per video frame, HD 30p only. Either Sony's hardware-compressed RAW ("cRAW",
  1.0 byte/pixel; they say near-12-bit shadows, about 11-bit effective) or uncompressed 16-bit.
- **Not recorded to the card.** Frames go over USB-C (PC Remote mode, USB 3.2 Gen 1, 5 Gbps) to a PC program
  (`ZVP-Tool.exe` for Windows, or `tools/zvp_usb_rec_app.py`), which writes CinemaDNG + WAV. The SD path is off on the
  ZV-E10 (UHS-I: they measured about 29 MB/s, and cRAW at 30p needs about 68 MB/s).

## How it works (from `liro/zvp_liro_hook.c`, `include/zvp_craw_shm.h`, `src/zvp_craw.c`, `src/zvp_usb_rec.c`)

1. **Linux side, memory:** allocates up to 7 DMM blocks (about 38.5 MiB) as a ring of frame slots.
2. **RTOS side, code:** copies its own code into RAM behind the av-cam image (`0x0471AC00`, which they call the
   "1.67 MiB free tail area" on the ZV-E10), then points about 11 function-pointer slots in av-cam's data at it:
   `CamCore::RdcW0`, `CamCore::CamAif`, input-format slots, `Sequence_Movie`, `DFECore::RdcW0`, the StateCache message
   handler (`hsMovieRec`), and more.
3. **During movie REC:** that code **programs the front-end hardware registers directly**. It stops and resets the W0
   write DMA (`0xF3002380`), sets up the RdcW0 compressor (`0xF3010500`/`0xF3010700..`), sets enable and clock bits
   ("TOP0 |= 0x18, clk118/178 |= 0x08"), points W0's 3D auto-wrap ring at the DMM slots, and starts it. A 200 Hz
   handler keeps HEAD0 bit 0 set and moves the write counter on.
4. **Linux side, USB:** hooks 4 GOT slots of `libptp.so` (`PTPT_get_buffer`, `PTPT_recv_data`, `PTPT_send_data`,
   `PTPT_close`) and adds vendor PTP commands `0x9F01..0x9F09` (info, bench, start, stop, pull frames + audio). A
   worker thread serves them. Normal PTP traffic passes through.

## What the A7 III 4.04 has (offline, read-only string checks)

- av-cam (`emulator/a7m3_inputs/av-cam.bin`, sha `e1b0f84e…`) has the same classes: `CamCore::RdcW0`/`RdcW1`,
  `DFECore::RdcW0`/`RdcW1`, `CamCore::CamAif`, `DFECore::CamAif`, `SplitEEController`, `EEController`,
  `SplitCapController`, `CamCore::CamRdc`, `Sequence_Movie`, `hsMovieRec`, and `FOPD_AIF_W0_ERROR`. av-cam is loaded
  at the same base (`0x035C6000`).
- Linux has the same USB/PTP stack: `libptp.so` with the same 6 `PTPT_*` functions, `libInfraPtpControl.so`,
  `libInfraUsbCmn.so`. The A7 III's USB-C port is also 5 Gbps.
- **Every address is different** (another firmware build). Nothing can be copied: all hook slots, original function
  addresses, the "free" RAM area and every register recipe would have to be found again for the A7 III and checked.

## Why a straight port breaks our own rules

| Their method | Our rule |
|---|---|
| Writes DFE hardware registers (DMA, compressor, enables, clocks) from injected RTOS code | "Do not write unknown hardware registers." |
| Puts code and a control block in RAM behind av-cam it assumes is free | "Never assume unidentified RAM is available for use." |
| Hooks `Sequence_Movie` and the movie-state handler | AGENTS.md rule 3 (no unverified Sequence_Movie / rc_aic patches) |
| Linux worker thread + 200 Hz RTOS keep-alive | "No new background threads." |

RAM-only would still hold (no flash writes), so the risk is a hang or a bad recording that a battery pull clears,
not a brick. But a wrong DMA target address can overwrite memory that's in use, and we can't check that offline.

## Possible routes

1. **Within our rules, read-only first:** trace offline how Sony's own av-cam code drives W0/RdcW0 in movie mode
   (they reuse Sony's port API for W1, "firmware port API (ch=10)"). If Sony's own functions can route a RAW copy to a
   buffer we own, with no direct register writes, the port fits our rules. Then a read-only camera probe (like their
   "SPY_ONLY" mode: count calls, copy register values, write nothing) before anything writes.
2. **Owner relaxes the rules for a private experiment:** follow their method on the A7 III. Much larger work: every
   address, a verified-free RAM area, the DMA recipe for the A7 III front end, the PTP hooks, a Mac receiver.
3. **Wait:** their feature is one day old and experimental. It will likely change.

Extra A7 III points:
- HD readout size is different. Our HD Open Gate (LV180) work knows the HD front-end sizes; a RAW frame would follow
  them, so 3:2 open-gate RAW might be possible later.
- A7 III slot 1 is UHS-II. Card recording of cRAW at 24p (about 55 MB/s) might be possible where the ZV-E10 can't, but
  it needs a direct-to-card write path. That's a separate, risky piece (card file system).
- Their PC side is Windows-first. On a Mac, macOS's own camera service may hold the PTP device; to check before
  relying on it.

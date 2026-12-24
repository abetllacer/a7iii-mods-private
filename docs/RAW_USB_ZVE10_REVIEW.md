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

## Read-only study, part 1: Sony's RAW output on the A7 III 4.04 (2026-12-24, offline)

Owner chose "Read-only study first". Static analysis of `emulator/a7m3_inputs/av-cam.bin` (sha `e1b0f84e…`, load base
`0x635C6000`, physical = VA − `0x60000000`). Nothing written anywhere.

**How av-cam reaches its objects:** position-independent code through one GOT at `0x647538B4` (18 127 code sites load
it). Vtables and static objects are read from GOT slots (`ldr rX,[GOT, #off]`), so they don't show up as plain
literals.

**Vtables** (first virtual slot; same slot layout as the ZV-E10 code expects):

| Class | vtable | slots | notes |
|---|---|---|---|
| `CamCore::RdcW0` | `0x646B9748` | 9 | slot 7 `0x6377DD65` = cfg `{case 1..5, w, h}` (ZV-E10: case 2 = cRAW, case 5 = bypass); slot 8 `0x63CD0503` |
| `CamCore::RdcW1` | `0x646B9778` | 9 | slot 7 `0x6377DC91` |
| `DFECore::RdcW0` | `0x646BADE0` | 12 | slot 10 `0x637AA9F1` (ZV-E10 hooks slot 10) |
| `DFECore::RdcW1` | `0x646BAE50` | 12 | |
| `CamCore::CamAif` / `DFECore::CamAif` | `0x646B9538` / `0x646BAA38` | 7 / 10 | |
| `EEController` / `SplitEEController` / `SplitCapController` | `0x646B91D8` / `0x646B9358` / `0x646B92F0` | 22 / 23 / 24 | slot 17 = `0x6377A429` in all three (ZV-E10 calls it the "W0" slot): live view (EE) and capture (Cap) share Sony's W0 set-up |

**Static objects** (constructed at start-up; constructors found from the vtable loads):
- CamCore container `0x640C92C8` (GOT `+0x6B58`), built by `0x63CD2851` → two cores of `0x860` bytes.
  - core 0: `RdcW0` object `0x640C994C`, `RdcW1` `0x640C996C`
  - core 1: `RdcW0` `0x640CA1AC`, `RdcW1` `0x640CA1CC`
- `DFECore::RdcW0` object `0x641FE374` (GOT `+0x7C68`), `DFECore::RdcW1` `0x641FE0B8` (GOT `+0x75E0`).
- Constructors: `CamCore::RdcW0` `0x6377F7F9`, `RdcW1` `0x6377F819`; `DFECore::RdcW0` `0x637AAE21`, `RdcW1`
  `0x637AAE41`.

**RdcW0 register access:** the object keeps its hardware register base at `+4` (`0x63CCCE08` returns `[this+4]`).
Its helpers write `base+0x1000C/0x10010/…` and `base+0x10510..0x10538`. That matches the ZV-E10's RdcW0 block at
`0xF3010500..`, but on the A7 III the base is only known at run time: **a probe can read it from RAM** (`[obj+4]`)
instead of touching any hardware register.

### Proposed read-only camera probe (not built)

A small library on the existing read-only dumper method (`research/tenbit/ram_diagnostic`: `pread` on `/dev/mem`,
LIRO header check, no writes). It reads only fixed RAM addresses, about 1 KiB in total, and **no hardware
registers**:
1. Fingerprint: the av-cam code bytes at the vtable slots above, and the GOT entries `+0x6B58`, `+0x7C68`, `+0x75E0`
   (must give the addresses above). Any mismatch → read nothing else.
2. Objects: each RdcW0/RdcW1 object (vptr must equal its vtable), its `+4` register base and its first `0x60` bytes;
   the two CamCore cores' first `0x100` bytes around the RdcW0 members.
3. One snapshot per state, picked with the dumper's existing level choice: Photo standby; right after a RAW still;
   Movie standby HD 30p; Movie REC HD 30p; Movie REC 4K 24p.

What it would answer: whether Sony's movie path configures W0 at all (case, width, height), which core it uses, and
the register base. If movie mode leaves W0 off (as on the ZV-E10), a RAW copy needs a change in Sony's movie set-up
(a `Sequence_Movie`-side patch, rule 3) or direct register writes (against our rules). Both stay owner decisions.

Caveat: Linux reads DRAM; the RTOS core may hold newer values in its cache, so a field can lag. Several snapshots per
state help.

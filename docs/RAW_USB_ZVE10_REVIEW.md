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

### Proposed read-only camera probe (built 2026-12-24, then parked: see part 2)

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

## Read-only study, part 2: the probe, and why it is parked (2026-12-24, offline)

**Correction to part 1:** the RdcW0/RdcW1 objects do **not** keep the case, width or height. Their set-up slots write
straight to the hardware through `[obj+4]`, and the objects are small (`0x20` apart in a core).

- **Probe built** in `research/tenbit/raw_probe/` (not in git): `libJit_raw_probe.so` 6,472 B, `6f18778c…`. Read-only:
  `pread64` only, LIRO + 13 fingerprint ranges first (fail closed), then about 4.4 KiB of fixed RAM (both CamCore
  cores, `0x860` each, 17 member vptrs checked; the two DFECore objects). Emulator 10/10 on the real 4.04 image
  (only the fixed ranges are read, any fingerprint change stops it before the dump, no writes), dry run OK.
- **Why it was not sent to the camera:** the 8 `CAMCORE_DUMP_20261209*` sessions already captured this exact block
  (`0x640C92C8`, `0x1400` B) in stock HD 60p, stock 4K 24p and kit states. Every RAW member (RdcR0, RdcW0, RdcW1,
  CamAif0..5, Bussel) holds only its vptr and the core's register base `0xF3000000` / `0xF3100000`. The next words
  are 0, or a flag that differs between two dumps of the same state. The `DFECore` base constructor `0x637AADB4`
  stores the vptr and the fixed base `0xFC000000`; RdcW0 slot 10 has no stores into the object. A photo-state run
  would show the same, so it cannot answer the question.
- Members of one CamCore core (constructor-checked): Iif `+0x000`, CamHead `+0x0D8`, CamNrMov `+0x3D0`, CamNrStl
  `+0x444`, CamSigMov `+0x4B8`, CamSigStl `+0x52C`, CamDev `+0x5A0`, RdcR0 `+0x664`, RdcW0 `+0x684`, RdcW1 `+0x6A4`,
  CamAif `+0x6C4/+0x6F4/+0x724/+0x754/+0x784/+0x7B4` (`0x30` each), Bussel `+0x7E4`.

**What is left:** whether movie mode turns on the RAW write port is a hardware-register fact.
- `research/tenbit/isp_reg_dump/` (12-09) is a gated, read-only MMIO kit for 22 registers (PFR banks, AIF W1
  `0xF3002400..`, W2 `0xF3002480..`). It was **never run on the camera**: no `ISP_REG_DUMP_*` results exist.
- W0 would by that layout sit at `0xF3002380` (the ZV-E10 uses `0xF3002380` for its W0). The RdcW0 helpers write
  `base+0x1000C..` and `base+0x10510..0x10538`, which is `0xF301xxxx` with base `0xF3000000`. **Neither is verified in
  A7 III code yet**: the W0 port offset needs the CamAif channel-to-address code checked before any read.
- An MMIO read is a new class of camera access (the kit's README names the risk: an access to a clock-gated block
  could hang the bus; recovery is the power switch, or the battery). Owner decision.

## Read-only study, part 3: where the RAW port is, and what movie mode asks for (2026-12-24, offline)

**W0 port registers (verified in A7 III code, not guessed).**
- AIF channel table `0x63E33158` (12-byte rows: block, port base, `index<<8 | write`): row 3 = **W0 at `0xF3002380`**
  (bank 0), row 9 = `0xF3102380` (bank 1), both marked as write ports (`0x301`). W1 `0x...2400`, W2 `0x...2480`.
- CamAif init `0x63CCD070` stores the channel at `+0x20`; ch 3's partner unit is core `+0x684` = **RdcW0**.
- Sony's own register-dump routine `0x6377AE24` (format `AIF%d W0 en:%d,run:%d,cuAdrs:%08x,size:%08x,loop:%04x`)
  reads exactly: `+0x00` (en, bit 0), `+0x04` (run), `+0x10` (current address), `+0x24` (size), `+0x2C` (loop). It is
  only called from a debug routine (`0x63CCB786`); no fetched camera log contains its lines.
- The RdcW0 compressor registers (`base+0x1000C..`, `base+0x10510..0x10538`, i.e. `0xF301xxxx` on bank 0) are only
  written by Sony's set-up code; no Sony routine reads them back.

**W0 + RdcW0 is the RAW output.** The shared slot-17 method `0x6377A428` (inherited by every CamCore controller:
Cap, Cdet, CompDecomp, Core, Develop, EE, NR, SplitCap, SplitCapSub, SplitEE; SuperSlowCap has its own `0x6377D1F8`)
arms slot `+0x2C` (W0) with a `rawOut` image. Its errors: "typeof(rawOut) must be RdcImage." and "encType must be ENC4
when RAW is precompressed in the imager." It sets `RdcImage+0x60` (encType) to 1, or to 4 when precompressed.

**Movie mode does not ask for RAW output (from 51 existing camera dumps, no new test).**
- Sony's movie-format log `0x6394D2E8` prints `[app] … RawOut … RawSize`, `[tgt] … RawOut … IsRawOut` and
  `[vd] … RawOut … IsRawOut … RawSize` from the pointer table `0x64356128`: `[+0]` = app object `0x640E0998`,
  `[+8]` = tgt/vd object `0x640E13C4` (the same pointers the 11-30 context probe printed).
- Fields: app Size `+0x20`, Fr `+0x24`, RawOut `+0x40`, RawSize `+0x44`; tgt Size `+0x28`, IsPal `+0x18` (byte), Fr
  `+0x1C`, RawOut `+0x44`, IsRawOut `+0x48` (byte), RawSize `+0x4C`; vd Size `+0x74`, IsRawOut `+0x590` (byte),
  RawOut `+0x594`, RawSize `+0x598`.
- All 51 `mem_cam_core_state_0x640e0998.bin` dumps (15,616 B each, `camera_private/`) cover both objects. The fields
  are live: stock 4K 24p shows Size 4 / Fr 3 in app, tgt and vd alike; the PAL sessions show IsPal 1; HD sessions
  show Fr 0/2/3/4. **RawOut, IsRawOut and RawSize are 0 in every state** (stock HD 24/30/60p, stock 4K 24p, kit
  states).
- So the A7 III's movie path never requests RAW output, as on the ZV-E10. A register read of W0 is no longer needed
  to answer that.

**What a RAW route would need now.** Setting RawOut ourselves is a change to Sony's movie settings (AGENTS.md rule 3:
only after verification, owner decision). What Sony's code does with RawOut = 1 on a body that has no RAW output is
unknown. The offsets `+0x590/+0x594/+0x598` appear in about 70 places each (other structures too), so finding the real
readers needs pointer tracking from `0x640E13C4`, not an offset search.

## Read-only study, part 4: what Sony's code does with RawOut (2026-12-24, offline)

Method: every PIC load of the settings table `0x64356128` (246, all in `0x6394xxxx..0x6395xxxx`) and of the app object
`0x640E0998` (262) was followed into the objects, and every load/store of a RAW field listed (scratch tracker, offline).
Then byte reads of `+0x590` and the users of the published values.

**The chain.**
1. **Request:** `app.RawOut` (`0x640E0998+0x40`) and `app.RawSize` (`+0x44`). No direct store to them was found: they
   are probably filled in bulk from a settings message. Not traced further.
2. **Gate** (`0x63952FCC`): `tgt.RawOut = (tgt+0x68F & 0x20) ? app.RawOut : 0`. Byte `tgt+0x68F` is a feature-flags
   byte; Sony tests bits `0x01/0x02/0x08/0x10/0x20/0xC0` of it in about 12 places (`0x6393xxxx`, `0x6394F242`,
   `0x638EEF16`). It is `0x00` in 49 of 51 dumps. The other two show different data across the whole `+0x680..+0x6A0`
   area; one of them is a stock HD 60p state whose repeat dump shows `0x00`, so these look like mid-update snapshots.
3. `tgt.IsRawOut = (tgt.RawOut == 1)`, `tgt.RawSize = app.RawSize` (same function).
4. **Sensor shutter rate** (`0x6395331C`): with IsRawOut on, `RawSize ≠ 0` sets `ShsFr` (`tgt+0x60`) to 0; RawSize 0 with
   ImgFr 8 or 9 takes `ShsFr` from the table `0x63E2FAC0`.
5. **Copy to vd** (`0x6395380E`): RawOut / IsRawOut / RawSize go to `tgt+0x594/+0x590/+0x598`. A change posts event
   `0x203E` (`0x6396A2DC(4, 0x203E)`). The globals `0x64688AFA` / `0x6435644C` are only this function's last-value
   copies (C++ static guards), not a hand-off.
6. **CamCore "use the 4K path?"** (`0x637F6F74`, 9 callers in CamCore movie code `0x637CE566..0x637F8682`, through a
   second table `0x64213860` with the same layout): returns 1 if Size is 4 (4K), else `IsRawOut && RawSize == 1`. So RAW
   out with RawSize 1 would send an HD format down CamCore's 4K path.
7. **Five mode dispatchers** (`0x639BF568`, `0x639C33BE`, `0x639C3B04`, `0x639C3E32`, `0x639C481C`): `IsRawOut == 1`
   picks a different byte pair (`+0x10C/+0x10D`) than the normal ones (`+0x36/+0x3A`, `+0x34`, `+0xE10/+0xE11`). What
   these bytes are was not traced.

**What it means.**
- Sony's movie code does react to RawOut: other sensor shutter-rate choice, CamCore's 4K path, other parameter pairs.
- **No traced path from IsRawOut reaches the W0 port or the RdcW0 compressor.** The link between the movie RAW flag
  and the `rawOut` image of part 3 is not found.
- Switching it on would mean writing Sony's movie settings (`app.RawOut` and the flag bit). That is AGENTS.md rule 3
  territory (unverified `Sequence_Movie`-side changes; this class of change broke 24p before). It would force HD
  through the 4K path and change sensor timing, with no known RAW data path at the end. Not proposed.
- In-rules offline work on RAW is at its limit: every remaining step needs a write to Sony's movie state on the camera.

## Status: parked (2026-12-24, owner: "park it there. we will continue it soon.")

No camera test was run. Nothing for RAW is on the camera or in any pack.

When it continues, the agreed order (each step run by the owner):
1. Read-only: run `research/tenbit/isp_reg_dump` (extended with W0 `0xF3002380` +0x00/+0x04/+0x10/+0x24/+0x2C, the
   fields Sony's own dump `0x6377AE24` reads) in movie standby and REC, to see whether W0 ever runs. Worst case: a
   hang, fixed with a battery pull.
2. Only if the owner relaxes "no unknown hardware register writes" and "no assumed-free RAM": arm W0/RdcW0 once into
   a buffer proven free, with stock check, readback and full restore.
3. Only if the owner relaxes "no new background threads": USB streaming (ZV-E10 style, about 68 MB/s for HD 30p cRAW;
   whether the A7 III's USB link can carry that is unknown).
Not proposed: switching Sony's `RawOut` flag (part 4: no path to W0, forces HD through the 4K path).

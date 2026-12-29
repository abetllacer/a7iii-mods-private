# RAW video on the A7 III: the new lead, checked against our own findings (2026-12-29, offline)

Follows [RAW_USB_ZVE10_REVIEW.md](RAW_USB_ZVE10_REVIEW.md) (parts 1–4, parked 12-24). No camera test, nothing built.

## The lead (as passed on by the owner; not ours, not verified)

Someone else's A7 III RAW work. What they said:
- "It's 12-bit Bayer data."
- "HD RAW at 60 fps works in simulation." (Simulation means an emulator, not the camera.)
- "The camera has no RAW video mode, but the main chip has a RAW output that Sony uses for photos. Found a way to ask
  for a RAW copy of every movie frame while the normal clip keeps recording. Current goal is Super 35 4K at 24p."
- Their folder (screenshot only; we don't have the files): `C0013.MP4`, `dng/`, `half_private_copy.py`,
  `half_with_plain_blocks.c`, `raw_film_preview.mp4`, `slotA/`, `slotB/`.

## How it matches what we already found

| Their claim | Our 12-24 findings (A7 III 4.04 code) |
|---|---|
| "RAW output that Sony uses for photos" | The **W0 write port** (AIF channel 3, `0xF3002380` bank 0 / `0xF3102380` bank 1) plus the **RdcW0** compressor. Sony's shared CamCore method `0x6377A428` arms W0 with a `rawOut` image ("typeof(rawOut) must be RdcImage"). |
| "Ask for a RAW copy of every movie frame" | That method is a class-table entry in **12 controllers** (pointer words at `0x646B9034..0x646B9464`; SuperSlowCap has its own `0x6377D1F8` at `0x646B9524`). The list includes `EEController`/`SplitEEController`, the live-view/movie controllers, not only the stills ones. It has **no direct callers** (checked 12-29): Sony always reaches it through the object. So asking an already-running movie controller for a RAW copy through Sony's own method fits the code we have. |
| Movie has no RAW mode | Same: `RawOut`, `IsRawOut` and `RawSize` are 0 in all 51 of our camera dumps, and no traced path leads from them to W0 (part 4). A working route has to arm W0 itself, as the lead describes. |
| 12-bit Bayer | Plausible: the stills RAW is 14-bit, and video modes usually read 12-bit. Sony's code also knows a mode where RAW is "precompressed in the imager" (`encType` 4); which one a movie frame would use is unknown. |
| `slotA` / `slotB` | Most likely two frame buffers used in turn: W0 fills one while the other is copied out. |
| `half_…` files | Unknown. Possibly half-frame copies or half-size tests. |

## Sensor side: S35 4K is a good target

- **APS-C/S35 4K is a true 1:1 readout:** 3840×2160, sensor column 16, mode `0x4c` (our HD 60p oversampling work).
- We already ran that readout at **59.94p** on the owner's camera (v7e, 1080p 60p oversampled). So 24p from it is
  well inside what the sensor and front end do.
- **Full-frame HD** is a 3×3-mixed readout of 2000×1124 (column 17). A RAW frame from it would be that size.

## Data rate: the real wall

Frame sizes (Bayer, one value per pixel):

| Mode | Pixels | 12-bit packed | 16-bit | 1 byte/px (Sony cRAW, as on the ZV-E10) |
|---|---|---|---|---|
| S35 4K 24p | 3840×2160 | **298 MB/s** | 398 MB/s | **199 MB/s** |
| S35 4K 30p | 3840×2160 | 373 MB/s | 497 MB/s | 249 MB/s |
| FF HD 24p | 2000×1124 | 81 MB/s | 108 MB/s | **54 MB/s** |
| FF HD 30p | 2000×1124 | 101 MB/s | 135 MB/s | 67 MB/s |
| FF HD 60p | 2000×1124 | 202 MB/s | 270 MB/s | 135 MB/s |

What the camera can move:
- **SD card:** about **148 MB/s** measured in-camera on the A7 III with fast UHS-II cards, writing uncompressed RAW
  stills ([Alphashooters](https://www.alphashooters.com/cameras/a7iii/memory-cards/)). The normal clip shares the card
  (4K 100M ≈ 12.5 MB/s). The label speed of a card (e.g. 299 MB/s) is not reachable in this camera.
- **USB-C:** 5 Gbps link. The ZV-E10 plugin showed about 68 MB/s works over PTP; the A7 III's real ceiling is unmeasured.
- **Memory bus:** our 4K audit proved about 249 MB/s per pass in movie mode. A RAW copy adds one more write pass.

So:
- **S35 4K 24p RAW cannot be recorded continuously to the card.** Even 1 byte/px (199 MB/s) is about 35% above the
  card's real speed; 12-bit (298 MB/s) is twice it. It needs either compression below about 0.7 byte/px (none known in
  the hardware) or a fast USB path that hasn't been measured.
- **Short S35 4K bursts into memory** are physically plausible, if there's a buffer (next section).
- **HD RAW 24p/30p fits the card** (54–101 MB/s). HD 60p fits only compressed (135 MB/s, right at the limit), not
  12-bit (202 MB/s).

## Memory: no free room found yet

- In 4K movie mode, the 48 MiB region the pipeline uses (rid `0x33`) is fully carved into its six 8.29 MB frames.
  Our audit found no spare region (enlarging it would take about 50 MB from other regions).
- One S35 4K RAW frame is 8.3 MB (1 byte/px) to 12.4 MB (12-bit). Two slots need about 17–25 MB.
- The ZV-E10 plugin allocated its ring (about 38.5 MiB) from Linux through Sony's DMM allocator. Whether that works on
  the A7 III during 4K recording, and how much is free then, is unknown. Our rule: no assumed-free RAM.

## What it would take, against our rules (unchanged from 12-24)

| Piece | Rule it touches |
|---|---|
| Asking a movie controller for a RAW copy every frame (Sony's method, called from RTOS code we add, or W0 registers written directly) | "No unknown hardware register writes"; new RTOS code needs RAM, and the call sits next to `Sequence_Movie` (AGENTS.md rule 3) |
| Two frame buffers | "Never assume unidentified RAM is available" (fine only if Sony's allocator hands them out) |
| Copying frames to card or USB while recording | "No new background threads" |

All of it stays RAM-only (no flash writes), so the realistic risk is a hang or a bad clip that a battery pull clears.
A wrong DMA target address can still overwrite memory in use, which offline work can't rule out.

## Next steps (each the owner's call)

1. **Offline, in rules:** trace how Sony's stills capture calls the RAW-port method (slot `+0x44` of those 12
   controllers) and what the `RdcImage` it takes looks like. That tells whether "ask for a RAW copy" is one Sony call
   per frame or full register programming.
2. **Read-only on the camera, in rules:** the parked step 1: read W0's own fields (`+0x00/+0x04/+0x10/+0x24/+0x2C`) in
   movie standby and REC with `research/tenbit/isp_reg_dump`, to see that W0 is idle in movie mode and how it's set.
3. **Ask the lead** whether HD 60p ran on a real camera, how frames leave the camera (card, USB or a memory dump), and
   which packing they use.
4. **Writing anything** (arming W0, buffers, a copy thread) needs the owner to relax the register, RAM and thread
   rules first.

## Trace: how Sony asks for a RAW frame (2026-12-29, offline, A7 III 4.04 `av-cam.bin` e1b0f84e…)

**1. The RAW method is one call; Sony's own code does all the register work.**
- CamCore controller slot 17, `0x6377A428`, is effectively `SetRawOut(Image *rawOut, descriptor, source, mode)`. The
  fifth argument (a byte) says what encoding to expect.
- It accepts a `Camera::CamCore::Image` and branches on its type (Sony's own type information): `TanzOutImage`, or
  `RdcImage` (the RAW one). Anything else logs "typeof(rawOut) must be RdcImage.".
- For an `RdcImage` it sets `encType` (`+0x60`): 1 for plain RAW, 4 when RAW is "precompressed in the imager". In the
  precompressed case the width must be a multiple of 48. It also fills `+0x68`/`+0x70` from the source and `+0x78`
  (a float, 1.0 by default).
- It programs the W0 port only through Sony's port functions: `0x63CCD1A8` (set the target image), `0x6377D870` (set
  up) and `0x63CCD128` (arm). There is no direct register write in the method itself.

**2. The owners.** Sony's class names for the 13 class tables holding it: `CapController`, `CdetController`,
`CompDecompController`, `CoreController`, `DevelopController`, `EEController`, `NRController`,
`SplitCapSubController`, `SplitCapController`, `SplitEEController`, `SplitEESubController`, `StripCapController`
(all slot 17 = `0x6377A428`), and `SuperSlowCapController` (its own version, `0x6377D1F8`). `EE` is the live-view path.

**3. Who calls it.** No direct calls. The shared slot 16 (`0x63CCAE1C`, the same in every controller) sets up the
input side, then calls slot 17 on itself with mode 1. Sony builds the controllers in a factory (`0x6377A01C`, 25
modes); four stills-side functions ask it for mode 5.

**4. The RAW image object.** `RdcImage` = Sony's `Image` (`0x60` bytes: geometry at `+0x04..+0x2B`, a buffer descriptor
at `+0x2C..+0x5F`) plus `encType` (`+0x60`), two 64-bit values (`+0x68`, `+0x70`) and a float (`+0x78`): `0x7C` bytes.
Sony builds them in 13 places:
- the RAW-file loader (`DCIM/100MSDCF/DSC%05d.ARW`);
- the decompress stage (`Stage_Decomp.cpp`);
- `DevOPDAfterCap` and `MiniRawAfterCap`;
- the shared capture sequence (`Sequence_Common.cpp`: `Sync_SetCamCore` and `Sync_EndExpose`);
- a global `RdcImage` at `0x640DC0F8`;
- `SplitRdcImage` (striped);
- `SuperSlowManagerBase`, which holds one at `+0x20`.

**5. The big one: Sony's super-slow-motion RAW buffering is in the A7 III firmware.**
- `Sequence_ShsMovie.cpp` ("SHS", super high speed), `SuperSlowManagerBase/Dfe/MainLsi.cpp`. It records sensor frames
  as RAW into a ring in memory: "SHS prepareBuf addr, 1frame, max, rate, time", "SHS BUF index addr", "SHS wrap around".
  Then a `[Transfer]` stage develops them into a movie. This is the RX-series high-frame-rate design.
- **Our 12-24 movie `RawOut`/`IsRawOut`/`RawSize`/`ShsFr` fields are this feature's controls.** The check
  `0x63933CDE` reads `tgt+0x48` (IsRawOut), `+0x4C` (RawSize) and `+0x60` (ShsFr). IsRawOut 1 + RawSize 1 + ShsFr 1 is
  "4KSuperSlowMotion[Buffering]"; with IsRawOut 0 it chooses the front-end-chip ("DFE") variant. The 12-24 feature-flag
  bit (`tgt+0x68F` & `0x20`) that gates RawOut, 0 in 49 of 51 dumps, fits a model without this feature.
- **The A7 III has no memory set aside for it.** The front-end-chip manager allocates its ring as unit type `0x344`
  (`0x6394AC92`; on failure "SHS AllocNew err"). Stock `DmmConfig.bin` (sha 3de50aea…) maps `0x344` to internal type
  `0x486`, but no memory region provides `0x486` (checked against `0x484` and `0x489`, which appear in both the map
  and a region). The stock super-slow path would fail at its first allocation.

## What the trace means

- "Ask for a RAW copy of every movie frame" is realistic as **one Sony call** on a running CamCore controller, given an
  `RdcImage` that points at a buffer. Sony's code does the W0/RdcW0 register programming. That is much cleaner than the
  ZV-E10 method (writing the registers directly).
- That call still has to come from RTOS-side code (av-cam runs on the RTOS core, our mods run in Linux). It also needs
  a buffer the RAW port may write, and a way to move about 200–300 MB/s out for S35 4K 24p. Those are the same three
  walls as before: new RTOS code next to the movie sequence, memory, and a copy thread.
- Sony's own super-slow buffering is a ready-made "RAW frames into a memory ring during a movie" design in the same
  firmware, but on the A7 III it's switched off by a model flag and has no memory. Waking it would mean changing
  Sony's movie settings (AGENTS.md rule 3) and carving memory. Not proposed.
- Whether `SetRawOut` re-arms every frame or runs once with W0 looping (W0 has a loop field at `+0x2C`) isn't known yet.
  `SuperSlowCapController`'s own version (`0x6377D1F8`) is the place to check, since super-slow buffering needs a ring.

## Updated next steps (each the owner's call)

1. **Offline:** read `SuperSlowCapController`'s RAW method (`0x6377D1F8`) and the main-chip super-slow manager, to see
   how Sony writes a continuous ring (one arm with looping, or a per-frame call).
2. **Read-only on the camera:** read the global `RdcImage` at `0x640DC0F8` and the W0 fields in movie standby, REC and
   after a photo, to see whether stills capture leaves a filled RAW descriptor we could learn from.
3. **Ask the lead** whether they call Sony's method or write W0 directly, and where their `slotA`/`slotB` memory comes
   from.

## Trace 2: how super-slow keeps a continuous RAW ring (2026-12-29, offline)

**Answer: Sony arms the RAW port once with a ring, and the hardware loops on its own. There is no call per frame.**

- **Normal `SetRawOut`** (`0x6377A428`): one target image. It fills the port descriptor with the image's address and
  size, and leaves the ring fields alone.
- **`SuperSlowCapController`'s version** (`0x6377D1F8`): the same checks (RdcImage, encType 1/4, width % 48), plus three
  ring fields in the descriptor it hands Sony's port set-up (`0x6377D870`):
  - `+0x18` = ring slots − 1 (slot count from the controller's `+0xA4`);
  - `+0x1C` = a negative jump of one whole ring (start − slots × frame), back to slot 0;
  - `+0x20` = `0xFFFF` repeats (the maximum).

  The port set-up copies four (offset, count) pairs (`+0x0C..+0x28`) into its call to `0x639DA72C`: nested step/repeat
  loops, like a DMA address generator. Read as: write a frame, step to the next slot, after the last slot jump back,
  repeat. Then it arms once (`0x63CCD128`).
- **At stop**, slot 19 (`0x63CCCD96`, SuperSlowCap's own) works out the last slot written as
  `(slots − 1 + frame count) mod slots`, and hands it back through the pointer at `+0x128`. So the software only learns
  where the ring ended. It doesn't take part in the writing.
- **Front-end-chip variant** (`SuperSlowManagerDfe`): also armed once.
  `DFE::SetSyncParamRawBuffering(addr +0xB0, size +0xB4, …)` (`0x6394AD28`); during buffering it only polls a write
  index (virtual `+0x34`) and logs "SHS wrap around old→new" when the index goes down (`0x6394AAB4`). `prepareBuf` logs
  address, frame size, slot count, rate and buffer seconds (`0x6394ADD2`). Its strings mention "DFE DDR power supply",
  so on some models that ring sits in the front-end chip's own memory. Unknown for the A7 III.

## What trace 2 means for RAW video

- **Per-frame RTOS work is not needed.** One Sony `SetRawOut`-style call with ring fields keeps the RAW port writing
  slot after slot while the movie records. This fits the lead's `slotA`/`slotB` (a two-slot ring).
- **Still needed, and still behind our rules:**
  - that one call has to be made on the RTOS core while the movie controller runs;
  - the ring needs memory: 2 slots × 8–12 MB for S35 4K, about 4.5–6.75 MB for FF HD;
  - a reader needs the current slot. Super-slow only computes it at stop. A live copy would need a running frame
    count, from Sony's software or a port status register (a hardware read, not yet allowed);
  - getting 200–300 MB/s off the camera for S35 4K 24p (card ≈148 MB/s).
- **Unchanged:** nothing here is proposed for the camera. Arming the port, carving memory and reading port registers
  each need the owner to relax a rule first.

## Read-only probe built (2026-12-29): `research/tenbit/rdc_probe/` (not in git)

- **What it reads:** Sony's RAW image global (`0x640DC0F8`) and `Sync_SetCamCore`'s last set-up record
  (`0x64355620..0x643557A0`, with the `raw_out` pointer at `0x64355738`). Sony's shared capture sequence copies
  the RAW image it hands CamCore into that global (`0x6393D0F6`) and keeps pointers to its images in the record
  (`0x6393D130..0x6393D18A`).
- **Safety:** LIRO header and 9 fingerprint ranges first, then 0x210 bytes of fixed RAM. Pointers are labelled, never
  followed. No registers, no writes (`pwrite64` not compiled in).
- **Status:** `libJit_rdc_probe.so` sha `ec2be3e5a3971ec3…`; emulator 11/11, dry run OK. **Not run on the camera yet.**
- **Camera plan:** 4 owner-run K2 sessions, steps in the probe's README:
  - baseline;
  - after one RAW Compressed still;
  - after one Uncompressed still;
  - after a 5 s HD 24p clip.

## Probe result (camera, 2026-12-29, owner-run, stock camera, no MODS pack)

Sessions `RDC_PROBE_20261229T022508Z` (baseline, also deleted the leftover MODS loader `a9233af6…` after saving a
copy), `…T022939Z` (one RAW Compressed still), `…T023030Z` (one RAW Uncompressed still), `…T023125Z` (5 s XAVC S HD
24p 50M). Every run: LIRO header and all 9 fingerprint ranges matched, `VERDICT READ-ONLY DUMP COMPLETE`.

- **Sony's RAW image global stays empty in all four runs** (vptr `0x646B94D0` OK, every other word 0), and the record's
  `raw_out` pointer stays 0, as do the other three image pointers. **Normal RAW stills and HD movie recording don't send
  their RAW image through this record.**
- **`Sync_SetCamCore` did run on each still:** the 12-byte copy at `0x6435569C` (from ctx `+0x19C`, code
  `0x6393D0C0`) changed in every run, and so did its twin at `0x64355630`:

  | Run | Words |
  |---|---|
  | baseline | `00010400 00000869 1` |
  | RAW Compressed still | `00016C00 00000E1F 2` |
  | RAW Uncompressed still | `00014200 00001997 2` |
  | movie | `00014E00 000024DD 2` |

  That copy sits in branch A (`0x6393D0A0..0x6393D0D2`). It hands its images straight to CamCore (`0x63779F1C`) and
  jumps over the RAW-image record.
- **Branch B** (copy into the RAW image global, record pointers, `0x6393D0D4..`) runs only when the context byte
  `+0x5C2` isn't 0 (`0x6393CDBE`). The sequence set-up clears it (`0x639347FA`). No other write to it was found in
  the sequence code (two byte copies at `0x639AA2B4` and `0x63D41A42` touch `+0x5C2` of other objects, unconfirmed).
  Which shooting mode sets it is still unknown.
- **Not a cache artefact:** in the same 32-byte line as `raw_out` (`0x64355720..0x6435573F`), the word `0x64355724`
  changed (1 → 0). So that line was written back, and `raw_out` = 0 is real.
- **Other words that moved:**
  - `0x64355714..0x6435571F`: `03030100 0000BB80 00007D00` → `04040201 00005DC0 00003E80` after the first still,
    then constant;
  - a counter at `0x64355708`;
  - two pointers at `0x64355620/24` that step by `0xEB8`.

  Meaning unknown.

**Conclusion:** this record doesn't show the RAW image a normal still uses. In branch A the RAW image (if any) is
passed to CamCore as a call argument, built on the stack, and never stored in a global. A RAM snapshot taken after
the shot can't see it. Seeing it would take tracing branch A's arguments offline, or reading while a capture runs
(which needs code running at capture time, a step our rules don't allow yet).

## Comparison with the lead's notes (received 2026-12-29: "Raw video on the Sony A7 III: start here", 28 Dec 19:10)

The lead's notes (their folders `~/a7iii-lab`, `~/a7iii-mods`, not on this Mac) report a working "RAW Film" mod:
three films on a real A7 III with the red button, 1,005 raw frames, none lost, the normal clip unharmed. Super 35 4K
24p, mostly "half size" raw, up to 32 s. **Their camera claims are theirs: we have no files to check them.** Their
code-level claims we could check against our own 4.04 firmware and probe data:

| Their claim | Our check | Result |
|---|---|---|
| 12 frame objects at `0x643496BC + i×0xEB8`, vptr `0x646BDC10` = in use | Class name at that vptr; our probe's pointers at `0x64355620/24` | **Confirmed.** `Camera::Sync::ImageParam_Sync`. Our pointers land in objects 3, 4, 4, 5 at `+0x880`/`+0x972` in all runs |
| Raw wanted = byte `+0xE29`; address `+0xE2C`, size `+0xE30`, kind `+0xE34` | `Sync_SetCamCore` (the function our probe watched) | **Confirmed.** `0x6393CA3A`: if `+0xE29` ≠ 0 it builds a RAW descriptor from `+0xE2C/+0xE30/+0xE34` (`0x6393CA46..56`), and at `0x6393CB48..64` uses a stack RAW image for the CamCore call |
| A refusal shows only as byte `+0xE70` = 1 | Same function | **Confirmed.** `0x6393D1CA` stores 1 there when the CamCore call fails |
| Sensor mode at `+0x1B0` | Same function | Read at `0x6393CF58/CFA8/CFDE` (meaning not checked) |
| Raw is built per frame and not kept in a global | Our 4 probe runs | **Matches.** The RAW image global and `raw_out` stayed empty after RAW stills and a clip |

**Where we were wrong or behind:**
- **Rates:** we used the visible 3840×2160 for S35 4K. Their stored size is 4352×2176 (Sony's two halves overlap by 488
  columns), so kind 2 at 24p is about 227 MB/s, not our 199. Their "half size" (kinds 1/4, 0.5 B/px, 10-bit) brings it
  to about 114 MB/s, which their two cards together (about 120 MB/s measured) just carry.
- **Memory:** our "no free room in 4K mode" came from the static `DmmConfig.bin` pools. They allocate at run time
  through Sony's memory manager. They report the 1 GB stills-raw area empty in movie standby, and 400 MB free while an
  HD clip records; their mod uses 248 MB.
- **Mechanism:** we expected "one Sony call from new RTOS code". They need no RTOS code: a Linux-side thread writes five
  data fields into Sony's next frame object inside a one-frame window, and Sony's own `Sync_SetCamCore` then sets up
  W0. Saving goes to both cards with `Fsys_WriteDirectFile`.

**What we have that their notes don't use:** Sony's super-slow controller arms the RAW port once with a hardware ring
(trace 2), where their recorder writes every frame. Also the branch-B gate (`+0x5C2`), and the full reads-only probe
framework.

**Against our rules** (each would be an owner decision before any such build):
- a mod thread writing Sony's live frame objects every frame. Their own notes flag a crash case if the timing slips:
  an address of 0 reaching the raw output;
- run-time allocation of hundreds of MB;
- direct card writes.

Their notes also say Open Gate 3:2 must be OFF for raw (it causes refusals) and that camera-side USB transfer is off
limits.

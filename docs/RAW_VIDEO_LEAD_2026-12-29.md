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

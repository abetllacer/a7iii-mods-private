# RAW recorder for the A7 III: plan (2026-12-29)

**Goal:** record RAW frames during a normal movie clip. The red button starts and stops both; Sony's normal clip
records alongside. First target HD, then Super 35 4K 24p. Saved to the cards, developed on the Mac.

**Status:** plan only. Nothing built, nothing run on the camera. Every phase below needs the owner's go-ahead, and
phases 2–5 need rule changes the owner hasn't made yet (section 2).

Background: `RAW_VIDEO_LEAD_2026-12-29.md` (our traces, the probe result, and the comparison with the lead's notes).
We write our own code; we don't have the lead's.

## 1. How it would work (method confirmed in our firmware)

- **Frame forms:** Sony keeps 12 frame forms, `Camera::Sync::ImageParam_Sync` at `0x643496BC + i×0xEB8`, one per
  movie frame.
- **The RAW request:** if the form's byte `+0xE29` is set, Sony's `Sync_SetCamCore` builds a RAW image from
  `+0xE2C` (address), `+0xE30` (size) and `+0xE34` (kind), and hands it to the RAW port (W0) for that frame
  (`0x6393CA3A..56`, `0x6393CB48..64`). A refusal sets `+0xE70` = 1 (`0x6393D1CA`).
- **The window:** Sony's preparation (`0x639345D8`) clears the form's RAW fields (`+0x16C`, `+0x5C2`). The mod has
  until Sony's set-up of that frame, about one frame, to fill in the request.
- **Saving and memory:** Sony's own functions write frames to the cards (`Fsys_WriteDirectFile`, `Fsys_Flush` in
  `libInfraFsys.so`). Memory comes only from Sony's memory manager (`mcmn_dmm_alloc/getextent/getunithandle/free` in
  `libInfraMediaCommon.so`). All four are exported in our 4.04 libraries.
- **Still from the lead's notes, not yet checked by us:**
  - the timing rules (how close to Sony's set-up a write may come);
  - the lock object `0x643AB4AC` that says a frame is finished;
  - the path word `0x64339E28` (2 photo, 8 movie standby, 9 recording);
  - free memory while recording;
  - the RAW sizes per kind.

  Code that uses the lock object and the path word does exist in our firmware.

| Picture | Stored size | 1 B/px (kind 2) | half size (kinds 1/4) |
|---|---|---|---|
| HD 24p | 2016 × 1136 | 55 MB/s | 27 MB/s |
| Super 35 4K 24p | 4352 × 2176 | 227 MB/s | 114 MB/s |

Kind 0 = 2 B/px uncompressed, the easiest to decode, used for the first single frame. Card limit: about 120 MB/s
with two cards, from the lead's measurements; ours not measured.

## 2. Rule changes needed (owner decisions)

| # | Change | Needed from | Why it's a risk |
|---|---|---|---|
| R1 | A mod may run its own background task (thread) while recording | phase 2 | New: our mods react to UI events today |
| R2 | That task may write five fields into Sony's live frame forms, every frame | phase 3 | Timing-critical. A late or torn write gets the frame refused; a zero address reaching the RAW port is the crash case. Recovery: battery pull (RAM only) |
| R3 | Reserve memory through Sony's memory manager while recording (up to about 250 MB), freed at stop | phase 3 | A unit that's already taken blocks the camera for up to 10 s (lead's note) |
| R4 | Write files directly to the cards with Sony's function | phase 3 | Card data. Use spare cards, never format |

Rules that stay as they are: RAM only, never flash. No code patches, no hardware register writes. No camera-side
USB transfer. The owner does every camera step. Nothing pushed.

## 3. Phases (each one passes on the camera before the next starts)

**Phase 1: offline, no camera.**
1. Trace the form's life in our firmware: preparation `0x639345D8`, who writes `+0x16C` and when, and where Sony's
   set-up reads `+0xE29`. Derive our own safe-write rule.
2. Sony's RAW size function per kind and mode, and the stored widths and heights.
3. Signatures of `Fsys_WriteDirectFile`, `Fsys_Flush` and `mcmn_dmm_*` from the 4.04 libraries.
4. An emulator harness that runs the recorder's write logic against Sony's real `Sync_SetCamCore` code (Unicorn,
   4.04 image), including late, torn and refused cases.

**Phase 2: reads-only watcher on the camera (needs R1).** A mod task that only reads:
- the 12 frame forms (in use, `+0x16C`, `+0xE29`, `+0xE70`), the path word and the lock object, every few
  milliseconds;
- the memory list `/proc/udm/dmm_units`, in standby and while recording.

It logs to RAM and saves after the clip. It answers: how long the window really is on our camera, how regular the
frames are, and what memory is free while recording. No writes to Sony anywhere.

**Phase 3: one RAW frame (needs R2–R4).** In movie standby, HD:
- reserve one buffer through Sony's manager;
- request kind 0 for one frame, using the phase 1 rule;
- wait for it to finish, write it to slot 1, flush, free the buffer.

On the Mac: decode it to an image. Then repeat with kind 2 and half size.

**Phase 4: continuous HD 24p during a clip, one card.**
- Start on the red button (path word 9); stop and save on the second press.
- Stop at the first refusal. Never write late.
- Measure lost frames, card speed and free buffers.

**Phase 5: Super 35 4K 24p, half size, both cards.** Join the two halves (488 overlapping columns) on the Mac.

**Phase 6: Mac tool.** Decode kinds 0, 2, 1 and 4; write DNG files that Resolve opens as one clip.

## 4. Safety gates built into every build that writes

- Fingerprint of every Sony code range it depends on (`Sync_SetCamCore` reads, preparation, `Fsys_*`, `mcmn_dmm_*`);
  any mismatch and it does nothing.
- Write a form only when it's in use and `+0x16C` is 0, confirmed on a second look. Fields first, `+0xE29` last.
  Never a zero or unreserved address. A size that covers the whole stored frame.
- Give up on a frame rather than write late; keep the lead's margin (5 ms and 30 % of a frame) or wider.
- Stop RAW at the first refusal (`+0xE70`).
- Refuse to arm when Open Gate 3:2 is on (it causes refusals) or when the path word isn't a movie state.
- Reserve only units the memory list shows free; free everything at stop. Hold nothing while only armed.
- A clear on-screen state (armed / recording / saving / SAVED / take battery out); battery pull always returns to stock.

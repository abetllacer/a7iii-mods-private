# Draft replies to the open issues (2026-12-23) — posted 2026-12-23 (#12, #11, #10, #8, #7; [check] markers removed)

Written in the maintainer's voice. Lines marked **[check]** are promises or plans; edit them if they don't match
what you want to commit to.

---

## #12 — Cinema HUD: red REC frame stays on the LCD after recording stops (yanispap)

Thank you for this. It's one of the most thorough reports I've received, and your analysis is spot on.

The red frame staying after REC stops is already fixed in my next build. It asks Sony for a whole-screen repaint for a
few renders after the frame turns off, and that clears it after recording on my camera. But your point about the
request being wiped when it's made inside the render explained something I couldn't. You guessed right about
**Frame Blink**: on my camera it blinked a few times and then stayed for the rest of the recording.

I checked your "full redraws pending" count in libObj 4.04 (the reader at `+0x614ca8`, the count-down next to it, and
`GraphicsEngine::render` calling both through its table), and built a test version that uses it whenever the frame
turns off, including the blink-off phases, with fingerprints on all three and a fallback to the old method. I'll test
it on my camera. If it holds up, it goes into the next release in 2027, and I'll credit you for the method.
**[check: credit]**

Thanks again, and happy holidays!

---

## #11 — Missing sources, reproducible build and license (ch3p4ll3)

Thanks for taking the time to check this before installing, that's exactly the right approach. Point by point:

1. **Missing sources.** `core.bin`, `ModsTabLook.mod` and the USB RAM kit (`template_libJit.so`) come from the
   upstream MLV2 loader by [ivica00](https://github.com/ivica00) and the
   [AlphaPrism-dev/prism-research](https://github.com/AlphaPrism-dev/prism-research) contributors (MIT). Their sources
   are in that repository under `tools/native_camera/` (`mlv2/core.c`, `mods_tab_look.c` and the RAM kit in `mlv2/`).
   The comment in `fnt_mbox.h` means I don't rebuild `core.bin` myself, not that its source is missing. I haven't yet
   confirmed that those sources rebuild the exact binaries shipped here; I'll document that.
2. **Sources not on `main`.** Correct: the Fn Tiles source is on `experimental/opengate-r726` and the installer on
   `android-mod-installer` for now. With the next release in 2027 I plan to bring the sources for everything that
   ships, including the APK, onto `main` and tag each release. **[check]**
3. **Reproducible build.** Agreed, the hard-coded local paths are a problem. I've already reworked the build so those
   paths become settings, and every mod I build myself rebuilds byte for byte from the sources that way. The
   cleaned-up build scripts and a toolchain/dependency list (for the mods and the APK) will come with the next
   release. **[check]**
4. **License.** The upstream parts keep their licences: Recipe Lab and Film Sims 3D are GPL-3.0, and the MLV2 loader
   and the USB tools are MIT (texts in `LICENSES/`). I'll add a root `LICENSE` that states the licence for my own
   code and for the project as a whole. **[check: which licence]**
5. **Releases.** Good idea. I'll look at tagged GitHub Releases for the 2027 release instead of committing APKs to
   `downloads/`. **[check]**

Thanks, and happy holidays to you too!

---

## #10 — Open Gate not applying; banding and black bottom strip after power cycle (vertstream)

Quick update: the proper fix is in **Final Update v2** (December 22, the newest pack in the README). After a power
OFF/ON with Open Gate enabled, **enter Playback once and half-press the shutter before recording**. Open Gate then
re-applies its sensor settings by itself. Toggling Open Gate OFF and ON from Playback still works as a fallback.

The cause: the power switch only puts the camera in standby, so the mods stay in RAM, but the camera starts its
sensor up again with stock settings, which no longer match Open Gate's.

Could you try v2 and let me know if the strip or banding still comes back? If it does, please run `--fetch-logs`
right away (before any cold reset, which clears the logs) and attach the files.

---

## #8 — Stock 8-bit 50M with the red REC frame and 6K FHD 24p, and safe recovery (kaigunkizaru-lab)

**[optional]** A quick follow-up, since you mainly want the red REC frame: in the current pack the frame can stay on
the LCD after you stop recording (reported in #12). The recording itself does stop; only the border stays on screen. It's fixed in
the next release (2027). Until then, please go by Sony's own REC indicator and timecode to confirm you've stopped,
especially at a wedding.

---

## #7 — MLV2 loader never starts on Asia-region A7 III FW 4.04 (jixx-choi)

Thanks again for the detailed logs. You were right about the 1-byte receipt read (`0x10000201`): the camera always
rejects that request, so `--run` printed SUCCESS without ever seeing whether the loader actually started. It happens
on my camera too; I never noticed because I always read the results with `--fetch-logs`. It's fixed for the next
release: `--run` will read the receipt the same way `--fetch-logs` does, show it, and say clearly if the camera
refused.

On your camera the receipt was never found at all (`0x10000006`). The launch script keeps its receipt even when it
refuses, until a cold reset or battery pull clears the camera's RAM. Could you try this order once?

1. Full Cold Reset, then `--run` as before.
2. Without turning the camera off and without another cold reset, run `--fetch-logs` right away.
3. Post the full terminal output of both, plus `a7m3_ram_test_log.json` from the pack folder and everything in the
   new `camera_logs/<time>/` folder (including `fetch_log.json`).

If the receipt is still missing, the launch script never got to run on the camera, and that narrows it down a lot.
Your earlier PMCA `tweak` isn't something the launcher refuses on: its safety check only looks for MLV2's own SD-boot
files.

---

## #5 — Feature request: AF focus frame colour + battery level with third-party batteries (LuisMoreStudio)

No new reply needed: you answered on December 19 ("I'll keep you updated"), and nothing has changed since.

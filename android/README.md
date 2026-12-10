# A7 III MODS — Android 0.2 safety alpha

Experimental, not certified safe. Only Sony ILCE-7M3 FW 4.04. USB IDs do not establish exact model or firmware; user must verify on the camera. No firmware flash functions. Use a charged battery and remove SD cards before any USB operation.

## First test: diagnostic only
Cold reset by removing battery for 10–15 seconds, reinsert, Bluetooth OFF, USB Mass Storage, connect USB-C data cable, verify checkboxes. Run **Test service mode (no mod payload)** and grant both permission prompts. It authenticates and exits service mode without mounting or uploading any file. A non-forced interface claim is required; Android may refuse it. Copy log. Do not load MODS until diagnostic results are reviewed.

## Install (experimental)
After a passed diagnostic, cold reset again and reconnect. Confirm checklist. Upload the exact built-in pack, verifying every staged TAR chunk by GET_FILE2 byte comparison and full SHA-256 before sending usb_ready. The existing libJit bootstrap still runs before this staging step and is removed immediately, matching the desktop sequence. Readback capability on staged chunks is not camera-verified; rejection stops installation without sending usb_ready. Only the three exact completion receipt markers plus acknowledged cleanup qualify as verified; the camera may disconnect before receipt, so unverified does not imply failure. Receipt is a report from loader, not independent proof of unchanged flash.

No automatic retries. A persistent recovery interlock is set before each operation, survives process death, and requires a fresh diagnostic after each attempt. Partial wake lock and screen-on reduce suspension, not protection against force-stop or cable removal. Do not run concurrent operations or change cameras. A stale USB stream receives no further file commands. Service stop is best effort. If any stage fails, wait until transfer stops, disconnect, switch off and remove battery 10–15 seconds. Never assume recovery is guaranteed.

## Build
JDK 17, SDK 35, Gradle 8.11.1, Python 3. From android directory run gradle assembleDebug. Pre-build checks manifest + launcher pins + actual pack hashes. Private debug APK embeds the private mod pack. No root or internet required by app. Keep private. Upstream protocol adapted from ma1co/sony-pmca-re (MIT). No changes to camera payloads or main branch.

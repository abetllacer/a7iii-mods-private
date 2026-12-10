# A7 III MODS — Android alpha
Experimental Android USB host port of the repository's existing RAM-only loader. No root or internet permission required by the app. No firmware updater or arbitrary remote path UI.

## Build
Use Android Studio with JDK 17, SDK 35, Gradle 8.11.1 and Python 3. Open the android directory and build a debug APK (or run gradle :assembleDebug from this directory). The Gradle pre-build task verifies manifest + launcher pins + actual pack hashes and generates private APK assets, including PMCA protocol constants. Output: android/build/outputs/apk/debug/android-debug.apk. Do not share this APK publicly; it embeds the private mod pack. The debug signing key is for testing.

## First hardware test
1. Use only ILCE-7M3 firmware 4.04, a charged battery and a data-capable USB-C OTG cable. Disable Bluetooth, set USB Connection to Mass Storage. Keep a spare battery available.
2. Install APK, open app, connect camera, check pack and USB. Preflight checks VID/PID but does NOT independently verify firmware/model.
3. Confirm the checklist, load MODS. Accept Android USB permission for Mass Storage and again when the service-mode device appears.
4. Wait for transfer/cleanup and inspect log. A receipt is not proof every mod works; verify MODS tab manually. If cleanup or receipt fails, do not automatically retry; return to stock via power-off/battery removal 10–15 seconds as in the existing desktop workflow.
5. Test the mod toggles separately using HANDOFFS.md. Do not combine Pro 422 and 6K. Keep private.

## Limitations
First Android port, untested on hardware. Android may block force-claiming a mounted Mass Storage interface or fail USB re-enumeration/permission. Service stop and cleanup are best effort; cannot recover from cable removal, OS process kill or battery loss. No flash operations, no arbitrary file writes, no root. No individual-mod selection yet; loads the exact full pack. Copy transfer log from app. No automatic upgrades.
Protocol adapted from bundled Sony-PMCA-RE by ma1co (MIT) and repository loader; retain upstream notices. No changes to existing camera code or payloads.

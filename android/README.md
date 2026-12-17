# Android installer — production and Cinema builds

The Cinema APK is now **v0.8.2-cinema-hotfix (version code 14)**, packaging the exact [Cinema snapshot 1e46b789](https://github.com/abetllacer/a7iii-mods-private/tree/1e46b789f419b3eb5215b2ba5bdc5fa8e3e005a9/experimental/cinema_update). The GPU postRender hotfix ([ecd5e5c](https://github.com/abetllacer/a7iii-mods-private/commit/ecd5e5cef7b4055a3e0e8cd58365cb25bf810580)) addresses a camera restart when toggling Cinema HUD OFF by retaining the callback chain until battery removal and forwarding without drawing when disabled. The same fix is included in Film Sims 3D and Recipe Lab. Previous Cinema features are camera-verified according to the repository README and owner; this exact hotfix and its Android installation still require physical retesting. Auto shutter and custom display-only LUT monitoring are not included. The new desktop fetch_camera_logs.py diagnostic is separate from the APK.

The original production APK remains v0.7.0-rc1 with unchanged payload. Build from android/:
- Production: `gradle assembleDebug -PmodPack=stable` (default).
- Cinema: `gradle assembleDebug -PmodPack=cinema`.

Cinema payload SHA-256:
- MLV2.TAR: `5fea6c2f49ef12ecc962a4ae885a977e72941c994f329a14f2bd5952d775e642`
- libJit.so: `67d9352b4c9318197b67f37dda0f635757e9f8d256068f21663a3bdaba0ec912`

CI builds both separately, runs transfer safety tests and verifies embedded assets against the pinned payloads. Both variants retain the same application ID and recovery interlock when updated with the same signing key. Finish receipt verification, disconnect and cold-reset before switching packs. CI debug signing can differ between runs; if uninstall is required, preserve logs and cold-reset first. Do not install over an active transfer. Never combine Pro 422 Advanced and 6K; obey existing 4K restrictions and power-cycle requirements. Test on noncritical shoots before relying on Cinema.

Historical v0.7.0 documentation follows (some earlier status statements are historical, not current release claims).

# A7 III MODS — Android v0.7.0 release candidate

Private, experimental, RAM-only installer for ILCE-7M3 firmware 4.04 (NTSC pack). Model and firmware are manually verified; USB IDs do not prove them. The camera payload and USB transport are unchanged from v0.4.0, preserved in branch android-v0.4.0-hardware-validated (commit 1d34582ab9d80685e1e5156e8830f4bd06f12510). On December 11, 2026, the user physically verified rootless USB entry, 14/14 TAR chunk readbacks, launch start, return to Mass Storage, visible MODS tab and working mod features. Individual feature results were not enumerated; final receipt and battery-pull recovery were not yet reported for that Android run. v0.5.0 itself is not yet hardware validated.

## v0.7.0 one-tap interface

The user requested removal of routine confirmation buttons after successful physical v0.5.0 receipt verification. The screen is centered vertically and horizontally. Tap Apply Mods only after preparing a charged, cold-reset ILCE-7M3 FW 4.04 (battery removed 10–15 seconds), both SD slots empty, Bluetooth OFF, Mass Storage USB and no mounted camera storage. The button directly starts the existing authenticated RAM transfer, without the former separate temporary file probe and second cold reset. This is a deliberate change in preflight behavior, not proof of hardware safety; the prerequisite cold reset remains manual. Every staged chunk, archive hash and completion receipt are still checked; no automatic re-upload. The app records activation intent before sending the marker.

After transfer, the camera may need USB disconnected to enter shooting mode. The app displays transfer complete without claiming installation verified, and waits up to five minutes for a physical Mass Storage disconnect/reconnect in the same app session. Reconnect the same camera only after confirming MODS is visible and the camera responsive; the app automatically runs the read-only receipt verification once, without another button. A successful verified receipt triggers a success toast. If the user does not reconnect, final verification stays pending. OS USB permission prompts cannot be eliminated. Only recovery/ambiguous prior activation requires an extra confirmation to prevent duplicate installation. No routine automatic retry. This simplified path has not yet been hardware tested. Mod payload unchanged. Previous versions remain in git history.

## v0.6.0 minimal interface (previous release)

One primary Apply Mods button, automatic camera detection, progress and concise result. No mod catalogue or pack card on screen; original payload remains hash-checked. Technical log opens on demand, with copy/share. Apply Mods starts the safety readback, then automatically opens a prompt to cold-reset and reconnect the same camera. Confirm that physical step to start the unchanged RAM install. After successful transfer, the app opens a second prompt to disconnect USB, keep battery inserted, wait for shooting mode and visible MODS, then reconnect and confirm to fetch the receipt only. These physical steps cannot be automated reliably; USB permission dialogs are still controlled by Android. A pending activation intent is synchronously recorded before the marker is sent, and on app restart Apply Mods resumes receipt-only verification unless a fresh cold reset is explicitly confirmed. No automatic retry or duplicate installation. The new guided flow requires hardware testing. 

## v0.5.1 interface (previous release)
The primary Install MODS button guides the existing safety readback and RAM installation steps without exposing separate diagnostic controls. Cold battery reset between the steps is retained. Verify Installation is a separate receipt-only action because the camera must return to normal shooting mode before its receipt can complete. The default screen presents a short last-operation result; Show technical details reveals raw logs, copy/share and manual recovery record. On December 11, 2026 the user provided a full v0.5.0 receipt with all 178 threads resumed, successful RAM hook installation, matching pre/post settings-manifest hashes and all completion markers. This confirms the loader-reported settings checks, not a full NAND audit. The v0.5.1 UI requires physical testing; battery-reset recovery still needs a reported observation.

## Guided workflow
1. Confirm charged battery, FW 4.04, Bluetooth OFF, USB Mass Storage, both SD slots empty, camera storage unmounted. Cold reset by removing battery 10–15 seconds; reconnect.
2. Run safety readback; the app sends only random non-executable 20 KiB temporary data, verifies, deletes, unmounts and observes USB return. A pass allows one install in this app session.
3. Cold-reset same camera again and reconnect. Confirm checklist and load RAM pack. Forced driver detach occurs only with explicit consent. All 14 TAR chunks must match, and the archive hash must match before activation. Executable bootstrap runs before TAR verification; interruption may cause a freeze.
4. If activation is delivered but receipt is incomplete, disconnect USB after transfer ends, leave battery inserted, allow normal shooting mode and check MENU tab 7. Launcher readiness may take up to 300 one-second waits.
5. Reconnect without battery reset, check model and USB/storage prerequisites, then choose Verify installation receipt. This session only mounts temporary service area, selects the receipt, GET_FILE2 reads it and unmounts. No file upload, deletion, executable or activation command. Receipt must contain ordered install/unchanged/done markers and identical pre/post preload and settings-manifest hashes; cleanup and Mass Storage return also required. This proves only the loader's reported checks, not independent full NAND integrity. USB service-mode reentry may affect camera behavior; this Android receipt-only path needs physical testing.
6. Record stock recovery manually after disconnecting and cold-resetting: confirm normal operation and MODS tab absent. This does not clear the install lock or independently verify NAND.

## Safety
No automatic retries or flash commands; existing payload is unchanged. Recovery interlock survives process death; installation permission is single-use and never restored after app restart. No concurrent operations, use same camera. If USB stream becomes uncertain, no further file commands are attempted. Stop is best effort; stable Mass Storage return is independently observed. Wake lock reduces suspension but cannot prevent disconnection, force stop or power loss. Keep cable attached until operation stops; cold reset if unresponsive. Do not use on irreplaceable footage or critical jobs without testing. Known mod limitations and incompatibilities are displayed in the catalogue, sourced from manifest.json and HANDOFFS.md; do not combine Recipe Lab and Film Sims 3D, or Pro 422 and 6K. No true >8-bit sensor/ISP output.

## Logs
Recent operation history (bounded to 96,000 characters) is saved privately on device; copy current log or share history as text. No internet permission, no automatic upload. Local preferences may lose the most recent log entry on abrupt termination; recovery lock uses synchronous commit.

## Build
JDK 17, SDK 35, Gradle 8.11.1, Python 3. From android directory run gradle assembleDebug. Pre-build validates original payload hashes. CI tests simulated interrupted staging, corruption, activation timeout and receipt validation. Private debug APK; do not distribute publicly. Debug signing can differ across CI runs; uninstall may be necessary, which clears app history. Preserve logs before uninstalling. Desktop installer and main branch unchanged.

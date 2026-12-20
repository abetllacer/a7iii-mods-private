# Sony A7 III MODS

Experimental, RAM-only Mod Loader v2 (`MLV2`) pack for the **Sony A7 III (`ILCE-7M3`), Firmware 4.04 only**. Adds a **MODS** tab (`MENU → tab 7`) without flashing camera firmware.

> [!TIP]
> **December 20, 2026 — Open Gate & False Color update is now available!**
>
> The [Final Update pack](experimental/final_update/) includes **12 mods**, including **Open Gate 3:2 at 4K 24p**, **in-camera False Color** on the rear LCD, and Arri Curves v2. Open Gate recording and the False Color palette/legend have been tested on the A7 III. [**Download the Android APK v0.9.0**](https://github.com/abetllacer/a7iii-mods-private/raw/refs/heads/main/downloads/A7IIIModsInstaller-Final-v0.9.0.apk).
>
> The December 18 Cinema stability fixes for Film Sims 3D, Recipe Lab and Cinema HUD are retained: reload-safe shared GPU `postRender` hub (`PRH1`), zero-blink overlays, and `ERR 25` protection. Perform the **Full Cold Reset** in Step 1 before loading this update.

> [!IMPORTANT]
> **Open Gate's in-camera LiveView Desqueeze is not functional yet.** The LCD/EVF may still show squeezed proportions; this does not mean Open Gate recording has failed. The 3:2 file-aspect tag works, and footage can be desqueezed in post. The new S-Cinetone approximation is still awaiting camera validation. This is an experimental release: test it before important shoots.

> [!CAUTION]
> **SECURITY WARNING — malicious GitHub comments**
>
> Attackers have posted fake USB troubleshooting instructions in this repository's issue threads to trick users into running malicious PowerShell commands. **Do not copy and run commands from untrusted comments, especially those that download and immediately execute remote scripts (e.g. `Invoke-RestMethod` combined with `Invoke-Expression`, or their aliases).** A confirmed example used the malware-delivery domain `syslog[.]sbs` ([ThreatFox security report](https://threatfox.abuse.ch/ioc/2109388/)).
>
> Use only the installer, APK and documented commands published by this repository's maintainer. Report suspicious comments instead of running them. If you've already executed a suspicious command, disconnect the affected computer from the network, treat it as potentially compromised, scan it using trusted security software, and secure your accounts from a clean device.

## ⚠️ Disclaimer — Use at Your Own Risk

> [!CAUTION]
> **Unofficial, experimental software — not affiliated with, endorsed by, or supported by Sony.** Provided **AS IS**, without warranty of any kind. Camera modifications can cause freezes, recording failure, overheating, corrupted footage, or equipment issues. RAM-only operation is designed to be reversible, but does not guarantee safety or recovery.
>
> - **Sony A7 III (`ILCE-7M3`), Firmware `4.04` ONLY.** Never run on other models or firmware versions.
> - **Test on non-critical shoots first.** Use a charged battery, keep backups, and never unplug USB or pull the battery during an active transfer or recording.
> - **Return to stock (Full Cold Reset):** power OFF, remove the battery, flip the power switch **ON for 5 seconds** (drains internal capacitor), flip **OFF**, wait **10 seconds**, then reinsert the battery.

## Camera-Verified Proof

### Open Gate 3:2 — 4K 24p + Arri Curves + Pro 422 Advanced 200M

| Original camera recording — 3840 × 2160 (squeezed) | Desqueezed to 3:2 — 3840 × 2560 (color graded) |
|---|---|
| ![Original Open Gate test footage](docs/images/a7iii_opengate_original.webp) | ![Open Gate footage desqueezed and graded in post](docs/images/a7iii_opengate_desqueezed_graded.webp) |

Test footage: **23.976 fps, 197.19 Mbps, H.264 4:2:2 (10-bit coded from an 8-bit sensor/ISP source)**. The camera records a squeezed 3840 × 2160 file; the 3840 × 2560 result shown here is desqueezed in post, not a native 3840 × 2560 recording. The original clip is compressed H.264, not RAW video.

### False Color

| False Color menu — S-Log3 palette and legend | Live false color exposure monitoring |
|---|---|
| <img src="docs/images/a7iii_false_color_menu.webp" alt="False Color menu on the Sony A7 III" width="360"> | <img src="docs/images/a7iii_false_color_live.webp" alt="Live False Color exposure mapping and legend on the rear LCD" width="360"> |

### Open Gate, Face Track 120p & Cinema HUD

| Open Gate 3:2 + Pro 422 Advanced enabled | HD 120p face detection + red recording frame and guides |
|---|---|
| <img src="docs/images/a7iii_opengate_mods_menu.webp" alt="Open Gate 3:2 and Pro 422 Advanced enabled in the MODS tab" width="360"> | <img src="docs/images/a7iii_face_track_120p_cinema_hud.webp" alt="Face detection during 120p recording with Cinema HUD red recording frame and guides" width="360"> |

### Previous camera tests

| MODS Tab | Pro 422 Advanced Submenu |
|---|---|
| ![MODS Tab](docs/images/mods_tab.jpg) | ![Pro 422 Advanced](docs/images/pro422_advanced_menu.jpg) |

| Cinema HUD (Red REC Frame + 9:16 Guide) | Film Sims 3D + Cinema HUD (Zero-Blink GPU) |
|---|---|
| ![Cinema HUD REC + Guides](docs/images/cinema_hud_rec_guides.jpg) | ![Film Sims 3D + Guides](docs/images/filmsims3d_cinema_hud_live.jpg) |

## Packs & Included Mods

- **Final Update — latest experimental pack ([`experimental/final_update/`](experimental/final_update/)):** `MLV2.TAR` `eab022e2…` + `libJit.so` `8777d5d9…` — 12 mods including Open Gate R726, False Color v2.10, and Arri Curves v2.
- **Cinema Update — previous camera-tested pack (`experimental/cinema_update/`):** `MLV2.TAR` `c9dd80f0…` + `libJit.so` `34e2c16b…` *(Pro 422 Advanced, Cinema HUD, **Face Track 120p**, Film Sims 3D, Recipe Lab, shared reload-safe `PRH1` GPU hub, zero-blink Photo & Movie overlays, zero background threads, and `ERR 25` fix)*
- **Previous stable pack (repo root):** `MLV2.TAR` `128439d9…` + `libJit.so` `9275ed72…`

### Working mods — Final Update (12 mods)

| Mod | What works | Status |
|---|---|---|
| **Open Gate 3:2** | Full-sensor 3:2 at 4K 23.976p (R726; 99.8% vertical coverage), 3:2 file tagging, recording with Pro 422 Advanced 200M | ✅ Working — camera-verified |
| **False Color** | In-camera exposure monitoring on rear LCD, Skin / Rec709 / S-Log3 / Atomos-style palettes and exposure legend | ✅ Working — camera-tested; v2.10 menu cleanup |
| **Pro 422 Advanced** | H.264 High 4:2:2, up to 200 Mbps, in 4K 24p/30p and HD 24p/30p/60p/120p; optional v7h oversampled HD 60p. Sensor/ISP remains 8-bit. | ✅ Working — camera-verified |
| **Cinema HUD** | Red recording frame, 1:1 / 4:5 / 9:16 guides, zero-blink GPU overlays | ✅ Working — camera-verified |
| **Face Track 120p** | Face Detection and Face Priority AF at HD 120p/100p, with Pro 422 Advanced 200M | ✅ Working — camera-verified |
| **Film Sims 3D** | 56 hardware 3D-LUT looks for video and JPEG; GPU banner and ERR 25 fix | ✅ Working — camera-verified |
| **Recipe Lab** | 77 colour recipes, selection/locking and GPU banner | ✅ Working — camera-verified |
| **6K 24p/30p** | 6K-oversampled Full HD recording at 24p/30p; see mandatory activation steps | ✅ Working — camera-verified |
| **Arri Curves v2** | ARRI Classic gamma curve (unchanged); adds S-Cinetone-style curve | ⚠️ ARRI Classic retained; new S-Cinetone curve awaiting hardware testing |
| **Remove NTSC/PAL Banner** | Disables startup warning following a power cycle | ✅ Working — camera-verified |
| **Full Touch Menu** | Touch navigation in Sony menus (not inside MODS) | ✅ Working |
| **Mods Tab Look** | Custom MODS tab icon | ✅ Working |

#### New feature status

| Feature | Status |
|---|---|
| Open Gate 4K24 recording | ✅ Camera-verified |
| Open Gate + Pro 422 Advanced 200 Mbps | ✅ Camera-verified |
| Open Gate 3:2 file metadata tag | ✅ Camera-verified |
| In-camera Open Gate LiveView Desqueeze (LCD/EVF) | ❌ Not working yet — desqueeze in post |
| False Color exposure monitoring and legend (rear LCD only) | ✅ Working — owner visually validated v2.9; v2.10 removes the test legend option |
| S-Cinetone-style curve | ⚠️ Experimental — not camera-tested |
| Final Update Android installer v0.9.0 | ⚠️ Build and payload tests passed; physical USB-OTG validation pending |


**Key notes:**
- **Pro 422** outputs 10-bit coded 4:2:2 H.264 (the underlying sensor/ISP remains 8-bit; gains are higher bitrate, 4:2:2 chroma, and 10-bit coding precision). Camera playback cannot decode 4:2:2 10-bit — use VLC or DaVinci Resolve.
- **Face Track 120p:** Toggle **MODS → Face Track 120p → ON**, then enable **MENU → Camera 1 → Face/Eye AF Set. → Face/Eye Prty in AF → ON** (and **Face Dtct Frame Dsp → ON**). Switch Record Setting out of 120p and back once if needed to re-init the 120p sequence.
- **Cinema HUD**, **Film Sims 3D**, and **Recipe Lab** share a reload-safe GPU `GraphicsEngine::postRender` hub (`PRH1`) for zero-blink rendering in both Photo and Movie modes with zero background threads.
- **Diagnostics:** Run `sudo .venv/bin/python fetch_camera_logs.py` (macOS) or `.\.venv\Scripts\python.exe fetch_camera_logs.py` (Admin PowerShell) while the camera is still powered on to pull read-only RAM logs and auto-decode `ERR 25`.

## Open Gate 3:2 — How to Use

> [!WARNING]
> **Enable and disable Open Gate only from Playback (recommended) or a photo mode (P/A/S/M), never directly from the movie shooting screen or during recording.** Use NTSC XAVC S 4K 24p only. Keep **6K 24p/30p** and **Face Track 120p** OFF while Open Gate is active.

1. Install the Final Update pack and set the camera to **NTSC → XAVC S 4K → 24p 100M**.
2. Stop recording, press **Playback**, then press **MENU → MODS → Open Gate 3:2**.
3. Set **Mod Status → ON**. R726 is the default and only public sensor mode.
4. Leave the menu and exit Playback (or half-press the shutter). Record normally in Movie mode.
5. To disable it, stop recording and return to **Playback → MENU → MODS → Open Gate 3:2 → Mod Status OFF** before changing recording modes.

**Do not switch to 30p, HD, or 120p with Open Gate enabled.** If OFF is attempted from the movie shooting screen, the patch may remain active even if the menu shows OFF. Return to Playback, toggle ON then OFF, or perform a Full Cold Reset when it is safe to do so.

**Recording quality:** Open Gate R726 at 23.976p was tested with Pro 422 Advanced at approximately **200 Mbps, 4:2:2** (10-bit coded H.264; underlying sensor/ISP remains 8-bit). Upstream measurements cover 99.9% of the still frame's width and 99.8% of its height. It is near-full-sensor 3:2 readout, not native 6K recording or native 3840 × 2560 encoding.

### Desqueeze in post-production

> [!NOTE]
> The **LV Desqueeze** menu option is present but currently has **no visible effect** on the camera's screen. This is still being worked on. The separate **3/2 File Tag** option has been camera-verified and sets 3:2 display metadata, without changing the encoded resolution.

- Files are encoded at **3840 × 2160** (vertically squeezed).
- If your editor respects the 3:2 file tag, no extra desqueeze is needed.
- If your editor ignores the tag, create a **3840 × 2560** square-pixel sequence at 23.976 fps and disable Uniform Scale. At native clip size, set Scale Width to 100% and Scale Height to **118.52%**. Alternatively, use 84.375% width and 100% height on a 3240 × 2160 timeline.
- For a 1080-high 3:2 timeline, use **1620 × 1080**. With a squeezed square-pixel source at its native size and no automatic scaling, use 42.1875% width and 50% height.
- If Premiere Pro on macOS reports frame-retrieval errors or inserts black frames with the 4:2:2 files, turn off hardware-accelerated decoding in Media preferences and restart Premiere. The original files can be checked using FFmpeg.

See the [Open Gate documentation and camera test results](src/opengate_7m3/README.md) for the research, test clips' metadata and implementation details (older test procedures refer to menu options removed from the current release).

## False Color — How to Use

1. Go to **MENU → MODS → False Color**.
2. Choose a palette: **Skin** (default), **Rec709**, **S-Log3**, or **Atomos**.
3. Select **Legend → On** to display the exposure colour scale, then set **Mod Status → ON**.
4. Turn Mod Status OFF to restore the normal LCD image. If the display does not immediately refresh, switch LCD/EVF once; if needed, perform a Full Cold Reset.

False Color is an exposure-monitoring aid on the **rear LCD only**. It does **not** bake the colours into recorded footage, nor change HDMI output or the EVF. Palette selection should match the picture profile and exposure workflow; the legend has been visually checked on the camera. The exposure bands are approximate and absolute IRE calibration has not been independently established across all modes.

See the [False Color documentation](src/false_color/README.md) for palette details.

### Arri Curves v2

Arri Curves now includes **ARRI Classic** and an experimental **S-Cinetone** approximation. It changes the gamma curve of a Picture Profile using **S-Log3**; it does not reproduce Sony's native S-Cinetone colour science. Use only one of Arri Curves, Film Sims 3D and Recipe Lab at a time. [Read the Arri Curves v2 notes](src/arri_curves/README.md).

### ⚠️ 6K 24p/30p — Mandatory Activation Steps

> [!WARNING]
> **DO NOT select or record in XAVC S 4K while `6K 24p/30p` is ON.** This mod is for oversampled Full HD (1080p) only.

1. Stop recording. Set File Format to **XAVC S HD** → **24p 50M** or **30p 50M** (NTSC).
2. Ensure **Pro 422 Advanced / Bitrate and Open Gate are OFF** (never enable either together with 6K).
3. Toggle **MENU → MODS → 6K 24p/30p** ON.
4. Switch physical power **OFF**, wait **5 seconds**, then switch **ON** (keep battery inserted). Repeat this OFF → 5 s → ON cycle after turning the mod OFF.

## Installation (macOS, Windows, Android)

### 1. Prepare the Camera (All Platforms — Required Steps)
1. **Verify model & firmware:** Confirm **ILCE-7M3 FW 4.04** (`MENU → Setup → Version`).
2. **Battery & SD cards:** Use a charged battery, back up footage, and remove SD cards (recommended on desktop; required on Android).
3. **Full Cold Reset (capacitor drain — required when updating from an older pack or if you ever saw `ERR 25`):**
   - Power **OFF** and **remove the battery**.
   - With the battery removed, flip the camera power switch **ON for 5 seconds** (drains the internal capacitor so DRAM fully clears).
   - Flip the power switch **OFF**, wait **10 seconds**, reinsert the battery, and power **ON**.
4. **Camera settings:** Set **Network → Bluetooth Function → Off** (power-cycle if it was on) and **Setup → USB Connection → Mass Storage**. Use a reliable USB data cable (not charge-only).

### 2. macOS
```bash
git clone https://github.com/abetllacer/a7iii-mods-private.git
cd a7iii-mods-private
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```
1. Connect camera and unmount only the verified *Sony DSC Media* disk (`diskutil list external` → `diskutil unmountDisk /dev/diskN`).
2. Preflight (must report `PREFLIGHT READY: detected 054C:0C02`):
   ```bash
   cd experimental/final_update
   ../../.venv/bin/python run_a7m3_ram_test.py --check
   ```
3. Load to RAM:
   ```bash
   sudo ../../.venv/bin/python run_a7m3_ram_test.py --run
   ```
4. Unplug USB → **MENU → tab 7 (MODS)**. Optional logs before power-off: reconnect USB, unmount, run `sudo ../../.venv/bin/python run_a7m3_ram_test.py --fetch-logs`.

### 3. Windows (Administrator PowerShell)
1. Install Python 3 (`Add Python to PATH`). Clone or download ZIP and open PowerShell **as Administrator** in the folder:
   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
2. Connect camera in Mass Storage mode. If needed, install **WinUSB** via [Zadig](https://zadig.akeo.ie/) *only* for Sony USB ID **`054C:0C02`** (and **`054C:0336`** in service mode).
3. Run preflight and load from `experimental\final_update\`:
   ```powershell
   ..\..\.venv\Scripts\python.exe run_a7m3_ram_test.py --check
   ..\..\.venv\Scripts\python.exe run_a7m3_ram_test.py --run
   ```

### 4. Android Mod Installer (USB OTG, Experimental)
**[Download Android Mod Installer — Final Update v0.9.0 APK](https://github.com/abetllacer/a7iii-mods-private/raw/refs/heads/main/downloads/A7IIIModsInstaller-Final-v0.9.0.apk)** *(source: [android-mod-installer](https://github.com/abetllacer/a7iii-mods-private/tree/1b634be0fa0f8d09b363dabcc6a1f71d53a933e3/android))*

This debug APK includes the exact Final Update 12-mod pack. [GitHub Actions build](https://github.com/abetllacer/a7iii-mods-private/actions/runs/50626401232), simulated USB transfer safety tests (18 chunks), and verification of all embedded mod hashes passed. This APK still requires physical USB-OTG camera testing. SHA-256: `66c2a61845bf843e4435ed8ec765d849c9fafd8c8ee8ad0ec202dd5e153a2ec9`.

Previous [Cinema v0.8.4 APK](downloads/A7IIIModsInstaller-Cinema-v0.8.4.apk) remains available for users who prefer the earlier pack.

**Requirements:** Android 9+ phone with USB OTG support and a reliable USB-C / OTG data cable (not charge-only).

1. **Install the APK:** Download the APK above, tap the `.apk`, and allow *Install unknown apps* when prompted. If Android rejects the update because the debug signing key differs, preserve any installer logs and complete a Full Cold Reset before uninstalling the old APK.
2. **Prepare the camera:**
   - Confirm **ILCE-7M3 FW 4.04**, charged battery, and **remove both SD cards** (required for Android).
   - Perform the **Full Cold Reset (capacitor drain)** in Step 1 above before loading the new pack.
   - Set **Bluetooth Function = Off** (power-cycle if it was on) and **USB Connection = Mass Storage**.
3. **Connect & install:**
   - Plug the camera into your phone via USB OTG, open **A7 III MODS Final**, and tap **Allow** on Android's USB permission prompt.
   - Tap **Apply Final Mods** once and wait until the transfer finishes — do not unplug or tap again while transferring.
4. **Verify & finish:**
   - Unplug USB (keep battery inserted) and check **MENU → tab 7 (MODS)**.
   - Optional receipt check: reconnect USB within 5 minutes while the app is open and grant USB permission for automatic read-only verification.
   - Power OFF the camera, reinsert your SD cards, power ON, and test before important shoots.

### 5. Return to Stock / Troubleshooting
- **Return to stock (Full Cold Reset):** stop recording, power OFF, remove the battery, flip power **ON for 5 s** (capacitor drain), flip **OFF**, wait **10 s**, and reinsert the battery.
- **If Film Sims 3D shows `ERR 25`:** a quick battery pull can leave DRAM alive on the internal capacitor — run the **Full Cold Reset** above and reload.
- If an install fails, do not blindly retry — run `fetch_camera_logs.py` to save logs, perform a Full Cold Reset, and check drivers/USB cable.

## Credits & Licensing

| Component | Credits |
|---|---|
| **MLV2, MODS Tab, USB-to-RAM Launcher (`run_a7m3_ram_test.py`, `mlv2_ram_launch.sh`), MLV2 Guard (`mlv2_guard.c`), SD-Boot Hook & Worker (`sd_boot_hook.c`, `sd_boot_ilce7m3.sh`), Arri Curves, Full Touch Menu, Mods Tab Look, A7 III FW 4.04 SMOD v2 Toolchain & QEMU `sony-a7m3` Target** | **[ivica00](https://github.com/ivica00)** & [AlphaPrism-dev/prism-research](https://github.com/AlphaPrism-dev/prism-research) (formerly `ivica00/bionz-x-research`) contributors (MIT) |
| **Open Gate research & testing** | **[azarcoya97](https://github.com/AlexAzarcoya97)** and **[ivica00](https://github.com/ivica00)** |
| **Recipe Lab** | **André Domingues ([voxivoid](https://github.com/voxivoid))** — [recipe-lab-sony-pmca](https://github.com/voxivoid/recipe-lab-sony-pmca) (GPL-3.0) |
| **Film Sims 3D** | **[nolan2628](https://github.com/nolan2628)** — [ZVE10-Plugin](https://github.com/nolan2628/ZVE10-Plugin) (GPL-3.0) |
| **Sony USB Transport** | **[ma1co](https://github.com/ma1co)** & [Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE) contributors (MIT) |
| **Pro 422 Advanced, Cinema HUD, Face Track 120p, False Color, 6K 24p/30p, Remove NTSC/PAL Banner, Zero-Blink GPU `postRender` & A7 III Integration** | **[Abet Llacer (abetllacer)](https://github.com/abetllacer)** & community contributors |

Upstream GPL-3.0 and MIT licences remain in effect; see [`LICENSES/`](LICENSES/) (and [`share/A7III-FW404-RecipeLab-FilmSims3D-RAM-Pack/LICENSES/`](share/A7III-FW404-RecipeLab-FilmSims3D-RAM-Pack/LICENSES/)).

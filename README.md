# 🎬 FULL HD OPEN GATE UNLOCKED — A7 III Cinema Mods (`v0.9.7`)

> [!IMPORTANT]
> **MAJOR RELEASE (`v0.9.7` Private Build):** Full HD **1080p 3:2 Open Gate** is now unlocked at **24p, 30p, 60p, and 120p** (with **Face Track 120p**, **4:2:2**, **HDMI Both Screens**, and **centered `1.0x`–`2.0x` anamorphic desqueeze**) — alongside **XAVC S-I**, **Cine Clean NR**, **Cinema HUD**, **MODS Control**, and **permanent 30-min recording limit removal**.

**Target:** Sony A7 III (`ILCE-7M3`) — **Firmware 4.04**  
**By:** `abetllacer`  
**Status:** Private build (not pushed to public `main`)  
**Legacy Docs:** [Previous v2 README & full original instructions](docs/README_LEGACY.md) | [Build & Reproducibility Guide](BUILDING.md) | [License](LICENSE)

Cinema Mods loads into **volatile camera RAM** over USB (pulling the battery restores stock firmware completely), and automatically applies a **permanent 30-minute video recording limit unlock** in NVRAM on install.

Everything here is free and will stay free — no donations needed or expected. Just dropping this here in case anyone ever feels like buying a coffee: [**ko-fi.com/abetcllacer**](https://ko-fi.com/abetcllacer) ☕

---

## Downloads (`v0.9.7`)

| Platform | Installer | Status |
|---|---|---|
| **macOS** (`macOS 13.0+`, Apple Silicon) | [**Download `A7III-Cinema-Mods-v0.9.7-macOS.dmg`**](https://github.com/abetllacer/a7iii-mods-private/raw/main/downloads/A7III-Cinema-Mods-v0.9.7-macOS.dmg) | Verified |
| **Windows** (`Windows 10 / 11 x64`) | [**Download `A7III-Cinema-Mods-v0.9.7-Windows.exe`**](https://github.com/abetllacer/a7iii-mods-private/raw/main/downloads/A7III-Cinema-Mods-v0.9.7-Windows.exe) | `BETA-TESTING` (Untested) |
| **Android** (`USB OTG`) | [**Download `A7III-Final-Pack-v0.9.7.apk`**](https://github.com/abetllacer/a7iii-mods-private/raw/main/downloads/A7III-Final-Pack-v0.9.7.apk) | Verified |

---

## UI Previews (Cinema HUD, MODS Control, Fn Tiles & macOS Installer)

### Cinema HUD (Cine View, Guides, Audio & SD Status)
![Cinema HUD UI](images/cinema_hud_ui.png)

### MODS Control (Latest v0.9.7 Full-Screen UI, Category Browser & 30-Min Unlock)
![MODS Control UI](images/mods_control_ui.png)

### Fn Menu Quick Tiles (False Color, Frame Guides & LV Desqueeze)
![Fn Menu Quick Tiles UI](images/fn_tiles_ui.png)

### macOS Installer (`A7 III Cinema Mods.app`)
![macOS Installer UI](images/macos_installer_ui.png)

---

## What Changed vs. Public `main` (`Final Update v2`, Dec 22)

| Area | Public `main` (`Final Update v2`) | Private `v0.9.7` (`fx3-final-v8`) |
|---|---|---|
| **Mod Count & Slots** | 12 mods (`MLV2.TAR` `86d2715f…`) | **16 mods** (`MLV2.TAR` `4bf8106d…`) |
| **New Recording / IQ Mods** | — | **XAVC S-I** (All-I / Short GOP 200–300M 4:2:2) & **Cine Clean NR (BETA)** |
| **Open Gate 3:2** | 4K 24p only, Top/Centred/Off desqueeze, Fn Tiles | **Full HD Open Gate (24/30/60/120p)**, **centered anamorphic desqueeze (`1.0x`–`2.0x`)**, **standby black-bar fix** |
| **HDMI Output** | Stock HDMI (LCD blanks on 4K/1080p HDMI) | **HDMI Both Screens** (simultaneous rear LCD + external 4K & 1080p HDMI) |
| **Cinema HUD** | Red REC frame, 14 guides, grid | **+ Cine View, Audio/SD status, Center Cross, anamorphic-aware guides, zero-syscall 20 Hz sync** |
| **UI & System** | Standard Sony MODS tab list | **MODS Control** auto-opens on Tab 7 (`1 REC`–`4 SYS`, descriptions, half-shutter exit, wired Cine View + Sony Info hide), **About & Credits** |
| **30-Min Rec Limit** | Not included | **Permanent NVRAM unlock on install** (`"30min Limit Removed"`) |
| **Arri Curves** | ARRI Classic + S-Cinetone | **+ S-Gamut.Cine** & Picture Profile settings guide |
| **Installers** | Python CLI scripts + Android `v0.9.2` APK | **Native macOS `.dmg`**, **standalone Windows `.exe`**, **Android `v0.9.7` APK** (all with auto-updater & 30-min unlock) |

---

## What's New & Improved in `v0.9.7`

### 1. Native Desktop & Mobile Installers
- **macOS (`A7III-Cinema-Mods-v0.9.7-macOS.dmg`):**
  - Native SwiftUI app (`arm64`, **macOS 13.0+**) with bundled `libusb-1.0.dylib` and native C USB helper (no Python, Homebrew, or Xcode required).
  - Pre-install **Requirements & Disclaimer** checklist (including **Bluetooth OFF**), tactile dark UI, scrollable **Logs** viewer, dedicated **Credits** window, and **Mods (`16`) & Changelog** window dynamically parsed from `MLV2.TAR`.
  - Built-in **GitHub Releases auto-updater** with `SHA256SUMS` verification and release changelog preview.
- **Windows (`A7III-Cinema-Mods-v0.9.7-Windows.exe`) — `BETA-TESTING` (Not Yet Tested on Live Hardware):**
  - Standalone **single-file Win32 x64 `.exe`** (no Python or external DLLs required) using built-in `winusb.dll`, `setupapi.dll`, `bcrypt.dll`, and `winhttp.dll`.
  - Dark UI matching macOS: live USB detection (`054C:0C02` / `054C:0336`), automatic **Zadig / WinUSB** detection & guide, pre-install checklist, dynamic **Mods & Changelog**, **Credits**, scrollable **Logs**, and **GitHub Releases auto-updater**.
  - > [!WARNING]
    > **Windows Installer is `BETA-TESTING`:** Cross-compiled cleanly for Windows x64, but **not yet tested on a physical Windows PC with a camera**. Use macOS `.dmg` or Android `.apk` for verified installs, or report Windows test results!
- **Android (`A7III-Final-Pack-v0.9.7.apk`):**
  - Updated with the latest `v0.9.7` pack and automatic permanent 30-minute recording limit unlock.

### 2. Camera Mod Fixes & Improvements
- **Anamorphic Desqueeze, HDMI Both Screens & Guides (`OpenGate7M3` + `CinemaHUD`):**
  - **HDMI Both Screens:** Simultaneous rear LCD + external 4K HDMI output enabled.
  - **Centered anamorphic desqueeze** (`1.0x`–`2.0x` presets) instead of top-aligned.
  - **Anamorphic-aware framing guides + Center Cross** combined cleanly in `CinemaHUD`.
  - **Zero-syscall 20 Hz guide sync** for lag-free real-time guide updates.
  - **Standby black-bar fix** preventing bottom black bars baked into footage after power-off/on.
  - **Switching to 120p Open Gate:** When switching from any other mode to **120p Open Gate**, enter **Playback** first (`Any Mode → Playback → Open Gate 120p`) so the sensor pipeline reconfigures cleanly.
- **XAVC S-I Hotfix (`XavcSI` + `OpenGate7M3`):**
  - Fixed HD recording restart by capping `All-I` mode to hardware-safe GOP limits on high frame rates (`N=2` on HD 60p, `N=4` on HD 120p; true `N=1` on 4K 24/30p & HD 24/30p) and setting the default bitrate to `200M/194M (Safe)` (`200M` on 4K & HD 120p, `194M` on HD 24/30/60p).
  - Coordinated `4k30_gop` and `4k24_gop` in `OpenGate7M3` (`og_coord.h`) so **Open Gate 3:2** can be toggled ON even when **XAVC S-I** is already enabled.
- **30-Minute Recording Limit Removed:**
  - Silently and permanently unlocked in NVRAM during installation (shown in `MODS Control` as `"30min Limit Removed"`).
- **MODS Control UI & Navigation:**
  - Full-screen custom Cinema MODS interface with category drill-down, mod descriptions, half-shutter exit, wired Cinema HUD + Sony Info auto-hide, and complete Credits.

---

## Included Mods (`16` Total)

### `1 REC` — Recording & Codec
- **Open Gate 3:2** (`OpenGate7M3.mod`) — Full 3:2 open-gate (4K + Full HD 24/30/60/120p), `1.0x`–`2.0x` centered anamorphic desqueeze, and **HDMI Both Screens (LCD + external 4K HDMI)**
- **6K 24p/30p** (`Sixk2430.mod`) — Oversampled 1080p 4:2:2
- **XAVC S-I** (`XavcSI.mod`) — All-I / Short GOP 200–300M 4:2:2 *(Note: the A7 III's in-camera playback decoder only supports 4:2:0 8-bit — playing back 4:2:2 10-bit clips in-camera, especially `Short GOP`, can glitch or freeze the camera and require a battery pull; review footage on a computer in VLC or your NLE instead)*
- **Pro 422 Advanced** (`Pro422Advanced.mod`) — 4K/HD 4:2:2 Long GOP bitrates
- **Cine Clean NR (BETA)** (`CineCleanNR.mod`) — Clean low-light noise reduction *(currently in BETA testing)*

### `2 MON` — Monitoring & AF
- **Cinema HUD** (`CinemaHUD.mod`) — Cine View, anamorphic-aware guides, center cross, audio meters, SD status
- **False Color** (`FalseColor.mod`) — IRE exposure false color overlay
- **Face Track 120p** (`Face120p.mod`) — Enables face/eye tracking at 120fps

### `3 COL` — Color & LUTs
- **Film Sims 3D** (`FilmSims3D.mod`) — 56 3D LUT film simulations *(Note: it can be hard to tell whether Film Sims 3D is active on live view until you cycle a LUT/look; intermittent restart risk)*
- **Recipe Lab** (`RecipeLab.mod`) — 77 film recipes + WB shift *(Note: it can be hard to tell whether Recipe Lab is active on live view until you cycle a recipe; intermittent restart risk)*
- **Arri Curves** (`ArriCurves.mod`) — LogC / S-Gamut.Cine curves

### `4 SYS` — System & UI
- **MODS Control** (`ModsControl.mod`) — Custom full-screen Cinema MODS UI
- **Full Touch Menu** (`MenuTouchFull.mod`) — Touch navigation across Sony menus
- **Mods Tab Look** (`ModsTabLook.mod`) — Custom MODS tab icon & styling
- **About & Credits** (`AboutCredits.mod`) — In-camera credits viewer
- **30-Min Limit Unlock** (`NVRAM`) — Permanent NVRAM recording limit removal on install

---

## Before You Install (Camera Requirements)
1. **Sony A7 III (`ILCE-7M3`)** running **Firmware 4.04**.
2. **Turn Bluetooth OFF:** `Menu → Network → Bluetooth → Off` *(Bluetooth ON will prevent installation)*.
3. **Set USB Connection to Mass Storage:** `Menu → Setup → USB Connection → Mass Storage`.
4. Ensure sufficient battery and keep the USB cable connected until installation finishes.
5. **Reinstalling / Updating:** If a pack is already running in camera RAM, the installers detect `/tmp_bt/mlv2/receipt` and block re-injection — **pull the battery for 10 seconds (Full Cold Reset)** before reinstalling.

---

## Installation

### macOS (`macOS 13.0+`, Apple Silicon)
1. Download and open [**A7III-Cinema-Mods-v0.9.7-macOS.dmg**](https://github.com/abetllacer/a7iii-mods-private/raw/main/downloads/A7III-Cinema-Mods-v0.9.7-macOS.dmg) and drag **A7 III Cinema Mods.app** to **Applications**.
2. On first launch, if macOS Gatekeeper warns about an unverified developer, go to **System Settings → Privacy & Security → Open Anyway** (or run `xattr -cr "/Applications/A7 III Cinema Mods.app"`).
3. Connect the A7 III via USB, click **Install Cinema Mods**, accept the requirements checklist, and enter your Mac administrator password when prompted.

### Windows (`Windows 10 / 11 x64`) — `BETA-TESTING` (Untested)
> [!WARNING]
> The Windows `.exe` installer is currently **`BETA-TESTING`** and has not yet been verified on a live Windows machine.

1. Download and run [**A7III-Cinema-Mods-v0.9.7-Windows.exe**](https://github.com/abetllacer/a7iii-mods-private/raw/main/downloads/A7III-Cinema-Mods-v0.9.7-Windows.exe).
2. Connect the A7 III via USB.
   - If the app shows **Bind WinUSB Driver (Zadig)**, download [Zadig](https://zadig.akeo.ie), enable **Options → List All Devices**, select **ILCE-7M3** (`054C:0C02` / `054C:0336`), and install **WinUSB** (one-time setup).
3. Click **Install Cinema Mods** and accept the requirements checklist.

### Android
1. Download and install [**A7III-Final-Pack-v0.9.7.apk**](https://github.com/abetllacer/a7iii-mods-private/raw/main/downloads/A7III-Final-Pack-v0.9.7.apk).
2. Connect the camera via USB OTG in **Mass Storage** mode (with **Bluetooth OFF**) and tap **Install**.

---

## Verification (`SHA-256`)

| File | SHA-256 |
|---|---|
| [`downloads/A7III-Cinema-Mods-v0.9.7-macOS.dmg`](downloads/A7III-Cinema-Mods-v0.9.7-macOS.dmg) | `3a589a04a2b8c6e1f90e7acc366520884c14c51f5d987dc54faea6ebac5d04a7` |
| [`downloads/A7III-Cinema-Mods-v0.9.7-Windows.exe`](downloads/A7III-Cinema-Mods-v0.9.7-Windows.exe) | `3e8770f1a7221d468f6e99b673378378cf3263c677a458867cb491bea8e451ca` |
| [`downloads/A7III-Final-Pack-v0.9.7.apk`](downloads/A7III-Final-Pack-v0.9.7.apk) | `b82b940c4f55d21e8b8c0a95f1599257840dbc58f1a9b7aa8f69c98abdc2bc88` |
| [`MLV2.TAR`](MLV2.TAR) (`512000` B) | `aa7d526dee405a9863d6c8d5a0072670d7e3779f8c408d72889a8a00779213b5` |
| [`libJit.so`](libJit.so) (`17116` B) | `1551c20b211c1d1f8ceb407b4637c4441ed98f11289915efa163cd662a3a7d87` |

---

## License
- Original code in this repository (`src/`, `macos/`, `windows/`, `android/`, `tools/`) is licensed under the **GNU General Public License v3.0** (see [LICENSE](LICENSE)).
- Third-party / upstream components retain their original licenses in [LICENSES/](LICENSES/) (`FilmSims3D` & `RecipeLab` are **GPL-3.0**; `MLV2` / `sony-pmca` / `OpenMemories` are **MIT**).

---

## Credits
- **abetllacer** — 4:2:2 Advanced Pro, Full HD OpenGate (not 4K), Oversampled 6K, S-Cinetone, False Color, FaceTrack, CinemaHUD (Cine View, Guides, Center Cross, Audio/SD), XAVC S-I (All-I / Short GOP 200-300M), Cine Clean NR, MODS Control UI & Installers (macOS, Windows, Android).
- **ivica00 & alphaprism (MIT)** — MLV2 Core Loader, USB RAM Scripts, Mods Tab & Original ARRI Curves.
- **alexazarcoya97** — 4K OpenGate 3:2.
- **ArcaneLantern** — K2 Research & OpenGate Integration.
- **nolan2628 & voxivoid (GPL-3.0)** — FilmSims (56 LUTs) & RecipeLab (77 Recipes).
- **klauckter** — 4K HDMI Info+Face & 120p Face Fixes.
- **ma1co (MIT)** — `sony-pmca` USB Stack & OpenMemories 30m Rec-Limit Unlock.

## Disclaimer
This software is **100% free** and provided as-is for educational/personal use. `abetllacer` and contributors accept zero liability for any camera issues, lost footage, or misuse.

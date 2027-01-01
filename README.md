# 🎬 FULL HD OPEN GATE UNLOCKED — A7 III Cinema Mods (`v0.9.8`)

> [!CAUTION]
> ## 🚨 PINK / PURPLE / BLUE PHOTOS AFTER USING `v0.9.7` CINE CLEAN NR? READ THIS FIRST!
>
> In `v0.9.7`, **Cine Clean NR** saved a setting that made JPGs (and RAW previews) look pink/purple/blue even after a battery pull with no mods loaded. Your actual RAW data is untouched — **do NOT reinstall Sony firmware** (it won't clear this setting).
>
> **`v0.9.8` fixes this permanently with `Photo Color Fix` — BUT YOU MUST FOLLOW EVERY STEP IN ORDER (ESPECIALLY STEP 6!) SO THE CAMERA SAVES THE FIX:**
>
> 1. **Start clean:** Remove the battery for **10 seconds**, put it back in, and turn the camera **ON**.
> 2. On the camera: **`MENU → Setup → USB Connection → Mass Storage`** *(Android users: turn Bluetooth **OFF**)*.
> 3. **Install `v0.9.8`** using the macOS app, Android APK, or Python CLI. Keep USB plugged in until it says finished, then **unplug USB**.
> 4. **Press `MENU` once, then close the menu.** *(Photo Color Fix runs automatically on this first MENU press.)*
> 5. **Take one test photo** — colors should look normal now.
> 6. **⚠️ CRITICAL — SAVE THE FIX (DO NOT PULL THE BATTERY YET!):** Switch the camera **OFF using the physical power switch** and **wait 10 full seconds** until the screen is completely black and the card access lamp is off. *(Do NOT pull the battery and do NOT plug USB back in during these 10 seconds — the camera only copies the repaired setting from RAM to permanent memory during a normal power-switch shutdown!)*
> 7. **Now verify stock boot:** Remove the battery for **10 seconds** (unloads all mods), put it back in, and turn the camera **ON** (stock, no mods loaded).
> 8. **Take one test photo** — colors will now stay permanently normal even with no mods loaded and across battery pulls.
>
> *(Tip: works with or without an SD card inserted during steps 1–6 — just insert a card for your test photo in step 8.)*

> [!IMPORTANT]
> **MAJOR RELEASE (`v0.9.7` Private Build):** Full HD **1080p 3:2 Open Gate** is now unlocked at **24p, 30p, 60p, and 120p** (with **Face Track 120p**, **4:2:2**, **HDMI Both Screens**, and **centered `1.0x`–`2.0x` anamorphic desqueeze**) — alongside **XAVC S-I**, **Cinema HUD**, **MODS Control**, and **permanent 30-min recording limit removal**.

**Target:** Sony A7 III (`ILCE-7M3`) — **Firmware 4.04**  
**By:** `abetllacer`  
**Status:** Private build (not pushed to public `main`)  
**Legacy Docs:** [Previous v2 README & full original instructions](docs/README_LEGACY.md) | [Build & Reproducibility Guide](BUILDING.md) | [License](LICENSE)

Cinema Mods loads into **volatile camera RAM** over USB (pulling the battery restores stock firmware completely), and automatically applies a **permanent 30-minute video recording limit unlock** in NVRAM on install.

Everything here is free and will stay free — no donations needed or expected. Just dropping this here in case anyone ever feels like buying a coffee: [**ko-fi.com/abetcllacer**](https://ko-fi.com/abetcllacer) ☕

---

## Downloads (`v0.9.8`)

| Platform | Installer | Status |
|---|---|---|
| **macOS** (`macOS 13.0+`, Apple Silicon) | [**Download `A7III-Cinema-Mods-v0.9.8-macOS.dmg`**](https://github.com/abetllacer/a7iii-mods-private/raw/main/downloads/A7III-Cinema-Mods-v0.9.8-macOS.dmg) | Verified |
| **Windows** (`Windows 10 / 11 x64`) | ~~[**Download `A7III-Cinema-Mods-v0.9.7-Windows.exe`**](https://github.com/abetllacer/a7iii-mods-private/raw/main/downloads/A7III-Cinema-Mods-v0.9.7-Windows.exe)~~ | **Not working at the moment** (use macOS / Android / Python CLI) |
| **Android** (`USB OTG`) | [**Download `A7III-Final-Pack-v0.9.8.apk`**](https://github.com/abetllacer/a7iii-mods-private/raw/main/downloads/A7III-Final-Pack-v0.9.8.apk) | Verified |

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
| **New Recording / IQ Mods** | — | **XAVC S-I** (All-I / Short GOP 200–300M 4:2:2) *(Cine Clean NR removed in `v0.9.8`)* |
| **Open Gate 3:2** | 4K 24p only, Top/Centred/Off desqueeze, Fn Tiles | **Full HD Open Gate (24/30/60/120p)**, **centered anamorphic desqueeze (`1.0x`–`2.0x`)**, **standby black-bar fix** |
| **HDMI Output** | Stock HDMI (LCD blanks on 4K/1080p HDMI) | **HDMI Both Screens** (simultaneous rear LCD + external 4K & 1080p HDMI) |
| **Cinema HUD** | Red REC frame, 14 guides, grid | **+ Cine View, Audio/SD status, Center Cross, anamorphic-aware guides, zero-syscall 20 Hz sync** |
| **UI & System** | Standard Sony MODS tab list | **MODS Control** auto-opens on Tab 7 (`1 REC`–`4 SYS`, descriptions, half-shutter exit, wired Cine View + Sony Info hide), **About & Credits** |
| **30-Min Rec Limit** | Not included | **Permanent NVRAM unlock on install** (`"30min Limit Removed"`) |
| **Arri Curves** | ARRI Classic + S-Cinetone | **+ S-Gamut.Cine** & Picture Profile settings guide |
| **Installers** | Python CLI scripts + Android `v0.9.2` APK | **Native macOS `.dmg`**, **standalone Windows `.exe`**, **Android `v0.9.7` APK** (all with auto-updater & 30-min unlock) |

---

## What's New in `v0.9.8` (Jan 1, 2027)

- **Cine Clean NR removed.** Its *Shadow Detail* setting wrote a byte that the camera stores with its saved settings (av-cam `0x64340d14`, backup value `0x0003002d` +`0x1434`). If the camera powered off while Cine Clean NR was on, every photo stayed pink, even after a battery pull.
- **New: Photo Color Fix** (`PhotoColorFix.mod`, `4 SYS`). It runs once on its own at the first MENU open. It only touches that one byte, and only if it holds Cine Clean NR's value (`0x10`/`0x20`), resetting it to stock `0`. Camera-tested: a stuck camera went back to normal photos and stayed normal after a battery pull. Log: `/tmp_bt/mods/photo_color_fix.log` (`pcf_fixed 00000020` = repaired, `pcf_ok` = nothing to do).
- All other mods are byte-identical to `v0.9.7`. Source: [`src/photo_color_fix/`](src/photo_color_fix/); bundle script: [`tools/pack_v098_photo_fix.py`](tools/pack_v098_photo_fix.py).
- macOS app users on `v0.9.7` are offered this update in the app.

## What's New & Improved in `v0.9.7`

### 1. Native Desktop & Mobile Installers
- **macOS (`A7III-Cinema-Mods-v0.9.7-macOS.dmg`):**
  - Native SwiftUI app (`arm64`, **macOS 13.0+**) with bundled `libusb-1.0.dylib` and native C USB helper (no Python, Homebrew, or Xcode required).
  - Pre-install **Requirements & Disclaimer** checklist (including **Bluetooth OFF**), tactile dark UI, scrollable **Logs** viewer, dedicated **Credits** window, and **Mods (`16`) & Changelog** window dynamically parsed from `MLV2.TAR`.
  - Built-in **GitHub Releases auto-updater** with `SHA256SUMS` verification and release changelog preview.
- ~~**Windows (`A7III-Cinema-Mods-v0.9.7-Windows.exe`)**~~ — **Not working at the moment:**
  - Standalone **single-file Win32 x64 `.exe`** (no Python or external DLLs required) using built-in `winusb.dll`, `setupapi.dll`, `bcrypt.dll`, and `winhttp.dll`.
  - Dark UI matching macOS: live USB detection (`054C:0C02` / `054C:0336`), automatic **Zadig / WinUSB** detection & guide, pre-install checklist, dynamic **Mods & Changelog**, **Credits**, scrollable **Logs**, and **GitHub Releases auto-updater**.
  - > [!WARNING]
    > **Windows Installer is currently NOT working:** Reported broken on Windows. Please use the **macOS `.dmg`**, **Android `.apk`**, or the **Python CLI** (`run_a7m3_ram_test.py`) until the Windows installer is fixed.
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
- **Photo Color Fix** (`PhotoColorFix.mod`) — Repairs pink photos left by Cine Clean NR (runs once, automatically)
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
1. Download and open [**A7III-Cinema-Mods-v0.9.8-macOS.dmg**](https://github.com/abetllacer/a7iii-mods-private/raw/main/downloads/A7III-Cinema-Mods-v0.9.8-macOS.dmg) and drag **A7 III Cinema Mods.app** to **Applications**.
2. On first launch, if macOS Gatekeeper warns about an unverified developer, go to **System Settings → Privacy & Security → Open Anyway** (or run `xattr -cr "/Applications/A7 III Cinema Mods.app"`).
3. Connect the A7 III via USB, click **Install Cinema Mods**, accept the requirements checklist, and enter your Mac administrator password when prompted.

### ~~Windows (`Windows 10 / 11 x64`)~~ — Not Working at the Moment
> [!WARNING]
> The Windows `.exe` installer (`A7III-Cinema-Mods-v0.9.7-Windows.exe`) is **currently not working** on Windows. Please use the **macOS `.dmg`**, **Android `.apk`**, or the **Python CLI** (`run_a7m3_ram_test.py`) instead.

### Android
1. Download and install [**A7III-Final-Pack-v0.9.8.apk**](https://github.com/abetllacer/a7iii-mods-private/raw/main/downloads/A7III-Final-Pack-v0.9.8.apk).
2. Connect the camera via USB OTG in **Mass Storage** mode (with **Bluetooth OFF**) and tap **Install**.

---

## Verification (`SHA-256`)

| File | SHA-256 |
|---|---|
| [`downloads/A7III-Cinema-Mods-v0.9.8-macOS.dmg`](downloads/A7III-Cinema-Mods-v0.9.8-macOS.dmg) | `13c5e59e9909c1de80e54c2e1b7e71a9644da6c1afe96bec915d5c0dc5513d44` |
| [`downloads/A7III-Cinema-Mods-v0.9.7-Windows.exe`](downloads/A7III-Cinema-Mods-v0.9.7-Windows.exe) | `3e8770f1a7221d468f6e99b673378378cf3263c677a458867cb491bea8e451ca` |
| [`downloads/A7III-Final-Pack-v0.9.8.apk`](downloads/A7III-Final-Pack-v0.9.8.apk) | `894f8294f13482e674c1623577506369728ced6e5d2e2a0d7c90d874348a3071` |
| [`MLV2.TAR`](MLV2.TAR) (`501760` B) | `bd6f973e14cdd22322c3fa5a611ab749339858e85514b2672867dd916a13be04` |
| [`libJit.so`](libJit.so) (`17116` B) | `7c2308d6e770637e393b16dec81c680d3fab9e31c79306ddf8ffd71deffd377c` |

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

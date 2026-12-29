# About & Credits — Sony A7 III (`ILCE-7M3`) FW 4.04 MODS

> [!NOTE]
> An in-camera **About & Credits** Privacy-Notice-style full-screen 5-page viewer is built right into **`MENU → tab 7 (MODS) → About & Credits`** in `experimental/final_update_v7/` (`AboutCredits.mod`, 1 key hook on `EventManager::push + 0x24`, `PRH1` GPU slot `4`, 0 `/dev/mem` writes, 0 background threads). Use `LEFT`/`RIGHT`/`UP`/`DOWN` to flip pages (`1/5`–`5/5`) and `SET` or `MENU` to close.

---

## About This Pack

- **Target Camera & Firmware:** Sony A7 III (`ILCE-7M3`), **Firmware 4.04 ONLY** (`BIONZ X` / `IMX410`). Never run on other camera models or firmware versions.
- **100% RAM-Only Architecture (`MLV2` / `SMOD v2`):**
  - Loads temporarily into RAM via USB (`Mass Storage` updater transport on macOS / Windows / Android OTG).
  - Never flashes firmware, never writes `/setting`, `Backup.bin`, `/etc/ld.so.preload`, `/system`, or `/usr`.
  - **No permanent persistence:** removing the battery and draining the capacitor returns the camera to 100% stock.
- **Stability Design:**
  - **Zero background threads** across active HUD / color / LUT mods.
  - Shared reload-safe GPU `GraphicsEngine::postRender` hub (`PRH1`) for zero-blink overlays over Sony’s UI & HDMI Out.
  - Strict firmware byte fingerprinting, readback verification, and rollback before every memory patch.

---

## Included Modules (`v7`, 12 / 12 Loader Slots)

| # | Binary | MODS Menu Name | Summary |
|---|---|---|---|
| 1 | `Pro422Advanced.mod` | **Pro 422 Advanced** | Per-mode H.264 High 4:2:2 10-bit coding (`4K 24p/30p` up to `200M`, `HD 24p/30p/60p` up to `194M + v7h`, `HD 120p` up to `200M`; sensor/ISP remains 8-bit) |
| 2 | `CinemaHUD.mod` | **Cinema HUD** | Recording red frame + blink, `1:1`/`4:5`/`9:16` & Sony aspect guides, rule-of-thirds grid, **Cine View** (always-transparent exposure strip, LV Top 3-column bar, **Pro 422 live bitrate readout**, **OPENGATE** label), **Audio Meter**, **Both Screens** (`HDMI 4K Info+Face` Fixes 1/2/3), **Focus Frame Yellow**, and merged **Fn Tiles** |
| 3 | `Face120p.mod` | **Face Track 120p** | Unlocks real-time Face Detection & Face Priority AF in `XAVC S HD 120p / 100p` |
| 4 | `FilmSims3D.mod` | **Film Sims 3D** | 56 hardware 3D-LUT + matrix + EC gamma film looks (Photo & Movie), zero-blink GPU banner, `ERR 25` DRAM decay protection |
| 5 | `RecipeLab.mod` | **Recipe Lab** | 77 Creative Style / WB / DRO recipes with zero-blink GPU selector |
| 6 | `ArriCurves.mod` | **Arri Curves** | ARRI Classic & S-Cinetone EC record-31 S-Log3 gamma curves |
| 7 | `MenuTouchFull.mod` | **Full Touch Menu** | Touch navigation inside Sony camera menus |
| 8 | `Sixk2430.mod` | **6K 24p/30p** | Full-width / 1.2x oversampled `1080p 24p/30p` High 4:2:2 recording (`~100–112 Mb/s`) |
| 9 | `ModsTabLook.mod` | **Mods Tab Look** | Custom `MODS` tab header icon |
| 10 | `OpenGate7M3.mod` | **Open Gate 3:2** | Full-sensor 3:2 readout (`R726` / `R731` / `R739` / `A3rL17`, HD & 120p experimental modes) + `LiveView Desqueeze` (`Centred` / `Top`) |
| 11 | `FalseColor.mod` | **False Color** | Rear-LCD luma false-color LUT + 0–100 IRE GPU legend bar (`Rec709`, `S-Log3`, `Atomos`, `Skin`) via Fn tile shortcut |
| 12 | `AboutCredits.mod` | **About & Credits** | Privacy-Notice-style 5-page full-screen GPU viewer: version, credits (`AlexAzarcoya97`, `ArcaneLantern`, etc.), safety & cold reset (`MENU → MODS → About & Credits`) |

*(Legacy `Remove NTSC/PAL Banner` and standalone `FnTiles.mod` are also preserved in `src/`; `FnTiles` is built directly inside `CinemaHUD.mod` in `v7`.)*

---

## Credits & Upstream Attribution

| Contributor / Project | License | Contribution |
|---|---|---|
| **[ivica00](https://github.com/ivica00)** & **[AlphaPrism-dev/prism-research](https://github.com/AlphaPrism-dev/prism-research)** contributors *(formerly `ivica00/bionz-x-research`)* | MIT | Built original **`Arri Curves`** (`Arrivederci` gamma), `MLV2` loader core (`core.bin`), `MODS` tab framework, `SMOD v2` toolchain (`pack_mod_v2.py`), USB-to-RAM launcher (`run_a7m3_ram_test.py`, `mlv2_ram_launch.sh`), `MLV2 Guard`, SD-boot hook & worker, `Full Touch Menu`, `Mods Tab Look`, and QEMU `sony-a7m3` emulation target |
| **[AlexAzarcoya97](https://github.com/AlexAzarcoya97)** ([prism-mods](https://github.com/AlexAzarcoya97/prism-mods)) | MIT | Built **4K Open Gate 3:2 (`OpenGate7M3.mod`)** — `R726` / `R731` / `R739` / `A3rL17` full-sensor 3:2 4K readout |
| **[ArcaneLantern](https://github.com/ArcaneLantern)** ([a7iii-open-gate-test](https://github.com/ArcaneLantern/a7iii-open-gate-test)) | — | Early Sony A7 III Open Gate sensor readout research, K2 header & sensor/subsystem dumps (`OG_KIT_HEADER`) |
| **[nolan2628](https://github.com/nolan2628)** ([ZVE10-Plugin](https://github.com/nolan2628/ZVE10-Plugin)) | GPL-3.0 | **Film Sims 3D** — Hardware 3D LUT / matrix / EC gamma pipeline and 56 `ZPLOOK01` LUT presets |
| **André Domingues ([voxivoid](https://github.com/voxivoid))** ([recipe-lab-sony-pmca](https://github.com/voxivoid/recipe-lab-sony-pmca)) | GPL-3.0 | **Recipe Lab** — 77 custom Creative Style / WB / DRO camera recipes engine |
| **klauckter** *(private repo issue #13 contributor)* | GPL-3.0 | **HDMI 4K Info+Face** (`Hdmi4K8.mod`) patches — integrated into `CinemaHUD.mod` with readback, rollback, and `Both Screens` support |
| **[ma1co](https://github.com/ma1co)** & **[Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE)** contributors | MIT | Sony USB service & mass-storage updater communication protocol (`libusb`) |
| **[Abet Llacer (`abetllacer`)](https://github.com/abetllacer)** & community testers | Mixed (MIT / GPL-3.0) | Built **Full 1080p Open Gate** (`HD 24p/30p/60p/120p` 3:2 readout), **LiveView Desqueeze** (`Centred` / `Top`), **HDMI 1080p & 4K Both Screens** (`Fixes 1/2/3`), **Pro 422 Advanced**, **Cinema HUD** (`Cine View`, transparent HDMI Out HUD, Audio Meter, Pro 422 live bitrate readout, Focus Frame Yellow, merged Fn Tiles), **False Color**, **Face Track 120p**, **6K 24p/30p**, **Remove NTSC/PAL Banner**, **About & Credits**, shared `PRH1` GPU `postRender` hub, `ERR 25` DRAM fix, and Android USB OTG Installer |

---

## Recovery & Safety Reminder

To return the camera cleanly to 100% stock Sony firmware at any time (**Full Cold Reset**):

1. Stop recording and power **OFF** the camera.
2. **Remove the battery.**
3. Flip the power switch **ON for 5 seconds** (drains internal capacitors so RAM clears completely).
4. Flip the power switch **OFF**, wait **10 seconds**, reinsert the battery, and power **ON**.

---

## Disclaimer & Licenses

Provided **AS IS**, without warranty of any kind. Not affiliated with, endorsed by, or supported by Sony Corporation. Upstream licenses remain in effect under [`LICENSES/`](LICENSES/) (`MIT` and `GPL-3.0`).

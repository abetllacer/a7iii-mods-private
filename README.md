# Sony A7 III MODS

> [!TIP]
> # 🎬 Coming in 2027 — Full HD Open Gate is already working
>
> Open Gate 3:2 isn't limited to 4K 24p anymore. It now also works in **XAVC S HD 1080p at 24p, 30p, 60p and even 120p**. It records the full 3:2 sensor area (about 98 % of it at 120p), squeezed about 1.18× into the 16:9 file, with the 3:2 file tag. Change the Record Setting from Playback and Open Gate switches to the matching mode by itself, and **Face Track works at 120p with Open Gate on**.
>
> It's done and tested on my A7 III, just not pushed to this repository yet 😛. It will be released next year, after the holiday break. Stay tuned!

Experimental, RAM-only Mod Loader v2 (`MLV2`) pack for the **Sony A7 III (`ILCE-7M3`), Firmware 4.04 only**. Adds a **MODS** tab (`MENU → tab 7`) without flashing camera firmware.

> [!NOTE]
> **🎄 Holiday break — development resumes in 2027**
>
> I'll be taking a break and won't be making any new changes until next year. If you encounter any bugs or issues, please [submit an issue on GitHub](https://github.com/abetllacer/a7iii-mods-private/issues/new) with a description, your camera settings, and logs if available. I'll look into them when development resumes.
>
> Thank you for all the support and testing! Merry Christmas and happy holidays, everyone! 🎄

> [!TIP]
> **December 22, 2026 — Final Update v2 + Open Gate a10 hotfix**
>
> The [latest 12-mod pack](experimental/final_update_v2/) brings **Open Gate 3:2 with working LCD live-view desqueeze (Top / Centred / Off)**, the **Fn menu shortcuts**, expanded Cinema HUD guides and grid, **False Color v2.12**, and the rebuilt **S-Cinetone curve**. These updates have been tested on the A7 III. The a10 hotfix lets you change LV Desqueeze without switching Open Gate OFF and back ON.
>
> [**Download the latest Android APK v0.9.2**](https://github.com/abetllacer/a7iii-mods-private/raw/refs/heads/main/downloads/A7IIIModsInstaller-Final-v0.9.2.apk) — includes the latest hotfix, a required safety acknowledgment screen, and the simplified installer. Perform a **Full Cold Reset** before installing a new pack.

> [!IMPORTANT]
> **New to the project?** Start with the [beginner recording-mode guide](#beginner-guide--which-recording-mod-should-i-use), [4K 24p Open Gate activation steps](#open-gate-32--how-to-use), [Pro 422 Advanced setup](#pro-422-advanced--how-to-use) and [v7h HD 60p oversampling instructions](#v7h--sharper-1080p-60fps-aps-c). If installation stops at service mode on Windows or Android, see [USB service-mode troubleshooting](#usb-service-mode-troubleshooting). Open Gate must be activated from Playback or photo mode, and 4:2:2 10-bit clips may glitch in the camera's own playback. Do not combine Open Gate with the separate 6K 24p/30p mod.

> [!IMPORTANT]
> **Open Gate live-view desqueeze now works on the rear LCD only.** The EVF and HDMI remain squeezed. After power OFF/ON with Open Gate enabled, enter Playback once and half-press the shutter before recording to restore the Open Gate sensor settings. Test a short clip if you see a black strip. The S-Cinetone curve is camera-tested, but its full exposure response has not been measured. The Android v0.9.2 build and payload checks passed; physical USB-OTG testing of this exact APK is still pending.

## ⚠️ Disclaimer — Use at Your Own Risk

> [!CAUTION]
> **Unofficial, experimental software — not affiliated with, endorsed by, or supported by Sony.** Provided **AS IS**, without warranty of any kind. Camera modifications can cause freezes, recording failure, overheating, corrupted footage, or equipment issues. RAM-only operation is designed to be reversible, but does not guarantee safety or recovery. To the extent permitted by applicable law, the creator and contributors disclaim liability for damage, lost footage or other losses.
>
> - **Sony A7 III (`ILCE-7M3`), Firmware `4.04` ONLY.** Never run on other models or firmware versions.
> - **Test on non-critical shoots first.** Use a charged battery, keep backups, and never unplug USB or pull the battery during an active transfer or recording.
> - **Return to stock (Full Cold Reset):** power OFF, remove the battery, flip the power switch **ON for 5 seconds** (drains internal capacitor), flip **OFF**, wait **10 seconds**, then reinsert the battery.

> [!WARNING]
> **Known restart risk:** Film Sims 3D and Recipe Lab have previously caused intermittent camera restarts and loss of the RAM mods. The shared GPU rendering and ERR 25 fixes are retained, but the cause of every restart is not confirmed. A restart also occurred once during a December 22 Guides/Fn + Open Gate desqueeze test (not reproduced in the next two runs). Avoid experimental mods on critical shoots; save logs if a restart occurs, and use the APK to reapply only after a safe Full Cold Reset.

## Camera-Verified Proof

### Open Gate 3:2 — 4K 24p + Arri Curves + Pro 422 Advanced 200M

| Original camera recording — 3840 × 2160 (squeezed) | Desqueezed to 3:2 — 3840 × 2560 (color graded) |
|---|---|
| ![Original Open Gate test footage](docs/images/a7iii_opengate_original.webp) | ![Open Gate footage desqueezed and graded in post](docs/images/a7iii_opengate_desqueezed_graded.webp) |

Test footage: **23.976 fps, 197.19 Mbps, H.264 4:2:2 (10-bit coded from an 8-bit sensor/ISP source)**. The camera records a squeezed 3840 × 2160 file; the 3840 × 2560 result shown here is desqueezed in post, not a native 3840 × 2560 recording. The original clip is compressed H.264, not RAW video.

### Open Gate 3:2 — LCD Desqueeze & Cinema HUD (December 22, 2026)

| Open Gate recording — desqueezed live view | Open Gate 3:2 settings |
|---|---|
| <img src="docs/images/a7iii_opengate_desqueezed_live_rec.webp" alt="Sony A7 III recording in Open Gate with desqueezed rear LCD preview, red recording frame, yellow aspect guide and thirds grid" width="360"> | <img src="docs/images/a7iii_opengate_desqueeze_menu.webp" alt="Open Gate 3:2 menu showing Mod Status ON, LV Desqueeze Top and 3/2 File Tag On" width="360"> |
| The rear LCD displays the expanded 3:2 composition while recording, with the Cinema HUD red REC border, aspect guide, rule-of-thirds grid and exposure information visible. | Open Gate enabled with LV Desqueeze set to **Top** and the **3/2 File Tag** enabled. The hotfix also supports Centred and Off preview options. |

| Open Gate — XAVC S 4K 24p recording | Fn menu — 4:3 framing guide |
|---|---|
| <img src="docs/images/a7iii_opengate_4k24_cinema_hud.webp" alt="Active XAVC S 4K 24p recording on the A7 III with Cinema HUD red REC frame, yellow horizontal framing guide, thirds grid and stock shooting information" width="360"> | <img src="docs/images/a7iii_opengate_fn_4x3_guide.webp" alt="Movie Fn menu showing the 4:3 guide selected and its yellow framing outline over the live image" width="360"> |
| Live 4K 24p recording with the red recording indicator, aspect guide, grid, audio meters and exposure settings on the same screen. | Select the **4:3 guide** directly from the movie Fn menu. The overlay lets you compose for a different delivery aspect ratio while using the Open Gate image area. |

These are actual photos of the A7 III rear LCD during camera testing. The desqueeze changes the live-view presentation, and the guides are monitoring overlays rather than a change to the encoded video resolution. EVF and HDMI desqueeze are not supported in this release.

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

- **Final Update v2 (2026-12-22b) — latest experimental pack:** [`experimental/final_update_v2/`](experimental/final_update_v2/) · [manifest](experimental/final_update_v2/manifest.json) · [SHA-256 checksums](experimental/final_update_v2/SHA256SUMS). `MLV2.TAR` `86d2715f…` + `libJit.so` `909dea6a…`. 12 mods, Open Gate a10 hotfix. Fn Tiles replaces Remove NTSC/PAL Banner (the loader has 12 slots).
- **December 20 Final Update — earlier pack:** [`experimental/final_update/`](experimental/final_update/) · `MLV2.TAR` `eab022e2…` + `libJit.so` `8777d5d9…`.
- **Cinema Update — earlier camera-tested pack:** [`experimental/cinema_update/`](experimental/cinema_update/) · `MLV2.TAR` `c9dd80f0…` + `libJit.so` `34e2c16b…`. Includes shared reload-safe PRH1 GPU hub and ERR 25 fixes.
- **Previous stable pack (repo root):** `MLV2.TAR` `128439d9…` + `libJit.so` `9275ed72…`.

### Working mods — Final Update v2 (12 mods)

**Camera-verified** means a feature was confirmed on actual A7 III hardware in documented testing. **Previously tested / retained** means the previously working mod bytes are unchanged; not every combination has been re-tested in the hotfix.

| Mod | What works | Status |
|---|---|---|
| **Open Gate 3:2** | Near-full-sensor 3:2 at 4K 23.976p (R726), 3:2 file tag, Pro 422 Advanced 200M together, LCD desqueeze Top / Centred / Off, Playback repair after OFF/ON, a10 desqueeze menu switching | ✅ Camera-verified; see known limits below |
| **False Color** | Rear LCD exposure mapping and legend; Off, Skin, Rec709, S-Log3 and Atomos-style choices; fast switching from Fn | ✅ Camera-verified — v2.12; absolute IRE calibration across all modes not established |
| **Pro 422 Advanced** | H.264 High 4:2:2, up to 200 Mbps, in 4K 24p/30p and HD 24p/30p/60p/120p; optional v7h oversampled HD 60p. 10-bit coded, 8-bit underlying source | ✅ Previously camera-verified; retained; 4K24 + Open Gate verified |
| **Cinema HUD** | Red REC frame, 14 guide choices including Off, combined social/cinema guides, solid rule-of-thirds grid; guide geometry follows Open Gate desqueeze | ✅ Camera-verified — a19 HUD |
| **Face Track 120p** | Face Detection and Face Priority AF at HD 120p/100p, with Pro 422 Advanced 200M | ✅ Previously camera-verified; retained |
| **Film Sims 3D** | 56 hardware 3D-LUT looks for video and JPEG; GPU banner and ERR 25 fix | ✅ Previously camera-verified; retained — intermittent restart risk |
| **Recipe Lab** | 77 colour recipes, selection/locking and GPU banner | ✅ Previously camera-verified; retained — intermittent restart risk |
| **6K 24p/30p** | 6K-oversampled Full HD at 24p/30p; see mandatory activation steps | ✅ Previously camera-verified; retained |
| **Arri Curves** | ARRI Classic and rebuilt S-Cinetone-style gamma curve | ✅ Camera-verified S-Cinetone curve; full exposure calibration pending |
| **Fn Tiles** | Movie Fn menu shortcuts: Drive Mode → False Color, Flash Mode → Guides, Wireless Flash → Grid; normal Sony functions remain in photo modes | ✅ Camera-verified; replaces Remove NTSC/PAL Banner |
| **Full Touch Menu** | Touch navigation in Sony menus (not inside MODS) | ✅ Previously working; retained |
| **Mods Tab Look** | Custom MODS tab icon | ✅ Previously working; retained |

#### Latest camera test status and known limits

| Feature | Status |
|---|---|
| Open Gate 4K24 recording, 3:2 file tag and Pro 422 Advanced 200M together | ✅ Camera-verified |
| Open Gate power-cycle repair by entering Playback | ✅ Camera-verified |
| Open Gate LV Desqueeze — rear LCD Top mode and Top / Centred / Off menu changes | ✅ Camera-verified (a10 hotfix); applies when returning from Playback/photo mode or at the next Playback press |
| Open Gate LV Desqueeze — EVF / HDMI | ❌ Not supported; picture remains squeezed |
| Open Gate OFF switch while LV Desqueeze Top is active | ⚠️ Not yet directly observed on camera; desqueeze Off restoration was verified |
| Fn Tiles default-on, icons and option switching | ✅ Camera-verified |
| Cinema HUD 14 guide choices, grid, Open Gate geometry and no blinking | ✅ Camera-verified |
| False Color v2.12 rapid palette switching (rear LCD only) | ✅ Camera-verified; not applied to footage, EVF or HDMI |
| Rebuilt S-Cinetone curve | ✅ Camera-verified; black, grey and 109% top response not fully measured |
| Restart-free operation in all combinations | ⚠️ Not established; one intermittent Guides/Fn + Open Gate restart on December 22; prior Film Sims 3D / Recipe Lab restart reports |
| Android installer v0.9.2 | ✅ Build, simulated USB safety tests and all embedded payload checks passed; ⚠️ physical USB-OTG validation of this exact APK pending |

For the latest pack-specific test details and limitations, see the [Final Update v2 documentation](experimental/final_update_v2/README.md).

**Key notes:**
- **Pro 422** outputs 10-bit coded 4:2:2 H.264 (the underlying sensor/ISP remains 8-bit; gains are higher bitrate, 4:2:2 chroma, and 10-bit coding precision). Camera playback cannot decode 4:2:2 10-bit — use VLC or DaVinci Resolve.
- **Face Track 120p:** Toggle **MODS → Face Track 120p → ON**, then enable **MENU → Camera 1 → Face/Eye AF Set. → Face/Eye Prty in AF → ON** (and **Face Dtct Frame Dsp → ON**). Switch Record Setting out of 120p and back once if needed to re-init the 120p sequence.
- **Cinema HUD**, **Film Sims 3D**, and **Recipe Lab** share a reload-safe GPU `GraphicsEngine::postRender` hub (`PRH1`) for zero-blink rendering in both Photo and Movie modes with zero background threads.
- **Diagnostics:** Run `sudo .venv/bin/python fetch_camera_logs.py` (macOS) or `.\.venv\Scripts\python.exe fetch_camera_logs.py` (Admin PowerShell) while the camera is still powered on to pull read-only RAM logs and auto-decode `ERR 25`.

## Beginner Guide — Which Recording Mod Should I Use?

If you are new to Sony camera settings, start with **one recording mod at a time**. The latest public pack described here is Final Update v2 (APK v0.9.2). First follow the [installation guide](#installation-macos-windows-android) for your device. After installation, the normal Sony menu still selects the **resolution and frame rate**; the MODS tab selects what changes about that recording. Enabling a mod does not automatically select the correct Sony recording mode.

| What you want | Set the normal Sony menu to (NTSC) | Enable in MODS |
|---|---|---|
| Ordinary 4K video, widest compatibility | XAVC S 4K / 24p 100M or 30p 100M | Recording mods OFF (stock 4:2:0 8-bit) |
| 4K with higher bitrate and 4:2:2 | XAVC S 4K / 24p 100M or 30p 100M | Pro 422 Advanced; choose the corresponding 4K row, e.g. 422 200M |
| 3:2 Open Gate for horizontal and vertical reframing | XAVC S 4K / 24p 100M | Open Gate 3:2; optional Pro 422 Advanced 4K 24p after testing separately |
| Sharper Full HD at 60p with APS-C/Super 35 crop | XAVC S HD / 60p 50M; APS-C/Super 35mm On | Pro 422 Advanced / HD 60p: 194M+v7h; power-cycle |
| Full-frame HD 60p with higher bitrate and 4:2:2 (without v7h oversampling) | XAVC S HD / 60p 50M; APS-C/Super 35mm Off | Pro 422 Advanced / HD 60p: 422 194M |
| Oversampled Full HD at 24p/30p | XAVC S HD / 24p 50M or 30p 50M | 6K 24p/30p only (no Pro 422 or Open Gate); power-cycle |
| Full HD 120p slow motion | XAVC S HD / 120p 100M | Pro 422 Advanced / HD 120p: 422 200M; optional Face Track 120p |

### What do these settings mean?

- **4K / HD:** 4K XAVC S records 3840 × 2160 pixels; HD records 1920 × 1080 (Full HD).
- **24p / 30p / 60p / 120p:** how many frames are captured per second; NTSC actually uses approximately 23.976 / 29.97 / 59.94 / 119.88 fps. 60p can be played at 40% speed on a 23.976p timeline for 2.5× slow motion without generating additional frames.
- **100M / 150M / 194M / 200M:** bitrate limits in megabits per second (Mbps). A higher bitrate can reduce compression artifacts, but uses more card space and increases processing/storage demands. It does not change resolution, frame rate or the sensor's native bit depth.
- **4:2:0 vs 4:2:2:** 4:2:2 stores more colour detail, which can be useful when grading. The mod encodes a real 10-bit H.264 stream from the camera's 8-bit sensor/ISP image path; it does not unlock genuine 10-bit sensor capture.
- **Oversampling:** the camera reads a higher-resolution image and downsamples it internally to a smaller recorded image. The v7h and 6K mods use different readout/scaling methods. A sharper HD file is still HD, not a 4K or 6K recording.
- **APS-C / Super 35mm:** uses a smaller, central region of the sensor (roughly 1.5× crop), giving a tighter field of view at the same focal length. v7h's oversampling requires this crop. It is not Open Gate.
- **Open Gate:** the current public 4K24 mode reads a near-full 3:2 sensor image and fits it into a squeezed 3840 × 2160 recording. The LCD preview and file tag can correct the displayed shape, but do not increase the encoded pixel dimensions.

### Power switch vs Full Cold Reset

These are two different procedures. Do not confuse them:

| Procedure | When to use it |
|---|---|
| **Normal power cycle:** switch OFF, wait 5 seconds, switch ON; leave the battery inside | Required after enabling/disabling 6K 24p/30p or changing the active v7h option. The RAM mods normally remain loaded. If Open Gate is ON, enter Playback once and half-press the shutter after powering ON. |
| **Full Cold Reset:** stop recording/finish USB transfer, power OFF, remove battery, switch ON for 5 seconds, switch OFF, wait 10 seconds, reinsert battery and power ON | Required for a fresh pack/update or documented recovery after a failed/uncertain install. Clears RAM mods and returns to stock; reinstall if you want the mods back. |

Removing the battery or an unexpected camera restart can remove the RAM mods; a very quick battery pull is not a reliable Full Cold Reset. If the MODS tab disappears, do not assume your settings are still active. Confirm stock operation, follow the documented reset and installation steps, then verify a short recording. Do not use experimental features on irreplaceable footage.

## Open Gate 3:2 — How to Use

> [!WARNING]
> **The order of activation matters.** Enable and disable Open Gate only from **Playback** (recommended) or a photo mode (P/A/S/M), never directly from the movie shooting screen or during recording. For the current public pack (v0.9.2 / December 22b), use **NTSC XAVC S 4K 24p only**. Keep **6K 24p/30p** and **Face Track 120p** OFF. The separate 6K mod is for oversampled Full HD; it is not required for Open Gate and must not be combined with it.

### Step-by-step activation (4K 24p)

1. Install the [latest Final Update v2 pack or APK](#installation-macos-windows-android), following the camera preparation and Full Cold Reset instructions. After installation, disconnect USB as instructed, **press MENU once and close it** to initialize the mods. Confirm the MODS tab is present and the SD card is installed before recording.
2. With the mode dial in **Movie** and recording stopped, set the normal Sony camera settings:
   - **NTSC/PAL Selector → NTSC**
   - **File Format → XAVC S 4K**
   - **Record Setting → 24p 100M** (23.976 fps)
   - Use the full-frame setting (APS-C/Super 35mm **Off**) for the near-full-sensor framing test.
3. For the first test, leave **Pro 422 Advanced**, **6K 24p/30p**, **Face Track 120p**, **Film Sims 3D** and **Recipe Lab** OFF. If 6K or the optional HD 60p v7h mode was previously active, follow its required OFF/power-cycle procedure or start with a Full Cold Reset and reload the pack.
4. Press the camera's physical **Playback** button first. While in Playback, open **MENU → MODS → Open Gate 3:2 → Mod Status → ON**. R726 is the default and only public sensor mode. Do not skip the Playback step: enabling it from the movie shooting screen is refused by the activation gate, even if the menu appears to show ON.
5. In the same submenu, use **LV Desqueeze → Top** (or **Centred**) and **3/2 File Tag → On**.
6. Close MENU and **half-press the shutter** to return from Playback to Movie live view. Record a short test clip. If the camera has been switched OFF and back ON while Open Gate is enabled, press Playback once and half-press the shutter again before recording (see below).
7. Copy the test clip to a computer and confirm the expanded vertical field of view. For a controlled comparison, record a stock 4K 24p clip before enabling Open Gate with the same tripod position, lens and focal length (disable auto framing/cropping if applicable). Open Gate should reveal more of the scene above and below the stock 16:9 frame; the encoded resolution will still be 3840 × 2160. A 3:2 display tag or desqueezed preview alone does not prove the sensor readout has changed.
8. Once Open Gate alone works, follow the [Pro 422 Advanced guide](#pro-422-advanced--how-to-use) to try the camera-tested **Open Gate + 4K 24p 422 200M** combination.

To disable Open Gate, stop recording and return to **Playback → MENU → MODS → Open Gate 3:2 → Mod Status OFF** before changing recording modes.

**Open Gate appears to have no effect?** Check the exact File Format/Record Setting, confirm 6K and Face Track 120p are OFF, and repeat the ON procedure from Playback. If the menu state is uncertain, toggle it ON then OFF from Playback before enabling it again. Check the original file and compare the framing, not just the aspect ratio shown by your editor. If it still fails, save logs and report the issue rather than assuming the mod has applied.

**Do not switch to 30p, HD, or 120p with Open Gate enabled.** If OFF is attempted from the movie shooting screen, the patch may remain active even if the menu shows OFF. Return to Playback, toggle ON then OFF, or perform a Full Cold Reset when it is safe to do so.

**Recording quality:** Open Gate R726 at 23.976p was tested with Pro 422 Advanced at approximately **200 Mbps, 4:2:2** (10-bit coded H.264; underlying sensor/ISP remains 8-bit). Upstream measurements cover 99.9% of the still frame's width and 99.8% of its height. It is near-full-sensor 3:2 readout, not native 6K recording or native 3840 × 2560 encoding.

### In-camera LV Desqueeze (now working)

With Open Gate ON, choose **MENU → MODS → Open Gate 3:2 → LV Desqueeze**:

- **Top (default):** 3:2 image aligned to the top of the rear LCD, with exposure/status information below.
- **Centred:** 3:2 image centred on the LCD, with thin bars above and below.
- **Off:** original squeezed preview.

**Open Gate a10 hotfix:** If you choose a mode from Playback or a photo mode, the change is visible when you return to movie. If you choose it from movie mode, press Playback once, then half-press the shutter to apply the change. No need to toggle Open Gate OFF/ON just to change the preview. The EVF and HDMI still show the squeezed image.

### Black bar after switching the camera OFF/ON

With Open Gate enabled, a standby power cycle can restore some sensor geometry values to stock, causing a black strip/banding that can appear in recorded footage. After every OFF/ON cycle with Open Gate enabled:

1. Turn the camera ON, press **Playback** once, then **half-press the shutter** to return to live view.
2. Verify the preview and record a short test clip before important footage.
3. If the strip persists, from Playback set Open Gate OFF then ON; return to movie and test again.
4. If it still persists, perform a safe Full Cold Reset and reload the pack.

### Desqueeze in post-production

The **3/2 File Tag** option is camera-verified and sets display metadata without changing the encoded resolution. LCD desqueeze changes the preview, not the encoded pixels.

- Files are encoded at **3840 × 2160** (vertically squeezed).
- If your editor respects the 3:2 file tag, no extra desqueeze is needed.
- If your editor ignores the tag, create a **3840 × 2560** square-pixel sequence at 23.976 fps and disable Uniform Scale. At native clip size, set Scale Width to 100% and Scale Height to **118.52%**. Alternatively, use 84.375% width and 100% height on a 3240 × 2160 timeline.
- For a 1080-high 3:2 timeline, use **1620 × 1080**. With a squeezed square-pixel source at its native size and no automatic scaling, use 42.1875% width and 50% height.
- If Premiere Pro on macOS reports frame-retrieval errors or inserts black frames with the 4:2:2 files, turn off hardware-accelerated decoding in Media preferences and restart Premiere. The original files can be checked using FFmpeg.

See the [Open Gate documentation and camera test results](src/opengate_7m3/README.md) for the research, test clips' metadata and implementation details (older test procedures refer to menu options removed from the current release).

## Pro 422 Advanced — How to Use

The 4:2:2 mod changes the encoder settings of specific **NTSC XAVC S** recording modes. **The normal Sony Record Setting labels do not change.** Select the supported stock high-bitrate option in Sony's menu, then select the desired encoder bitrate in the MODS submenu.

### Step-by-step activation (4K 24p or 30p)

1. Prepare and install the current pack as described above. Press MENU once and close it after installation. Stop recording and ensure **6K 24p/30p is OFF**. For the first test, leave Open Gate, Film Sims 3D and Recipe Lab OFF to isolate the encoder.
2. In Movie mode, select **NTSC → XAVC S 4K → 24p 100M** or **30p 100M** in Sony's stock menu (not the 60M setting).
3. Open **MENU → MODS → Pro 422 Advanced**. In the submenu, set the frame rate you intend to record (e.g. **4K 24p → 422 200M** or **4K 30p → 422 200M**), and set **Mod Status → ON**. A row set to **Stock** will keep recording in the stock format even if the mod is ON.
4. For a simple 4K-only troubleshooting test, set **HD 60p → Stock** before enabling the mod so the optional v7h oversampling patch is not applied. If **HD 60p → 194M+v7h** is enabled (the default), or you change into or out of that v7h option while the mod is active, a physical power-switch **OFF → wait 5 seconds → ON** cycle is required (keep the battery inserted). If Open Gate is active, use the Playback repair procedure after the cycle.
5. Record 5–10 seconds, then copy the original MP4 to a computer and verify playback and codec information before using this mode on a real shoot. A fast UHS-II V60/V90 card in Slot 1 is recommended for 150–200 Mbps.
6. To combine with Open Gate, use **4K 24p 100M** only and follow the Open Gate Playback activation procedure. Never switch to 30p or HD while Open Gate is ON.

| Normal Sony Record Setting (NTSC) | Pro 422 Advanced submenu choices |
|---|---|
| XAVC S 4K — 24p 100M | 4K 24p: Stock / 422 100M / 422 150M / 422 200M |
| XAVC S 4K — 30p 100M | 4K 30p: Stock / 422 100M / 422 150M / 422 200M |
| XAVC S HD — 24p 50M | HD 24p: Stock / 422 100M / 422 194M |
| XAVC S HD — 30p 50M | HD 30p: Stock / 422 100M / 422 194M |
| XAVC S HD — 60p 50M | HD 60p: Stock / 422 100M / 422 194M / 194M+v7h |
| XAVC S HD — 120p 100M | HD 120p: Stock / 422 100M / 422 200M |

Other stock bitrate options and PAL modes are not covered by this mod. The menu choices are bitrate caps, not a guarantee of the exact measured bitrate; not every combination has been physically tested. **4K 24p/30p at 200M** has previously passed camera recording tests. The encoder writes H.264 High 4:2:2 10-bit, but the underlying sensor/ISP source remains 8-bit.

### v7h — Sharper 1080p 60fps (APS-C)

**What is v7h?** It is the internal name of the camera-tested 2×2 oversampling patch for **HD 59.94p in APS-C / Super 35mm**. Instead of the normal HD readout, it uses a 3840 × 2160 cropped sensor readout and downsamples that image in the camera to 1920 × 1080. This gives noticeably sharper HD footage with less aliasing than the stock APS-C HD readout in the recorded research tests. It is still a **16:9 1080p recording**, not full-frame 4K60, 6K, or 3:2 Open Gate.

| HD 60p option | What it does |
|---|---|
| **Stock** | Original Sony HD 60p encoder, no v7h |
| **422 100M** | 4:2:2 encoding at up to about 100 Mbps, no v7h |
| **422 194M** | 4:2:2 encoding at up to about 194 Mbps, no v7h |
| **194M+v7h** (default) | Same higher bitrate 4:2:2 encoding plus v7h oversampling when APS-C/Super 35mm is On |

### How to activate v7h (HD 60p)

1. Stop recording. Turn **Open Gate OFF from Playback**, if it was on. Ensure **6K 24p/30p is OFF**; if you just switched 6K off, power-cycle as required before continuing.
2. Set the mode dial to Movie. In the Sony menu, select **NTSC → File Format: XAVC S HD → Record Setting: 60p 50M**.
3. In the Sony camera settings, set **APS-C/Super 35mm → On** (not Auto). This deliberately crops the sensor to Super 35.
4. Open **MENU → MODS → Pro 422 Advanced**. Select the **HD 60p → 194M+v7h** option, then make sure **Mod Status → ON**.
5. Close MENU. With USB disconnected and the battery still inserted, turn the physical power switch **OFF → wait 5 seconds → ON**. This step activates the changed sensor readout logic. It does not reinstall the mods.
6. Verify the HD 60p mode and APS-C setting, record a short test clip, then inspect it on your computer. Expected file properties: **1920 × 1080, 59.94fps, High 4:2:2, 10-bit coded (8-bit source)**. The actual bitrate is variable and may be below 194 Mbps.
7. To return to a non-oversampled mode, stop recording and choose **HD 60p → 422 194M** (or Stock), or turn Pro 422 Advanced OFF; do another **OFF → 5 seconds → ON** cycle when v7h is removed. For full-frame HD, set APS-C/Super 35mm Off. Changing APS-C to Off with v7h enabled does not provide full-frame oversampling; it uses the normal full-frame readout with the selected encoder settings.

**Do I need v7h for 4K or Open Gate?** No. It only adds the HD 60p APS-C oversampling path. However, the default Pro 422 Advanced configuration enables the v7h patch even when you intend to shoot 4K, so the normal power cycle is required when that patch is applied/removed. Beginners who only shoot 4K can select **HD 60p → Stock** or **422 194M** before enabling Pro 422 Advanced.

See the [original v7h research, comparisons and camera test](https://github.com/abetllacer/a7iii-1080p-10bit-comp0/tree/main/research/hd_60p_c16_oversample/hd_60p_c16_fev7h_422_200m).

### 4:2:2 files look scrambled, glitch or show black frames?

> [!IMPORTANT]
> **Do not judge Pro 422 footage by in-camera playback.** The A7 III's internal playback decoder cannot properly decode the modified High 4:2:2 10-bit files. Glitches on the camera LCD do not, by themselves, establish that the footage is corrupted.

- **Copy the original MP4 to a computer** and try VLC (with hardware decoding disabled) or an editor using software decoding. Do not rely on in-camera playback, proxies or thumbnails.
- **Premiere Pro (especially macOS):** open Settings/Preferences → Media, disable hardware-accelerated decoding, restart Premiere and test the original clip again. This resolved previously reproduced frame retrieval/black-frame errors; the same footage passed strict software decoding. Some hardware decoders do not accept these streams.
- If the file is still visually scrambled in software playback, or the camera fails to record, stop using the mode for important footage. Try a short stock control clip and then a short isolated Pro 422 clip. Confirm the supported stock recording setting, 6K OFF and the v7h power-cycle requirements. If necessary, save logs, perform the documented Full Cold Reset and reload the pack. Do not assume every playback problem is harmless.

Optional computer-side checks (FFmpeg/ffprobe must be installed; replace the filename with your original clip):

```bash
ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,profile,pix_fmt,width,height,r_frame_rate,bit_rate,sample_aspect_ratio,display_aspect_ratio -of default=noprint_wrappers=1 "C0001.MP4"
ffmpeg -v error -xerror -hwaccel none -i "C0001.MP4" -map 0:v:0 -f null -
```

For the 4K 24p 422 200M test, expect **h264 / High 4:2:2 / yuv422p10le / 3840 × 2160 / 24000/1001**, with measured bitrate around 200 Mbps depending on the clip. For Open Gate with the 3/2 File Tag ON, the intended display aspect ratio is 3:2. Successful decoding checks the bitstream, but also inspect the picture visually for any recorded geometry or image artifacts.

If the problem persists, [open a GitHub issue](https://github.com/abetllacer/a7iii-mods-private/issues/new) with the installed pack/APK version, firmware, NTSC/PAL setting, File Format and Record Setting, active mods and their submenu settings, whether you enabled Open Gate from Playback, SD card/slot, playback software, ffprobe output, and a short original sample clip or logs if possible.

More details: [Pro 422 test guide](docs/CINEMA_UPDATE_CAMERA_TEST_GUIDE.md) · [original Pro 422 encoding research](docs/PRO_422_BITRATE.md).

## False Color — How to Use

False Color v2.12, Cinema HUD and Fn Tiles start enabled after the first MENU opening following installation.

1. Go to **MENU → MODS → False Color**.
2. Choose **Skin**, **Rec709**, **S-Log3**, or **Atomos**; choose **Off** to disable the palette.
3. Select **Legend → On** for the exposure colour scale; ensure Mod Status is ON.
4. In movie mode, the Fn **False Color** tile can cycle the palette, including Off, without reopening MODS.

False Color is an exposure-monitoring aid on the **rear LCD only**. It does **not** bake the colours into recorded footage, nor change HDMI output or the EVF. Palette selection should match the picture profile and exposure workflow; the legend has been visually checked on the camera. The exposure bands are approximate and absolute IRE calibration has not been independently established across all modes.

See the [False Color documentation](src/false_color/README.md) for palette details.

## Fn Tiles & Cinema HUD — How to Use

After installation, disconnect USB as instructed, **press MENU once and close it** to initialize the mods. Configure **MENU → Camera Settings 2 → Function Menu Set** so that **Drive Mode**, **Flash Mode**, and **Wireless Flash** are assigned to Fn slots (Wireless Flash normally needs to be added).

In movie mode, press **Fn** and use the centre button to cycle:

| Fn slot (original Sony label) | Movie mode shortcut |
|---|---|
| Drive Mode | False Color: Off / Rec709 / S-Log3 / Atomos / Skin |
| Flash Mode | Guides: Off / 1:1 / 4:5 / 9:16 / 16:9+9:16 / 16:9+4:5 / 16:9+1:1 / 4:3 / 13:9 / 14:9 / 15:9 / 1.66:1 / 1.85:1 / 2.35:1 |
| Wireless Flash | Grid: Off / Thirds |

In photo modes, these slots keep their normal Sony functions. Cinema HUD guides and grid follow the Open Gate preview geometry when **Guide Area → Auto** is selected. The thirds grid can appear alongside an aspect guide.

### Arri Curves

Arri Curves includes **ARRI Classic** and a rebuilt **S-Cinetone-style curve**, based on Sony's published S-Cinetone graphs. The new curve was camera-tested; full black, grey and 109% highlight calibration is still pending. It changes the gamma curve using **S-Log3**; it does not reproduce Sony's native S-Cinetone colour science. Use only one of Arri Curves, Film Sims 3D and Recipe Lab at a time. [Read the Arri Curves v2 notes](src/arri_curves/README.md).

### ⚠️ 6K 24p/30p — Mandatory Activation Steps

**What is this?** The 6K name refers to the higher-resolution sensor-readout/downsampling path, not the recorded resolution. The result is a **1920 × 1080 Full HD file** at 24p or 30p, with a tighter field of view possible at 30p. It is separate from both v7h HD 60p and Open Gate. Do not turn it on just because you are recording 4K or want Open Gate.

> [!WARNING]
> **DO NOT select or record in XAVC S 4K while `6K 24p/30p` is ON.** This mod is for oversampled Full HD (1080p) only.

1. Stop recording. Ensure **Pro 422 Advanced / Bitrate and Open Gate are OFF** (never enable either together with 6K). If Open Gate is active, disable it from Playback **before** changing to HD. If v7h was active, power-cycle after turning it off. To isolate this mode, leave Film Sims 3D and Recipe Lab OFF.
2. Set File Format to **XAVC S HD** → **24p 50M** or **30p 50M** (NTSC).
3. Toggle **MENU → MODS → 6K 24p/30p** ON.
4. Switch physical power **OFF**, wait **5 seconds**, then switch **ON** (keep battery inserted). Verify the HD recording mode, make a short test clip and inspect it on a computer. Repeat this OFF → 5 s → ON cycle after turning the mod OFF, before using another recording mod or switching to 4K.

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
   cd experimental/final_update_v2
   ../../.venv/bin/python run_a7m3_ram_test.py --check
   ```
3. Load to RAM:
   ```bash
   sudo ../../.venv/bin/python run_a7m3_ram_test.py --run
   ```
4. After transfer completes, unplug USB → **MENU → tab 7 (MODS)**, then close MENU once to initialize the mods. If you removed the SD cards, power OFF safely, reinsert them and turn the camera ON (keep the battery inserted). Make a short test recording. Optional logs before power-off: reconnect USB, unmount, run `sudo ../../.venv/bin/python run_a7m3_ram_test.py --fetch-logs`.

### 3. Windows (Administrator PowerShell)

**Before you start:** Windows needs a compatible WinUSB driver for **both** of the camera's USB identities, not only the one that appears when you first plug in the camera. See the [USB service-mode troubleshooting guide](#usb-service-mode-troubleshooting) if either ID is missing.

#### A. Download and prepare the installer

1. Install [Python 3](https://www.python.org/downloads/windows/) and select **Add Python to PATH** during installation.
2. Download or clone this repository. If you use GitHub's **Code → Download ZIP**, extract it to a folder first. Open that folder (the one containing `requirements.txt` and `experimental`).
3. Open PowerShell **as Administrator** and change to the extracted repository folder. Run these two commands one at a time from that folder:

   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

   If Python or the dependency installation reports an error, resolve it before proceeding.

#### B. Check both WinUSB drivers

| Camera USB ID (VID:PID) | When it appears | Required driver for this installer |
|---|---|---|
| `054C:0C02` | Normal USB Mass Storage, before starting the installation | WinUSB |
| `054C:0336` | Service mode, after the camera changes its USB identity during the install | WinUSB |

1. Prepare the camera using Step 1 above (FW 4.04 only, Bluetooth Off, USB Connection = Mass Storage, charged battery, preferably both SD cards removed). Disconnect other Sony cameras to avoid choosing the wrong device. Connect directly to your PC with a reliable USB data cable.
2. Download [Zadig](https://zadig.akeo.ie/) from its official site and run it as Administrator. Select **Options → List All Devices**. The dropdown lists USB devices; the **USB ID** identifies the selected device.
3. Select the verified Sony device whose USB ID is exactly **054C:0C02**. If the driver is not already WinUSB, choose **WinUSB** as the target and click **Install Driver** or **Replace Driver**. Wait for Zadig to complete. Do not install drivers for any other device, keyboard, mouse, USB hub, phone or storage drive.
4. The second Sony USB ID, **054C:0336**, normally does not appear until the camera transitions to service mode. It has its own Windows driver binding. If this device is already present after a failed installation and the installer has stopped, verify its exact USB ID in Zadig and install WinUSB for that device too. If it is not yet present, continue to Step C and check it if the installer reports the service-mode error.
5. Replacing a default Mass Storage driver may prevent the camera from appearing normally as a storage drive in File Explorer. Use a separate SD card reader for footage transfer. Do not replace a driver while a mod transfer or file transfer is active. See the [official Zadig user guide](https://github.com/pbatard/libwdi/wiki/Zadig) for details.

#### C. Preflight and install

From the repository folder, open PowerShell as Administrator and run:

```powershell
cd experimental\final_update_v2
..\..\.venv\Scripts\python.exe run_a7m3_ram_test.py --check
```

The preflight should say **Bundle OK** and **PREFLIGHT READY: detected 054C:0C02** on a freshly prepared camera. The read-only preflight verifies the bundle and detects the initial USB ID; it **does not** switch the camera to service mode or prove that the second WinUSB driver is installed. If there is a preflight note, missing device, or unexpected USB ID, stop and resolve it before running the installer.

Run the installation only when the preflight is correct:

```powershell
..\..\.venv\Scripts\python.exe run_a7m3_ram_test.py --run
```

Confirm the requested camera model/firmware by typing `YES` at the prompt. Leave the cable connected and do not power off while the installer is running. Windows may play a USB disconnect/reconnect sound as the camera changes PID; this is expected. If it fails with `Camera did not re-enumerate as service mode 054C:0336.`, follow the [service-mode troubleshooting steps](#usb-service-mode-troubleshooting) below.

After a successful transfer has completed, unplug USB as instructed → **MENU → tab 7 (MODS)** → close MENU to initialize the mods. If you removed the SD cards, power OFF safely, reinsert the cards and turn the camera ON (keep the battery inserted). Make a short test recording before shooting.

### 4. Android Mod Installer (USB OTG, Experimental)

**[Download Android Mod Installer — Final Update v0.9.2 Hotfix APK](https://github.com/abetllacer/a7iii-mods-private/raw/refs/heads/main/downloads/A7IIIModsInstaller-Final-v0.9.2.apk)** *(source: [android-mod-installer](https://github.com/abetllacer/a7iii-mods-private/tree/169a0a11f9443e6b10204c9fe4682dda48813233/android))*

This debug APK embeds the exact December 22b pack (12 mods, Open Gate a10). [GitHub Actions build](https://github.com/abetllacer/a7iii-mods-private/actions/runs/51038652078), simulated USB transfer safety tests (19 chunks), and verification of all embedded payload hashes passed. This exact APK still requires physical USB-OTG camera testing.

**APK SHA-256:** `887e54af02fdd8f6008042616137bd4066193089e23d3631169b9fdf2d395b31`.

Previous [Final v0.9.0 APK](downloads/A7IIIModsInstaller-Final-v0.9.0.apk) and [Cinema v0.8.4 APK](downloads/A7IIIModsInstaller-Cinema-v0.8.4.apk) remain available as earlier packs.

**Requirements:** Android 9+ phone with USB OTG support and a reliable USB-C / OTG data cable (not charge-only).

1. **Install the APK:** Download the latest APK and allow *Install unknown apps* if prompted. If Android rejects the update because the debug signing key differs, finish any pending installer verification, save your technical logs and perform a Full Cold Reset before uninstalling the old APK.
2. **Prepare the camera:**
   - Confirm **ILCE-7M3 FW 4.04**, charged battery, **both SD cards removed** and camera storage unmounted on the phone.
   - Perform the **Full Cold Reset (capacitor drain)** in Step 1 before a new installation.
   - Set **Bluetooth Function = Off** (power-cycle if previously on) and **USB Connection = Mass Storage**.
3. **Open the app:** At every fresh launch, review the safety disclaimer and camera requirements. Tick **I understand the risks** and tap **Continue** to open the simplified main installer screen.
4. **Connect & install:** Plug the prepared camera into the phone via USB OTG, grant Android USB permission as requested, and tap **Apply Final Mods** once. Wait until transfer completes; do not disconnect, remove the battery or close the app during transfer. The camera will change its USB identity from Mass Storage to Service mode; Android may ask permission again for the new USB device. Keep the phone unlocked, the installer in the foreground and allow permission prompts for the verified Sony camera. If it stops waiting for service mode, follow [USB service-mode troubleshooting](#usb-service-mode-troubleshooting).
5. **Verify & finish:**
   - When instructed, unplug USB (keep the battery inserted) and press **MENU → tab 7 (MODS)**. Close MENU once to initialize the mods.
   - Reconnect USB within five minutes while the app remains open and grant USB permission as needed for automatic read-only receipt verification. If verification is pending, finish it without reinstalling.
   - Power OFF safely, reinsert the SD cards and power ON; test the features before any critical shoot. With Open Gate enabled, use the Playback repair procedure after a normal power cycle.
   - Use **Technical log** for diagnostics and **Safety requirements** to review preparation instructions again.

### USB Service-Mode Troubleshooting

**Reported errors**

- Windows: `RuntimeError: Camera did not re-enumerate as service mode 054C:0336.`
- Android: `Camera did not re-enumerate as service mode` / `Camera did not re-enumerate as 054C:0336`.

Both installers communicate with the A7 III over USB in two stages: first the normal **Mass Storage** identity (`054C:0C02`), then **Service mode** (`054C:0336`). The camera is temporarily presented to the host as a different USB device. This is a normal part of the installation, not a firmware update. Both stages must work before the mod payload can be transferred.

#### Windows 11 — Mass Storage works, but Service mode is not detected

A community member using Windows 11, FW 4.04 and the earlier `experimental/final_update` pack reported that the camera did switch to service mode, but the Windows driver for the second ID was missing. Installing WinUSB for both Sony IDs with Zadig resolved their installation failure.

1. Verify Bluetooth Off, USB Mass Storage, FW 4.04, charged battery and the correct USB data cable. Use a direct PC USB port rather than a hub.
2. Verify the WinUSB driver for `054C:0C02` as described in the Windows installation steps.
3. If the installer fails while waiting for service mode, **wait until the script has stopped**. Keep the USB cable connected and inspect Windows Device Manager and Zadig (**Options → List All Devices**). The service device may appear only during or just after the transition. Verify the hardware ID in Device Manager (Properties → Details → Hardware Ids: `VID_054C&PID_0336`) or the USB ID field in Zadig.
4. If `054C:0336` is present and lacks WinUSB, select that exact device and install WinUSB. If it is not present, observe Device Manager during a carefully prepared attempt; do not change drivers during an active install, select an unrelated USB device, or repeatedly run the script blindly. If the device cannot be identified or disappears before it can be configured, save the logs and report it.
5. Once the failed operation has stopped and the driver setup is complete, disconnect USB, perform the documented **Full Cold Reset**, confirm normal stock operation, reconnect, and repeat the official preflight and installation once. If the initial stage passes but the second ID still never appears, further investigation is needed.

A missing or unsuitable Windows driver is **one documented cause**, not proof that every service-mode timeout is a driver issue. The same error can occur if the host never sees the USB transition. Save the complete PowerShell output and the `a7m3_ram_test_log.json` written in the pack directory before another run overwrites it.

#### Android — Service mode does not appear

Android uses its own USB host system; Zadig/WinUSB is a Windows driver, not an Android fix. The current app detects the initial USB device, authenticates it, waits for `054C:0336` and then requests USB permission for that device. If permission is denied/times out, that is a different failure from not detecting the new USB identity.

1. Confirm the phone supports USB OTG, the camera battery is charged, **both SD cards are removed**, Bluetooth is OFF and USB Connection is **Mass Storage**. Try a reliable OTG/data cable and avoid unpowered hubs or adapters when troubleshooting. Ensure camera storage is not mounted.
2. Keep the phone unlocked and stay in the installer. Allow the initial USB permission and any second permission prompt for the camera when it enters service mode. Do not unplug or switch USB modes while a transfer is running.
3. If the app stops with an error, save/copy the **Technical log** first. Wait until the operation has stopped. If installation verification is pending, follow the receipt-only verification prompts rather than reinstalling. Otherwise, disconnect USB, perform the **Full Cold Reset** and confirm normal stock operation before a new attempt.
4. Try another reliable data cable/OTG adapter or a different supported Android phone if available. If the error persists, the Windows installer is an alternative. It is not required to use Windows before installing from Android.

**Community observation (not a confirmed fix):** the same Windows 11 user reported that their Samsung Galaxy S24 initially failed to detect service mode, but Android installation succeeded after the successful Windows installation. They removed the camera battery for 30 seconds and successfully installed directly from Android without reconnecting Windows, so they reported a fresh Android installation. There is not enough evidence to establish why it started working or whether the Windows session caused the change. We do not recommend treating a Windows installation as a mandatory Android setup step.

For a future investigation, the most helpful information is:

- Android phone model/OS version, APK version, camera firmware, exact error, cable/adapter and camera settings.
- Full technical log showing whether Mass Storage authentication passed, whether `Service USB detected • 054C:0336` appeared, and whether the app instead reported a USB permission error.
- On Windows, whether Device Manager saw `054C:0336` and which driver was bound to each Sony USB ID.
- Whether the issue occurs consistently after a Full Cold Reset and whether another cable/host changes the result.

[Submit a GitHub issue with the logs](https://github.com/abetllacer/a7iii-mods-private/issues/new). Please do not run third-party troubleshooting commands posted in comments. A proposed future improvement is to distinguish a missing service-mode driver/USB device from a service-mode permission or interface-claim failure in the installer error messages. No launcher or APK behavior has been changed by this documentation update.

### 5. Return to Stock / Troubleshooting
- **Return to stock (Full Cold Reset):** stop recording, power OFF, remove the battery, flip power **ON for 5 s** (capacitor drain), flip **OFF**, wait **10 s**, and reinsert the battery.
- **If Film Sims 3D shows `ERR 25`:** a quick battery pull can leave DRAM alive on the internal capacitor — run the **Full Cold Reset** above and reload.
- If an install fails, do not blindly retry. First save the existing installer log (Android Technical log or Windows/macOS `a7m3_ram_test_log.json`). If USB is working and the camera is responsive, camera RAM logs can also be collected using the documented `--fetch-logs` procedure; it requires a working service-mode connection. Complete pending receipt verification as instructed, and use a Full Cold Reset for a fresh attempt after a failed/uncertain operation.

## Credits & Licensing

| Component | Credits |
|---|---|
| **MLV2, MODS Tab, USB-to-RAM Launcher (`run_a7m3_ram_test.py`, `mlv2_ram_launch.sh`), MLV2 Guard (`mlv2_guard.c`), SD-Boot Hook & Worker (`sd_boot_hook.c`, `sd_boot_ilce7m3.sh`), Arri Curves, Full Touch Menu, Mods Tab Look, A7 III FW 4.04 SMOD v2 Toolchain & QEMU `sony-a7m3` Target** | **[ivica00](https://github.com/ivica00)** & [AlphaPrism-dev/prism-research](https://github.com/AlphaPrism-dev/prism-research) (formerly `ivica00/bionz-x-research`) contributors (MIT) |
| **Open Gate research & testing** | **[azarcoya97](https://github.com/AlexAzarcoya97)** and **[ivica00](https://github.com/ivica00)** |
| **Recipe Lab** | **André Domingues ([voxivoid](https://github.com/voxivoid))** — [recipe-lab-sony-pmca](https://github.com/voxivoid/recipe-lab-sony-pmca) (GPL-3.0) |
| **Film Sims 3D** | **[nolan2628](https://github.com/nolan2628)** — [ZVE10-Plugin](https://github.com/nolan2628/ZVE10-Plugin) (GPL-3.0) |
| **Sony USB Transport** | **[ma1co](https://github.com/ma1co)** & [Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE) contributors (MIT) |
| **Pro 422 Advanced, Cinema HUD, Face Track 120p, False Color, 6K 24p/30p, Remove NTSC/PAL Banner (historical), Zero-Blink GPU `postRender` & A7 III Integration** | **[Abet Llacer (abetllacer)](https://github.com/abetllacer)** & community contributors |

**License:** this project's own code is licensed under the [GNU General Public License v3.0](LICENSE). The upstream parts keep their own licences: Recipe Lab and Film Sims 3D are GPL-3.0, and the MLV2 loader, toolchain and Sony USB transport are MIT; see [`LICENSES/`](LICENSES/) (and [`share/A7III-FW404-RecipeLab-FilmSims3D-RAM-Pack/LICENSES/`](share/A7III-FW404-RecipeLab-FilmSims3D-RAM-Pack/LICENSES/)).

**Sources and releases:** the sources of every mod in Final Update v2, the USB launcher and the Android installer ([`android/`](android/)) are on `main`. See [BUILDING.md](BUILDING.md) to rebuild the mods and compare them with the published hashes. Each release is also tagged on the [Releases page](https://github.com/abetllacer/a7iii-mods-private/releases).

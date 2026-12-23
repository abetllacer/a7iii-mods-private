# Sony A7 III MODS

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
> **New to the recording mods?** Follow the [4K 24p Open Gate activation steps](#open-gate-32--how-to-use) and the [Pro 422 Advanced setup and playback troubleshooting guide](#pro-422-advanced--how-to-use) before recording. Open Gate must be activated from Playback or photo mode, and 4:2:2 10-bit clips may glitch in the camera's own playback. Do not combine Open Gate with the separate 6K 24p/30p mod.

> [!IMPORTANT]
> **Open Gate live-view desqueeze now works on the rear LCD only.** The EVF and HDMI remain squeezed. After power OFF/ON with Open Gate enabled, enter Playback once and half-press the shutter before recording to restore the Open Gate sensor settings. Test a short clip if you see a black strip. The S-Cinetone curve is camera-tested, but its full exposure response has not been measured. The Android v0.9.2 build and payload checks passed; physical USB-OTG testing of this exact APK is still pending.

> [!CAUTION]
> **SECURITY WARNING — malicious GitHub comments**
>
> Attackers have posted fake USB troubleshooting instructions in this repository's issue threads to trick users into running malicious PowerShell commands. **Do not copy and run commands from untrusted comments, especially those that download and immediately execute remote scripts (e.g. `Invoke-RestMethod` combined with `Invoke-Expression`, or their aliases).** A confirmed example used the malware-delivery domain `syslog[.]sbs` ([ThreatFox security report](https://threatfox.abuse.ch/ioc/2109388/)).
>
> Use only the installer, APK and documented commands published by this repository's maintainer. Report suspicious comments instead of running them. If you've already executed a suspicious command, disconnect the affected computer from the network, treat it as potentially compromised, scan it using trusted security software, and secure your accounts from a clean device.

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
   cd experimental/final_update_v2
   ../../.venv/bin/python run_a7m3_ram_test.py --check
   ```
3. Load to RAM:
   ```bash
   sudo ../../.venv/bin/python run_a7m3_ram_test.py --run
   ```
4. After transfer completes, unplug USB → **MENU → tab 7 (MODS)**, then close MENU once to initialize the mods. Optional logs before power-off: reconnect USB, unmount, run `sudo ../../.venv/bin/python run_a7m3_ram_test.py --fetch-logs`.

### 3. Windows (Administrator PowerShell)
1. Install Python 3 (`Add Python to PATH`). Clone or download ZIP and open PowerShell **as Administrator** in the folder:
   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
2. Connect camera in Mass Storage mode. If needed, install **WinUSB** via [Zadig](https://zadig.akeo.ie/) *only* for Sony USB ID **`054C:0C02`** (and **`054C:0336`** in service mode).
3. Run preflight and load from the repository root:
   ```powershell
   cd experimental\final_update_v2
   ..\..\.venv\Scripts\python.exe run_a7m3_ram_test.py --check
   ..\..\.venv\Scripts\python.exe run_a7m3_ram_test.py --run
   ```
4. Once transfer completes, unplug USB → **MENU → tab 7 (MODS)**, then close MENU once to initialize the mods.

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
4. **Connect & install:** Plug the prepared camera into the phone via USB OTG, grant Android USB permission as requested, and tap **Apply Final Mods** once. Wait until transfer completes; do not disconnect, remove the battery or close the app during transfer.
5. **Verify & finish:**
   - When instructed, unplug USB (keep the battery inserted) and press **MENU → tab 7 (MODS)**. Close MENU once to initialize the mods.
   - Reconnect USB within five minutes while the app remains open and grant USB permission as needed for automatic read-only receipt verification. If verification is pending, finish it without reinstalling.
   - Power OFF safely, reinsert the SD cards and power ON; test the features before any critical shoot. With Open Gate enabled, use the Playback repair procedure after a normal power cycle.
   - Use **Technical log** for diagnostics and **Safety requirements** to review preparation instructions again.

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
| **Pro 422 Advanced, Cinema HUD, Face Track 120p, False Color, 6K 24p/30p, Remove NTSC/PAL Banner (historical), Zero-Blink GPU `postRender` & A7 III Integration** | **[Abet Llacer (abetllacer)](https://github.com/abetllacer)** & community contributors |

Upstream GPL-3.0 and MIT licences remain in effect; see [`LICENSES/`](LICENSES/) (and [`share/A7III-FW404-RecipeLab-FilmSims3D-RAM-Pack/LICENSES/`](share/A7III-FW404-RecipeLab-FilmSims3D-RAM-Pack/LICENSES/)).

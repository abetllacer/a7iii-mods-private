# Handoff — A7 III MODS: FX3 Final v8 + `MODS Control` + Android APK (Private, 2026-12-27)

**Status:** Private local release (`experimental/opengate-r726`, **not pushed to GitHub**). Protected packs (`MLV2.TAR` at repo root, `experimental/cinema_update/`, and `experimental/final_update_v7/`) are untouched.

---

## 1. Summary of Changes Since `final_update_v7`

1. **`core.bin` (`src/mods_control/mlv2_core/core.c` + `mods_tab_look_layout.h`)**
   - Extended `MAX_MODS` to `16` and `CTX_VERSION` to `6`, exposing `MlModsApi` (`MLV2_MAPI_MAGIC = 0x4950414d`) at `ShimState + 0x100` for `  MODS Control`.
   - **Wired `Cinema HUD` pair (`wire_cinema_hud_pair()`):** toggling `Cinema HUD` ON or changing `Cine View` (`sub_vals[0]`) / `Sony Info` (`sub_vals[1]`) keeps `Cine View = On` paired with `Sony Info != Show` (`Hide: Segments` default when enabled), and resets `Sony Info = Show` when `Cine View = Off`.
   - **Fixed missing `MODS` tab header icon (`mtl_present()`):** removed `MLV2_TARGET_ILCE7M3` from the disabled `#if` branch in `core.c:mtl_present()` and defined `MTL_HOOK_ADDR = 0x0652d9feu` (`REF_LIBOBJ_BASE 0x05d18000u + 0x008159feu`, matching `ModsTabLook.mod`'s `0x06ad59fe` hook `+2` check `0xf000f8dfu`) in `mods_tab_look_layout.h`. Verified in Unicorn (`test_02_core_bin_ml_mods_api_in_unicorn`) returning `0x020cc012`, `0x020cc019`, and `0x020cc01a` for `node_resid_prop(tab_node, 29..31)`.

2. **`ModsControl.mod` (`src/mods_control/`)**
   - Redesigned UI: 4 workflow tabs (`1 REC`, `2 MON`, `3 COL`, `4 SYS`), dedicated per-mod Settings drill-down screen (`Power` + `SMNU` options + `Mod Guide, Restart & Conflicts`), 21 px `BarlowCondensed-SemiBold` glyph tables, and 7-page built-in `About & Credits`.
   - **Updated guides & footer (`gen_mc_data.py`):** updated `"Arri Curves"` guide (`PP: S-Log3 + Pro/Movie/S-Gamut3.Cine`) and multi-option footer (`"U/D: Row   ENTER or L/R: Set   MENU: Back"`).
   - **Fixed Half-Shutter (`S1`) Exit (`mods_control.c`):** added `KEY_S1_LOCK_PRESS` (`0x15010022`, physical `KEY_TACT_LOCK` on `ILCE-7M3`) plus aliases `0x15010252`/`0x150102b2` alongside `0x15010042` (`KEY_S1_PRESS`) and `0x15010032` (`KEY_S2_PRESS`) via `mc_is_shutter_ev()`.
   - **Fixed Lingering `MODS Control` Pixels (`mods_control.c`):** `trigger_clear_ui()` + `mc_post_render_cb()` now flush all `CLR_RENDERS = 4` swapchain frames via `*pend = 1` on exit; added full-screen opaque `(0, 0, 640, 480)` `#090C12` backdrop draw and 3-frame open flush (`open_clr = 2u`).
   - **Fixed Selection Lag (`mc_trampoline.S` + `build_mods_control.py`):** added 2nd hook `HOOK_WS` (`mc_ws_hook_entry` at `0x06ac5842`, `libObj.so + 0x805842`, `WidgetSystem::render`, 10 original bytes `b0b582b000af04463946`). When `mc_ws_should_skip()` is true (`open && !skip_first_menu && !need_clear && !clr_left`), skips Sony's hidden child widget draws and jumps to `0x06ac5887` with `r5 = 0` to clear dirty bits cleanly.

3. **`CinemaHUD.mod` (`src/cinema_hud/`)**
   - Added solid SD card slot + remaining recording time wing indicators and floating audio level meters positioned cleanly above the bottom-left SD/recording block.
   - Reordered `SMNU` items (`Cine View` above `Red Frame` at index `0`, `Sony Info` at index `1`) and added `XAVC S-I` / `300M` / `422` badges (`S-I 422 300M`, etc.).
   - Fixed lingering red frame across multi-buffered GLES swapchains when recording ends (`!s->rec`): `hud_post_render_cb()` now flushes `HUD_CLR_RENDERS - 1 = 3` full-screen `*pend = 1` repaints instead of only 1.
   - **Recording UI Lag Optimization (60p / 120p 4:2:2 200M):** while recording (`s->rec == 1`), `CinemaHUD` now throttles exposure polling (`16 ms -> 64 ms`), auxiliary IPCs (`100 ms -> 250 ms`), audio meter polling (`33 ms -> 120 ms`, paced by `am_beat = 500 ms` during rec instead of triggering `16 ms` `RH_DIAL_GAP_MS` full-screen repaints), heartbeat repaints (`RH_BEAT_MS` -> `1000 ms` stock cadence), dial repaint gap (`16 ms -> 100 ms`), and skips `@M00A` SD card free-space queries mid-recording (`if (!s->rec || first)`), freeing Sony's UI thread and SD/RTOS bus during high-rate 60p/120p recording while keeping full 60 Hz / 30 Hz responsiveness in standby.

4. **`Face120p.mod` (`src/face_120p/`)**
   - Added `PRH1` slot 3 (`PR_HUB_SLOT_F120`) 1 Hz power-on repair callback (`f120_tick_cb` via `f120_trampoline.S`): automatically detects if power OFF -> ON reloaded RTOS `av-cam.bin` from flash (`0x03b2f67e == stock`) and re-applies all 5 RTOS Face/Eye AF patches (`f120_repair 00000005`). Unregisters cleanly on OFF (`20 ms` drain).

4. **New & Coordinated Codec / NR Mods**
   - **`XavcSI.mod` (`src/xavc_si/`):** Self-contained 36-block All-I / Short GOP preset with automatic High 4:2:2 (`4K300M / HD200M`, `200M (Safe)`, `300M (All V90)`). Mutually excluded with `Pro422Advanced.mod` (`30` shared bitrate/profile/chroma blocks); 4-order runtime handoff with `Sixk2430.mod` across `15` HD 24/30/60p shared blocks.
   - **`Sixk2430.mod` & `Pro422Advanced.mod`:** Updated for bidirectional coexistence / exclusion with `XavcSI.mod`.
   - **`CineCleanNR.mod` (`src/cine_clean_nr/`):** Data-RAM GOT + LIRO tail-RAM experiment (`41` GOT slots + `4 KiB` shadow at `PA 0x04833000` + `DFENR 0x64340d14`); zero static memory overlap with `Pro422Advanced`, `Sixk2430`, or `XavcSI`.
   - **`ArriCurves.mod` docs (`src/arri_curves/README.md`):** Documented `PP` recommendation (`S-Log3` + `Pro` / `Movie` / `S-Gamut3.Cine`).

5. **Android Installer APK (`private_share/A7III-MODS-v8-fx3-final-private-20261227/android/`)**
   - Derived locally from `origin/android-mod-installer:android/` without pushing to GitHub.
   - Bumped `versionCode = 20`, `versionName = '0.9.3-fx3-final'`, updated `prepare_assets.py` pins for the `501,760 B` (`25` chunks) `MLV2.TAR` (`e0271211...`) and `17,116 B` `libJit.so` (`7880385b...`) + exact 15-mod inventory, updated compatibility text in `MainActivity.java`, and extended `SafeTransferTest.java` to cover `501,760 B` (`50` staging interruption + `25` corruption cases).

---

## 2. Verification Inventory (Current Builds)

| Component / Suite | Command | Verified Result |
|---|---|---|
| `ModsControl` + `core.bin` | `re_venv/bin/python src/mods_control/build_mods_control.py` + `test_mods_control_unicorn.py` | Built (`ModsControl.mod` `16,748 B` `e9bfd687...`, `core.bin` `18,864 B` with cached `/proc/self/maps` bases); `Ran 4 tests in 1.365s — OK` |
| `CinemaHUD` | `re_venv/bin/python src/cinema_hud/test_cinema_hud_unicorn.py` | `Ran 156 tests in 40.726s — OK (skipped=18)` (`CinemaHUD.mod` `83,504 B` `80227181...`; standby `50 ms` expo / `66 ms` audio / `2.0 s` SD) |
| `Face120p` | `re_venv/bin/python src/face_120p/test_face_120p_unicorn.py` | `Ran 3 tests in 0.051s — OK` (`Face120p.mod` `3,664 B` `86e0bf10...`, including power-cycle RTOS auto-repair + recording safety guard) |
| FX3 Pack & Audit | `mods_menu_custom/.venv/bin/python experimental/fx3_upgrades/pack_fx3_upgrades.py` + `run_a7m3_ram_test.py --check` | `Bundle OK`; `Conflict audit`: `0` uncoordinated collisions; `MLV2.TAR` `42db24c2...`, `libJit.so` `5951c9a8...` |
| Android `SafeTransfer` | `javac` + `java SafeTransferTest` | `PASS` for `286720`, `296960`, `358400`, `389120`, and `501760` B (`50` interrupt + `25` corrupt cases) |
| Android APK Build & Verify | `gradle assembleDebug --no-daemon -PmodPack=cinema` + `verify_apk.py cinema` | `BUILD SUCCESSFUL` (`A7IIIModsInstaller-v8-fx3-final-v0.9.3-debug.apk`, sha256 `5eb992083f1790c71ae3e4fe94ae3cc6f54adce08d9b9b246a0c13263aa741fa`) |
| Physical Camera Status | Pending next `--run` after fixes | Prior run (`20261227_130309`) logged `mc_fp 00001111`, `mc_perf`, `hud_prfp 1`; latest build adds `MODS` tab icon fix (`mtl_present`), `0x15010022` S1 exit, `0x06ac5842` widget-skip, and 4-frame exit flush |

---

## 3. Private Output Paths

- **Working FX3 pack (`fx3_upgrades`):** `mods_menu_custom_opengate/experimental/fx3_upgrades/`
- **Standalone Private Final v8 Bundle + APK:** `Sony-A7III-10bit-Research/private_share/A7III-MODS-v8-fx3-final-private-20261227/`
  - `pack/` (`MLV2.TAR`, `libJit.so`, `manifest.json`, `run_a7m3_ram_test.py`, `pmca/`, `LICENSES/`, `README.md`, `SHA256SUMS`)
  - `android/` (updated Gradle project + `local.properties`)
  - `A7IIIModsInstaller-v8-fx3-final-v0.9.3-debug.apk`

---

## 4. Camera Run & Log Fetch Commands (User Only)

```zsh
cd <workspace>/private_share/A7III-MODS-v8-fx3-final-private-20261227/pack
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run
```
After testing `MODS` tab icon, `  MODS Control` navigation smoothness, `S1` half-shutter exit, and zero UI remnants:
```zsh
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs
```

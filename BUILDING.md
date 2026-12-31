# Building & Reproducibility Guide

Every `.mod` file, `core.bin`, and desktop/mobile installer in this release can be rebuilt from source without any hardcoded local paths.

## 1. Prerequisites
- **Python 3.10+**
- **Zig (`ziglang` Python package)** — provides the `thumb-linux-gnueabi` ARM Cortex-A5 compiler/linker for camera mods and `x86_64-windows-gnu` for the Windows installer:
  ```bash
  python3 -m pip install ziglang
  ```
- **Unicorn (`unicorn` Python package, optional for offline emulation tests):**
  ```bash
  python3 -m pip install unicorn
  ```
- **USB installer dependencies (optional, for `run_a7m3_ram_test.py`):**
  ```bash
  python3 -m pip install pyusb libusb-package
  ```
- **macOS installer:** Xcode Command Line Tools (`clang`, `swiftc`, `codesign`, `hdiutil`) + `libusb-1.0.dylib` (from `libusb_package` or `brew install libusb`).
- **Android installer:** JDK 17 + Android SDK (`ANDROID_HOME` set or `android/local.properties` created locally).

## 2. Rebuilding Camera Mods & `core.bin`
All MLV2 linker scripts and packers are vendored under `tools/mlv2_build/`. Each mod under `src/*/` has a self-contained `build_*.py` script:

```bash
# Example: rebuild core.bin + ModsControl.mod
python3 src/mods_control/build_mods_control.py

# Example: rebuild OpenGate7M3.mod, CinemaHUD.mod, XavcSI.mod, PhotoColorFix.mod, FnTiles.mod
python3 src/opengate_7m3/build_opengate_7m3.py
python3 src/cinema_hud/build_cinema_hud.py
python3 src/xavc_si/build_xavc_si.py
python3 src/photo_color_fix/build_photo_color_fix.py
python3 src/fn_tiles/build_fn_tiles.py
```

If you use a separate Python virtualenv for `ziglang`, set `RE_PYTHON=/path/to/venv/bin/python`.

### Source Coverage Note
- `core.bin` is built from `src/mods_control/mlv2_core/core.c`.
- `FnTiles.mod` is built from `src/fn_tiles/`.
- `components/ModsTabLook.mod` and `components/template_libJit.so` are upstream prebuilt binaries from the base MLV2 / PMCA framework (`ivica00` / `ma1co`); `build_custom_pack.py` verifies `template_libJit.so` and patches only its 64-byte `MLV2.TAR` SHA-256 digest into `libJit.so`.

## 3. Running Offline Unicorn Tests
To run the Unicorn emulation test suites (`src/*/test_*_unicorn.py`) with extracted ILCE-7M3 FW 4.04 binaries, set:
```bash
export A7M3_FW_LIB=/path/to/a7m3_extracted_404/usr/lib
export A7M3_AVCAM=/path/to/a7m3_inputs/av-cam.bin
python3 src/mods_control/test_mods_control_unicorn.py
```

## 4. Rebuilding Installers
- **macOS (`.dmg`):**
  ```bash
  bash macos/build_macos_dmg.sh
  ```
- **Windows (`.exe`, cross-compiled from macOS/Linux via `zig cc`):**
  ```bash
  python3 windows/build_windows_exe.py
  ```
- **Android (`.apk`):**
  ```bash
  cd android && python3 prepare_assets.py && ./gradlew assembleDebug
  ```

# Building the mods

How to rebuild the mods of **Final Update v2** (`experimental/final_update_v2/`) from the sources on `main` and
compare them with the published hashes. Tested on macOS (Apple Silicon). All 11 mods below rebuild byte for byte.

## What you need

- **Python 3** with `pyelftools`, `ziglang` (for `ld.lld`), and for the emulator tests also `unicorn` and `capstone`:
  ```bash
  python3 -m pip install pyelftools ziglang unicorn capstone
  ```
- **LLVM clang** from Homebrew (`brew install llvm`; the scripts call `/opt/homebrew/opt/llvm/bin/clang`).
- **Upstream sources** (not in this repository):
  - [AlphaPrism-dev/prism-research](https://github.com/AlphaPrism-dev/prism-research) (formerly
    `ivica00/bionz-x-research`): the MLV2 loader, SMOD toolchain, reference layout and `ModsTabLook` sources.
  - [voxivoid/recipe-lab-sony-pmca](https://github.com/voxivoid/recipe-lab-sony-pmca) for Recipe Lab.
  - [nolan2628/ZVE10-Plugin](https://github.com/nolan2628/ZVE10-Plugin) for Film Sims 3D.
- **Sony firmware 4.04 files** from your own copy of the official update: the build scripts verify every patch
  site against the stock bytes. They are never included in this repository. Expected layout:
  ```
  $A7M3_WORK/emulator/a7m3_inputs/av-cam.bin
  $A7M3_WORK/emulator/a7m3_extracted_404/usr/lib/   (libObj.so, libSysDef.so, ...)
  ```

## Settings

The scripts read these environment variables (defaults in brackets):

| Variable | Points to |
|---|---|
| `A7M3_WORK` [`~/A7M3_WORK`] | Work folder holding `emulator/` (firmware files above). Put this repository at `$A7M3_WORK/mods_menu_custom`. |
| `A7M3_BIONZ` [`~/bionz-x-research`] | Your clone of prism-research |
| `RECIPE_LAB_SRC` [`~/recipe-lab-sony-pmca`] | Your clone of recipe-lab-sony-pmca |
| `A7M3_ZVE10` [`~/ZVE10-Plugin`] | Your clone of ZVE10-Plugin |
| `A7M3_RE_PYTHON` [the Python running the script] | Python with the packages above |

## Build and compare

Each mod builds from its own folder and writes `build/<Name>.mod`:

| Mod | Build |
|---|---|
| `Pro422Advanced.mod` | `src/pro_422_advanced/build_pro_422_advanced.py` |
| `CinemaHUD.mod` | `src/cinema_hud/build_cinema_hud.py` |
| `Face120p.mod` | `src/face_120p/build_face_120p.py` |
| `FilmSims3D.mod` | `src/film_sims_3d/build_film_sims_3d.py` |
| `RecipeLab.mod` | `src/recipe_lab/build_recipe_lab.py` |
| `ArriCurves.mod` | `src/arri_curves/build_arri_curves.py` |
| `MenuTouchFull.mod` | `src/menu_touch_full/build_menu_touch_full.py` |
| `Sixk2430.mod` | `src/sixk_2430/build_sixk_2430.py` |
| `OpenGate7M3.mod` | `src/opengate_7m3/build_opengate_7m3.py` |
| `FalseColor.mod` | `src/false_color/build_false_color.py` |
| `FnTiles.mod` | `src/fn_tiles/build_fn_tiles.py` |

```bash
cd src/fn_tiles && python3 build_fn_tiles.py && shasum -a 256 build/FnTiles.mod
```

Compare with `experimental/final_update_v2/manifest.json`. `ModsTabLook.mod`, `core.bin` and the USB RAM kit
(`template_libJit.so`) are used as built by upstream (sources in prism-research under `tools/native_camera/`).

Note: the Recipe Lab and Film Sims 3D build scripts also copy their result into `components/` (the root pack). Use
`git checkout -- components/` afterwards if you only wanted to compare.

## Android installer

The installer source is in [`android/`](android/). Build with Gradle from that folder:
`gradle assembleDebug -PmodPack=cinema` packages `experimental/final_update_v2` (v0.9.2).

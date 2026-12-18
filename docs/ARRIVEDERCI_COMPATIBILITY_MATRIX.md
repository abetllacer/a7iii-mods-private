# Arrivederci Cinema — Compatibility Matrix, Memory Ownership & Hook Conflict Report

## 1. Unified Color-Engine Ownership Protocol
Volatile lock file: `/tmp_bt/mods/color_engine_owner` (values: `STOCK`, `ARRIVEDERCI`, `FILM_SIMS_3D`, `RECIPE_LAB`, `LEGACY_ARRI`).

| Engine | Shared ISP / Hook Resources | Mutual Exclusion Rule |
|---|---|---|
| **`ArrivederciCinema.mod`** | `libObj.so` `0x06B23F9C` (`EventManager::push+0x14`), `PA 0x04860000..0x04867FFF`, `VTable A/B`, `EC_DIR` | Claims `ARRIVEDERCI`; refuses if foreign owner, modified EC31, foreign VTables, or busy DRAM. Excluded from Cinema Update until physical validation; shipped in isolated pack `experimental/arrivederci_cinema/`. |
| **`FilmSims3D.mod`** | Same `0x06B23F9C`, `0x04860000..0x04867FFF`, `VTable A/B`, `EC_DIR` | **MUTUALLY EXCLUSIVE** with `ArrivederciCinema.mod` (cannot be packed simultaneously in `MLV2.TAR` due to identical hook address `0x06B23F9C`). |
| **`RecipeLab.mod`** | `0x06B23F88` (`push+0x00`), Picture Effect / Creative Style | Excluded from isolated test pack (`experimental/arrivederci_cinema/`). |
| **`ArriCurves.mod`** | Direct in-place patch of `EC Record 31` (`PA 0x03E7D90C`) | **MUTUALLY EXCLUSIVE** — `ArrivederciCinema.mod` fingerprints `PA 0x03E7D90C` and refuses (`AC_ERR_EC31_MOD = 3`) if `ArriCurves.mod` modified it. Candidate for replacement once `ArrivederciCinema.mod` passes physical validation. |

## 2. Isolated Pack (`experimental/arrivederci_cinema/MLV2.TAR`) Hook & Memory Audit
| Mod | Hook Addresses (`libObj.so`) | RTOS / `/dev/mem` Region | Conflict? |
|---|---|---|---|
| `ArrivederciCinema.mod` | `0x06B23F9C` | `0x04860000..0x04867FFF`, `VTable A/B`, `EC_DIR` | None |
| `CinemaHUD.mod` | None (chains `[gfxeng+0x22C]`) | None (Movie GPU only) | None (chains cleanly) |
| `Pro422Advanced.mod` | None | Encoder bitrate/profile rows (`av-cam.bin`) | None (keep OFF during initial Stage 1–5 camera tests) |
| `Face120p.mod` | None | `0x03B2F67E`, `0x03934EEC/F0A/F38` + `libObj`/`libSysDef` | None |
| `Sixk2430.mod` | None | Oversampled HD sensor rows | Mutually exclusive with `Pro422Advanced` (preserved) |
| `MenuTouchFull.mod` | `0x068A6DD8`, `0x068A6EE4` | None | None |
| `NoTvNag.mod` | None | Startup nag flag | None |
| `ModsTabLook.mod` | `0x06AD59FE` | None | None |

## 3. Mode & Feature Compatibility Matrix
| Mode / Feature | Status | Notes |
|---|---|---|
| **Movie Mode — PP8 (S-Log3 / S-Gamut3.Cine)** | **TARGET (UNICORN VERIFIED)** | Primary target; `EC_DIR[63]` carries exact S-Log3 `exps=(3,3,4,4,3,3,3,4,3)`, `tail=(7,31,0,1)` |
| XAVC S 4K 24p/30p & HD 24p/30p/60p/120p (NTSC/PAL) | **PENDING PHYSICAL TEST** | Shares `CC_MonLV` VTable B color path; test 1080p24 & 4K24 first |
| Active Movie Recording preset switching | **BLOCKED BY DESIGN** | Refused via `WrapperSettingUtil::isMovieRecording()` (`AC_ERR_REC_ACTIVE = 29`) |
| Cinema HUD (`postRender` chaining) | **UNICORN VERIFIED** | Both chain on `[gfxeng+0x22C]` without clearing to 0 |
| Still Photography / Picture Effect / Non-PP8 | **RESTRICTED (UNVERIFIED)** | Do not rely on photo mode or non-PP8 Picture Profiles until physically validated |
| Pro 422 Advanced / 6K 24p/30p | **PENDING ISOLATED TEST** | Keep OFF during initial Arrivederci color validation; existing Pro422/6K lockout preserved |

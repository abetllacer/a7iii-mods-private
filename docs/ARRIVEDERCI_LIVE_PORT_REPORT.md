# Arrivederci Cinema — Native 3-Stage ISP Port Report (`ILCE-7M3` FW `4.04`)

**Branch:** `feature/arrivederci-live-a7m3` (branched from `origin/main` `a31fd63`)
**Date:** 2026-12-18
**Target:** Sony A7 III (`ILCE-7M3`), Firmware `4.04` ONLY — 100% RAM-only, volatile SMOD v2 (`ArrivederciCinema.mod`)

## 1. Provenance & Source Hashes
| Source | Revision / SHA-256 | License |
|---|---|---|
| `AlphaPrism-dev/prism-mods` | `55970e44341c8d133397f89eb72f93e4c330f778` | MIT (`LICENSES/MIT-prism-research-ivica00.txt`) |
| `bionz-x-research` (local scratch) | `d2eadce5fa2d592fc949f7bcf894a0a41d196159` | MIT |
| `abetllacer/a7iii-mods-private` (`main`) | `a31fd63` | MIT / GPL-3.0 (upstream notices in `LICENSES/`) |
| `abetllacer/a7iii-mods-private` (`arrivederci-3stage-a7m3`) | `ffa4d00` (`docs/ARRIVEDERCI_3STAGE_RESEARCH.md`) | MIT |
| `av-cam.bin` (local FW `4.04`) | `e1b0f84e8323005a34b43de6dd0083fca712d2c654f0d9716512e0a54631bbe7` | Proprietary Sony FW (never committed) |
| `libObj.so` (local FW `4.04`) | `1117453a969c9dedeb9bf6b006514fd9c2644a79085590a797189df109d64d23` | Proprietary Sony FW (never committed) |
| `viewUnified2.so` (local FW `4.04`) | `f561a1e5fa0d10d55727dd4a10ced97c9613b698a40b489ff9317634485e5129` | Proprietary Sony FW (never committed) |
| **Built `ArrivederciCinema.mod`** | `da5ebef1c2e52efda3526e9450b44b0fd62d8284f57e9ad3515503ccfeeec947` (`23,504 B`, 1 hook, 9 RLC1 relocs) | MIT / GPL-3.0 |
| **Isolated `experimental/arrivederci_cinema/MLV2.TAR`** | `e1fe78740db415b2e737e24bd7e14ca3fa7385a791f4b0aa01d5645d271a3319` (`143,360 B`) | Experimental |
| **Isolated `experimental/arrivederci_cinema/libJit.so`** | `77b22574762d6dc1eb7c84301dcc3e822da9094e260da9296620273aff07d416` (`17,116 B`) | Experimental |

*Note: Full clone of `AlphaPrism-dev/prism-research` (80,963 objects) timed out over the network during this session; all A7 III FW `4.04` addresses, structures, and consumers were independently reverse-engineered and verified directly against the local FW `4.04` binaries.*

## 2. Capability & Feasibility Classification
| Capability | Status | Feasibility | Notes |
|---|---|---|---|
| A7 III FW `4.04` 3-stage ISP pipeline map (`Matrix -> EC Gamma -> 5×9×9 3D LUT`) | **STATIC ANALYSIS VERIFIED** | VERY POSSIBLE | Independently verified in `av-cam.bin` (`0x63D9348A`, `0x63AE8DA8`, `0x63BAD52C`) |
| 100% volatile non-persistent matrix/gamma/LUT substitution (zero `Backup.bin` writes) | **UNICORN VERIFIED** | VERY POSSIBLE | Uses post-`CC_MonLV` output substitution (`coord_out+0x50`, `aux+0xAE`, `EC_DIR[63]`, SHM `0x04860000`) |
| Offline `.cube` parser & 3-stage A7 III fitter (`fit_cube_a7m3.py`) | **UNIT TEST VERIFIED** | VERY POSSIBLE | Supports user-supplied `--phantom-dir` & `--custom-cube`; strict validation + ΔE00 benchmarks |
| Native `ArrivederciCinema.mod` SMOD v2 binary (`23,504 B`, 9 RLC1 relocs) | **BUILT & UNICORN VERIFIED** | VERY POSSIBLE | 4/4 Unicorn suites + 1,000 randomized transitions PASS |
| Zero-blink native GPU bottom carousel UI (`GraphicsEngine::postRender`) | **UNICORN VERIFIED** | VERY POSSIBLE | Cycle-proof chaining; never clears `[gfxeng+0x22c]` to 0 (BLX-to-NULL immune) |
| Unified color-engine ownership (`/tmp_bt/mods/color_engine_owner`) & fail-closed guards | **UNICORN VERIFIED** | VERY POSSIBLE | Refuses foreign owner, modified EC31, foreign VTables, bad EC_DIR, busy DRAM |
| Isolated experimental MLV2 pack (`experimental/arrivederci_cinema/`) | **BUILT** | VERY POSSIBLE | Excludes `FilmSims3D`, `RecipeLab`, `ArriCurves`; 0 hook conflicts |
| Physical camera live-view & recorded MP4 color parity | **UNVERIFIED (PENDING OWNER CAMERA TEST)** | VERY POSSIBLE | Blocked on explicit owner approval & physical camera execution per Section 14 |
| Proprietary Phantom A7sIII G4 `.cube` presets | **BLOCKED (MISSING USER-OWNED LUT FILES)** | VERY POSSIBLE | Not redistributed; default build ships clean-room MIT cinema test presets + MIT ARRI Classic + MIT S-Cinetone |
| Experimental Android APK integration | **UNVERIFIED (GATED ON PHYSICAL CAMERA TEST)** | VERY POSSIBLE | Deferred until physical camera validation passes |
| True native 10-bit sensor/ISP YC processing | **BLOCKED (HARDWARE LIMITATION)** | NOT POSSIBLE WITH CURRENT EVIDENCE | Ruled out in prior 4-way silicon audit (`CXD90045GG` CamAif/VFX/HDMI are 8-bit YC) |

## 3. UI Layout (`GraphicsEngine::postRender` Bottom Cinema Dock)
Rendered synchronously on Sony's UI thread (`640×480` GPU coordinate space, `y = 382..474`, `x = 20..620`):
```
+----------------------------------------------------------------------+
| ARRIVEDERCI CINEMA  3-STAGE ISP                                [ERR] |
|  [ PREV PRESET ]    |  [●] ACTIVE PRESET NAME  |    [ NEXT PRESET ]  |
|                         •  •  ■  •  •  •  •  •                       |
+----------------------------------------------------------------------+
```
- **Controls:** `LEFT`/`RIGHT` (or `UP`/`DOWN`): cycle presets with transactional ping-pong commit; `ENTER`: lock preset & hide dock; `MENU` / `S1` / `PLAY` / `REC`: disarm & pass through. Preset changes are blocked (`AC_ERR_REC_ACTIVE = 29`) during active movie recording.

## 4. Recovery Guide
1. **Normal deactivation:** Open **MENU → MODS → Arrivederci Cinema → OFF** (switches to BYPASS for 120 ms, restores `VTable A/B` + `EC_DIR[0..71]`, wipes 32 KiB RAM, releases ownership).
2. **Full return to stock:** Power OFF, pull battery for **10–15 s**, reinsert. Zero persistent changes exist on flash or `/setting/Backup.bin`.

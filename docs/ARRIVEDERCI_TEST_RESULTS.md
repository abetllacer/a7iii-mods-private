# Arrivederci Cinema — Automated Test Results & Color Accuracy Benchmarks

**Date:** 2026-12-18 | **Branch:** `feature/arrivederci-live-a7m3` | **Binary:** `ArrivederciCinema.mod` (`23,504 B`, SHA-256 `da5ebef1…`)

## 1. Automated Verification Summary (`4/4 PASS` in `1.679 s`)
Command: `../research/tools/re_venv/bin/python src/arrivederci_cinema/test_arrivederci_cinema_unicorn.py`

| Test Suite | Result | Scenarios Verified |
|---|---|---|
| `test_01_cube_parser_validation` | **PASS** | Valid `9×9×9` `.cube` load; rejects NaN/Inf, truncated entries, 1D LUT, oversized `> 65`, invalid `DOMAIN_MIN >= DOMAIN_MAX` |
| `test_02_lifecycle_presets_gpu_and_clean_restore` | **PASS** | First ON, LIRO thunk install (`ac_kit_ok 64864c43`), VTable A/B patch, GPU `postRender` carousel draw (`>50` `fillRect` calls) + pre-existing callback chaining, all 8 preset transitions (`0..7`), recording lockout (`ac_rec_blk`), `ENTER` lock hiding dock, clean OFF restoring exact stock `VTable A/B` + `EC_DIR[0..71]` + 32 KiB zero-wipe + `color_engine_owner = STOCK` + non-null `[gfxeng+0x22C]` (BLX-to-NULL immune) |
| `test_03_fault_injection_fails_closed` | **PASS** | All 6 fail-closed guards verified with zero RTOS writes: foreign owner (`ERR 2`), modified EC Record 31 (`ERR 3`), foreign VTable B (`ERR 4`), bad `EC_DIR[63]` (`ERR 5`), 16-bit busy DRAM word (`ERR 25`), dense 10-bit/word 64-word chunk (`ERR 25`) |
| `test_04_randomized_1000_transitions` | **PASS** | 1,000 randomized preset, key, recording toggle, GPU `postRender`, and ON/OFF transitions; `[gfxeng+0x22C] != 0` invariant held on every step; final clean 32 KiB RAM wipe verified |

## 2. Offline 3-Stage Color Accuracy Benchmarks (Held-Out Validation Set, CIEDE2000 ΔE00)
Generated deterministically by `python3 src/arrivederci_cinema/fit_cube_a7m3.py` (separate training & held-out validation sets; A7 III FW `4.04` stock EC Record 31 knot abscissas + verified `LUT3D_PERM` `7073168e…`):

| Slot | Preset | Gamma-Only Mean ΔE00 | Matrix+Gamma Mean ΔE00 | **3-Stage Mean ΔE00** | 3-Stage p95 ΔE00 | 3-Stage Skin ΔE00 | 3-Stage Neutral ΔE00 |
|---:|---|---:|---:|---:|---:|---:|---:|
| 0 | `STOCK (OFF)` | — | — | 0.000 (exact stock) | — | — | — |
| 1 | `NEUTRAL 709` (MIT) | 5.37 | 5.24 | **4.01** | 16.43 | 2.31 | **0.26** |
| 2 | `COOL CINEMA` (MIT) | 7.68 | 5.39 | **3.95** | 16.83 | **0.72** | **0.57** |
| 3 | `WARM FILM` (MIT) | 6.83 | 6.68 | **4.79** | 19.00 | 2.50 | **0.47** |
| 4 | `TUNGSTEN` (MIT) | 7.59 | 5.96 | **4.55** | 18.31 | 2.24 | **0.58** |
| 5 | `TEAL ORANGE` (MIT) | 7.54 | 6.14 | **4.86** | 19.09 | 1.76 | **0.32** |
| 6 | `ARRI CLASSIC` (MIT) | — | — | Direct upstream MIT tables converted to A7 III 109-`u16` EC + `LUT3D_PERM` | — | — | — |
| 7 | `S-CINETONE` (MIT) | 5.90 | 5.87 | **4.69** | 18.16 | 2.72 | **0.27** |

*Note: High `max ΔE00` (~20–23) occurs solely on extreme out-of-gamut corners of the random S-Log3 validation cube where the `5×9×9` YCbCr grid (405 nodes) has coarse chroma step spacing (32/255). Neutral grayscale (`0.26–0.58 ΔE00`) and skin tones (`0.72–2.72 ΔE00`) are tightly tracked. Arbitrary `.cube` LUTs cannot be reproduced bit-for-bit on a 405-node hardware grid.*

## 3. Emulator Scope & Limitations
- **Unicorn proves:** ARM/Thumb instruction correctness, zero GOT relocations, RLC1 address layout, syscall/file/mmap/pread/pwrite correctness, fail-closed guards, transactional ping-pong SHM publication, GPU `postRender` callback chaining & BLX-to-NULL safety, and exact stock VTable/EC_DIR/RAM restoration.
- **Unicorn & QEMU CANNOT prove:** Real BIONZ X hardware ISP pixel output, live-view vs recorded MP4 color parity, hardware eSRAM 3D LUT DMA timing, thermal behavior, or long-recording stability. Those require explicit owner-approved physical camera validation (`docs/ARRIVEDERCI_PHYSICAL_TEST_PLAN.md`).

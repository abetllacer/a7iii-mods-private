# Arrivederci Cinema — Sony A7 III (`ILCE-7M3` FW `4.04`) Firmware Address & Stock-Byte Map

All addresses below were **independently verified** against the local FW `4.04` firmware binaries (never copied from A6400).

## 1. Firmware Binary Fingerprints
| Binary | Size | Base VA / PA | SHA-256 |
|---|---|---|---|
| `av-cam.bin` | `18,449,784 B` | VA `0x635C6000` / PA `0x035C6000` (`PA = VA - 0x60000000`) | `e1b0f84e8323005a34b43de6dd0083fca712d2c654f0d9716512e0a54631bbe7` |
| `libObj.so` | `19,863,296 B` | PIC ET_DYN (ref VA `0x062C0000`) | `1117453a969c9dedeb9bf6b006514fd9c2644a79085590a797189df109d64d23` |
| `viewUnified2.so` | `10,854,816 B` | PIC ET_DYN | `f561a1e5fa0d10d55727dd4a10ced97c9613b698a40b489ff9317634485e5129` |

## 2. RTOS (`av-cam.bin`) Targets
| Target | VA | PA | File Offset | Size | Expected Stock Bytes / Value | Consumer / Ownership | Status |
|---|---|---|---|---|---|---|---|
| LIRO Header Magic | `0x635C6004` | `0x035C6004` | `0x00000004` | `4 B` | `4F 52 49 4C` (`"ORIL"`) | Bootloader / Read-only fingerprint | STATIC VERIFIED |
| `CC_Cap` VTable A (`A[0..7]`) | `0x64725618` | `0x04725618` | `0x0115F618` | `32 B` | `A[0]=0x63B0D455`, `A[1]=0x63D99B3D`, `A[2]=0x63D99B07`, `A[3]=0x63D99AE9`, `A[4]=0x63D99BBB`, `A[5]=0x63D99A97`, `A[6]=0x63D99A1F`, `A[7]=0x63D999FD` | `0x63B0C868` dispatcher; R/W volatile RAM | STATIC & UNICORN VERIFIED |
| `CC_MonLV` VTable B (`B[0..22]`) | `0x64725638` | `0x04725638` | `0x0115F638` | `92 B` | `B[2]=0x63D9A34F`, `B[3]=0x63D9A2FB`, `B[4]=0x63D9A293`, `B[6]=0x63B0D9DD`, `B[22]=0x63D9A177` (23 states clamped at `0x63B0DFA2`) | `0x63B0DB0A` dispatcher; R/W volatile RAM | STATIC & UNICORN VERIFIED |
| `EC_DIR[0..71]` | `0x647293A0` | `0x047293A0` | `0x011633A0` | `288 B` | `EC_DIR[0]=0x63E7F708`, `EC_DIR[63]=0x63E7D90C` | `0x63BAD52C`, `0x63BAE61C`, `0x63BAE964`; R/W volatile RAM | STATIC & UNICORN VERIFIED |
| EC Record 31 (S-Log3) | `0x63E7D90C` | `0x03E7D90C` | `0x008B790C` | `218 B` (`109×u16`) | First 16 B: `00150021c0294030c035403a403e8041`; `exps=(3,3,4,4,3,3,3,4,3)`; `tail=(7,31,0,1)`; SHA-256 `f0ed2d20…` | Read-only fingerprint (never overwritten in-place; swapped via `EC_DIR[63]`) | STATIC & UNICORN VERIFIED |
| `LUT3D_PERM` (`5×9×9`) | `0x63E6F658` | `0x03E6F658` | `0x008A9658` | `810 B` (`405×u16`) | Bijection of `0..404`; SHA-256 `7073168e…` | `0x63AE8DA8` node encoder; Read-only offline extraction | STATIC VERIFIED |
| Volatile LIRO SHM Window | `0x64860000` | `0x04860000` | N/A (free DRAM) | `16 KiB` | Unused `0xAAAAAAAA` DRAM fill (+ 64 KiB guard `0x04850000..0x04860000`) | Owned by `ArrivederciCinema` when claimed | UNICORN VERIFIED |
| Volatile LIRO CODE Window | `0x64864000` | `0x04864000` | N/A (free DRAM) | `16 KiB` | Unused `0xAAAAAAAA` DRAM fill (+ 64 KiB guard `0x04868000..0x04878000`) | Owned by `ArrivederciCinema` when claimed | UNICORN VERIFIED |

## 3. Linux (`libObj.so` & `viewUnified2.so`) Targets
| Target | Library & Offset | Ref VA (Thumb) | Expected Stock Bytes (16 B) | Ownership / Usage | Status |
|---|---|---|---|---|---|
| `EventManager::push + 0x14` | `libObj.so +0x863F9C` | `0x06B23F9C` | `0128804601d0032836d12046` (12 B) | SMOD v2 hook (key interception) | STATIC & UNICORN VERIFIED |
| `GraphicsEngine::sys_getInstance` | `libObj.so +0x5E1078` | `0x068A1079` | `034b044a7b4480b500af9b58186880bd` | Read-only call (GPU instance) | STATIC & UNICORN VERIFIED |
| `GraphicsEngine::postRender` | `libObj.so +0x5E1426` | `0x068A1427` | `90f83132b0b5054600af9bb1d0f82c32` | Fingerprint + `[this+0x22C]` callback chain | STATIC & UNICORN VERIFIED |
| `ux_get_canvas` | `libObj.so +0x60DFB0` | `0x068CDFB1` | `024880b57844006800af80bddc53ce00` | Read-only call | STATIC & UNICORN VERIFIED |
| `ux_set_scissor` | `libObj.so +0x611FB4` | `0x068D1FB5` | `2de9f04786b004af994604460d469046` | Read-only call | STATIC & UNICORN VERIFIED |
| `ux_begin_scene` / `ux_end_scene` | `libObj.so +0x6120E8` / `+0x61211E` | `0x068D20E9` / `0x068D211F` | `90b583b0…` / `80b500af…` | Read-only call | STATIC & UNICORN VERIFIED |
| `GraphicsContext3DOGL::fillRect` | `libObj.so +0x812344` | `0x06AD2345` | `2de9f04182b00d4602af044690f80414` | Read-only call (carousel rendering) | STATIC & UNICORN VERIFIED |
| `WrapperSettingUtil::isMovieRecording` | `viewUnified2.so +0x2EDDB2` | Thumb `+0x2EDDB3` | `80b5162200af0323bde8804071f60dbb` | Read-only call (recording lockout) | STATIC & UNICORN VERIFIED |

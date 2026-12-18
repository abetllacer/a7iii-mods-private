# Arrivederci Cinema — Persistence Safety Audit (`ILCE-7M3` FW `4.04`)

## 1. Why Upstream A6400 Arrivederci Live Persists on Shutdown
In upstream `AlphaPrism-dev/prism-mods` (`arrivederci_live.c`, ILCE-6400 FW `2.00`), the mod directly overwrites the settings-backed B8 color matrix table (`PA 0x0444B1D4`). Sony's Linux backup service (`libbackup.so`) serializes that settings-backed RAM table into `/setting/Backup.bin` and `/setting/Backup.bak` on normal power-off, causing the modified matrix to survive across power cycles and battery pulls.

## 2. How Our A7 III Port Eliminates All Persistence Risk
`ArrivederciCinema.mod` **NEVER writes to Sony's settings-backed color matrix tables**. Instead, it uses **transient post-`CC_MonLV` output substitution** entirely inside RTOS (`av-cam.bin`) volatile RAM:

| Written Memory Region | Physical Address | Backing Store | Flows to `/setting/Backup.bin`? |
|---|---|---|---|
| LIRO SHM (`zvp_color_shm_t`) | `0x04860000..0x04863FFF` | Unused RTOS DRAM | **NO** — unknown to Linux `libbackup.so` |
| LIRO CODE (`a7m3_color_hook.bin`) | `0x04864000..0x04867FFF` | Unused RTOS DRAM | **NO** |
| `CC_Cap` VTable A / `CC_MonLV` VTable B | `0x04725618` / `0x04725638` | RTOS `.data` (reloaded from flash on boot) | **NO** |
| `EC_DIR[0..71]` | `0x047293A0` | RTOS `.data` (reloaded from flash on boot) | **NO** |
| Transient `coord_out + 0x50` & `aux + 0xAE` | Runtime RTOS heap buffer | Output-only struct computed per frame by `0x63D9348A` | **NO** — `av-cam.bin` contains zero references to `Backup.bin` or `libbackup`; data flow is strictly one-way `im.elf -> param1 -> CC_MonLV -> coord_out -> ISP` |
| `/tmp_bt/mods/{arrivederci_cinema.log,color_engine_owner}` | Linux `tmpfs` (RAM) | Volatile RAM filesystem | **NO** — cleared on every power-off |

## 3. Prohibited Write Audit
Verified by source inspection (`src/arrivederci_cinema/arrivederci_cinema.c`) and Unicorn syscall tracing:
- Writes to `/setting/*`, `Backup.bin`, `Backup.bak`: **0**
- Writes to `/etc/ld.so.preload`, `/system`, `/usr`, bootloader, firmware partitions: **0**
- Writes to Sony settings-backed matrix table or `EC Record 31` (`PA 0x03E7D90C`): **0** (EC Record 31 is read-only fingerprinted; gamma is redirected via `EC_DIR[63]`).

## 4. State Transition Audit
| Event | Expected Result |
|---|---|
| Normal OFF toggle (`MODS → OFF`) | Switches SHM to BYPASS (3-frame stock restore), restores `VTable A/B` & `EC_DIR[0..71]`, zeroes 32 KiB RAM, releases `color_engine_owner = STOCK`. |
| Normal power-off while active (user forgets `STOCK`) | RTOS DRAM and `tmpfs` are lost on power-off; Linux `Backup.bin` only contains untouched stock settings. Next boot is 100% stock. |
| Battery pull / unexpected restart | 100% stock on next boot. |
| Standby / sleep / mode switching | Volatile hooks remain in RAM; selecting `STOCK (OFF)` restores stock `coord_out` + `EC_DIR` within 3 frames. |

**Audit Conclusion:** **STATIC & UNICORN VERIFIED — ZERO PERSISTENCE PATHS.** Physical camera shutdown & cold-boot verification remains required per `docs/ARRIVEDERCI_PHYSICAL_TEST_PLAN.md` before any non-experimental release.

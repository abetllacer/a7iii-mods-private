# FX3 Upgrades (`XavcSI` + `CineCleanNR`) — Paused Handoff (`2026-12-27`)

Status: **Paused at user request (`CineCleanNR` on hold; `fx3_upgrades` experimental pack left intact).**

---

## 1. Current Build & Pack State

- Pack directory: `experimental/fx3_upgrades/` (`14/16` mods = `experimental/final_update_v7/` + `XavcSI.mod` + `CineCleanNR.mod`)
- `MLV2.TAR`: `471040 B`, sha256 `8ea5b830e35d89f180c407f66b7efceee5f583d67e3659f7487bcfb3bbc69a0b`
- `libJit.so`: `17116 B`, sha256 `82df8b13e94dfefce95d2837aeb1fb38035e3566bd8be1e796d8537794810ae0`
- `CineCleanNR.mod` v2 (`src/cine_clean_nr/`):
  - Data-RAM GOT + LIRO tail RAM (`0x04833000`, `0x1000` B shadow `T'` of `0x6470f934..0x6471046b`, `41` GOT slots swapped, zero `.text` writes).
  - Leaves Sony's live `.bss` structs `A` (`0x6433f8e0`, `GOT 0x6475a59c`) and `B` (`0x64341bf8`, `GOT 0x647581cc`) live in GOT so `YNR`, `CnrTap`, `GnrTap`, and knot tables stay populated.
  - Also toggles `DFENR` override byte (`0x64340d14`: `0x20` Smooth / `0x10` Sharp) with clean save/restore.
  - Offline checks passed when built: `test_cine_clean_nr_unicorn.py` (`3/3`), `run_a7m3_ram_test.py --check`.
- `experimental/cinema_update/`, root `MLV2.TAR`, and `experimental/final_update_v7/` remain untouched.

---

## 2. Physical Camera Session `20261227_025813` (`C0158`–`C0167`)

Logs: `experimental/fx3_upgrades/camera_logs/20261227_025813/` (`cine_clean_nr.log`, `mod_loader.log`, `cinema_hud.log`)

### What worked
- Clean apply & clean restore (`ccn_fill_ok 00000004`, `ccn_on 29000100`, `ccn_off 29000200`).
- Zero crashes, and the earlier `v1` `1080p` chroma NR collapse (`stdV=3.04`) is **completely fixed**.

### Recorded clip order (from `mod_loader.log` + `cinema_hud.log`)
No `OFF` clip was recorded during `C0158`–`C0167` (`OFF` was toggled only after `REC #10` / `C0167`):
- `C0158` (`1080p 23.98p`, ISO 6400, PP9): `Clean Smooth` (`mod_cfg 1`) — dark wall `dY=2.87 dU=1.05 dV=1.01`, `immY=0.98`
- `C0159` (`1080p 23.98p`, ISO 25600, PP9): `Clean Smooth` (`mod_cfg 1`) — dark wall `dY=7.34 dU=0.91 dV=2.92`, `immY=1.90 immU=0.18 immV=0.46`
- `C0160` (`1080p 23.98p`, ISO 25600, PP9): `Max Smooth` (`mod_cfg 2`) — dark wall `dY=7.33 dU=0.80 dV=2.97`, `immY=1.86 immU=0.16 immV=0.51`
- `C0161`–`C0162` (`1080p 23.98p`, ISO 6400, PP9): `Max Smooth` — `dY=2.90`/`2.87`, `immY=1.00`/`1.01`
- `C0163` (`1080p 23.98p`, ISO 25600, PP9): `Max Smooth` — dark wall `dY=7.36 dU=0.90 dV=2.79`, `immY=1.84 immU=0.16 immV=0.49`
- `C0164`, `C0167` (`4K 23.98p`, ISO 25600): `Max Smooth` — pixel-level `immY=1.29` vs `1.32`
- `C0165`–`C0166` (`4K 23.98p`, ISO 6400): `Max Smooth` — `dY=2.67`/`2.72`, `immY=1.43`/`1.46`

Visual comparisons saved in artifacts directory:
- `c0158_to_163_1080p_lifted.png`
- `c0164_to_167_4k_lifted.png`
- `c0159_160_163_164_167_wall_5ev.png`

### Measured result
Doubling `gnr2` (`320 → 640`) and pushing `cnr1` (`192 → 240`) / `cnr2..5` (`80 → 112`) between `Clean` (`C0159`) and `Max` (`C0160`/`C0163`) yielded **~0% change in high-ISO noise** (`dY = 7.34` vs `7.33`/`7.36`).

---

## 3. Root Cause Found in `av-cam.bin` (FW 4.04)

1. **`GNR` is gated off by `B[8] = 0` (`CalcGnr case 7`, `0x639a6b32`):**
   - `GnrOut[0]` (`[r4]`) loads `(mov_size == 5) ? B[0x524] : B[8]` (`B = 0x64341bf8`).
   - Stock live RAM dump (`MOV_NR_LIVE_20261210T083204Z_dump/m3og_result.txt`) shows `B[0..8] = [1, 1, 1, 1, 1, 0, 2, 1, 0]`, i.e., `B[8] == 0`.
   - In addition, `CalcGnr` reads ~16 `T` tables (`0x639a69da..0x639a6b22`), many of which (`gnr4..8`, `10..21`) were left at stock while `GnrOut[0]` remained `0`.
2. **`CNR` only handles chroma**, which is already strongly smoothed at ISO 25600 (`immU=0.18`), and stock `cnr1[2]` is already `[0, 16, 48, 224]` near the `255` HW cap (`CnrOut[0x20]` reads `B[0x415] = 0x02`). Visible ISO 25600 grain (`dY=7.34`, `immY=1.90`) is **luma grain**.
3. **Movie Luma `YNR` (`0x639a11e4` → `CalcYnr` `0x6399f8e8` + `0x639a0ab8`) reads `A` (`0x6433f8e0`), not `T'`:**
   - `CalcYnr case 7` (`0x6399fc20`) checks `[A + 0x14b2]` (`0x64340d92`) at `0x6399fc3c`.
   - When `0`, Sony's built-in Q4 scaling helpers (`0x6399e6c8`, `0x6399e748`, `0x6399e7f8`, `0x6399e850`) multiply YNR strengths directly by **`[A + 0x14a0..0x14a6] / 16`** (`0x64340d80..0x64340d86`, `0x10 = 1.0x`, zero `.text` writes).

---

## 4. Exact Next Step If Resumed

1. Read/log live stock values of `A + 0x14a0..0x14b2` (`0x64340d80..0x64340d92`) and `B[8]` / `B[0x524]` inside `CineCleanNR` `on()` so we know whether Sony sets `A + 0x14b2 = 1` or `A + 0x14a0 = 0x10` in Movie mode.
2. Wire `YNR` Q4 multipliers (`[A + 0x14a0..0x14a6]`, `[A + 0x14b2] = 0`) + `B[8] = 1` (with exact save/restore), rebuild `CineCleanNR.mod`, verify in Unicorn, and run one decisive **`OFF` vs `Max` (`1080p` ISO 25600)** camera clip pair.
3. Also note minor doc cleanup if shipping: `experimental/fx3_upgrades/BUILD_INFO.txt` still mentions `43 GOT slots / 0x04830000` from v1 instead of v2's `41 GOT slots / 0x04833000`.

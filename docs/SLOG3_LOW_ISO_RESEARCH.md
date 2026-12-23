# S-Log3 below ISO 800: research notes (started 2026-12-23)

Goal: allow ISO 400–640 in the S-Log3 picture profile on the A7 III (FW 4.04).
Status: **offline research only.** Nothing has been built, patched or tested on the camera.

## What a lower S-Log3 ISO would really do

At ISO 800, S-Log3 already runs the sensor at its lowest gain. ISO 400 would be a
**digital pull**: the picture is darkened after the sensor, so highlights clip about
1 stop earlier. Total dynamic range stays the same (or shrinks). It works like a
built-in ND filter, the same way ISO 50/64 work in normal picture profiles. The False
Color "S-Log3" palette assumes ISO 800 exposure.

## Findings

### 1. Menu side (Linux)

- The ISO menu takes its lowest and highest choices from two settings values,
  IDs **0x1f5** (min) and **0x1f6** (max). This is in `viewUnified2.so`,
  `CmnViewIsoUtil::getIsoMin` @0x2dc325 and `getIsoMax` @0x2dc2d1. If a value is
  missing, the menu falls back to code 0x2a.
- `libObj.so` turns menu ISO codes **0x21..0x4a** (1/3-stop steps) into av-cam's one-byte
  codes **0..41**. It sends them as ISO_SPEED_RATE_MENU_STD_RANGE_MIN/MAX in messages
  0x989e / 0x98a1 (conversion at 0xabcfba / 0xabd232; checked in an emulator).
  Codes 0x274..0x277, 0x3fd..0x3ff and 0x50e..0x513 map to the special codes 32..50.
- **Still open:** what sets the min to ISO 800 when the gamma is S-Log2/3. It could be
  Linux deciding it, or av-cam reporting it back (`libObj` has the log line
  "IsoSpeedRateMin Set Act").

### 2. Camera side (av-cam, RTOS)

- **The digital pull already exists** ("us_ExtendedISOGain", code @0x63bcd14a). It
  accepts exactly three amounts:
  - 0 → multiplier ×1.0 (0x80)
  - 0xaa (2/3 stop) → ×0.63 (0x51)
  - 0x100 (1 stop) → ×0.5 (0x40)

  Any other amount logs an error and falls back to no pull. The multiplier is sent with
  message 0x7316. From S-Log3's 800, these steps are **ISO 500 and ISO 400**. How
  ISO 640 (1/3 stop) would work is unclear.
- **Gamma gain offset.** av-cam keeps a standard gain offset per gamma
  ("ss_AgcStdgOfs", field +0x224). It is copied in at 0x63bbe45a, 0x63bcac58 and
  0x63bcc1e2. At 0x63bba0c0 the gain is reduced by this offset only when the requested
  ISO is above the allowed floor. Otherwise it logs "job_SB_DvCalc IsoCont error" and
  **skips the reduction**, which would probably give a badly wrong brightness. The same
  check exists for the high-res map at 0x63bbbc28. So unlocking the menu alone is very
  likely **not enough**.
- **"EC::CapISO Error : ISO %x MinCap %x"** (check @0x63b933ae) compares ISO against a
  minimum and only logs; it does not clamp.
- The per-gamma exposure-target code in `EC_Ref.cpp` (@0x63bb8c1c) picks different table
  values for gamma 0x1c / 0x1f (S-Log2 / S-Log3) and 0x1d. This sets the target level,
  not the ISO limit.
- Gamma byte: 0x1c = S-Log2, 0x1f = S-Log3 (`[ctx,#0xb18]`).
- av-cam's ISO number tables are at 0x63e45d84 / 0x63e45e44 / 0x63e45f10 / 0x63e45fdc
  (index → ISO value; 10 … 819200).

### 3. Values are only on the camera

The exposure table these checks use is reached through the pointer at 0x64753c28, which
points to 0x643455f8. It is **all zeros in the firmware file**, so Sony fills it at boot
from its adjustment data. The real offsets and floors can only be read on a running
camera.

## Next steps (nothing done yet)

1. **Read-only camera probe** (recommended): read these at fixed addresses, with no
   writes and no scanning, once in a normal profile and once in S-Log3:
   - the exposure table at 0x643455f8
   - the gain offset (+0x224)
   - the menu min/max values (0x1f5 / 0x1f6)

   This shows exactly what changes at the ISO 800 floor.
2. Offline: find the code that sets the ISO menu min for S-Log, and check how the
   extended-pull amount is computed (who writes `[ctx,#0xcc]`).
3. Only then design a patch: lower the menu min, make the IsoCont path use the pull
   instead of erroring, and keep ISO ≥ 800 unchanged. This would need careful
   emulator tests before any camera test.

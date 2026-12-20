# Arri Curves v2: ARRI Classic | S-Cinetone (A7 III FW 4.04, EXPERIMENTAL)

MENU → MODS → **Arri Curves >**: Mod Status OFF/ON, **Curve: ARRI Classic | S-Cinetone** (default ARRI Classic).

Not camera-tested yet. It replaces the shipped `ArriCurves.mod` only in the Open Gate test pack
(`experimental/opengate_update/`, pack a11). The stable Cinema pack and the root production pack are unchanged.

## What it does

The A7 III S-Log3 movie gamma is EC record 31: 96 knots (10-bit code << 6) at PA `0x03E7D90C` in av-cam's
loaded image (E0868). Like the shipped Arri Curves (ivica00 / bionz-x-research "Arrivederci", gamma-only A7 III
build), this mod maps that one `/dev/mem` page and swaps the 96 words. RAM only, no hooks, no threads; a
battery pull returns the camera to stock.

- **ARRI Classic** is byte-identical to the table the shipped mod writes.
- **S-Cinetone** is new (see below).
- Guards: it writes only over a table it recognises (stock, ARRI Classic, the older ARRI table the shipped mod
  also recognised, S-Cinetone). Every write is read back; on a mismatch the previous table is put back.
  OFF writes stock only over one of these tables.
- Changing **Curve** while ON swaps straight to the other curve.

Because it changes the S-Log3 gamma, it only acts on a Picture Profile whose **Gamma is S-Log3**.

## The S-Cinetone curve

Sony publishes no S-Cinetone curve data and the A7 III firmware has none, so this is an approximation built
from what is published (`gen_curves.py`):

| Point | Level | Source |
|---|---|---|
| black | 1.5 % | Sony S-Cinetone whitepaper |
| 18 % grey | 44 % | assumption (between Rec.709's 41 % and the ~45 % implied by the next row) |
| skin (≈1 stop over grey) | ≈60 % | Alister Chapman's S-Cinetone exposure (skin ~63 %) |
| 90 % white card | 80 % | Chapman (white card ~81 %) |
| highlight roll-off | gradual from ~70 % | Sony whitepaper |
| top | 100 % at 460 % reflectance, flat above | Sony whitepaper (dynamic range 460 %); 100 % is our choice (legal range) |

Upstream prism-research also has an analytical "S-Cinetone" (`fit_presets.py` `AnalyticalSCinetoneCube`),
but its tone curve puts black near 23 % and grey near 70 %, so it is not used.

Only the tone curve changes. Colour comes from the Picture Profile's **Color Mode** (S-Cinetone's own colour
science is not in the A7 III). Pro or Movie gives the closest Rec.709 look; S-Gamut3.Cine will look flat in
colour.

Sources: [Sony S-Cinetone whitepaper summary](https://sony-cinematography.com/articles/s-cinetone-whitepaper-version-1/),
[Alister Chapman, exposing S-Cinetone](https://www.xdcam-user.com/2021/03/how-do-you-expose-s-cinetone-with-the-fx6-fx3-a7siii).

## Files

- `gen_curves.py`: writes `arri_curves_tables.h`; checks the stock table against av-cam.bin (unique match) and
  the ARRI tables against the sha-pinned shipped mod.
- `arri_curves.c`, `build_arri_curves.py`: the mod (1972 B, sha `d3382cd1c978c03e…`).
- `test_arri_curves_unicorn.py`: 14 emulator tests running the real mod code on a copy of the av-cam page:
  menu, table proofs, curve shape, ON/OFF/switch for every case, only 192 bytes ever change, unknown content
  never written, read-back failure rolls back, open/map failures, fds closed and page unmapped.

## Log

`/tmp_bt/mods/arrivederci.log`, one line per call: `ac_on|ac_off|ac_cfg 00WWPPRR`.
WW = table wanted, PP = table found (1 stock, 2 ARRI Classic, 3 old ARRI, 4 S-Cinetone, 0 unknown),
RR = result (`77` w written, `61` a already, `78` x unknown content, `72` r rolled back, `52` R rollback failed,
`6f` open failed, `6d` map failed).

## Camera test (pack a11)

1. Pull the battery for 10 s, power on. Movie mode, XAVC S 4K 24p (or any movie format).
2. Pick a Picture Profile and set **Gamma S-Log3**, **Color Mode Pro**. Turn **Gamma Disp. Assist OFF**.
   Record a 5 s stock clip.
3. Load the pack, then unplug USB.
4. MENU → MODS → **Arri Curves >** → Curve **S-Cinetone** → Mod Status **ON**.
5. The live view should now look contrasty like normal video. If it doesn't change, re-select the Picture
   Profile (or switch the dial away from Movie and back): when the camera reloads record 31 is not proven yet.
   Expose normally (not +2 like S-Log3).
6. Record a 10 s clip. Then switch Curve to **ARRI Classic**, re-select the PP, record 5 s.
7. Mod Status **OFF**, re-select the PP: live view should be flat S-Log3 again.
8. Fetch the logs.

Use only one of Arri Curves, Film Sims 3D and Recipe Lab at a time.

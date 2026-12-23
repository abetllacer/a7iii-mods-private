# Final pack v5: complete camera test

About 30 minutes. One log fetch at the end covers everything. Write down **OK** or what you saw at each step.
If the camera restarts or a picture breaks: stop, fetch the logs (step 30) and send them before going on.

You need: tripod, a scene with detail, the camera on NTSC, a card with space.

## A. Load (steps 1–4)

1. **Full Cold Reset:** power OFF, battery out, power switch ON 5 s, OFF, wait 10 s, battery in, power ON.
2. Setup → USB Connection → **Mass Storage**. Plug USB. In the terminal, go to **this** pack's folder first (not an
   older test pack folder), then load:
   ```bash
   cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/final_update_v5
   ```
   ```bash
   sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
   ```
   Type `YES`. The bundle line must show `MLV2.TAR: 409600 B  sha256=03abe2cb…`.
3. Unplug USB. **Press MENU once, then close it.**
4. MENU → MODS tab: all 12 mods are listed.

## B. Fn tiles, False Color, guides, red frame (steps 5–9) — movie mode, Open Gate OFF

5. Press **Fn**: three tiles with their own icons (False Color, Guides, Grid). If one is missing, put Drive Mode,
   Flash Mode and Wireless Flash in MENU → Camera Settings 2 → Function Menu Set.
6. **False Color tile:** step Rec709 → S-Log3 → Atomos → Skin → Off. Each one shows quickly, with the legend bar.
7. **Guides tile:** step through a few (1:1, 9:16, 16:9+9:16, 2.35:1). **Grid tile:** Thirds on, then Off.
8. Guides Off. Record **5 s** (clip 1). While recording the red frame shows.
9. Stop. **The red frame must disappear from the LCD** within a moment.

## C. Open Gate, every mode (steps 10–21) — tripod, same framing for all

10. Photo mode, **Aspect Ratio 3:2**, take **one photo** of the scene (the reference).
11. **XAVC S 4K 24p**, 6K OFF → **Playback** → MODS → Open Gate 3:2 → **ON** → leave Playback.
    Live view on the LCD: full picture, not squashed. Record **5 s** (clip 2).
    From here Open Gate **stays ON**. Change every setting **from Playback**: Playback → MENU → change → close the
    menu → wait 2 s → leave Playback. That is the new auto switch. Never change it in movie mode.
12. Playback → MENU → **XAVC S HD 24p** (6K OFF) → close, wait 2 s → leave → 3:2 picture → record **5 s** (clip 3).
13. Playback → MENU → **HD 30p** → close, wait 2 s → leave → record **5 s** (clip 4).
14. Playback → MENU → **HD 60p** → close, wait 2 s → leave → record **5 s** (clip 5).
15. Playback → MENU → **HD 120p** (Face Track 120p ON or OFF) → close, wait 2 s → leave → clean live view (no half-screen
    glitch) → record **5 s** (clip 6).
16. Still on 120p Open Gate: MODS → Open Gate → **LV Desqueeze Centred**, then **Off**, then back to **Top**. Each
    shows on the LCD (at once if picked from Playback, otherwise at the next Playback press).
    With the **Grid tile on (Thirds)** and Guides **16:9+9:16**: the lines must sit on the 3:2 picture each time
    (Top: from the top edge; Centred: inside the centred picture; Off: on the squeezed 16:9 view). Then Grid and
    Guides Off.
17. Still on 120p Open Gate: Fn → False Color **Rec709** → it shows on the 120p picture. Then False Color Off.
18. **Power-on repair, 120p (photo-mode route):** still on 120p Open Gate, turn the dial to **P** (photo). The photo
    live view must look normal. Power switch **OFF**, wait 5 s, **ON** (the camera starts in P). Press **Playback
    once**, then turn the dial back to **Movie**: normal 120p Open Gate picture, no black strip. Record **5 s**
    (clip 7). **Do not** power OFF/ON while the dial is on Movie with 120p Open Gate ON (see README section 4).
19. Playback → MENU → **HD 60p** → close, wait 2 s → leave (auto switch from 120p). Power switch **OFF** 5 s, **ON** → Playback once
    → half-press → record **5 s** (clip 8). (First camera check of the HD repair.)
19b. **Unsupported setting:** Playback → MENU → **XAVC S 4K 30p** → close, wait 2 s → leave: Sony's normal 16:9
    picture (Open Gate waits, MENU still shows ON). Playback → MENU → **XAVC S 4K 24p** → close, wait 2 s → leave:
    3:2 again. No clip needed.
20. **6K path:** Playback → MENU → MODS → 6K 24p/30p **ON** and Record Setting **HD 24p** → close, wait 2 s → leave →
    3:2 → record **5 s** (clip 9). Then Playback → MENU → 6K 24p/30p **OFF** → close, wait 2 s → leave (Open Gate
    moves to Sony's HD 24p mode).
21. **Open Gate + Pro 422:** Playback → Open Gate **OFF**. Pro 422 Advanced **4K 24p 200M ON** (the way you normally
    do it; if you power OFF/ON, press Playback once after). Set XAVC S 4K 24p → Playback → Open Gate **ON** → record
    **5 s** (clip 10) → Playback → Open Gate **OFF** → Pro 422 Advanced **OFF**.

## D. Open Gate OFF is really off (step 22)

22. XAVC S HD 120p, Open Gate OFF: the movie live view is Sony's normal 16:9 again. Record **5 s** (clip 11).

## E. The other mods (steps 23–29) — Open Gate OFF

23. **Face Track 120p ON** (HD 120p): face tracking works. Then OFF.
24. **Arri Curves → S-Cinetone ON** (4K 24p): record **5 s** (clip 12). Then OFF.
25. **Film Sims 3D:** pick one look, it shows. Then OFF.
26. **Recipe Lab:** load one recipe, it applies. Then OFF.
27. **Full Touch Menu:** touch works in the menus.
28. **6K 24p/30p** alone (HD 24p, Open Gate OFF): record **5 s** (clip 13). Then 6K OFF.
29. Note anything odd: restarts, frozen screen, menu glitches, slow Fn tiles.

## F. Hand-off (steps 30–31)

30. Plug USB (Mass Storage) and fetch the logs, from the same `final_update_v5` folder:
    ```bash
    sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
    ```
31. Then mount the card on the Mac (or leave the camera on USB Mass Storage). I check the logs, the 13 clips and the
    photo.

## What I measure afterwards

| Clip | Mode | Expect |
|---|---|---|
| 1 | normal 4K or HD (whatever was set) | red frame not in the file |
| 2 | Open Gate 4K 24p | 3840 × 2160 tagged 3840 × 2560, full sensor 3:2 |
| 3 / 4 / 5 | Open Gate HD 24p / 30p / 60p | 1920 × 1080 tagged 1920 × 1280, ~3:2, no repeated frames |
| 6 | Open Gate HD 120p | ~97.8 % × 97.7 % of the photo, tagged 1920 × 1280, 119.88 fps |
| 7 / 8 | after power OFF/ON + Playback | no black strip, same framing as 6 / 5 |
| 9 | Open Gate HD 24p via 6K | 3:2, tagged 1920 × 1280 |
| 10 | Open Gate 4K + Pro 422 200M | 4:2:2 10-bit, ~200 Mb/s, 3:2 |
| 11 | HD 120p, Open Gate OFF | Sony's normal 16:9 120p |
| 12 | S-Cinetone | S-Cinetone levels |
| 13 | 6K 24p/30p | 1920 × 1080 24p, sharp |

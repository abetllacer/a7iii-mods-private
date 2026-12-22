# Fn Tiles (EXPERIMENTAL, partly camera-tested)

Sony A7 III (ILCE-7M3) firmware 4.04 only. RAM only: nothing is written to the camera's storage, and pulling the
battery always returns the camera to stock.

## What it does

In **movie mode**, three Fn-menu tiles that Sony greys out in movies become MODS controls, drawn by Sony's own Fn menu
with a title, an icon of the current choice and Sony's option list:

| Sony tile (in movie mode) | Becomes | Options | Controls |
|---|---|---|---|
| Drive Mode | **False Color** | Off / Rec709 / S-Log3 / Atomos / Skin | the False Color mod |
| Flash Mode | **Guides** | Off / 1:1 / 4:5 / 9:16 / 16:9+9:16 / 16:9+4:5 / 16:9+1:1 / 4:3 / 13:9 / 14:9 / 15:9 / 1.66:1 / 1.85:1 / 2.35:1 | Cinema HUD's guide |
| Wireless Flash (a15) | **Grid** | Off / Thirds | Cinema HUD's rule of thirds (shows with any guide) |

- Wireless Flash is not in Sony's default Fn menu: put it in one slot once (MENU → Camera Settings 2 → Function Menu
  Set, e.g. in place of Flash Comp.). In photo mode that slot stays Sony's Wireless Flash.

- In photo mode (and every other mode) both tiles are Sony's, unchanged.
- **a5: no MODS trip needed.** Fn Tiles, False Color and Cinema HUD switch themselves ON when the pack loads (the
  loader's auto-on, at the `--run` step, not at camera power-on). False Color starts on **Off**, Guides on **Off**.
- The MODS menu stays the master switch: a tile is **grey** while its mod (False Color, Cinema HUD) is OFF in MODS.
  A mod you turn OFF stays OFF until the next pack load.
- A choice made on a tile also shows in that mod's MODS submenu, and the other way round.
- False Color "Off" on the tile puts Sony's screen colours back; the mod stays ON in MODS, ready for the next choice.
- The tiles appear wherever Drive Mode, Flash Mode and Wireless Flash sit in your Fn menu (Function Menu Set).

How to choose (a3, camera-verified with a4):
- **Press the centre button** on a tile: it steps to the next option (Off → … → Off). The screen and the tile icon
  follow each press. Sony opens a setting's own screen on a press; our settings have none, so a press steps instead.
- **Turn the front dial** on a tile: Sony's option strip should appear, as for Sony's own tiles (not camera-tested yet).

Icons (64×60 RGBA4444 since a10, drawn by `gen_fn_tiles_data.py`; since a7 in the a6400 style the owner asked for): a white
frame filled with the palette's colour bars over OFF/709/SL3/ATM/SKN (Off shows the 709 bars, since a9), and a 16:9
frame with teal dashed 1:1 / 4:5 / 9:16 crop lines and a centre cross (Off: teal dashed top/bottom lines and the cross). Preview on the normal and the orange (selected) tile:
[fnt_icons_preview.png](fnt_icons_preview.png) (`gen_fn_tiles_data.py --preview out.ppm`).

## How it works (short)

Details and firmware evidence: `docs/FN_MENU_RESEARCH.md`.

- Sony's Fn menu (viewUnified4.so) reads its tiles from a list of setting nodes, and every time the menu opens it calls
  the list's `initSettingNode`. Fn Tiles changes two pointers in Sony's memory:
  1. the Fn list's vtable pointer, to a copy whose `initSettingNode` puts our tile (movie mode) or Sony's tile (other
     modes) into list positions 0 and 18, then runs Sony's own code;
  2. the settings manager's vtable pointer, to a copy that answers get / grey / set / press for our two setting IDs
     (0x7f0, 0x7f1; Sony's own lookup stops at 0x269) and passes every other ID to Sony unchanged.
- Press (a3): the Fn menu's grid press (action 0x11, after a 50 ms timer) asks the manager's `+0x58` whether the
  setting handles the press, then `+0x54` opens its screen. For our IDs, `+0x58` steps the tile through the owning mod
  and calls Sony's own tile redraw (`viewUnified4 +0x199e34`). The redraw runs only when the call returns to that exact
  call site (`+0x19afcf`) and the caller's r4 holds the Fn view (class table `+0x292188`); the call site, the redraw
  code and the class-table GOT word are all checked at ON.
- a4: Sony keeps a separate settings manager in each view library. The Fn menu uses viewUnified4's own copy
  (`+0x2a4e58`, built on first use by `+0xa76a4` and stored in the Fn view at `+0x13c`), not viewUnified2's. Fn Tiles
  points both at the same vtable copy: viewUnified4's at ON if it already exists, otherwise in the root stub at the
  first Fn open (Sony builds it just before calling the root's `initSettingNode`).
- Our tiles, options, texts, vtable copies and stubs live in one permanent 8 KiB page; icons in one permanent mapping
  (about 88 KB). Neither is ever unmapped, so Sony never holds a pointer into freed memory.
- Two hooks in libObj.so: `GEN_Label::setText` (only for our text IDs, block 0x2fe) and the image record lookup (only
  for our icon slots in image block 0x66). Everything else runs Sony's code.
- The tiles reach False Color and Cinema HUD through a mailbox in the shared PRH1 hub page (`cinema_common/fnt_mbox.h`).
  Those two mods publish their tile functions while ON in MODS and remove them before OFF.

## Safety

- Before using anything, Fn Tiles compares Sony's code bytes (`fnt_fw.h`, generated from the firmware) and checks
  Sony's data (Fn list size 82, the Drive Mode / Flash Mode entries and their classes, both vtable pointers).
  Anything unexpected: nothing is written, and the reason and the values it saw go to the log (`fnt_fail`).
- ON writes two or three words (the root, both managers) and reads them back (undoes all if a readback fails). The list entries only change inside
  Sony's own Fn-menu open, on Sony's UI thread.
- OFF puts back every word that is still ours and leaves any word someone else changed. If something can't be put
  back, the page stays marked, and the next ON refuses until an OFF finishes.
- A list entry that holds neither Sony's tile nor ours is never touched.
- If the camera uses Sony's second Fn list (backup setting 0x1070316 = 0x3a), the tiles simply stay Sony's.
- No threads, no file writes except the log `/tmp_bt/mods/fn_tiles.log`, no hardware registers.

## Status

| Part | State |
|---|---|
| Build | `build_fn_tiles.py`: FnTiles.mod a5 (= a4 + auto-on), 13980 B, sha256 `d9255fc1…`, 2 hooks, 21 relocated words |
| Emulator | `test_fn_tiles_unicorn.py`: 18/18 pass (real FW 4.04 libObj, viewUnified2, CautionConfig and viewUnified4 mapped) |
| False Color tile | `test_false_color_unicorn.py` tests 46, 49–54 (64/64 pass); FalseColor.mod v2.12 `00bf3ad3…` |
| Guides tile | `test_cinema_hud_unicorn.py` tests 12–14 (14/14 pass); CinemaHUD.mod `17202c94…` |
| Camera | a1 refused safely; a2 tiles show, press dead; a3 select but no effect; **a4, a5 work** (owner, 2026-12-22); a6 **not tested** |

The emulator can't run Sony's Fn menu screens. Whether the press redraw and the dial strip look right needs the camera.

## Test pack

`experimental/fntiles_update/` (`tools/cinema/build_fntiles_pack.py`): the final build plus Fn Tiles and the two
updated mods. The loader holds at most 12 mods, so **Remove NTSC/PAL Banner is left out of this test pack only**.

## Camera test 1 (the owner runs every step)

1. Pull the battery for 10 s. Power on with the dial on **Movie**. NTSC, **Bluetooth Off**, **USB Mass Storage**.
2. Plug in USB, unmount only Sony DSC Media (`diskutil list external`, `diskutil unmountDisk /dev/diskN`), then run:
   `cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/fntiles_update && sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom`
3. Unplug USB. MENU → MODS: turn **False Color** ON, **Cinema HUD** ON, then **Fn Tiles** ON.
4. Press **Fn**. Where Drive Mode was: a **False Color** tile. Where Flash Mode was: a **Guides** tile.
5. False Color tile → **Atomos**: the screen turns false colour and the tile shows ATM. Then **Off**: normal colours.
6. Guides tile → **9:16**, then **1:1**, then **Off**: the yellow guide follows.
7. MENU → MODS → False Color **OFF**. Press Fn: the False Color tile is grey. Turn False Color ON again.
8. Turn the dial to **P**, press Fn: Sony's Drive Mode and Flash Mode are back and work. Back to **Movie**: our tiles.
9. MENU → MODS → **Fn Tiles OFF**. Press Fn in Movie: Sony's tiles are back.
10. Plug in USB, unmount as in step 2, then run the same command with `--fetch-logs` instead of `--run`.
11. Pull the battery for 10 s.

Take a photo of the Fn menu at step 4 if anything looks wrong (blank tile, wrong text, missing icon).
Stop and pull the battery if the camera freezes, restarts, shows an error, or gets hot.

## Camera test 1 result (2026-12-22, a1, log 20261222_112202)

- `fnt_fail 04000000`: Fn Tiles refused at the Drive Mode check and wrote nothing; the Fn menu stayed Sony's.
  False Color and Cinema HUD ran normally (their logs are clean).
- Cause (static, confirmed): Drive Mode and Flash Mode are subclasses, `CmnViewSettingNodeDriveMode`
  (`CautionConfig +0x952538`) and `CmnViewSettingNodeFlashMode` (`+0x930d28`). They only replace the two
  destructors and `clone()`; the layout is the base class's (the subclass constructor calls the base constructor
  `+0x68338d`: children +4, count +8, properties +0xc). a1 expected the base class table.
- a2: each tile slot checks its own subclass table (and that its `initSettingNode` slot is Sony's), and Sony's copies
  of those items keep their subclass. The Fn list itself is the base class (`viewUnified4` calls the base
  constructor). Refusals now also log the values seen (`fnt_item_vt`, `fnt_item_pr`, `fnt_root_vt`, ...).
- Retest with the same steps (camera test 1) and the rebuilt pack.

## Camera test 2 result (2026-12-22, a2, log 20261222_112934)

- Fn Tiles turned on (`fnt_vu4 28500000`, `fnt_on 04000000`). Owner's report: both tiles show their title and icon,
  but selecting does nothing.
- No `fc_tile` / `hud_tile` line in the logs: no choice ever reached False Color or Cinema HUD. Fn Tiles was not turned
  OFF before the logs were fetched, so its counters (`fnt_stats…`) are missing.
- Cause (static): a centre press on the Fn grid runs action 4 → 50 ms timer 0x13 → action 0x11 (`viewUnified4
  +0x19af8c`), which calls the settings manager's `+0x58(id, 3)`, then `+0x54(id)` to open the setting's own screen.
  Both look the setting up in Sony's table (`viewUnified2 +0x2f2764`); our IDs aren't there, so both return 0 and the
  press is dropped. Key → action map: `viewUnified4 +0x19bd84` (front dial → actions 7/8, rear dial → 9/10).
- a3: the press steps the tile (see "How to choose"). The front-dial path ends in our `setValue` and needs no change if
  Sony's strip builds from our options; the camera test checks it.

## Camera test 3 result (2026-12-22, a3, log 20261222_120447)

- Owner: "I can see the selection now but it doesn't change anything."
- Fn Tiles turned on (`fnt_vu4 28800000`, `fnt_on 0cef2000`). No `fc_tile` / `hud_tile` line: no choice reached
  False Color or Cinema HUD, neither from a press nor from Sony's option strip. Fn Tiles was not turned OFF before the
  fetch, so its counters are missing again.
- Cause (static, confirmed in the firmware): every manager call from the Fn view goes through `view+0x13c`, which
  viewUnified4 fills from its own getter (`+0xa76a4`: a function-local static `CmnViewProcessDataMgr` in viewUnified4's
  `.bss`, R_ARM_RELATIVE GOT words `+0x29d074` / guard `+0x29e778`). viewUnified2 has an identical getter with its own
  instance (`+0xa61c18`), which is the only one a1-a3 patched. So the Fn view asked Sony's unpatched manager for our
  IDs: value 0 (the Off icon), never grey, and set / press dropped. The tiles still drew because their titles and
  icons come from the item itself and the two libObj hooks.
- a4: patches viewUnified4's instance too (see "How it works"); refuses (`fnt_fail 07`) if it holds anything but
  Sony's vptr or "not built yet", and (`fnt_fail 16`) if the getter, the `+0x13c` store or the GOT words differ.

## Camera test 4 result (2026-12-22, a4)

Owner: "its working". Both tiles change False Color and the guides. Three things to fix, all done in a5:
- Fn Tiles, False Color and Cinema HUD had to be turned ON in MODS first. The Fn tiles should be the shortcut.
- False Color was slow and unreliable: sometimes one press, sometimes OFF/ON needed. The log shows why: v2.10
  blocked Sony's UI thread for up to 2 s per change waiting for the LCD, and Sony's display task only applies the
  change while the UI keeps drawing, so the wait itself held it up (`fc_off_stuck`, `fc_app 00020002`).
- Changing guide left a piece of the old guide on screen for a moment: the HUD drew the guide chosen at its last
  50 ms step, and Sony redrew only part of the screen.

## a5 changes (emulator-tested, not camera-tested)

- All three mods carry the loader's auto-on flag: ON as soon as the pack loads.
- False Color v2.11: a pick never waits. It writes the tables, makes one request to Sony and returns; the watcher
  repeats the request every 250 ms (up to 12 times) until the panel's own table registers match the chosen palette
  exactly. Off keeps the mod ON (instant next pick). Sony's full-screen redraw is requested after each pick.
- Cinema HUD: the guide is read at draw time, and a pick requests Sony's full-screen redraw, so the next frame shows
  only the new guide. A Red Frame change in MODS no longer undoes a guide picked on the tile.
- The full-redraw request is Sony's own (libObj `+0x5e1320`, the call `GraphicsEngine::updateResource` makes),
  checked against 32 bytes of FW 4.04 code at ON and never called if they differ.

## Camera test 5 result (2026-12-22, a5, log 20261222_124859)

Owner: "its working but sometimes theres still lag in changing the false color". All three mods came ON at pack load
(4 `auto_on` lines in the loader log). False Color log, about 45 picks: about half were on the LCD 20–130 ms after
the pick with one request; the rest needed 2–4 requests and showed 0.4–3.9 s after the pick. Each extra request
waited 250 ms after Sony took the previous one, plus the next render (the watcher runs only when Sony redraws, at
most every 100 ms). Sony's display task copies a queued request only on frames where its state checks pass (av-cam
`0x63a53fd8`, checks `0x63a5d5b4` / `0x63d7ad36`), so a request can be passed over. Fn Tiles was not turned OFF
before the fetch, so its counters are missing again.

## a6 change: False Color v2.12 (emulator-tested, not camera-tested)

While a pick is not on the LCD yet, the watcher runs at every render (at most every 20 ms) and arms the next request
in the same render it sees Sony took the last one, with no 250 ms wait, up to 30 requests or 4 s per pick. Emulator
replay of the slowest camera case (3 requests passed over, a render every 100 ms): on the LCD after 400 ms instead of
3.9 s. The log now has one line per pick: `fc_shown` = ms since the pick << 16 | requests << 8 | pick.

Camera test 6 = camera test 5 with the a6 pack (same steps).

## Camera test 6 result (2026-12-22, a6, log 20261222_130515)

Owner: "its almost lag less now". All 18 False Color picks were on the LCD 20–225 ms after the press (average
about 85 ms; 1–6 requests each), against up to 3.9 s with a5.

Owner also noticed: right after loading the pack, Fn still shows Sony's Drive Mode and Flash Mode; after opening MENU
once and going back, the tiles are ours. Cause: the loader itself starts lazily. The shim's only entry points are
Sony's MENU hooks in viewUnified2 (set root, refresh, open item); the first set-root loads `core.bin`, and only then
does the core list the mods and switch the auto-on ones ON (`mod_on`/`auto_on` in the loader log). Before the first
MENU, no mod runs at all. Starting the loader at the first Fn press would need a new shim hook in Sony's Fn menu code
and a core that accepts it (`core.bin` cannot be rebuilt safely, HANDOFF.md), so for now: **after loading, press MENU
once and close it**.

## a7 change: colour icons (emulator-tested, not camera-tested)

Owner: "we need to fix or improve the icons of False Color and Guides, it should be colorized just like the a6400
photo". New icons only (same slots, same record format, same code): see the Icons line above. Icon data 6856 B
(was 5408 B); FnTiles.mod 15428 B. Test 15 unpacks all 9 icons in the emulator and compares them pixel by pixel
with the generator. Camera test 7 = camera test 5 with the a7 pack; after loading, press MENU once and close it.

## Camera test 7 result (2026-12-22, a7, log 20261222_134839)

Owner: "check logs. nothing changed". The camera loaded pack a7 (runner pins its digest; FnTiles.mod 15428 B in the
TAR), `fnt_heap 10340001` = icons built, and the tiles worked (False Color picks in the log). Whether Sony draws our
pictures at all is not in the log: the icon counter (`fnt_hooks`) is only written at OFF, which no test reached.
Static check: our icon hook uses the same block test as Mods Tab Look (`db + 2` == block `0x66`), which works on
this camera, and slots `0x22…0xa0` are empty in Sony's table, so a picture on our tiles can only come from us.

a8: logs `fnt_icon` = (slot << 16) | uses, the first time each icon is handed to Sony after ON (at most 9 lines).
Camera test 8 = camera test 7 with the a8 pack, plus a photo of the Fn menu.

## Camera test 8 result (2026-12-22, a8, log 20261222_135453)

Owner: "still the old icon showing 3D and the box icon in the Fn". Six `fnt_icon` lines (slots 0x22, 0x46, 0x25,
0x47, 0x2c, 0x33 = False Color Off/709/SL3/SKN, Guides Off/1:1): Sony looks our pictures up. **Wrong conclusion at
the time:** that "3D" and the box were our grey Off icons. Test 9 photos show they are fixed pictures (see below). `fnt_mgr4 00000000`: the Fn view's manager was not built at ON
and was patched at the first Fn open (a4 path); picks worked.

a9: both Off icons are colourful (as the owner's a6400 photo, where the icon has colour bars while the live view is
normal): False Color Off shows the 709 bars, Guides Off the teal dashed frame lines and the cross. Labels say OFF.

## Camera test 9 result (2026-12-22, a9, log 20261222_135859)

Owner: "no change", with five photos. The False Color tile always shows a small "3D" badge and the Guides tile a
plain white rectangle, whatever the choice (Off / Atomos / Rec709, 4:5 / 1:1); the titles change correctly. The log
shows Sony looking up 8 of our 9 icons, each when its choice is picked. So Sony asks for our pictures but doesn't
show them.

**Cause (static, viewUnified2):** the tile button `PAS_BtnFnMenu` sets its picture in vtable slot `+0x1ac`
(`0x57f426`): it calls `ResourceManager::getImageSize(resid)` and, if the image is wider than `Widget::getWidth()`
or taller than `getHeight()`, returns without setting it, so the tile keeps the layout's default picture ("3D",
box). Sony's own Fn option icons are 70×60 (e.g. Flash Off `image_cmn_43` 0x28b), so the button is at least 70×60;
our records were declared 80 wide (rows padded to 16 px), so they were refused. The `getImageSize` call is the record
lookup our log saw.

## a10 change (emulator-tested, not camera-tested)

- Icons are 64×60: no wider than Sony's 70×60, rows still a multiple of 16 px (Mods Tab Look v3 rule). Same artwork,
  narrower frames ([fnt_icons_preview.png](fnt_icons_preview.png)).
- Diagnostic: after each Fn open or tile press, the next 40 picture lookups are logged once each as
  `fnt_req BBBBIIII` (image block, index), at most 160 lines per ON. If the tiles still keep Sony's pictures, this
  shows what the Fn menu asked for.

## Camera test 10 result (2026-12-22, a10, log 20261222_144137)

Owner: "i think it worked". The log has `fnt_icon` lookups for 8 of the 9 icons (all but Guides 9:16), each at its
pick; 7 False Color picks shown in 22-241 ms; 11 Guides picks. The `fnt_req` window (40 lookups) filled with Sony's
other images (blocks 0x3c, 0x2e, 0x27) before our tiles' lookups; the log is no longer needed and should be removed
before a final build.

## a12 change (emulator-tested, not camera-tested)

- Camera check a11 (2026-12-22, log 20261222_144643): all 9 icons used, 12 False Color picks shown in 20–268 ms,
  11 Guides picks. The owner then asked for combined guides, for normal and Open Gate recording.
- **Guides tile:** 7 choices: Off, 1:1, 4:5, 9:16, **16:9+9:16, 16:9+4:5, 16:9+1:1** (Sony's title text shows the full
  name; the icon shows "+9:16" etc. with cyan 16:9 lines). New icons in free slots `0xd9..0xdb` of
  `image_DSLR_Only_43` block `0x66` (checked: `0xffff` in the 4.04 index at file offset `0x10`).
- **Cinema HUD v3** draws the 16:9 frame in cyan and the crop in yellow. Geometry follows the recorded picture:
  normal video = the 16:9 picture (16:9 frame = the image edge; singles unchanged); Open Gate R726 = crops of the 3:2
  picture squeezed into the same screen area (16:9 = lines at rows 68 / 408, 9:16 = 240 px wide, 4:5 = 341, 1:1 = 427).
- New MODS item **Cinema HUD → Guide Area: Auto / 16:9 video / Open Gate 3:2**. Auto reads two words of Open Gate's
  `fe_rec_0a` rows in av-cam (PA `0x03e0d798` / `0x03e0d7a0`: stock = 16:9, R726 values = Open Gate) once a second,
  read-only: `/dev/mem` O_RDONLY without O_SYNC (the memory type Open Gate writes with), one page PROT_READ, unmapped
  after each read. The MODS menu allows 6 choices per item, so the combined guides are on the Fn tile only.
- Assumption to check on camera: in Open Gate the live view shows the whole 3:2 picture squeezed into the normal
  16:9 screen area (LV desqueeze had no visible effect, so the screen stays squeezed).
- FnTiles.mod `130f909a…` (17960 B), CinemaHUD.mod `2c40a774…`. Pack `experimental/fntiles_update` a12: MLV2.TAR `8ba34ce4…`.

## a15 change: aspect markers and Grid tile (2026-12-22, emulator-tested, not camera-tested)

- **Guides** has 14 choices. After the a12 combos come Sony's aspect markers: 4:3, 13:9, 14:9, 15:9, 1.66:1, 1.85:1,
  2.35:1. Cinema HUD v4 draws them as yellow outlines of that crop of the recorded picture (side lines if narrower than
  16:9, top/bottom lines if wider; in Open Gate, crops of the 3:2 picture). Icons: free slots 0xdc..0xe2.
- **Grid** (new): Sony's Wireless Flash tile (Fn list position 65) in movie mode, Off / Thirds. Cinema HUD draws the
  rule of thirds in 1 px light grey over the recorded picture, under any guide. Icons: free slots 0xe5, 0xe6.
- Sony builds the Wireless Flash item with the plain `CmnViewSettingNode` constructor (CautionConfig .init at
  `0x7bb84c` → PLT `0x674b44` → `_ZN18CmnViewSettingNodeC1…`), so its class table is the base one; ON checks it, its
  property object (`CC +0x9d8f50`) and its list entry like the other two, and refuses on any difference.
  `gen_fn_tiles_data.py` asserts all three items, property objects and list positions against the firmware.
- Icons made by an earlier ON are reused only when their version and size match this build.
- Emulator: Fn Tiles 18/18, Cinema HUD 23/23, False Color 64/64. Page heap 0x1824 of 0x2000.

## Camera test a15 (the owner runs every step)

1. Battery out and in. Camera on, dial on **Movie**, Record Setting XAVC S 4K 24p.
2. Load the pack (from `experimental/fntiles_update`):
   `sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom`
3. Press **MENU** once, then close it.
4. MENU → Camera Settings 2 → **Function Menu Set**: put **Wireless Flash** in one slot (e.g. Flash Comp.). Close MENU.
5. Press **Fn**. Check: Drive Mode slot = False Color, Flash Mode slot = Guides, Wireless Flash slot = **Grid**.
6. Guides tile: press the centre button through all 14 choices. Each marker should show at once, with no leftover of
   the one before. Note any that look wrong.
7. Grid tile: press once (Thirds), then try a few guides with it on. Press again (Off).
8. Turn the dial to a photo mode, press Fn: all three slots are Sony's own tiles.
9. Fetch the logs:
   `sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom`

## a11 change (emulator-tested, not camera-tested)

a10 without the `fnt_req` lookup log: `fn_tiles.c` and the build are the a9 code again; only the 64×60 icons stay from
a10. FnTiles.mod `f7cf634e…` (15744 B). Pack `experimental/fntiles_update` a11: MLV2.TAR `88a1bc33…`.

## Camera test 5 (a5; the owner runs every step)

1. Pull the battery for 10 s. Power on with the dial on **Movie**. NTSC, **Bluetooth Off**, **USB Mass Storage**.
2. Plug in USB, unmount only Sony DSC Media, then run the `--run` command from camera test 1 (same folder).
3. Unplug USB. **Don't open MODS.** Press **Fn**: the False Color and Guides tiles should already work.
4. False Color tile: press the centre button five times (Off → 709 → SL3 → ATM → SKN → Off). Each press should change
   the screen at once, with no OFF/ON needed.
5. Guides tile: press four times (1:1 → 4:5 → 9:16 → Off). No piece of the old guide should stay.
6. Record a few seconds: the red frame shows while recording (Cinema HUD default, Medium).
7. Dial to **P**, press Fn: Sony's Drive Mode and Flash Mode. Back to **Movie**.
8. MENU → MODS → **Fn Tiles OFF** (writes the press counters to the log; don't skip).
9. Plug in USB, unmount, run the same command with `--fetch-logs`.
10. Pull the battery for 10 s.

Log line `fnt_press PPRRSSGG`: PP presses that stepped a tile, RR tile redraws, SS press calls refused (not from the
Fn grid press), GG value reads (capped at 0xff). `fnt_mgr4 00000008` at ON = viewUnified4's manager already built and
patched at ON; `00000000` = patched at the first Fn open (`fnt_mgr4n` counts those).

## Files

| File | What |
|---|---|
| `fn_tiles.c` | ON/OFF, page building, the two hooks |
| `fnt_blob.c`, `fnt_blob.S`, `fnt_blob.ld` | Stubs copied into the permanent page (position-independent) |
| `fnt_page.h` | Permanent page layout |
| `fnt_api.S` | Firmware addresses (reference layout, relocated at load) and the setText trampoline |
| `fnt_fw.h`, `fnt_icons.h` | Generated by `gen_fn_tiles_data.py` (firmware fingerprints, icons); `--check` compares with the firmware |
| `build_fn_tiles.py` | Build (blob, then mod) |
| `test_fn_tiles_unicorn.py` | Emulator tests |
| `../cinema_common/fnt_mbox.h` | Tile mailbox shared with False Color and Cinema HUD |

Credits: the Fn-menu icon approach follows AlphaPrism contributors' Mods Tab Look (image record format). Loader:
ivica00 / AlphaPrism contributors (MLV2).

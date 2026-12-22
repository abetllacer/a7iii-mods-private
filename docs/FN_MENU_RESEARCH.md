# Fn menu: Guides and False Color in place of Flash Mode / Flash Comp (research, 2026-12-21)

Status: **offline research only.** Nothing built, nothing run on the camera.

Goal (from the owner): in the Fn menu, the two tiles that hold **Flash Mode** and **Flash Comp.** become
**Guides** (Cinema HUD social/cine guides: Off, 1:1, 4:5, 9:16, ...) and **False Color** (Off, Rec709,
S-Log3, Atomos, Skin). Pressing a tile opens its options; each tile shows a small icon of the current choice.

## 1. What already exists upstream (AlphaPrism prism-research, `c9acb6d`, 2026-12-17)

| Evidence | What it gives us |
|---|---|
| E0511 / E0512 / E0514 / E0515 (a6400) | How Sony builds every menu and Fn item: `CmnViewSettingNode` = `{vtable, children, count, props}`; props = sorted `{prop_id, type, value}` entries (prop 0 = title text, 1 = icon, 6 = help text, 14 = ProcId, 16/15 = ProcValId). |
| E0522 + `mods/mods_tab_look` (a6400 and `ilce_7m3` targets) | Custom pictures in Sony's own widgets: hook Sony's image lookup so a resource ID returns our raw RGBA4444 image (row width padded to 96 px). Already working on our A7 III as "Mods Tab Look". |
| MLV2 core (`tools/native_camera/mlv2/core.c`) | Custom text in Sony's own widgets: `GEN_Label::setTextDirect` (A7 III `viewUnified2.so` `0x158B48`) after Sony fills the widget. This is how the MODS tab shows our names. |
| `mods/ilce_7m3/color/banner/a7_picker_common.h` + Recipe Lab / Film Sims (A7 III) | A mod-drawn picker (carousel + banner) opened from a key, with key interception in Sony's event push (swallow or rewrite a key). Our copies of Recipe Lab / Film Sims are older and do not have it yet. |
| `docs/viewunified2-map/shards/V1C_menus_fn_settings.json` | Fn-belt classes: `PAS_BtnFnMenu`, `PAS_MenuSelectBeltFn`, and the imports `cmnViewSettingNodeRootFlashMode/FlashComp`. |

No upstream mod changes Fn-menu tiles yet. Nothing in prism-mods either (only a ZV-E10 Fn-menu *touch* mod).

## 2. A7 III FW 4.04 findings (static)

Inputs (`emulator/a7m3_extracted_404/usr/lib`, read-only):
`viewUnified2.so` `f561a1e5…`, `viewUnified4.so` `5dba5a3e…`, `CautionConfig.so` `0b9f2b85…`, `libObj.so` `1117453a…`.

- **Same architecture as the a6400.** `CautionConfig.so` has the Flash nodes and their option tables;
  `viewUnified2.so` has the widgets; the Fn view itself is in `viewUnified4.so`.
- **Fn view:** `ViewFnMenu` (`viewUnified4.so`): `ViewFnMenuToInstance` `0x197ad5`, constructor `0x197504`
  (object `0x398` bytes, vtable at `0x292188`). Fields seen: `+0x148` option belt widget
  (`PAS_MenuSelectBeltFn`), `+0x138` node shown on the belt. Layouts in the same library:
  `LayoutFNMENU_BELT_LCD/EVF` (option belt), `LayoutFN_DownIcons` (tile row), and
  **`LayoutFlashComp_LCD/EVF` - Flash Comp has its own slider screen, not the option belt.**
- **Fn slot item IDs** (`CautionConfig.so` `cmnViewSettingPropertyListFnFunctionCustomFunction{1..12}…`):
  Flash Mode = item **3**, Flash Comp. = item **4** (prop 16), the same for all 12 slots.
- **Flash Mode node:** class `CmnViewSettingNodeFlashMode` (options built at run time by `_getSubNode`);
  root props `cmnViewSettingPropertyListFlashModeRoot` `0x81bdb4`: title `0x0204e4de`, help `0x0204e1c7`,
  **ProcId 10**. Each option: title (prop 0), icon (prop 1, e.g. Flash Off `0x0205c28b`), help (prop 6),
  ProcValId (prop 16).
- **Flash Comp node:** class `CmnViewSettingNodeFlashComp`; root `cmnViewSettingPropertyListFlashCompRoot`
  `0x824a18`: title `0x0204e11a`, **ProcId 11**; options are step positions (`FlashComppos_*`).
- **Fn menu open flag:** `CmnForUseMultipleViewStatus::get/setFnMenuExistenceStatus`
  (`viewUnified2.so` `0x2f3689` / `0x2f3651`); `ViewFnMenu` sets it.
- **Tile widget:** `PAS_BtnFnMenu` (`setWidgetState`, `setFilterAlpha`, special pictures `setImageWb/Cs/Zebra`).
- **Unavailable (grey) items:** `ViewFnMenu` asks `WrapperSettingUtil::isInhOn` and `CmnRecUtil::isInhOn`.
  Flash items are expected to be grey in movie mode - **not checked on this camera yet.**
- **Changing a value:** Flash Mode is set through `WrapperFlashMode::setFlashMode`
  (`viewUnified2.so` `0x40f1e3`); the exact Fn-belt path to it is not traced yet.

## 3. Two ways to build it

### A. Sony's own Fn screens show our options ("native")
Swap, in RAM, what the Flash Mode / Flash Comp nodes return (our titles, our option list), give our options
custom icons (Mods Tab Look method) and texts (`setTextDirect`), catch the value change for ProcId 10/11 so
it goes to our mod instead of the flash, and make the tiles selectable in movie mode.

- Looks fully stock (Sony's animations, dials, touch).
- Most new hooks inside Sony's menu code: node swap, value-change path, grey-out, and Flash Comp's
  slider screen (it is not an option list, so False Color would need it turned into a belt or a different
  tile). Each is a new crash risk in the menu thread, and several still need tracing.

### B. Sony's Fn grid, our own option picker ("overlay")
Keep Sony's Fn grid. While it is open (`getFnMenuExistenceStatus`) and the focused tile is item 3 or 4,
draw our icon on that tile, and catch the centre button / dials (event-push hook, as Recipe Lab's picker
does) to open our own option strip, drawn with the existing GPU hub (`PRH1`) and banner font.
Sony never receives the press, so the flash setting, grey-out and the Flash Comp slider don't matter.

- Reuses pieces that already work on this camera (key interception, GPU drawing, our font).
- Not pixel-identical to Sony's look; needs the tile positions and the focused-tile index (to read from
  `ViewFnMenu`, not traced yet); drawn icons must follow Sony's open/close animation.

## 4. Still unknown (needed for either way)

1. Where `ViewFnMenu` keeps the 12 slot item IDs and the focused tile (B), or the exact belt
   value-change call (A).
2. Whether Flash Mode / Flash Comp are grey in movie mode on this camera (owner can check in 10 s).
3. Tile and belt screen positions on LCD and EVF (from `viewFnMenu.uxc` or a photo).
4. For A: whether replacing a node's children survives Sony rebuilding them (`_getSubNode` runs again).

## 5. Safety

Either way is RAM-only inside `im.elf` (Linux UI), like Recipe Lab and the MODS tab; no `/dev/mem`, no
flash, no Backup.bin writes. The Fn slot assignments themselves are not changed: turning the mod off or
pulling the battery shows Flash Mode / Flash Comp again.

## 6. Native route, traced further (2026-12-21, after the owner's screenshot)

The owner showed a photo of a Fn menu with a **"False Color" title and a custom colour-bar icon in
Sony's own tile**. That look is the native route (A). Static findings that make it possible:

1. **A Fn item is an object Sony only questions.** `CmnViewSettingNode` (`CautionConfig.so`, vtable
   `0x918ec0`, 65 methods) answers: title/icon (`getResidProperty*`), option list (`getSubItemByIndex`,
   `getCountAll`), current option (`getSelectedItem`, node `+0x18`), grey-out (`isItemGrayout`,
   state `+0x24`), select (`setItemSelectedByIndex`). Nodes keep UI state only; they never touch the camera.
2. **Flash Mode builds its options once.** `CmnViewSettingNodeFlashMode` overrides only `clone` and the
   destructor; its constructor calls `_getSubNode` once (children by model, Bkup `0x1070316`). So the
   object's props (`+0x0c`), children (`+0x04`) and count (`+0x08`) can be swapped in RAM and put back.
3. **The Fn menu's item list.** `ViewFnMenu` keeps the all-items node at `+0x130`, the focused slot at
   `+0x14c`, slot item ids at `+0x298 + 8*slot`, and asks `all_items->getSubItemByIndex(item_id)`.
   A `viewUnified2.so` array at `0x8f2cc4` holds exactly that order (1 DriveMode, 2 Bracket,
   **3 FlashMode, 4 FlashComp**, 5 RedEye ...).
4. **One place applies every choice.** `CmnSettingNodeUtil::setValueToModel` (`viewUnified2.so`
   `0x39ad55`) and `ViewFnMenu` (`0x1987ea`) both call the singleton `CmnViewProcessDataMgr`
   (`ViewFnMenu+0x13c`, vtable `0x87f718`): **`+0x44` set(ProcId, ProcValId)**, **`+0x0c` get(ProcId)**.
   The manager routes ProcIds `0..0x269` through a table (`0x72decc`); larger ids return nothing.
5. **Sony special-cases Flash Mode's ProcId 10** in `ViewFnMenu` (`0x19fe24`, flash availability).
   Our items should therefore use **new ProcIds above `0x269`**, which Sony never handles.
6. **Pictures:** Mods Tab Look's A7 III hook (`libObj` index lookup, live `0x06ad59fe`) already serves our
   own raw RGBA4444 images for unused resource indices; the same hook can serve tile and option icons.

### Build plan (native)
1. Our two items in RAM: title, option nodes (text + icon resource ids, ProcValId), new ProcId.
2. ON: copy them into the Flash Mode / Flash Comp objects (props, children, count) and give those two
   objects a method table copy whose grey-out answers "never grey". OFF: write the originals back.
3. Hook the settings manager's get/set (swap its one vtable pointer to a copy): our ProcIds go to the
   Guides / False Color code; every other id goes to Sony unchanged.
4. Icons through the Mods Tab Look lookup.
5. Text: **still open** - either a string-resource hook (not found yet on the A7 III) or writing the
   labels with `GEN_Label::setTextDirect` after Sony fills them.

### Still open for the native route
- The text hook (titles "Guides", "False Color", option names).
- Whether Flash Comp's slider screen is chosen by slot item 4 or by ProcId 11 (if by item 4, the
  False Color tile needs one more patch, or a different slot).
- Icon sizes of the Fn tile and the option belt (from `image_Fn_Menu_43.uxc` records).
- Which screen opens on the centre button for a list item, and that it reads the same node.

## 7. Text hook found (2026-12-21)

**Every Fn label that shows text by ID ends in one function: `GEN_Label::setText(unsigned resid)`,
`libObj.so` file offset `0x10dcc4`** (live `libObj base + 0x10dcc4`; reference base `0x062c0000`).

How each Fn label gets there (static, FW 4.04):
- Fn title (top-left, "Flash Mode"): `ViewFnMenu` keeps two `PAS_LabelCustom` widgets (`+0x220`, `+0x224`,
  set at `viewUnified4 0x19ae4a/0x19ae5a`). It reads the item's title with `node->getResidProperty(0)`
  (vtable `+0x80`) and calls the label's virtual `+0x1b0` (e.g. `0x19b162`, `0x19d038`).
  `PAS_LabelCustom` vtable `0x8d68c8` (`viewUnified2`): `+0x1b0` -> thunk `0x587ab7` -> embedded GEN_Label
  `+0x1bc` -> **`GEN_Label::setText(unsigned)`**; `+0x1ac` -> `GEN_Label::setTextDirect(const char*)`.
- Option names in the Fn belt: `PAS_MenuSelectBeltFn` / belt base (`viewUnified2 0x562c00..0x569800`) call
  `GEN_Label::setText(unsigned)` directly (7 calls) and `GEN_Icon::setImage(unsigned,bool)` (19 calls).
- `PAS_LabelAutoLine` (vtable `0x8d0cc0`) also forwards `+0x1b0` to `GEN_Label::setText(unsigned)`.

What happens inside (`libObj`):
`GEN_Label::setText(resid)` -> `TextSprite::setString(resid)` (`0x5f5310`) -> resource request (`0x5df3e4`)
-> `SystemLookupTable::lookupRecord` (`0x821690`, `0x82160c`: type = `(resid>>24)&3`) -> type 2 ->
`XDBTable` (`0x816630`: block = `(resid>>13)&0x7ff`, index = `resid&0x1fff`) -> record by index
(`0x815a7c`) -> **index lookup `0x8159fe`, the same function Mods Tab Look hooks for its icons.**
So text and pictures share one database; text records' internal format is not decoded yet.

### Chosen text route (does not need the text record format)
Hook `GEN_Label::setText(unsigned)` at `libObj 0x10dcc4`:
- If `resid` is one of our reserved IDs: call `GEN_Label::setTextDirect(label, "False Color")` and return.
  `setTextDirect` is the call the MLV2 core already uses for the MODS tab rows (camera-proven).
- Otherwise: run Sony's original code unchanged.
- Hook site: `0x10dcc4` is 4-byte aligned and its first 8 bytes are `ldr.w r3,[r0,#0x2dc]` and
  `push.w {r4-r8,lr}`: no PC-relative instruction, so a standard 8-byte `ldr.w pc,[pc,#0]` patch fits and the
  trampoline replays those two instructions and resumes at `0x10dccc`.

### Pictures (icons) - one constraint
Mods Tab Look already owns the hook at `libObj 0x8159fe`; two mods cannot patch one address. Our icon
server should sit one level up, at record-by-index `0x815a7c` (`push; add r7; mov r4,r0; bl 0x8159fe`):
the trampoline replays the first three instructions plus the `bl` (as an absolute call), and serves our own
RGBA4444 records (Mods Tab Look's proven format) for our reserved IDs. Still to verify: that images for the
Fn tile and belt reach `0x815a7c` (and no other caller of `0x8159fe`).

### Reserved IDs (to pick in the build)
Type-2 IDs whose block number does not exist in the camera's XDB tables (e.g. blocks near `0x7f8`). Any Sony
code that queries one through the normal lookup just gets "not found". The block count must be read from the
XDB header before choosing.

### Native route status
| Piece | Status |
|---|---|
| Item object (title, icon, options, grey-out, select) | found (section 6) |
| Apply chosen option (settings manager get/set, new ProcIds > `0x269`) | found (section 6) |
| Pictures | method found (Mods Tab Look format); hook site `0x815a7c` to verify |
| Text | **found**: `GEN_Label::setText(unsigned)` hook -> `setTextDirect` |
| Flash Comp slider screen | open |
| Fn tile / belt icon sizes | open |

## 8. Remaining unknowns closed (2026-12-21, static)

### 8.1 Where the Fn items live - swap two list entries, not Sony's objects
- `ViewFnMenu` gets its root at open (`viewUnified4 0x19d4bc`): a **static** `CmnViewSettingNode`, built once by
  the library start-up function `0x1a0815` (in `.init_array`). Root A `0x2a73c0` (82 children, list at
  **`0x2a05ec`**); root B `0x2a7318` (65 children, list at `0x2a074c`) is used only when Bkup `0x1070316 == 0x3a`.
- Each list entry is a pointer (`R_ARM_ABS32`, writable `.data`) to a global item in `CautionConfig.so`
  (`cmnViewSettingNodeRootFlashMode` `0xa73cf4`, `...FlashComp` `0xa7642c`).
- A Fn slot stores a **list position** (`ViewFnMenu+0x298+8*slot`, filled by the switch at `0x19c5xx`):
  Flash Comp = 8, Flash Mode = 18 (`0x12`), Wireless Flash = 65 (`0x41`), empty = 82.
- **Plan:** ON writes our item's address into the list entry (root A `0x2a0634` = position 18; root B `0x2a0794`),
  after checking the old word equals Sony's item address; OFF writes Sony's address back. Sony's own Flash Mode
  object, the main menu and the "Function Menu Set." screen are untouched.

### 8.2 How the current option and grey-out are read - one settings manager
`CmnViewProcessDataMgr` (singleton, vtable `viewUnified2 0x87f718`) forwards by ProcId to an element object
(`CmnViewProcessDataElementNormal` vtable `0x8a2e88`). Fn menu uses:
| Manager | Element method | Used for |
|---|---|---|
| `+0x0c` | `+0x14 getValue(int&)` | current option -> option whose prop 16 matches (`0x197d9c`) -> tile icon = that option's prop 1 (`0x19a964`) |
| `+0x24` | `+0x38 isGrayedOut()` | tile greyed (`0x197f1a`) |
| `+0x2c` | `+0x40 isValueGrayedOut(int)` | option greyed |
| `+0x44` | `+0x58 setValue(int)` | apply choice (`0x1987ea`, `CmnSettingNodeUtil::setValueToModel`) |
The manager's element lookup (`0x2f2764`) returns nothing for ProcIds above `0x269`. **Plan:** swap the singleton's
vtable pointer (one `.bss` word) to a copy whose four entries above answer for our ProcIds and call Sony for all
others. Data-only, put back on OFF.

### 8.3 Flash Comp is hard-wired; Flash Mode is not
Comparisons on the slot position in `ViewFnMenu` (every `ldr [..,#0x298]` followed by `cmp`; see 9.1 for the
corrected scan):
position 8 (Flash Comp) is checked 5 times (`0x19aa14`, `0x19b1da`, `0x19b236`, `0x19b438`, `0x19eed6`) for the
slider screen. **Positions 18 (Flash Mode) and 65 (Wireless Flash) are never checked**; no position-indexed tables.
So: Guides -> Flash Mode tile. For False Color either the **Wireless Flash** tile (root A only; clean), or the
Flash Comp tile plus patches of its 5 slider checks (more risk).

### 8.4 Icons
- Flash option icons are **70x60** (`image_cmn_43.uxc`, block `0x2e`, compressed `0xe0000000`). A raw
  RGBA4444 record must pad rows to a multiple of 16 px (Mods Tab Look v3 rule) -> declared width 80 (a2-a9).
  **Wrong:** the tile button refuses pictures larger than itself (see §16); a10 uses **64×60**.
- **`0x8159fe` has exactly one caller, `0x815a82` inside record-by-index `0x815a7c`** (whole-`.text` BL scan).
  So an icon hook at `0x815a7c` sees every record lookup and coexists with Mods Tab Look (which stays on `0x8159fe`).
- Free icon slots: `image_DSLR_Only_43.uxc` block `0x66` has 558 index slots, **74 free** (`0xffff`):
  `0x12,0x19,0x1a` (Mods Tab Look), then `0x22,0x25,0x2c,0x2d,0x33,0x46,0x47,0x9f,0xa0,0xd9..0xe2,...`.
  Our icon IDs: `0x020cc000 | k`. (Records in a non-existent block never reach the index lookup.)

### 8.5 Text IDs
The block lookup `0x816528` is bounds-checked (`ldrh [table,#2]` = block count) and returns 0 for a missing block.
So our text IDs use a block that does not exist (e.g. `0x02fe00xx`, block `0x7f0`): the `GEN_Label::setText`
hook catches them first, and any other lookup of them fails safely.

### 8.6 Native build - full patch list (all RAM, all reversible)
1. Our item objects in mod memory (node layout + copy of base vtable `CautionConfig 0x918ec0`).
2. Data word(s): Fn root list position 18 (and 65 if used) -> our items.
3. Data word: settings-manager vptr -> our vtable copy.
4. Code hook: `GEN_Label::setText(unsigned)` `libObj 0x10dcc4` (text).
5. Code hook: record-by-index `libObj 0x815a7c` (icons).

## 9. Which tiles can be swapped (2026-12-21, owner asked for 2-3 tiles incl. ones greyed in video)

### 9.1 Corrected position scan
The first scan counted `cmp rX,#0` null-pointer checks as "position 0" (Drive Mode). Rescan that stops when the
loaded register is overwritten, over all of `ViewFnMenu`:

| Position | Item | Real checks |
|---|---|---|
| 2 | Metering Mode | 3 |
| 5 | White Balance | 2 |
| 6 | DRO/Auto HDR | 5 |
| 8 | **Flash Comp** | 5 (`0x19aa14`, `0x19b1da`, `0x19b236`, `0x19b438`, `0x19eed6`): EV number text (`VariantInfoArray`), value scaling, slider steps |
| 9 | Picture Effect | 3 |
| 11 | Face Detect/Smile | 1 |
| 12 | Portrait Framing | 2 |
| 21 | Grid Line | 10 |
| 24 | Peaking Color | 4 |
| 31 | SteadyShot | 2 |
| 33 | Audio Level Display | 1 |
| 35 | Movie Exposure Mode | 1 |
| 52 | Priority Set in AWB | 1 |

All other positions are never compared. Drive Mode's special cases (`0x198de2`, `0x19a850`, `0x19dc9e`,
`0x19ebda`) are keyed on its **ProcId** (`0x28`, `0x111`, `0x1fd`), which our items do not use.

### 9.2 Clean tiles that are photo-only settings (likely greyed in movie mode; confirm on camera)
| Position | Item | Notes |
|---|---|---|
| 0 | Drive Mode | used in photo -> needs the photo/movie proxy (9.3) |
| 18 | Flash Mode | |
| 65 | Wireless Flash | root A only (root B has 65 items) |
| 14 / 16 / 17 | Image Size / Quality / Aspect Ratio | |
| 66 / 67 | File Format / JPEG Quality | root A only |
| 61 / 62 / 45 | Bracket / Self-timer options | |
| 72 / 81 | Smile Shutter / Interval Shooting | root A only |

Flash Comp (8) is **not** clean: our item would get its EV text and slider handling. Excluded.

### 9.3 Keep Sony's tile in photo mode (proxy item)
Our item can forward every method to Sony's original item when the camera is not in movie mode, so photo mode
shows Sony's tile (e.g. Drive Mode) and movie mode shows ours. Sony's own test:
`WrapperSettingUtil::isMovieMode` (`viewUnified2 0x2eec15`) = `getExposureMode()` in `0x1b..0x26`;
`getExposureMode` (`0x2ee16d`) reads the dial through `CmnViewBigModelUtil::getRecViewFromDial(false)`
(singleton) and a model-info query. Same family as `isMovieRecording`, which Open Gate / Pro 422 / HUD already
call with `(0,0)` after a 16-byte fingerprint. **To verify before use:** that `getExposureMode(NULL, ...)` never
dereferences its view argument on every branch (emulator), and that the view never compares a child's
`getSuperItem()` with the slot's item (proxy in photo mode hands out Sony's children).

## 10. Owner decision and build plan (2026-12-21)

Owner picked: **Flash Mode (18) -> Guides**, **Drive Mode (0) -> False Color**, **Wireless Flash (65) -> spare**.
All three are ours in movie mode and Sony's in photo mode (proxy, 9.3). Static checks, this pass:

### 10.1 Sony's movie-mode test is safe to call without a view
`isMovieMode` -> `getExposureMode(view, x)` (`0x2ee16d`). Every use of the two arguments only passes them on to
`0x2edf1c`, `0x2edf90`, `0x2edfb0`, `0x2edfd0`, `0x2ee000`, `0x2ee020`, `0x2ee040`, `0x2ee060`, `0x2ee110`; each of
those ignores them and reads only `CmnViewBigModelUtil::getRecViewFromDial(false)` or
`BackupManager::Bkup_Read` / `Bkup_Read_Setting_Attr` (read-only). So `isMovieMode(0, 0)` is safe, like the
`isMovieRecording(0, 0)` call Open Gate / Pro 422 / HUD already make. Still guard it with a 16-byte fingerprint.

### 10.2 Photo-mode pass-through
Node calls that walk *up* the tree (`getSuperItem`, vtable `+0x1c`): ViewFnMenu has none on nodes (its one `+0x1c`
call at `0x19b48e` is on the settings manager). The settings helper `CmnSettingNodeUtil::initSettingNodeData`
(`viewUnified2 0x399871`) walks a chosen option up to its top item, which in photo mode is Sony's real item, which
works as stock. Nothing found compares a node with the list entry. Confirm in the emulator at build time.
Fallback if the proxy fails: our tile in both modes, greyed in photo (Drive Mode stays on the control wheel's
left button).

### 10.3 How a tile controls False Color and Cinema HUD
- Our `core.bin` (10,684 B, `MLCR` v2) has **no** `MlUiApi` (`UI01`) control panel. Upstream's newer core does
  (`get_mod` / `toggle_mod` / `set_sub_val`), but HANDOFF.md records that core.bin cannot be rebuilt safely.
- Use our own **PRH1 hub page** instead: one permanent 4 KiB page, found from `[GraphicsEngine+0x22c]`, never
  unmapped or zeroed by the loader. Bytes `0x00..0x5b` are used (magic, prev_cb, 8 slots, dispatcher). Proposed
  mailbox at hub `+0x100`:
  `{u32 magic "FNT1"; u8 fc_req; u8 fc_shown; u8 fc_alive; u8 guides_req; u8 guides_shown; u8 hud_alive; ...}`.
  False Color and Cinema HUD set `*_alive` on ON and clear it on OFF, and read `*_req` in their existing
  postRender tick. The Fn tile writes `*_req` and shows `*_shown`.
- MODS stays the master switch. Mod OFF in MODS = tile greyed (Sony's own grey look). Mod ON = the tile picks:
  False Color Off / Rec709 / S-Log3 / Atomos / Skin; Guides Off / 1:1 / 4:5 / 9:16.

### 10.4 New mod `FnTiles.mod` (RAM-only, all reversible)
1. Permanent page (like PRH1) holding our three items, vtable copies and small forwarding thunks, so Sony never
   keeps a pointer into mod memory that the loader reloads or zeros on OFF/ON.
2. Root A list words at positions 0 / 18 / 65 and root B at 0 / 18 (B has no 65). Write only if the old word is
   Sony's item, read back, and restore only if the word is still ours.
3. Settings manager singleton vptr -> our copy; answers our ProcIds (> `0x269`), passes everything else on.
4. Hook `GEN_Label::setText` (`libObj 0x10dcc4`, 8 bytes, no PC-relative code) for our text IDs (block `0x7f0`).
5. Hook `0x815a7c` (icon record by index) for our icon IDs in free slots of `image_DSLR_Only_43` block `0x66`
   (not `0x12` / `0x19` / `0x1a`, used by Mods Tab Look). 70x60 RGBA4444, rows padded to 80 px (a2-a9; refused by the tile, §16; a10: 64x60).
6. False Color and Cinema HUD: a small mailbox read/write each. No change to their drawing.
Hook clash check: shipped mods hook `0x6b23f88`, `0x6b23f9c`, `0x68a6dd8`, `0x68a6ee4`, `0x6ad59fe`; ours would be
`0x063cdcc4` and `0x06ad5a7c`, no overlap.

## 11. As built: FnTiles a1 (2026-12-22, emulator-tested, not camera-tested)

Further static findings changed the design from 10.4:
- **viewUnified4 is loaded on demand** by Sony's view manager (`libObj 0x867890`, `dlopen(name, RTLD_NOW|RTLD_GLOBAL)`,
  view->library table in viewUnified2 `0x2e1438+`) and never unloaded (the only nearby `dlclose`, `0x8678de`, drops a
  duplicate handle). It is not in im.elf's DT_NEEDED nor in the reference layout. FnTiles makes the same `dlopen`
  call (which loads it or pins it) and finds its base from `dlsym("ViewFnMenuToInstance") - 0x197ad5`.
- **The root's `initSettingNode` (vtable +0x08) runs at every Fn open** (`viewUnified4 0x19d96c`: getter, then
  `root->vt[+8](root, 0, 0)`). Sony's `initSettingNode` (`CautionConfig 0x6830aa`) replaces a child that already has
  another parent with its copy (vtable +0xe4) **in the child array**, so list words can become Sony's heap copies.
- So no proxy item: the root's vtable pointer goes to a copy whose `initSettingNode` slot swaps list words 0 and 18
  per mode (ours in movie mode, Sony's node otherwise), tracks Sony's copies (same vtable + same property object),
  skips any foreign word, then calls Sony's `initSettingNode`. Wireless Flash (65) is not used yet; root B is not
  patched (tiles stay Sony's if the camera uses it).
- `getValue(procId, int &out)`: ViewFnMenu sets `out = -1` and reads a full word; Sony's element getValue
  (`0x43442b`) stores a full int. Ours does the same.
- Tile <-> mod link: the mailbox at hub `+0x100` holds function pointers (`get`, `set`) per tile instead of request
  bytes, because every caller (MODS menu, Fn menu) runs on Sony's UI thread: `set` runs the mod's own ON / OFF /
  option code directly. `get == 0` = mod OFF in MODS = grey tile.
- Loader limit: core.c `V2_MAX_MODS` = 12; the final build already has 12, so the test pack leaves one out.

- **Correction after camera test 1 (a1):** the Drive Mode and Flash Mode items are not base-class nodes. Their classes
  are `CmnViewSettingNodeDriveMode` (vtable `CautionConfig 0x952538`) and `CmnViewSettingNodeFlashMode`
  (`0x930d28`), which override only `D1`, `D0` and `clone` (`+0xe4`); fields are the base class's. a1 refused
  (`fnt_fail 04`), writing nothing. a2 checks each slot's own class.

## 12. Press and dial paths (2026-12-22, static, after camera test 2: tiles show, press does nothing)

All `viewUnified4` offsets (FW 4.04).

- Key → action map: ViewFnMenu UserMain `0x19bd84` turns event IDs into UserAction numbers (jump table `0x1a06b8`):
  events 1-4 → actions 0-3 (cursor), 5 → 4 (centre; 0xb = caution if `0x19bcdc(0)` objects), 8 / 0xa → 7 / 8
  (front dial), 0xb / 0xc → 9 / 0xa (rear dial), 0x13 → 0x11. The key-check helper `0x19bcdc(view, n)` picks one of
  several caution checks per key class.
- Grid state is `view+0x360 == 1`; the option strip is 2 (one level) or 3 (two levels).
- Centre press on the grid: action 4 (`0x19feb4`) with state 1 schedules timer 0x13 (50 ms) → event 0x13 → action
  0x11 (`0x19af8c`): `r4 = view`; procId = `view[0x158 + 4*slot]` (prop 14 of the tile, filled by `0x19f6b4`); if
  procId 0x26 → opens `@V0D3`; else `mgr->+0x58(procId, 3)` and, if 0, `mgr->+0x54(procId)`. In `viewUnified2`
  (`CmnViewProcessDataMgr`, class table `0x87f718`): `+0x58` = `0x2f27b4`, `+0x54` = `0x2f27cc`; both look the setting
  up with `0x2f2764(mgr, procId)` and call its object's `+0x6c(arg)` / `+0x68()`; an unknown ID returns 0. So the press
  on our tile was dropped. Fix (a3): our `+0x58` steps the tile and calls the tile redraw `0x199e34(view)` (Sony's own,
  also reached from action 0x13 and `0x199ebe`), guarded by the return address `0x19afcf` and the view's class table
  (`0x292188`, GOT word `0x29e370`, R_ARM_RELATIVE).
- Front dial on the grid: actions 7 / 8 (`0x19e14c`): state → 2, strip ID 0, `setDispState(strip, 1)`,
  `reqScroll(dir, 0, 1)`; special cases only for tile positions 9, 0xb, 0x4f, 0x18, 0x27. Apply after the dial stops:
  timers → action 0x0f (`0x19afe4`): `opt = item->getSubItemBySRNum(strip->getCurrentItemMenuID1(0))`, skips a greyed
  option, then `mgr->setValue(prop14(item), prop16(opt))` at `0x19b2d0` → our `+0x44`. Nothing in this path is keyed
  to Sony's own IDs; whether Sony's strip (`PAS_MenuSelectBeltFn`, a `GEN_GridList` filled on request) shows our
  options is for the camera.
- `PAS_MenuSelectBeltFn::hasOptions` (`viewUnified2 0x568fe6`) = the node given to `updateWidget` has a selected child
  that itself has children: it only gates the rear dial (two-level settings such as Drive Mode's Hi/Mid/Lo).

## 13. One settings manager per view library (2026-12-22, after camera test 3: tiles select, nothing changes)

- `viewUnified4 +0xa76a4` returns `[GOT +0x29d074]` = `+0x2a4e58` (`.bss`), built on first call with
  `CmnViewProcessDataMgr::C1` (`viewUnified2 +0x2f2739`, vptr = `_ZTV21CmnViewProcessDataMgr` + 8) under the guard at
  `+0x2a4e54`. Both GOT words are R_ARM_RELATIVE: the instance is viewUnified4's own, not interposed.
- `viewUnified2 +0x161950` (the getter a1-a3 used, `+0xa61c18`) has the same code: each library has its own instance.
- ViewFnMenu open (`viewUnified4 0x19d94a`): `view+0x13c = getter()`, then `0x19d96c` root getter and
  `root->initSettingNode`. Every Fn manager call (`0x19afc2` press, `0x19fa28` strip confirm `+0x44`, value / grey
  reads for the tile icons) goes through `view+0x13c`. a4 patches that instance as well.

Source, tests and camera steps: `src/fn_tiles/README.md`.

## 14. Speed and default ON (2026-12-22, after camera test 4: a4 works but slow; static + emulator)

- **Loader auto-on** (`core.c`, `SMOD_V2_FLAG_AUTO_ON`): the first rescan that lists a mod file with flag 8 switches
  it ON (`ml_log("auto_on", …)`). That rescan runs right after the pack loads and on each MENU open. A mod the owner
  turns OFF stays "known" and is not switched ON again until the next pack load. a5 sets the flag on FnTiles,
  FalseColor and CinemaHUD. It is pack-load time, not camera power-on: there is still no boot persistence.
- **Why False Color was slow** (v2.10, log `fc_off_stuck`, `fc_app 00020002`, `fc_wake 01010100`): av-cam's VPH
  commit (`0x63a53028`) queues the block and wakes the display task (`set_flg(10,1)`) only in some states; the task
  (`0x63a8209c`) sits in its frame loop (`0x63a82164`) once both ready words are 1. v2.10 slept on Sony's UI thread up
  to 3 × 700 ms per change waiting for the LCD; the apply did not land during the sleep. Working hypothesis: the VPH
  frame loop advances with UI/OSD presents, so blocking the UI thread delays the very apply we wait for. v2.11 never
  sleeps on a pick.
- **Exact check of what the LCD shows**: the panel's table registers (`0xF3445400 + c*0x50`, 17 words, two 11-bit
  entries per word) equal the active mode's RAM tables on the LCD (LV Probe run 2). v2.11 compares them read-only to
  know the chosen palette (not just "some false colour") is on screen.
- **Sony's full-redraw request**: libObj `+0x5e1320` (no symbol; called from `GraphicsEngine::updateResource`
  `0x5e1b67` and two other places): `getInstance()`, `addFullScreen(gfxeng+0x74)`, then `gfxeng[0x224] = 1`.
  32-byte fingerprint `98b500af…98bd`. Called only on the UI thread outside a render (tile / MODS callbacks).
- **Render rate**: Cinema HUD's `hud_pr` counters show about 1.4–2 renders/s in idle movie standby, about 10/s while
  the user moves through menus. So the HUD's postRender-driven state can lag a pick by a frame; v2.x HUD now reads
  the guide at draw time.

## 15. Why a request is passed over (2026-12-22, after camera test 5; static)

- Commit `0x63a53028` (called by `0x63728c74` when the commit-again flag `0x64653192` is set; the wrapper skips while
  its state word is 0..3, 0xd, 0xf or 0xff): if `0x63a5d838()` (a word) is 0 it queues the whole 0x4a4-byte pending
  block (message `0x6605d9`) and clears the pending flags (`0x63d7992c`); otherwise the block stays pending.
- The VPH frame iteration `0x63d7f9d8` (run on event-flag 10 bits 0x3 / 0x100) calls `0x63a548a0` → apply step
  `0x63a53fd8`. That step memcpys the latched block into its apply context (0xcb8 bytes) only when
  `0x63a5d5b4(1)` or `0x63d7ad36(1)` returns 1 (both read VPH state words), then applies each flagged change
  (`+0xc20` monitor LUT → `0x63a7f290` programs the panel tables).
- So a queued request is used only on a frame where those state checks pass; a later block without our flag can
  replace it first. Camera test 5 matches: about half the picks needed 2–4 requests. v2.12 keeps a request armed at
  every render until the panel registers show the pick.
- A redraw request from inside postRender does not survive: libObj's per-frame render `0x5e8490` renders, then
  `0x829b26` advances to the next buffer's dirty entry and clears it, and clears `gfxeng+0x232`. So the watcher
  cannot make Sony render more often; it can only act at the renders Sony makes.

## 16. Why the tiles kept Sony's pictures (a9 photos), and the a10 fix

- Photos (test 9): the False Color tile always shows a "3D" badge and the Guides tile a white rectangle, whatever the
  choice; titles follow the choice. The a9 log has `fnt_icon` lookups for 8 of our 9 icons, each at its pick.
- The Fn view (`viewUnified4`) never sets an ordinary tile's picture itself: per tile it only marks the option whose
  prop 16 equals the current value (`0x199d3e` -> `setItemSelected`, vtable `+0xb8`). The tile widget is
  `PAS_BtnFnMenu` (`viewUnified2`, vtable `0x8d50e0`, children: `GEN_Button` `+0x1c0`, `GEN_Icon` `+0x580` / `+0x7a0`,
  17 `PAS_Icon`).
- Its picture setter, vtable slot **`+0x1ac` = `0x57f426`**: `w = this->getWidth()` (`+0x24`), `h = this->getHeight()`
  (`+0x28`), `ResourceManager::getImageSize(resid, &iw, &ih)`; **if `iw > w` or `ih > h` it returns without setting
  the image**; otherwise `GEN_Icon(+0x580)::setImage(resid, false)`. Our 80-wide records were refused; the tile kept
  the picture from the layout data.
- Sony's own Fn option icons are 70×60 (`image_cmn_43.uxc`: Flash Off `0x28b`, Autoflash `0x28c`, Wireless `0x290`,
  drive modes `0x104`, `0x11d`, `0xafe`; 1278 records of that size), so the button is at least 70×60.
- Prop 20 (`(20, 1, n)` on Sony's Flash/Drive options, absent on ours) is read only by the option belts
  (`PAS_MenuSelectBeltBaseFn`, `PAS_MenuSelectBeltBaseZako`) and `PAS_DialSelect`, not by the tile.
- a10: icons 64×60 (≤ 70×60, rows a multiple of 16 px). Not camera-tested. a10 also logs the next 40 picture lookups
  after each Fn open / press (`fnt_req`).
- Camera test 10 (a10): the tiles show our icons (owner); log has lookups for 8 of 9 icons at their picks.
  a11 removes the `fnt_req` diagnostic again.


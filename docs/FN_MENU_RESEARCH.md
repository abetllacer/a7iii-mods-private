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

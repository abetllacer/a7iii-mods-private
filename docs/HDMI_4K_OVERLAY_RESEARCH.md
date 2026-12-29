# HDMI info overlay + face box over HDMI during internal 4K (research, 2026-12-24)

> **Parked (owner, 2026-12-24):** "save it for now". Repo issue #13 ("HDMI 4K Info+Face: shooting info and face
> tracking on an external monitor in XAVC S 4K (camera-tested, source included)") covers this feature; it has not
> been reviewed here yet. Nothing was built. To resume: review issue #13's source against the findings below
> (OSD layout switch, face AF block), then build a guarded test kit on top of final_update_v6.


Owner's goal (2026-12-24): while recording **XAVC S 4K internally**, the HDMI output shows Sony's **full info
overlay** and **face detection with the tracking box**. Private research; nothing built yet.

## Stock A7 III limits (Sony help guide, ILCE-7M3)

- HDMI Info. Display: "When this product is connected to a 4K-compatible TV, [Off] is selected automatically."
  (helpguide.sony.net/ilc/1720/v1/en/contents/TP0001629777.html)
- Same page: with File Format XAVC S 4K and an HDMI device connected, movie shooting shows no image on the
  camera's monitor.
- 4K Output Sel.: Memory Card+HDMI records and outputs at once; HDMI Only (24p/30p/25p) sets HDMI Info. Display to
  Off temporarily. With File Format XAVC S 4K and HDMI connected, **Face/Eye Prty in AF, Face Prty in Mlti Mtr and
  Center Lock-on AF are not available** (helpguide.sony.net/ilc/1720/v1/en/contents/TP0001661928.html).

So stock: 4K + HDMI = no face detection at all, and no info overlay with a 4K sink.

## The goal, from another user's patched camera (owner, 2026-12-24)

The photo the owner sent is **another user's patched camera**, not the owner's stock A7 III (my first reading was
wrong). It shows on a FEELWORLD monitor over HDMI (1080p signal): XAVC S 4K 24p recording (`REC 0:18`), Sony's full
icon set laid over a **full-frame 16:9 picture**, and a white face box with Face/Eye `AF ON`.

Owner: on a stock A7 III the HDMI view with icons is usually **3:2 or 4:3** (the picture in a smaller box with the
icons around it, like the camera's 4:3 LCD layout); the goal is the 16:9 full-frame picture with the icons over it,
plus face detection in 4K 24p with HDMI connected (stock greys Face/Eye Prty in AF out with 4K + HDMI).

Not known yet: what the owner's own A7 III sends today (photos of the stock HDMI view in movie 4K 24p and HD), and
which camera model the other user patched (a model with a 16:9 rear screen would have a 16:9 HDMI layout natively).

## Screen layouts (viewUnified2.so 4.04, offline)

- Movie live-view layouts (`LG_viewmovierecpatch`, 36 typeinfo names) come in two sets only: the LCD set
  (`ST_MOVR_INFO_ON_LR`, `ST_MOVR_INFO_OFF_LR`, `ST_MOVR_HISTOGRAM_LR`, `ST_MOVR_LEVEL_LR`, `ST_MOVR_NML`, …) and the
  viewfinder set (`ST_MOVR_EVF_*`). Names like `Layout_43_5w_Rec_…` say 4:3. No HDMI / TV / 16:9 movie layout
  exists, so the HDMI view with icons reuses a 4:3 layout (fits the owner's "3:2 or 4:3").
- HDMI routing class: `CmnViewHdmiLcdEvfController` (which screen gets the UI); setting elements
  `CmnViewProcessDataElementCustomHdmiInfoDisplay`, `…HDMIResolution`, `…HDMI4kOutput`, `…HdmiOutputSwitch`,
  `…SetupCtrlForHDMI`. Not traced yet.
- The other user's photo shows two card-slot icons (`1`, `2`), so it's a dual-slot body (A7 III / A7R III / A9 class),
  not a single-slot 16:9-screen body.

## Firmware leads (libObj.so 4.04, offline)

- Exclusion-parameter name switch at libObj +0xb1ca9c (emulated for ids 0..0xffff; 301 names). Face-related:
  - `0xc0a1 PARAMID_RECOGNITION_FACTOR_IN_4K`, values `VALUEID_RECOGNITION_FACTOR_4K`, `_4K_MOVIE`,
    `_4K_MOVIE_BODYREC`, `_4K_MOVIE_BODYREC_PROXY`, `_4K_MOVIE_BODYREC_RSRC_RELEASE`;
  - `0xc0a0 PARAMID_4K_MOVIE_BODYREC_RECOGNITION_RSRC`;
  - `0xc0e7 PARAMID_EXC_FACE_RECOGNITION_RESTRICTION`, values `..._MOVIE`, `..._MOVIE_PROXY`, `..._MOVIE_PROXY_4K`;
  - `0xc07f INTERNAL_FACE_DETECTION_MODE`, `0xc13f FACE_DETECTION_REGARDLESS_OF_MENU_MODE`.
  No HDMI-specific exclusion parameter in that list: the HDMI case likely goes through the resource manager
  (`RSRC_EVENT 0xc0c9`, `RSRC_ACSR_ID 0xc0ca`; ObjDisplay accessors `ACSRID_DISPLAY_EE_HDMI_STATE`,
  `ACSRID_DISPLAY_HDMI_OUTPUTTING`) and the `..._RSRC_RELEASE` recognition factor. Not traced yet.
- HDMI settings in CautionConfig.so: `HdmiInfoDisplay` On/Off nodes, `SetupHDMI4kOutputSelect` (MemCard_Hdmi,
  Hdmi_24P/25P/30P, _Super35). ObjDisplay logs `PRM_APP_HDMI_RESO_QFHD`, `PARAMID_HDMI_OUTPUT_SWITCH
  [switchMode, panelDispMode]`.
- Template: Face Track 120p (`src/face_120p`) unlocked face detection in HFR with the same three layers: libSysDef
  `DefInh::sm_refTbl` inhibit bits (menu), libObj `CamUser::ExcBase` forced-OFF exclusions (0xc09e handlers), and
  5 av-cam sites (face processing request). The 4K + HDMI case probably needs the same three layers, plus whatever
  the resource manager releases when HDMI is outputting.

## HDMI overlay layout: Sony's own switch (libObj.so 4.04, offline, 2026-12-24)

The boxed HDMI view is chosen on the Linux side, by a value Sony's renderer sends to its display framework (VDF).
No hardware register is involved.

- **The command:** `OBJRENDERER::ExecCommandVdfSetOsdLayout` (around libObj +0x2b8434; log `VDF OSD Layout Param:
  ...type[0x%x]...`, sent with `OsalSndMsg => VDF OSD Layout Cmd`). It sends one field, `type`, and skips the send
  when the stored value (param `0x116e`) already matches.
- **How `type` is chosen** (+0x2b85c6..0x2b8616):
  - message param `0x1732` true → `type 0`;
  - otherwise `type = 1` if `L_PRM_PANEL_ASPECT == 0`, else `0`;
  - backup setting `0x29007c` (non-zero, with panel aspect 0) can force `type 1`.
- **Param `0x1732` = `BKID_RENDERER_HD_LINEOUT_OSD_LAYOUT_FULL`** (backup id `0x290065`, read with
  `AvbbcBackup::Read1Byte`). Three senders turn the byte into the flag and send message `0x3200/0x272f`:

  | Sender | Where | When | Flag |
  |---|---|---|---|
  | A | +0x29c05a (`ldrb.w r3,[r7,#0x137]`) | `SequencePinNotify` (YC OUT pin notify) | bit0 → 1; bit1 → 0; bit2 → 0; else 1 |
  | B | +0x29cdb4 (`ldrb r3,[r7,#0x17]`) | "Send App Msg" helper | same as A |
  | C | +0x2a010c (`ldrb r5,[r7,#0x17]`) | `PARAMID_OBJMSG_RELAY`, message `0x1003 == 0x1017` | bit0 → 1; bit1 → 0; else 1 |

- **Reading:** the A7 III shows the boxed view, so its byte most likely has bit1 (or bit2) set, giving `type 1`.
  Sony's firmware has the "full" path built in (`HD_LINEOUT_OSD_LAYOUT_FULL`), used when the byte is 0 or bit0.
  This value is in Sony's settings store, so it is read on the camera (our read-only `bkset_probe` method), never
  written: no `Backup.bin` change.
- **Patch candidate (RAM, libObj code, restored on OFF):** force the flag to 1 at the three senders
  (`movs rX,#1`, plus a `nop` at A), so the renderer sends `type 0`. Sony sends the command on HDMI pin
  notify, so the mod must be ON before HDMI is connected (or HDMI is re-plugged).
- **Not known offline:** whether `type 0` also moves the video to full 16:9 (the video placement has its own
  YUV layout path, `PinYuvLayoutCalculator`, `BKID_RENDERER_YUV_LAYOUT_TYPE 0x29007c` in ObjDisplay), and how the
  4:3 UI is placed on a 16:9 OSD. Only the camera can show that.

## Face AF block in 4K + HDMI (offline, 2026-12-24)

- Face/Eye Prty in AF is DefInh feature `0x798`; its inhibit row lists 78 factor ids (`0x939..0x136c`). None of them
  is set by libObj with a constant (602 `ChangeInhFactorStatus` calls scanned; 517 with constants, 181 ids): the
  factors come from elsewhere (table-driven calls, another library, or the camera core).
- The 4K exclusion handlers for `0xc0a1` sit at libObj +0xb50b8c / +0xb50cba / +0xb50e38 (plus +0xa200a4,
  +0xb3febe, +0xb4944e, +0xb495b8, +0xb495e6); `0xc0e7` at +0x9fd3ce, +0x9fd3f4, +0x9fd468, +0xaf083a, +0xb1ab74.
  Not decoded yet.
- **Offline answer: not enough to write a safe unlock.** The first camera session should log, read-only, which
  inhibit factors and exclusion values are active with HDMI connected in 4K, the same way Face Track 120p was found.

## Review of issue #13's mod, Hdmi4K8.mod (2026-12-24, offline)

The owner downloaded `hdmi_4k_info_face.zip` (issue #13, by klauckter, GPL-3.0; zip sha256 `ba3cdd73…`). Inspected
from disk as data, nothing from it run:
- 6 files (COPYING = standard GPL-3.0 text, README.md, build.py, hdmi4k.c, tested_sites.json, Hdmi4K8.mod).
- **Hdmi4K8.mod is byte-identical to our own rebuild of hdmi4k.c** with our zig + mod_v2.ld + pack_mod_v2 (their
  build.py not used): sha256 `ed858759…`, 1728 B, 0 hooks, 0 submenu items. So the binary is exactly the reviewed code.
- hdmi4k.c uses only open/read/write/close, mprotect and cacheflush; reads /proc/self/maps to find the two libraries;
  checks all 118 bytes of the 3 sites (all stock or all patched, else changes nothing); writes only those sites; flushes
  the I-cache; logs to /tmp_bt/mods/hdmi4k8.log. Stock bytes match our 4.04 viewUnified2 `f561a1e5…` and libObj `1117453a…`.
- **Site 1, viewUnified2 `enterConcurrentHdmiMode(bool)` +0x2d2b3c (76 B):** the stock code computes the value it
  passes to +0x2d1444 through a small struct (+0x2838e6, +0x40e924, +0x40e5c6): it is `(0x1070b63 == 1) && !(0x1070a47
  == 1)`. The patch computes the same value inline to make room, then changes only one branch: with argument false,
  stock always sends param `0x12006010` = 0 (+0x2d1a0c); patched sends 1 (+0x2d196c) when +0x46be64 is true (backup
  `0x1070087` == 9 and `0x1070ca0` == 4, their "XAVC S 4K") and backup `0x1070ee6` reads 0 (their "4K Output Sel.
  normal"), else 0 as before.
- **Site 2, +0x2d2b8a (4 B):** face frame destination: `bl +0x2d19bc` (param `0x36f` = 3) -> `bl +0x2d1a5c` (= 7).
- Both new values are Sony's own: `exitConcurrentHdmiMode` (+0x2d2a88, Sony's normal state) sends `0x12006010` = 1
  and `0x36f` = 7; `enterConcurrentHdmiUsbMode` sends 1 and 3. So in 4K the patch keeps Sony's normal state.
- **Site 3, libObj +0xb49448 (2 B):** in the exclusion-rule table, `cmp r2, r1` (r1 = 0x23da) -> `cmp r1, #0`, so the
  rule "value 0x23da with `0xc0a1` RECOGNITION_FACTOR_IN_4K" never matches. Both branch targets (+0xc3c63c, +0xc3c642)
  are `movs r5,#0` (no restriction), so nothing else changes. This is the 4K face block our notes listed near
  +0xb4944e but had not decoded.
- No address overlap with our 12 mods (Face Track 120p patches other libObj/libSysDef sites and RTOS bytes).
- Differences from our own rules: leaves the code pages RWX after writing (Face Track 120p sets them back to R-X);
  on a readback mismatch it logs `hdmi8_readback` but does not roll back. Patches live code, so switch it only with
  HDMI unplugged and not recording.
- Their known limits (4:3 info area, face frame slightly beside the face) fit the boxed OSD layout above: if the
  overlay is 4:3 over 16:9 video, face coordinates mapped into the 4:3 box land off the face. The Sony "full" layout
  switch (`HD_LINEOUT_OSD_LAYOUT_FULL`, senders A/B/C) is the candidate improvement; camera only.

## h12: HDMI 4K Info+Face inside Cinema HUD (2026-12-24, offline; test pack hud_hdmi4k)

Owner chose to put issue #13's feature into Cinema HUD ("Into Cinema HUD"), because the packs are at the 12-mod limit.
New menu item **MODS → Cinema HUD → HDMI 4K Info+Face** (Off | On, default Off). Code: `src/cinema_hud/cinema_hdmi.inc.h`
(GPL-3.0 header, credit klauckter / issue #13); the three site addresses are in `hud_hdmi_api` (trampoline, relocated by
the loader); the stock and patched bytes are the ones in `tested_sites.json`, checked against our 4.04 libs.

Same three patches with the same bytes as Hdmi4K8.mod. Added on top:
- all 118 bytes checked first: all stock → write; all patched and ours → nothing to do; all patched and not ours →
  logged (`hud_hdmi_other`) and never restored; anything else → nothing written (`hud_hdmi_bad`);
- every page made writable before the first write; a refusal puts the opened pages back to R-X and writes nothing
  (`hud_hdmi_mprot`);
- only halfwords that differ are written, then cacheflush per site; readback of all 118 bytes; a mismatch writes the
  previous bytes back (`hud_hdmi_rollback got<<8|back`);
- pages back to R-X afterwards (the original leaves them RWX);
- the item's Off, or Cinema HUD OFF, puts Sony's bytes back (`hud_hdmi_off 00000015`); On at Cinema HUD ON applies again.

Emulator: 89 Cinema HUD tests pass, 7 new ones (test_60–66: menu item and relocations, only the 40 patched halfwords
change, restore, fail closed, someone else's patch, mprotect refused, readback rollback). While writing them the
emulator showed the byte table must be 4-byte aligned (`uint32_t len`, `aligned(4)`) so every halfword load is aligned;
fixed. A Unicorn write hook on those pages broke Thumb IT blocks in the emulator only, so the tests compare page
snapshots instead.

CinemaHUD.mod h12 `d307ef5b…` (40416 B, 121 relocations, 7 menu items). Test pack `experimental/hud_hdmi4k`
(MLV2.TAR `964c0775…` = hud_meter with only Cinema HUD changed). **Not camera-tested in Cinema HUD.** Camera steps in its
README: stock first, then On, then Exposure Info + Sony Info: Hide on HDMI, then Off back to stock.

## Open questions

1. Is the info overlay missing at 2160p HDMI output only (display hardware / OSD plane), and does it work with
   HDMI Resolution 1080p while recording 4K internally? (stock baseline test)
2. Which of the three layers blocks face detection when HDMI is connected in 4K, and does the face engine still get
   its input picture in that mode (the LCD goes dark with 4K + HDMI)?
3. No unknown hardware register writes: if the 2160p overlay is a display-hardware limit, the route is 1080p HDMI
   output with the overlay while the card records 4K.

## Owner's HDMI photos and "keep the camera screen on" (2026-12-24 evening)

**Owner's setup:** a Desview monitor, XAVC S HD 24p, MENU → Setup → HDMI Settings: HDMI Resolution 1080p,
24p/60p Output 60p, **HDMI Info. Display On**, TC Output On, REC Control On, CTRL FOR HDMI On. The camera was running
a Cinema HUD pack with Exposure Info On and a Sony Info: Hide style (the top-bar audio meter only draws with Hide, so
most likely `hud_audio`, h14). No logs.

**What the photos show:**
- **Our Cinema HUD drawing reaches the HDMI monitor.** On the monitor: our top bar (`HD 24P`, `STBY 0:00:00`, our
  audio meter, `PP8`, battery `41%`) and our short strip (`1/125 · F2.8 · ISO 10000 · +2.0 · 4100K`). This is the
  micro line that `cinema_expo.inc.h` draws when there is little room under the picture. This answers the open
  question in `FOCUS_FRAME_COLOR_RESEARCH.md` ("Our own UI on HDMI"): with HDMI Info. Display On, our drawing goes
  to the monitor.
- **Sony Info: Hide does not reach the HDMI screen.** Sony's histogram, its audio meter (bottom right) and the focus
  frame still show on the monitor. HDMI uses its own layouts, and our hide walks only the LCD/EVF widget trees.
- **The camera screen is black.** This is Sony's normal behaviour. Sony's help guide for HDMI Info. Display says that
  with On "nothing is displayed on the camera's monitor". With Off, the camera screen keeps the picture and the info,
  and the monitor gets a clean picture.

**Owner's goal:** in 1080p with HDMI Info. Display On, keep the picture (and our UI) on the camera screen too.

**Offline so far (libObj.so 4.04):**
- ObjDisplay keeps the display output as a 3-bit value read from parameter `0x2003`: bit 0 = Panel (camera screen),
  bit 1 = EVF, bit 2 = LINE (HDMI). It sets one flag per output: object `+0x55` Panel, `+0x56` EVF, `+0x57` Line
  (code at `+0xd15bf8..+0xd15c72`; log strings `[ObjDisplay]PARAMID_DISP_OUT [%x] Panel [%x]  Evf [%x] Line [%x]`).
- So Sony's display code is built to have more than one output on. It is **not** shown yet that the camera screen can
  get the picture and the UI layer while HDMI also has the UI layer. With Info Off the chip already drives the camera
  screen (picture + UI) and HDMI (clean picture) at the same time, so two video outputs are not the problem. The open
  question is the UI layer.
- Not found yet: which code picks "LINE only" when HDMI Info. Display is On. Parameter id `0x2003` appears at 247
  places in libObj, so it needs a targeted trace (from the HDMI Info. Display setting, or from the OSD panel-out
  commands `MSGID_OSD_PANELOUT_CMD` and `ExecCommandVdfDispSetPanelOut`).
- viewUnified2's `CmnViewDisplayDeviceControl::enter/exitConcurrentHdmiMode` (where issue #13's first patch sits)
  send model/DISPLAY parameter `0x12006010` (0 or 1) and the @M00B face-frame target `0x36f` (3 or 7). They look
  like the 4K "card + HDMI" path, not the HD Info On path.

**Workaround today, no mod:** HDMI Info. Display **Off**. The camera screen keeps the picture, Sony's info and our
Cinema HUD, and the monitor shows a clean picture (its own tools still work).

### Keep digging: where the camera screen gets switched off (2026-12-24 evening, offline)

**Dead end: `BKID_DISPLAY_POWER_SAVING_HDMI_LINEOUT_PANEL_ON`** (backup id `0x2a0006`, read at libObj `+0xcf07e8`
with `AvbbcBackup::Read1Byte`). Despite the name, this is the auto power-off logic ("upm_power_save_reload"). With the
flag 0 and HDMI plugged (VideoOutType 4/5, "Now Plug : HDMI") it sets power-save parameter `0x1068` = 0, otherwise 1.
It does not switch the screen.

**Dead end: `VBB::AVADJCTRL::SeqProcOsdPaneloutMode`** (`MSGID_OSD_PANELOUT_CMD ON/OFF`, libObj `+0x43124c`). This is
an adjustment-mode message (`0x3a50/0x3001`, param `0x2002`), not the live-view path.

**The screen on/off command:** ObjDisplay `ExecCommandProcVdfDispSetPanelOut` (`+0xcd5480..`) sends VDF a "set panel
out" message with three on/off fields: `panel`, `evf`, `projector`. ObjDisplay keeps the screen states in parameters
`0x1036` (panel state) and `0x1037` (EVF state). `ExecCommandSetPanelEvfSwitch` (`+0xd07f84`) accepts only Panel (1)
or EVF (2) for `PARAMID_DISP_OUT`. HDMI (LINE, 4) is handled by the line-out side.

**Best lead: the display device exclusion table** (libObj `+0xcbb7ac`, called by `GetResourceExclusion01`):
- Sony looks up an exclusion type for the camera screen and for the EVF. The lookup key is the screen's own hardware
  id: panel = backup `BKID_PNL_CTRL_000` (`0x5f0007`) + `BKID_PNL_CTRL_01C` (`0x5f0023`); EVF = `BKID_EVF_CTRL_000`
  (`0x600000`) + `BKID_EVF_CTRL_01C`.
- The table is in backup data: size `0x2a0023` (at most 14 entries), one type byte per entry in `0x2a0024`,
  per-entry pair counts in `0x2a0026, 28, 2a, 2c, 2e, 30, 32, 34, 3c, 43, 4f, 51, 54, 56` and records (device byte +
  up to 17 id pairs) in `0x2a0025, 27, 29, 2b, 2d, 2f, 31, 33, 3b, 42, 4e, 50, 53, 55`. The whole step runs only when
  backup flag `0x2a0003` (or `0x2a0040`) is non-zero.
- Types: 0 `EXCLUSION_LINE_NO_RESO`, 1 `EXCLUSION_LINE_D2D4_RESO`, 2 `EXCLUSION_LINE_ALL_RESO`. With the panel on
  (state `0x1036` set) and the EVF off, type 1 → resource exclusion code 9 and type 2 → code 10; the same for the EVF.
  ObjDisplay's `SequenceResourceExclusionCmd` (`+0xd15600..`) then pauses an output (its Panel / EVF / Line flags at
  `+0x55/+0x56/+0x57`).
- So Sony has a per-screen-hardware rule for "this screen and HDMI line out can't run together (at some resolutions /
  at all)". Which way it acts on the A7 III, and whether the A7 III's panel has an entry at all, depends on the
  backup values. **They are not in the firmware files** (camera backup memory only).
- How this fits with HDMI Info. Display Off (camera screen and HDMI both on) is not settled offline.

**Next step that settles it: a read-only Cinema HUD probe.** Read the backup ids above with Sony's own read function
(the same `Bkup_Read` route h14 already uses, with a large zeroed buffer). Also log the HDMI connection and the screen
state, with HDMI plugged / unplugged and Info On / Off. Nothing is written. **Never write backup values:** they are
the camera's persistent settings (the `Backup.bin` rule).

**Probe built (owner: "Build the probe", 2026-12-24): test pack `experimental/hud_dispprobe`** (MLV2.TAR `05af1397…`)
= hud_audio with Cinema HUD h15 (`17a46e89…`, `build_cinema_hud.py --dprobe`, source `src/cinema_hud/cinema_dprobe.inc.h`;
the normal build stays `1077b651…` byte for byte). Read-only. 3 s after ON it reads the backup ids above with Sony's own
`Backup_get_datasize` + `Backup_read` (the pair inside libBizFw `AvbbcBackup::Read1Byte` / `ReadMultiByte`), through
libObj's PLT stubs (+0x102cf4 / +0x1058f0), only when the size fits 40 bytes, and only up to the table's own size.
Then it logs `model/DISPLAY` groups 0–79, ids `0x12006000..0x1200605f` (every model/DISPLAY id viewUnified2 uses lies
there) when new, changed or gone, with ms since ON. 11 parts fingerprinted (stubs, ObjDisplay's id arrays at
+0x12ef15c / +0x12ef194 in .data, the literals, the model name), else no reads. 113 emulator tests (8 probe). Camera
steps in the pack README: no HDMI → HDMI with Info Off → Info On (+ 5 s recording) → Info Off → unplugged.

**Probe camera run 1 (hud_dispprobe, 2026-12-24):** stock behaviour confirmed (Info On: camera screen off; Info Off:
back on). The camera screen's hardware IDs are **0x10 / 0x02**, the viewfinder's 0x04 / 0x02; Sony's rule is enabled
(0x2a0003 = 1). The table has **14 entries**: the size is backup id **0x2a0024** and the type bytes are **0x2a0023**
(both swapped in my offline notes above and in h15; Sony's lookup: Read1Byte(0x2a0024) at +0xcbb804, ReadMultiByte
(0x2a0023) at +0xcbb826). Types `01 01 02 01 01 01 01 02 01 01 01 01 01 01`. Entry 0 = camera screen with IDs
(4,1)/(5,1), type 1: not ours. Entries 1-13 unread because of the swap. model/DISPLAY group 6 id 7 is Sony's line-out
type (getLineOutType +0x3f329c), which `enterConcurrentHdmiMode` tests == 4 (+0x2d125c): 4 most of the run, 0 for
8.8 s (55.7-64.5 s) and from the USB fetch on. Details in `experimental/hud_dispprobe/README.md`. Fixed probe h15b
(`edcf5bde…`, 2 s time marks) = test pack `experimental/hud_dispprobe_b` (MLV2 `c0f8b357…`), not camera-tested.

**Probe camera run 2 (hud_dispprobe_b, 2026-12-24): the resource table has no entry for this camera screen** (0x10,
0x02): Sony's lookup returns "no match" = HDMI never excludes it. Only the viewfinder (0x04, 0x02) has a rule (entry 6,
type 1). Line-out type (group 6 id 7) = 4 when HDMI is connected; group 0x20 id 0x0b = camera screen on (1) / off (0)
followed Info On / Off. **The screen-off is Sony's view policy:** viewUnified4 +0xfd3ac reads Bkup 0x01070a47 (very
likely HDMI Info. Display) and with HDMI connected calls `enterConcurrentHdmiMode(false)` (Info Off) or
`exitConcurrentHdmiMode()` (Info On); these send requestModelExecute("model/DISPLAY", 0x13, {0x12006010: 0 / 1}) and
("@M00B", 0x78, {0x36f: 3 / 7}). Full table, timings and addresses: `experimental/hud_dispprobe_b/README.md`.
Next idea (not built): with HDMI connected and Info On, send Sony's own request {0x12006010: 0} and see whether the
camera screen comes back while the monitor keeps Sony's info.

**Keep Screen test built (h16, 2026-12-24), not camera-tested.** Test build `build_cinema_hud.py --dscreen` = h15b
probe + `cinema_dscreen.inc.h`; test pack `experimental/hud_keepscreen` (MLV2 `24dbd1db…`, CinemaHUD `9b617fe7…`).
Menu: HDMI 4K Info+Face gets a third value, Keep Screen (test build only). With line-out type 4, Bkup 0x01070a47 == 1
and Bkup 0x01070b63 == 1 (Sony's +0x2d193c / +0x2d190c: whole 32-bit word == 1) and the screen value (group 0x20 id
0x1200600b) 0 for 2 s, it calls Sony's own viewUnified2 helper +0x2d1a0c once ({0x12006010: 0}); judged after 3 s
(hud_ds_ok / hud_ds_fail, no retry after a fail until HDMI / Info changes); at most 10 per ON, 3 s apart; undo =
helper +0x2d196c ({0x12006010: 1}) only after ours. It does not send "@M00B" 0x36f or run Sony's step +0x2d26bc.
Offline safety checks: CmnViewModelIfWrapper::requestModelExecute (+0x2db36c) → CmnMRUtil (+0x39bf14) →
viewManagerIf::requestModelExecute → AbstractUtilityManager::createRequestModelExecuteEvent + EventManager::push (queued,
no work inside our call); the CmnMRUtil Bkup_Write branch is only for "model/STILL_REC" groups 0x28/0x29; after the
push it only acts on the rec models. libObj's ModelDisplay code (+0x538970..+0x540a90) calls no backup write stub
(Bkup_Write 121 / Backup_write 164 callers elsewhere in libObj). Both lineout / screen values are type 1 in camera run 2
(Sony's getLineOutType reads type 1, e[4]). 123 emulator tests on all three builds (8 Keep Screen); normal build
`1077b651…` and probe build `edcf5bde…` unchanged.

**Keep Screen camera run (hud_keepscreen, 2026-12-24): the request moves Sony's info, it does not power the camera
screen.** hud_ds_fp 0000071f, hud_ds_st 04000101 (lineout 4, screen 0, Info 1, b63 1), one send at 185.5 s; group 0x0c
id 0x1200600b went 1 → 0 at 186.1 s (it went 0 → 1 at the HDMI plug with Info On, and back to 1 at the unplug);
hud_ds_fail at 188.8 s (group 0x20 screen value stayed 0). Owner: the monitor lost Sony's info (clean picture), camera
screen stayed black. So {0x12006010: 0 / 1} routes the OSD away from / to the line out; the camera screen's power comes
from elsewhere. Next candidate: viewUnified2 +0x2d26bc (run by enter / exit before the request when lineout == 4;
reads +0x2d1810 / +0x2d1834 / +0x2d1858 / +0x2d1c64 / +0x2d187c, logs, then +0x2d13b4 with literal ids). Design fault
found: after hud_ds_fail Keep Screen did not undo by itself (only on option Off), so the monitor stayed clean until
the HDMI unplug; fix = undo after a fail. Details: `experimental/hud_keepscreen/README.md`.

**Offline dig after the Keep Screen run (2026-12-24): what powers the camera screen, and a better route.**
- enterConcurrentHdmiMode (+0x2d2b10) and exitConcurrentHdmiMode (+0x2d2a88) start the same way: state =
  (+0x2d125c lineout4, +0x2d190c Bkup 0x01070b63 == 1, +0x2d193c Bkup 0x01070a47 == 1) → +0x40e924 → value →
  +0x2d1444(this, value). +0x40e924 ignores lineout4: b63 == 0 or Info On → (1, 0, 0); Info Off → (0, 1, 1); the
  middle field (0 Info On / 1 Info Off) goes to +0x2d1444. Then enter: if !Info && b63: [+0x2d26bc if lineout4],
  {0x12006010: 0} unless arg, {"@M00B" 0x36f: 3}; exit: if b63: [+0x2d26bc if lineout4], {0x12006010: 1}, {0x36f: 7}.
- +0x2d1444 reads Bkup tables 0x01070cd7 / 0x01070cd6 (and 0x01070cdb / 0x010708bb / 0x01070cd3), for 1 forces fields,
  for 0 copies the user's table back, **Bkup_Write**s them, then requestModelExecute("model/DISPLAY", 0x40,
  {0x12006043: 1}). Off-limits (backup writes).
- +0x2d26bc: touch pad areas (CmnViewTPAreaEnableUtil), CmnPanelCommonPattern::getPanelDisplayPattern, reads Bkup
  0x01070795 / 0x010708b8 / 0x01070172 / 0x010708e0, one Bkup_Write; +0x2d2298 = "setDispDirAndPatLCDEVF" (LCD / EVF
  direction and pattern, eye sensor), 6 Bkup_Writes and 2 requests. Both off-limits (backup writes).
- "@M00B" = Sony's camera model (libObj alias table next to modelCamera.so / ModelCameraToInstance). 0x36f (face frame
  destination, klauckter patch 2: 3 → 7) is a camera-model param; its handler is not checked for backup writes yet.
- **The route that fits the evidence:** klauckter's 4K patch keeps Sony's concurrent mode (enter(false): camera screen
  + HDMI, as with Info Off) and only sends {0x12006010: 1} instead of 0, and the HDMI shows the info (4:3 area) while
  the camera screen stays on. The Keep Screen run showed {0x12006010} is the HDMI info layer. So for 1080p: **HDMI Info.
  Display Off** (Sony keeps the camera screen on) **+ Sony's own {0x12006010: 1}** (helper +0x2d196c, already
  fingerprinted in h16) = info on the monitor and the camera screen on, with no code patch and no backup write on our
  side. Face frame on the monitor would also need {0x36f: 7} (+0x2d1a5c): a later step, after checking modelCamera.
- Open: group 0x0c id 0x1200600b followed our {0} (1 → 0) but did not drop at Info Off in run 2 and rose at the HDMI
  unplug here, so it is a "taken" hint, not a trigger.

**Both Screens test built (h17, 2026-12-24).** `src/cinema_hud/cinema_hdinfo.inc.h`, `build_cinema_hud.py --hdinfo`,
test pack `experimental/hud_hdinfo` (MLV2.TAR `0b4b69f9…`, CinemaHUD.mod `c1702b9b…`). HDMI 4K Info+Face gets a third
value, Both Screens: with HDMI connected, Info Off, Bkup 0x01070b63 = 1, 4K Output Sel. 0, camera screen on and the
info layer (group 0x0c id 0x1200600b) off for 2 s, not recording → Sony's own helper +0x2d196c ({0x12006010: 1}), the
value klauckter's 4K patch sends in the same mode. Judged after 3 s; re-armed when Sony resets the layer after a menu
(at most 40 per HDMI connection, 3 s apart); undone with +0x2d1a0c. No code patch, no backup write. 131 emulator
tests pass on all four builds; normal / probe / Keep Screen builds unchanged. Not camera-tested.

**Both Screens camera run (hud_hdinfo, 2026-12-24, log 20261224_200835) and h17b.** Camera screen + Sony's info on
the monitor: works (send 1 at +5 s after plug-in, `hud_ds_ok`). The info sits in a 4:3 box over the full 16:9 picture
(owner): Sony appears to mirror the camera screen's info layout; the 16:9 monitor layout belongs to Sony's HDMI-only
mode, whose layout switches (+0x2d1444, +0x2d26bc, +0x2d2298) write backup, so not usable as they are. DISP: Sony
resets the layer ~1.5 s after each press (`hud_si_t` change at 116.2 s, `hud_ds_ly 0` at 117.9 s); h17's next request
(120.3 s) was undone by further presses before a 500 ms poll saw it on, was judged `hud_ds_fail`, and h17 stopped for
good, so the info never came back. h17b (`cinema_hdinfo.inc.h`, pack `experimental/hud_hdinfo_b`, CinemaHUD.mod
`a3ec8e83…`): re-sends whenever the layer reads off for 1 s and Sony's screen (Sony Info's tracked live-view items,
which changed exactly at DISP presses and menus in the run, plus menu flag, recording, HDMI / Info / screen state) is
still for 2 s; a request whose window saw a screen change is `hud_ds_skip`; real fails pause 30 s and stop after 3;
resets with no screen change pause after 3 and stop after 3 pauses; 200 requests per connection. Not camera-tested.

**h17b camera run (hud_hdinfo_b, 2026-12-24, log 20261224_203036) and h17c / h18.** h17b works: after every DISP press
and menu the info came back (6 sends, all `hud_ds_ok`, no fail / skip / flap / stop). Delays: Sony resets the layer
~1.1-1.5 s after DISP and ~1.3-2.7 s after REC start (128.5 s for REC at 127.2 s; 154.2 s for REC at 151.5 s); h17b then
waited for its 500 ms poll, 2 s of quiet, 1 s of settle and the 3 s gap, so the info came back 4-5 s after DISP and
not at all while recording (it never sent with `rec` set). Owner photos at step 10 (Exposure Info On + Sony Info Hide):
**our own Cinema HUD UI is mirrored to the monitor** in the same 4:3 box, with our black top band and strip over the
16:9 picture. h17c (pack `experimental/hud_hdinfo_c`, CinemaHUD.mod `cd269820…`): poll 150 ms, settle 300 ms, quiet
500 ms, gap 1 s, judge after 1.5 s, sends while recording too (the same request Sony sends at HDMI unplug; klauckter's
camera-tested 4K patch has Sony's enter send it at REC start). The HUD step runs only inside a render, so while Both
Screens waits (layer off, or a request not yet seen on) the render hook asks for a repaint 150 ms after the last step
(reason bit 5, `RH->ds`). h18 (normal build too, `e5fc9077…`): with Sony Info: Hide, Exposure Info is see-through: no
black strip or band, every glyph on its 1 px black edge (`EXF*_ERECT` in expo_font.h, greedy cover of the glyph grown
by 1 px), lines / battery / REC dot in two passes (edges first), the audio meter on one dark backing; with Show the black
stays (Sony's icons sit there). 16:9 + top bar + meter: 839 rectangles (Show 376; h14 on camera ~555). Not
camera-tested.

**h17c / h18 camera run (hud_hdinfo_c, 2026-12-24, log 20261224_210226; loaded MLV2 9aa61586).** 13 requests, 10
`hud_ds_ok`, 1 `hud_ds_skip`, 2 `hud_ds_fail` (no stop, no flap). Sony's reset → our request: 0.32 s (DISP), 0.58 s
(DISP), 0.48 s and 0.34 s (Sony's reset 1.2 s / 1.6 s after REC start), 0.91 s and 1.02 s (REC stop, includes the 0.5 s
quiet), 1.19 s (menu close), 2.12 s (after the camera-screen value read 2 for 0.5 s, likely the eye sensor / EVF);
the layer read on 0.15-0.2 s after each request (h17b: ~3.5 s from Sony's reset to our request). **While recording the
info came back and stayed** for both recordings (48.2-60.7 s and 109.8-114.6 s): Sony reset it once after REC start,
never again until REC stop. The 2 fails: requests at 39.38 s and 43.88 s, during quick DISP presses (Sony Info's hide
count rose at each press), never read on; the next press brought it back (46.85 s). Their DISP presses did not change
`trk_n` (the tracked count can be equal on two screens), so the signature missed them and the requests were judged
fail, not skip; `hud_si_t` / `hud_si_n` are logged at most every 2 s, so the exact press times are not in the log.
Draw cost with see-through + meter (`hud_exp_cost`): 829-945 rectangles, slowest draw 9-16 ms per log window (h14
~555 rectangles, 5-10 ms). Step 11 set Exposure Info Off (cfg 10220200), not Sony Info Show, so Show was not checked.
Owner's view of the monitor (asked: bars gone, text readable, no doubled or smeared digits when the dials turn):
**"Looks good"** (2026-12-24 21:40). h17c + h18 are owner-verified on the camera in 1080p with HDMI Info. Display Off.

**h17d + Digital Level ("Levels") FW 4.04 audit (2026-12-24, pack `experimental/hud_hdinfo_d`, CinemaHUD `35d0aa7c…`, MLV2 `2d8d8f05…`).**
Three fixes implemented in `src/cinema_hud/` (`hud_ds_api` expanded from 5 to 8 relocated words for `--hdinfo`, `build_dscreen` kept at 5, normal `build` byte-identical `e5fc9077…`):
1. **Quick-DISP equal-`trk_n` skips (Fix 1):** added `#if HUD_HDINFO uint32_t ds_chg;` in `struct si_state` (`si_drop` + `hud_setmode` add path) and hashed `(si->hides + si->shows + si->ds_chg)` in non-overlapping bits of `ds_sig()`, so rapid DISP presses that leave `si->trk_n` unchanged classify as `hud_ds_skip` instead of `hud_ds_fail`.
2. **Face Box on HDMI monitor in 1080p Both Screens (Fix 2):** fingerprinted 76-byte helpers `viewUnified2 +0x2d1a5c` (`@M00B` `0x78` `{0x36f: 7}`) and `+0x2d19bc` (`{0x36f: 3}`) (`hud_ds_fp 0000077f`), sent alongside `{0x12006010: 1}` and restored on undo.
3. **Zero-dropout Both Screens (Fix 3):** safely patches 18 bytes at `viewUnified2 +0x2d2b80..+0x2d2b91` inside `enterConcurrentHdmiMode` (`bl #0x2d1a0c` → `bl #0x2d196c`, `bl #0x2d19bc` → `bl #0x2d1a5c`), mutually exclusive with `h12` (`CFG_HDMI == 1`), fail-closed on non-stock/foreign bytes with full readback, rollback, `R-X` restore, and clean transitions `1 ↔ 2` and `hud_life(OFF)`. Keeps `ds_step` resend loop as fallback (e.g. `+0x2d2a62`).
4. **Digital Level Gauge ("Levels") audit:** disassembled `PAS_WaterLeveling` (`viewUnified2.so` `+0x559f68` / `+0x559408`), `ACT_AudioLevelMeter`, `@M00B` (`0x36f`), `av-cam.bin`, and all 47 `getLineOutType()` callers in `viewUnified2.so`. Levels renders via standard `GEN_Icon` children inside `libObj.so`'s single OpenGL ES OSD canvas (not a separate hardware plane); no LCD-only Levels hide path exists in `viewUnified2.so`/`libObj.so`. On `h17c`, Levels vanished on HDMI when DISP reset `{0x12006010: 0}`, addressed by Fixes 1 + 3. 139 Unicorn tests pass on all four builds (`build`, `build_hdinfo`, `build_dprobe`, `build_dscreen`), plus all launcher checks (`44 + 10 + 8`). Not camera-tested yet.

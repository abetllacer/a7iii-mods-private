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

## Open questions

1. Is the info overlay missing at 2160p HDMI output only (display hardware / OSD plane), and does it work with
   HDMI Resolution 1080p while recording 4K internally? (stock baseline test)
2. Which of the three layers blocks face detection when HDMI is connected in 4K, and does the face engine still get
   its input picture in that mode (the LCD goes dark with 4K + HDMI)?
3. No unknown hardware register writes: if the 2160p overlay is a display-hardware limit, the route is 1080p HDMI
   output with the overlay while the card records 4K.

.syntax unified
.thumb
.section .text

/* viewUnified2.so (ILCE-7M3 4.04, ref base 0x1436c000) API table, relocated by RLC1 at load time.
 *   [0] +0x2eddb3 Thumb  WrapperSettingUtil::isMovieRecording(ViewBaseProduct*)
 *                        (r2 = 0x16, r3 = 3; tail-call to isInhOn +0x2edccd, which ignores r0/r1) */
.balign 4
.global hud_vu_api
.hidden hud_vu_api
hud_vu_api:
    .word 0x14659db3
    /* Exposure Info getters (viewUnified2.so 4.04 offsets + ref base 0x1436c000, Thumb), cinema_expo.inc.h */
    .word 0x1465203d   /* [1] +0x2e603d CmnViewModelWrpCameraShutter::getShutterSpeed() */
    .word 0x1465208d   /* [2] +0x2e608d CmnViewModelWrpCameraShutter::getShutterSpeedDenom() */
    .word 0x1464827d   /* [3] +0x2dc27d ISO setting (no symbol) */
    .word 0x14648429   /* [4] +0x2dc429 CmnViewIsoUtil::getISOtoInt(int) */
    .word 0x147c2211   /* [5] +0x456211 aperture triple (no symbol) */
    .word 0x14638f9d   /* [6] +0x2ccf9d CmnViewModelWrpCameraExposureBias::getExposureBias() */
    .word 0x14639075   /* [7] +0x2cd075 CmnViewModelWrpCameraExposureBias::getExposureBiasStep() */
    /* Exposure Info model reader (test c): Sony's own settings query, the call its widgets make, cinema_expo.inc.h */
    .word 0x1464739b   /* [8]  +0x2db39b CmnViewModelIfWrapper::getModelInfo(name, group, ParamList*, NULL) */
    .word 0x1474a0d1   /* [9]  +0x3de0d1 CmnModelAndTreeId::getInstance() */
    .word 0x1474a2c9   /* [10] +0x3de2c9 CmnModelAndTreeId::getCurrentMovieModelId() */
    .word 0x1474a329   /* [11] +0x3de329 CmnModelAndTreeId::getCurrentStillRecModelId() */
    .word 0x149abc55   /* [12] +0x63fc55 "@M00B" (data) */
    .word 0x149ada1d   /* [13] +0x641a1d "@M007" (data) */
    .word 0x149beb94   /* [14] +0x652b94 "model/POWER" (data) */
    .word 0x149abcaa   /* [15] +0x63fcaa "model/CAMERA" (data) */
    /* Exposure Info battery (test f): the request element Sony's battery icon (ACT_IconBattery, +0x5037d4) builds */
    .word 0x144cd7f5   /* [16] +0x1617f5 parameter clone: new(0x14) + [17] from (*src)+0x10 (no symbol) */
    .word 0x144cd7cd   /* [17] +0x1617cd integer parameter ctor (fingerprint only, never called directly) */
    /* h14 audio meter (cinema_audio.inc.h): the names Sony's meter widget queries, and its Bkup_Read PLT stub */
    .word 0x14aafa5e   /* [18] +0x743a5e "model/AUDIO_LEVEL_METER" (data) */
    .word 0x14a9219c   /* [19] +0x72619c "model/MIC" (data) */
    .word 0x144c5c54   /* [20] +0x159c54 PLT stub of BackupManager::Bkup_Read(int, void *) (ARM, no Thumb bit) */
    .word 0x149ac29b   /* [21] +0x64029b "@M00A" (data, slot media existence) */

/* libObj.so (ILCE-7M3 4.04, ref base 0x062c0000) GPU / GraphicsEngine API table, relocated by RLC1.
 *   [0] +0x5e1079 Thumb  ux::gfxeng::GraphicsEngine::sys_getInstance()
 *   [1] +0x5e1427 Thumb  ux::gfxeng::GraphicsEngine::postRender()  (16-byte firmware fingerprint only)
 *   [2] +0x60dfb1 Thumb  ux_get_canvas()
 *   [3] +0x611fb5 Thumb  ux_set_scissor(int16_t x, int16_t y, uint16_t w, uint16_t h)
 *   [4] +0x6120e9 Thumb  ux_begin_scene(const void *clear_color_or_null)
 *   [5] +0x61211f Thumb  ux_end_scene()
 *   [6] +0x812345 Thumb  GraphicsContext3DOGL::fillRect(canvas, const CColor *, const Rect16 *)
 *   [7] +0x5e1321 Thumb  GraphicsEngine full-redraw request (no symbol; called by updateResource)
 *   [8] +0x614ca9 Thumb  "full redraws pending" reader (no symbol; fingerprint only, never called)
 *   [9] +0x863aab Thumb  ParamList::ParamList(unsigned)          (Exposure Info model reader)
 *  [10] +0x862e4d Thumb  ParamList::~ParamList()
 *  [11] +0x863895 Thumb  ParamList::get(unsigned long id, unsigned long type) const
 *  [12] +0x863c03 Thumb  ParamList::add(unsigned long id, ParamBase *)  (battery request list, test f) */
.balign 4
.global hud_obj_api
.hidden hud_obj_api
hud_obj_api:
    .word 0x068a1079
    .word 0x068a1427
    .word 0x068cdfb1
    .word 0x068d1fb5
    .word 0x068d20e9
    .word 0x068d211f
    .word 0x06ad2345
    .word 0x068a1321
    .word 0x068d4ca9
    .word 0x06b23aab
    .word 0x06b22e4d
    .word 0x06b23895
    .word 0x06b23c03

/* Sony Info: Hide (test h, cinema_sonyinfo.inc.h), relocated by RLC1.
 *   [0] vu2 +0x2f37f5 Thumb  CmnForUseMultipleViewStatus::getMovieModeStatus()   (28-byte fingerprint)
 *   [1] vu2 +0x2f35a9 Thumb  CmnForUseMultipleViewStatus::getCurrentViewPbBase() (68-byte fingerprint)
 *   [2] obj +0x5e2809 Thumb  ux::wgtsys::Widget::getParent() const               (8-byte fingerprint, log only)
 *   [3] obj +0x5fb828 data   its tree-node helpers (62-byte fingerprint only, never called directly)
 * h4, the tree walk (cinema_sonyinfo.inc.h si_walk):
 *   [4] obj +0x5e283f Thumb  ux::wgtsys::Widget::getPrevSibling() const  (80-byte fingerprint over [4]..[6])
 *   [5] obj +0x5e2849 Thumb  ux::wgtsys::Widget::getNextSibling() const
 *   [6] obj +0x5e2879 Thumb  ux::wgtsys::Widget::getFirstChild() const
 *   [7] obj +0x5fb866 data   sibling node -> owner helpers   (44-byte fingerprint only)
 *   [8] obj +0x826e76 data   first child / next sibling node (56)
 *   [9] obj +0x826f4e data   parent / previous sibling node  (28)
 *   [10] obj +0x82efb2 data  link reads                      (50)
 *   [11] obj +0x82f3c0 data  list head -> node                (14) */
.balign 4
.global hud_si_api
.hidden hud_si_api
hud_si_api:
    .word 0x1465f7f5
    .word 0x1465f5a9
    .word 0x068a2809
    .word 0x068bb828
    .word 0x068a283f
    .word 0x068a2849
    .word 0x068a2879
    .word 0x068bb866
    .word 0x06ae6e76
    .word 0x06ae6f4e
    .word 0x06aeefb2   /* [10] WidgetNode / LayoutMaster child/sibling helper (16B + tail FP) */
    .word 0x06aef3c0   /* [11] node helper callee (FP) */
    .word 0x068a2525   /* [12] +0x5e2524|1 ux::wgtsys::Widget::setFilterColor (h13c AF yellow) */
    .word 0x068b6bf5   /* [13] +0x5f6bf4|1 ux::gfxeng::RenderAttr::setFilterColor (16B FP) */

/* ux::wgtsys::Widget::setMode(WidgetMode) (libObj 4.04 +0x5e255c): the loader replaces its first 12 bytes with a jump
 * to hud_setmode_entry (build_cinema_hud.py HOOKS). These are those 12 bytes, then back to +0x5e2568 (cmp r3, r1). */
.balign 4
.global hud_setmode_orig
.hidden hud_setmode_orig
.thumb_func
hud_setmode_orig:
    push {r4, r5, r7, lr}
    uxtb r1, r1
    ldrb.w r3, [r0, #0x21]
    add r7, sp, #0
    mov r4, r0
    ldr.w pc, [pc, #0]
    .word 0x068a2569

/* Hook entry: r1 = hud_setmode(widget, mode), every other register as Sony passed it, then Sony's own setMode. */
.balign 4
.global hud_setmode_entry
.hidden hud_setmode_entry
.thumb_func
hud_setmode_entry:
    push {r0, r1, r2, r3, r4, lr}
    bl hud_setmode
    str r0, [sp, #4]
    pop {r0, r1, r2, r3, r4, lr}
    b hud_setmode_orig

/* ux::wgtsys::Widget::~Widget() D2 (libObj 4.04 +0x5e25f8, every widget's destructor ends there): the loader replaces
 * its first 12 bytes with a jump to hud_wdtor_entry. hud_wdtor(widget) drops the widget from the Sony Info list, then
 * these 12 bytes run as Sony wrote them, with the two PC-relative loads done here:
 *   push {r3,r4,r7,lr}; mov r4,r0; ldr r3,[pc,#0x24] (= 0x00c88852, +0x5e2624); add r7,sp,#0;
 *   ldr r2,[pc,#0x24] (= 0x6a64, +0x5e2628); add r3,pc (r3 = 0x00c88852 + 0x068a2606 = 0x0752ae58: libObj's
 *   GOT, DT_PLTGOT +0x126ae58)
 * then back to +0x5e2604 (ldr r3,[r3,r2]). */
.balign 4
.global hud_wdtor_entry
.hidden hud_wdtor_entry
.thumb_func
hud_wdtor_entry:
    push {r0, r1, r2, r3, r4, lr}
    bl hud_wdtor
    pop {r0, r1, r2, r3, r4, lr}
    push {r3, r4, r7, lr}
    mov r4, r0
    ldr r3, .Lwd_got
    add r7, sp, #0
    movw r2, #0x6a64
    ldr.w pc, .Lwd_back
    .balign 4
.Lwd_got:
    .word 0x0752ae58
.Lwd_back:
    .word 0x068a2605

/* h8: GraphicsEngine render (libObj 4.04 +0x5e8490), entered on every UI frame tick on Sony's UI thread; at +0x5e84a6
 * it reads Sony's "full redraws pending" count, and only if that or its dirty ring says something changed does it
 * draw, present and call our postRender callback. The loader replaces its first 12 bytes with a jump to
 * hud_render_entry: hud_render_hook() may set that count to 1 (cinema_expo.inc.h, struct rh_state), then these 12
 * bytes run as Sony wrote them, the call made here with its absolute address:
 *   push {r4,r5,r7,lr}; mov r4,r0; sub sp,#8; add r7,sp,#0; bl +0x60de5c (render table +0x0c, if set)
 * then back to +0x5e849c (bl +0x6121b8). r0-r3 reach +0x60de5c as Sony passed them; ip is free there. */
.balign 4
.global hud_render_entry
.hidden hud_render_entry
.thumb_func
hud_render_entry:
    push {r0, r1, r2, r3, r4, lr}
    bl hud_render_hook
    pop {r0, r1, r2, r3, r4, lr}
    push {r4, r5, r7, lr}
    mov r4, r0
    sub sp, #8
    add r7, sp, #0
    ldr.w ip, .Lrn_fn
    blx ip
    ldr.w pc, .Lrn_back
    .balign 4
.Lrn_fn:
    .word 0x068cde5d
.Lrn_back:
    .word 0x068a849d

/* The 48 live-view item classes Sony Info: Hide acts on: vtable address points in viewUnified2.so 4.04 (each one's
 * +0x18 is Widget::setMode, +0x48 Widget::reset, +0x10c LayoutableWidgetBase::getDefWidgetMode). Order = class index
 * in the log. [0]..[13] since test h; [14]..[47] (test h3) are the status items of master_camera.uxc (the shooting
 * screens' layouts): WB, focus mode / area, metering, creative style / PP, DRO, card remaining, record format, frame
 * rate, audio, STBY label, face / AF / AE lock, APS-C, MR, LV setting, network, sensor, ND, the exposure gauges and the
 * small guides. Left out on purpose: warnings (temperature, card, shake, SteadyShot), focus frames and tracking, MF /
 * zoom bars, histogram, grid / markers / centre guide, the container (ManageShootingInfo), photo-only items.
 * Placed after the hook entries, not with the API tables above: the packer relocates words only in data runs of
 * at most 256 bytes between code, and the API tables plus this list would make one run of 332. */
.balign 4
.global hud_si_vt
.hidden hud_si_vt
hud_si_vt:
    .word 0x14c335d8   /* [0 ] +0x8c75d8 ACT_IconShutterSpeed */
    .word 0x14c27120   /* [1 ] +0x8bb120 ACT_IconIris */
    .word 0x14c23bf0   /* [2 ] +0x8b7bf0 ACT_IconExposureCompensation */
    .word 0x14c33970   /* [3 ] +0x8c7970 ACT_ISOSensitivity */
    .word 0x14c1efa0   /* [4 ] +0x8b2fa0 ACT_IconJogDialGuide */
    .word 0x14c1aa70   /* [5 ] +0x8aea70 ACT_IconTriDialGuide */
    .word 0x14c31d18   /* [6 ] +0x8c5d18 ACT_IconRecControl (STBY / REC) */
    .word 0x14c2d2a8   /* [7 ] +0x8c12a8 ACT_LabelMovieRecTime */
    .word 0x14c33410   /* [8 ] +0x8c7410 ACT_LabelMovieRecTimeWithTCUB */
    .word 0x14c26bd0   /* [9 ] +0x8babd0 ACT_IconExpModeMovie */
    .word 0x14c25308   /* [10] +0x8b9308 ACT_IconBattery_Rec */
    .word 0x14c32420   /* [11] +0x8c6420 ACT_IconBatteryLevel_C */
    .word 0x14c32978   /* [12] +0x8c6978 ACT_IconMediaMovieRec */
    .word 0x14c37238   /* [13] +0x8cb238 ACT_AudioLevelMeter */
    .word 0x14c25f70   /* [14] +0x8b9f70 ACT_IconWbMode */
    .word 0x14c1cc18   /* [15] +0x8b0c18 ACT_IconFocus */
    .word 0x14c289f0   /* [16] +0x8bc9f0 ACT_IconAfArea */
    .word 0x14c33248   /* [17] +0x8c7248 ACT_IconMeteringMode */
    .word 0x14c337a8   /* [18] +0x8c77a8 ACT_IconColorMode */
    .word 0x14c2e7e8   /* [19] +0x8c27e8 ACT_IconDrange */
    .word 0x14c20a48   /* [20] +0x8b4a48 ACT_LabelMovieRemain */
    .word 0x14c30600   /* [21] +0x8c4600 ACT_IconMovieRecQuality */
    .word 0x14c1a358   /* [22] +0x8ae358 ACT_IconFrameRate */
    .word 0x14c1edd8   /* [23] +0x8b2dd8 ACT_IconMovieAudio */
    .word 0x14c34408   /* [24] +0x8c8408 ACT_LabelMovieStanby */
    .word 0x14c198b0   /* [25] +0x8ad8b0 ACT_LabelMovieStanbyWithTCUB */
    .word 0x14c2e298   /* [26] +0x8c2298 ACT_IconFaceDetection */
    .word 0x14c2e450   /* [27] +0x8c2450 ACT_IconAFlock */
    .word 0x14c2b480   /* [28] +0x8bf480 ACT_IconAfLight_C */
    .word 0x14c19e08   /* [29] +0x8ade08 ACT_IconAELock */
    .word 0x14c28d88   /* [30] +0x8bcd88 ACT_IconAPSCSize */
    .word 0x14c2a648   /* [31] +0x8be648 ACT_IconMR */
    .word 0x14c1e328   /* [32] +0x8b2328 ACT_IconLiveViewDisplaySetting */
    .word 0x14c2bd50   /* [33] +0x8bfd50 ACT_IconWlanOrWifiStatus */
    .word 0x14c31ed0   /* [34] +0x8c5ed0 ACT_IconDropSensorOff */
    .word 0x14c35b28   /* [35] +0x8c9b28 ACT_IconDualRecWritingAnime */
    .word 0x14c216b0   /* [36] +0x8b56b0 ACT_IconNdFilterAct */
    .word 0x14c1e6b8   /* [37] +0x8b26b8 ACT_ExposureCompensation_Classic */
    .word 0x14c2f450   /* [38] +0x8c3450 ACT_ExposureCompensation_Evf */
    .word 0x14c31268   /* [39] +0x8c5268 ACT_EV_Guage */
    .word 0x14c299e8   /* [40] +0x8bd9e8 ACT_EV_Guage_Classical */
    .word 0x14c30d18   /* [41] +0x8c4d18 ACT_GainValue */
    .word 0x14c22bf0   /* [42] +0x8b6bf0 ACT_IconExpMode */
    .word 0x14c21a30   /* [43] +0x8b5a30 ACT_FocusRange */
    .word 0x14c30ee8   /* [44] +0x8c4ee8 ACT_IconControlRingGuide */
    .word 0x14c1afc0   /* [45] +0x8aefc0 ACT_IconDialLock */
    .word 0x14c2cd58   /* [46] +0x8c0d58 ACT_IconGpsLevel */
    .word 0x14c1c6c8   /* [47] +0x8b06c8 ACT_EcoMode */

.balign 4
.global hud_trampoline_end
.hidden hud_trampoline_end
.thumb_func
hud_trampoline_end:
    bx lr
    .balign 4

/* h13c: AF focus-frame leaf widget vtables (viewUnified2 4.04). Separated by bx lr stubs so every RLC1 data run
 * stays well under the 256-byte limit. Never includes ACT_IconAfArea (+0x8bc9f0, status-bar AF badge) or parent
 * container PAS_AfWindowFlex_C (+0x8d8600, whose GEN_FlexItemMove child is PAS_AfWindow_C: tinting both would double-
 * multiply worldFilterColor and clear the B=1 overdrive sentinel on Flexible Spot). */
.balign 4
.global hud_ffc_vt
.hidden hud_ffc_vt
hud_ffc_vt:
    .word 0x14c48020   /* [0] +0x8dc020 PAS_AfWindow_C (includes Flex children spawned at 0x5abd58) */
    .word 0x14c45fa8   /* [1] +0x8d9fa8 PAS_AssistFrame_C */
    .word 0x14c41a20   /* [2] +0x8d5a20 PAS_AfWindowSquare_C */
    .word 0x14c3db70   /* [3] +0x8d1b70 PAS_AfWindowSemiWide_C */
    .word 0x14c44980   /* [4] +0x8d8980 PAS_ZoneArea_C */
    .word 0x14c471c0   /* [5] +0x8db1c0 PAS_FocusWindow */
    .word 0x14c274b8   /* [6] +0x8bb4b8 ACT_IconPinpointAF */
    .word 0x14c48ed0   /* [7] +0x8dced0 PAS_IconMario */
    .word 0x14c45c10   /* [8] +0x8d9c10 PAS_IconRosario */

.balign 4
.thumb_func
hud_ffc_vt_end:
    bx lr
    .balign 4

/* Sony Info test h5: 22 more classes, [48]..[69], left on the LCD after test h4 (its walk census) or the same kind of
 * status item (network, location, copyright, S&Q, gamma assist, card writing). Same slots as the 48 (+0x18 setMode,
 * +0x48 reset, +0x10c getDefWidgetMode). A second list, after code, so neither data run passes 256 bytes. */
.balign 4
.global hud_si_vt2
.hidden hud_si_vt2
hud_si_vt2:
    .word 0x14c2b648   /* [48] +0x8bf648 ACT_PictureProfile */
    .word 0x14c26850   /* [49] +0x8ba850 ACT_IconArtFilter */
    .word 0x14c345d8   /* [50] +0x8c85d8 ACT_IconRemoteControl */
    .word 0x14c1f4f8   /* [51] +0x8b34f8 ACT_IconMediaMovieDualRec */
    .word 0x14c284b0   /* [52] +0x8bc4b0 ACT_LabelMovieRemainRelayRec */
    .word 0x14c292e0   /* [53] +0x8bd2e0 ACT_IconAfPoint */
    .word 0x14c2a0f8   /* [54] +0x8be0f8 ACT_IconSmileShutter */
    .word 0x14c23698   /* [55] +0x8b7698 ACT_IconMovieFileFormat */
    .word 0x14c26140   /* [56] +0x8ba140 ACT_IconCautionSteady */
    .word 0x14c2d470   /* [57] +0x8c1470 ACT_IconBluetooth */
    .word 0x14c2d0e0   /* [58] +0x8c10e0 ACT_IconNFCShooting */
    .word 0x14c29660   /* [59] +0x8bd660 ACT_Airplane */
    .word 0x14c22dc0   /* [60] +0x8b6dc0 ACT_IconLocationInfoDisp */
    .word 0x14c2ed38   /* [61] +0x8c2d38 ACT_IconCopyrightInformation */
    .word 0x14c1c178   /* [62] +0x8b0178 ACT_TransferStatusOfCameraShooting */
    .word 0x14c1fc00   /* [63] +0x8b3c00 ACT_CtrlWithSmartphone */
    .word 0x14c27f50   /* [64] +0x8bbf50 ACT_IconSLogDispAssist */
    .word 0x14c1e4f0   /* [65] +0x8b24f0 ACT_IconSteadyShotBody */
    .word 0x14c35eb8   /* [66] +0x8c9eb8 ACT_HfrRecFramerate */
    .word 0x14c31b50   /* [67] +0x8c5b50 ACT_HfrRecTiming */
    .word 0x14c2b810   /* [68] +0x8bf810 ACT_IconRelayRecMediaWritingAnimation */
    .word 0x14c28bb8   /* [69] +0x8bcbb8 ACT_IconRemainMediaWritingAnimation */

/* hud_spawn_thread(entry, stack_top): clone(CLONE_VM|FS|FILES|SIGHAND|THREAD|SYSVSEM) as in Recipe Lab. */
.balign 4
.global hud_spawn_thread
.hidden hud_spawn_thread
.thumb_func
hud_spawn_thread:
    push {r4, r7, lr}
    mov r4, r0
    movw r0, #0x0f00
    movt r0, #0x0005
    movs r2, #0
    movs r3, #0
    movs r7, #120
    svc #0
    cmp r0, #0
    bne 1f
    blx r4
    movs r0, #0
    movs r7, #1
    svc #0
1:  pop {r4, r7, pc}
    .balign 4

/* h12 "HDMI 4K Info+Face" patch sites (cinema_hdmi.inc.h), relocated by RLC1 at load time (data, no Thumb bit):
 *   [0] viewUnified2 +0x2d2b3c  CmnViewDisplayDeviceControl::enterConcurrentHdmiMode(bool) body (76 bytes)
 *   [1] viewUnified2 +0x2d2b88  same function, face frame destination call (10 bytes checked, 2 change)
 *   [2] libObj       +0xb49444  exclusion-rule table, the 0x23da / 0xc0a1 compare (32 bytes checked, 2 change) */
.balign 4
.global hud_hdmi_api
.hidden hud_hdmi_api
hud_hdmi_api:
    .word 0x1463eb3c
    .word 0x1463eb88
    .word 0x06e09444

#if HUD_DPROBE
/* h15 display probe (TEST BUILD ONLY, build_cinema_hud.py --dprobe; cinema_dprobe.inc.h), relocated by RLC1:
 *   [0] libObj +0x102cf4  PLT stub of Backup_get_datasize(id)       (ARM code, 12-byte fingerprint)
 *   [1] libObj +0x1058f0  PLT stub of Backup_read(id, buf)          (ARM code, 12-byte fingerprint)
 *   [2] libObj +0x12ef15c data: ObjDisplay's 14 exclusion pair-count ids  (must equal DP_CNT)
 *   [3] libObj +0x12ef194 data: ObjDisplay's 14 exclusion record ids      (must equal DP_REC)
 *   [4] libObj +0xcbb75c  literals 0x2a0003, 0x2a0040 (GetResourceExclusion01's two enable flags)
 *   [5] libObj +0xcbba10  literals 0x2a0024, 0x2a0023 (the type bytes and the table size)
 *   [6] libObj +0xcbbbd4  literals 0x5f0007, 0x5f0023 (BKID_PNL_CTRL_000 / _01C: the camera screen's ids)
 *   [7] libObj +0xcbba52  mov.w r0, #0x600000 (BKID_EVF_CTRL_000)
 *   [8] libObj +0xcbbb04  literal 0x60001c (BKID_EVF_CTRL_01C)
 *   [9] libObj +0xcf0a64  literal 0x2a0006 (BKID_DISPLAY_POWER_SAVING_HDMI_LINEOUT_PANEL_ON)
 *   [10] viewUnified2 +0x6400df "model/DISPLAY" (data) */
.balign 4
.global hud_dp_api
.hidden hud_dp_api
hud_dp_api:
    .word 0x063c2cf4
    .word 0x063c58f0
    .word 0x075af15c
    .word 0x075af194
    .word 0x06f7b75c
    .word 0x06f7ba10
    .word 0x06f7bbd4
    .word 0x06f7ba52
    .word 0x06f7bb04
    .word 0x06fb0a64
    .word 0x149ac0df
#endif

#if HUD_DSCREEN
/* Both Screens / Keep Screen (cinema_hdinfo.inc.h / cinema_dscreen.inc.h), relocated by RLC1
 * (viewUnified2 4.04 offsets + ref base 0x1436c000):
 *   [0] +0x2d1a0c (Thumb) Sony's helper: requestModelExecute("model/DISPLAY", 0x13, {0x12006010: 0}) (80-byte fp)
 *   [1] +0x2d196c (Thumb) Sony's helper: requestModelExecute("model/DISPLAY", 0x13, {0x12006010: 1}) (80-byte fp)
 *   [2] +0x2d1968 literal 0x01070a47 (Sony's Info test +0x2d193c)
 *   [3] +0x2d1938 literal 0x01070b63 (Sony's test +0x2d190c)
 *   [4] +0x2d1280 literal 0x12006007 (Sony's line-out type id)
 *   plus HUD_HDINFO only:
 *   [5] +0x2d1a5c (Thumb) Sony's helper: requestModelExecute("model/DISPLAY", 0x13, {0x36f: 7}) (76-byte fp)
 *   [6] +0x2d19bc (Thumb) Sony's helper: requestModelExecute("model/DISPLAY", 0x13, {0x36f: 3}) (76-byte fp)
 *   [7] +0x2d2b80 enterConcurrentHdmiMode 18-byte site
 *   [8] +0x6400df "model/DISPLAY" (data, when !HUD_DPROBE) */
.balign 4
.global hud_ds_api
.hidden hud_ds_api
hud_ds_api:
    .word 0x1463da0d
    .word 0x1463d96d
    .word 0x1463d968
    .word 0x1463d938
    .word 0x1463d280
#if HUD_HDINFO
    .word 0x1463da5d
    .word 0x1463d9bd
    .word 0x1463eb80
#if !HUD_DPROBE
    .word 0x149ac0df
#endif
#endif
#endif

/* h13c vertex-colour overdrive hooks (libObj.so 4.04 +0x80aa40 DrawTexturedQuad, +0x80a758 DrawTexturedQuadUV).
 * Both take (batcher, ..., rgba_ptr, sp_arg0, sp_arg1). Non-sentinel calls take a 6-reg fast path into *_orig
 * (replaying exact 12-byte prologue with original registers & 8B-aligned sp). Sentinel {0xff, 0xee, 0x01, A}
 * forwards both stack arguments, lets Sony build the 4 vertices (advancing batcher+0x50 by 0x100 when ret!=0),
 * and rewrites those 4 vertices' RGB floats to (2.75f, 2.55f, 0.0f) so Sony's ~45% grey AF bitmaps clamp to
 * full neon yellow while black 1px outlines (0.0) remain crisp black. */
.balign 4
.global hud_quad_orig
.hidden hud_quad_orig
.thumb_func
hud_quad_orig:
    push.w {r4, r5, r6, r7, r8, sb, sl, fp, lr}
    vpush {d8, d9, d10}
    sub sp, #0x1c
    mov r8, r3
    ldr.w pc, .Lq_back
    .balign 4
.Lq_back:
    .word 0x06acaa4d

.balign 4
.global hud_quad_entry
.hidden hud_quad_entry
.thumb_func
hud_quad_entry:
    push {r0, r1, r2, r3, r4, lr}
    mov r0, r3
    bl ffc_ui_is_sentinel
    cmp r0, #0
    pop {r0, r1, r2, r3, r4, lr}
    bne 1f
    b hud_quad_orig
1:
    push {r4, r5, r6, lr}
    mov r4, r0
    sub sp, sp, #8
    ldr r5, [sp, #24]
    str r5, [sp, #0]
    ldr r5, [sp, #28]
    str r5, [sp, #4]
    bl hud_quad_orig
    add sp, sp, #8
    mov r5, r0
    cmp r5, #0
    beq 2f
    mov r0, r4
    bl ffc_ui_boost_quad
2:
    mov r0, r5
    pop {r4, r5, r6, pc}

.balign 4
.global hud_quaduv_orig
.hidden hud_quaduv_orig
.thumb_func
hud_quaduv_orig:
    push.w {r4, r5, r6, r7, r8, sb, sl, fp, lr}
    vpush {d8, d9, d10}
    sub sp, #0x1c
    mov sb, r3
    ldr.w pc, .Lquv_back
    .balign 4
.Lquv_back:
    .word 0x06aca765

.balign 4
.global hud_quaduv_entry
.hidden hud_quaduv_entry
.thumb_func
hud_quaduv_entry:
    push {r0, r1, r2, r3, r4, lr}
    mov r0, r3
    bl ffc_ui_is_sentinel
    cmp r0, #0
    pop {r0, r1, r2, r3, r4, lr}
    bne 1f
    b hud_quaduv_orig
1:
    push {r4, r5, r6, lr}
    mov r4, r0
    sub sp, sp, #8
    ldr r5, [sp, #24]
    str r5, [sp, #0]
    ldr r5, [sp, #28]
    str r5, [sp, #4]
    bl hud_quaduv_orig
    add sp, sp, #8
    mov r5, r0
    cmp r5, #0
    beq 2f
    mov r0, r4
    bl ffc_ui_boost_quad
2:
    mov r0, r5
    pop {r4, r5, r6, pc}

.section .note.GNU-stack,"",%progbits

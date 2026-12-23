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
 *   [3] obj +0x5fb828 data   its tree-node helpers (62-byte fingerprint only, never called directly) */
.balign 4
.global hud_si_api
.hidden hud_si_api
hud_si_api:
    .word 0x1465f7f5
    .word 0x1465f5a9
    .word 0x068a2809
    .word 0x068bb828

/* The 14 movie-rec item classes Sony Info: Hide acts on: vtable address points in viewUnified2.so 4.04 (each one's
 * +0x18 is Widget::setMode, +0x10c LayoutableWidgetBase::getDefWidgetMode). Order = class index in the log. */
.balign 4
.global hud_si_vt
.hidden hud_si_vt
hud_si_vt:
    .word 0x14c335d8   /* [0]  +0x8c75d8 ACT_IconShutterSpeed */
    .word 0x14c27120   /* [1]  +0x8bb120 ACT_IconIris */
    .word 0x14c23bf0   /* [2]  +0x8b7bf0 ACT_IconExposureCompensation */
    .word 0x14c33970   /* [3]  +0x8c7970 ACT_ISOSensitivity */
    .word 0x14c1efa0   /* [4]  +0x8b2fa0 ACT_IconJogDialGuide */
    .word 0x14c1aa70   /* [5]  +0x8aea70 ACT_IconTriDialGuide */
    .word 0x14c31d18   /* [6]  +0x8c5d18 ACT_IconRecControl (STBY / REC) */
    .word 0x14c2d2a8   /* [7]  +0x8c12a8 ACT_LabelMovieRecTime */
    .word 0x14c33410   /* [8]  +0x8c7410 ACT_LabelMovieRecTimeWithTCUB */
    .word 0x14c26bd0   /* [9]  +0x8babd0 ACT_IconExpModeMovie */
    .word 0x14c25308   /* [10] +0x8b9308 ACT_IconBattery_Rec */
    .word 0x14c32420   /* [11] +0x8c6420 ACT_IconBatteryLevel_C */
    .word 0x14c32978   /* [12] +0x8c6978 ACT_IconMediaMovieRec */
    .word 0x14c37238   /* [13] +0x8cb238 ACT_AudioLevelMeter */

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

.balign 4
.global hud_trampoline_end
.hidden hud_trampoline_end
.thumb_func
hud_trampoline_end:
    bx lr
    .balign 4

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

.section .note.GNU-stack,"",%progbits

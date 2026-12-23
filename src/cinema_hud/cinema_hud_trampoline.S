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

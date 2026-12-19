.syntax unified
.thumb
.section .text

/* viewUnified2.so (ILCE-7M3 4.04, ref base 0x1436c000) API table, relocated by RLC1 at load time.
 *   [0] +0x2eddb3 Thumb  WrapperSettingUtil::isMovieRecording(ViewBaseProduct*)
 *                        (r2 = 0x16, r3 = 3; tail-call to isInhOn +0x2edccd, which ignores r0/r1) */
.balign 4
.global lvp_vu_api
.hidden lvp_vu_api
lvp_vu_api:
    .word 0x14659db3

/* libObj.so (ILCE-7M3 4.04, ref base 0x062c0000) GPU / GraphicsEngine API table, relocated by RLC1.
 *   [0] +0x5e1079 Thumb  ux::gfxeng::GraphicsEngine::sys_getInstance()
 *   [1] +0x5e1427 Thumb  ux::gfxeng::GraphicsEngine::postRender()  (16-byte firmware fingerprint only)
 */
.balign 4
.global lvp_obj_api
.hidden lvp_obj_api
lvp_obj_api:
    .word 0x068a1079
    .word 0x068a1427

.balign 4
.global lvp_trampoline_end
.hidden lvp_trampoline_end
.thumb_func
lvp_trampoline_end:
    bx lr
    .balign 4

/* (no thread spawn: LV Probe runs only inside Sony's postRender callback) */
.balign 4

.section .note.GNU-stack,"",%progbits

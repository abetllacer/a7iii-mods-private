.syntax unified
.thumb
.section .text

/* libObj.so (ILCE-7M3 4.04, ref base 0x062c0000) & viewUnified2.so (ref base 0x1436c000) API table, relocated by RLC1.
 *   [0] +0x5e1079 Thumb  ux::gfxeng::GraphicsEngine::sys_getInstance()
 *   [1] +0x2eddb3 Thumb  WrapperSettingUtil::isMovieRecording()
 */
.balign 4
.global f120_api
.hidden f120_api
f120_api:
    .word 0x068a1079
    .word 0x14659db3

/* End the literal pool with Thumb code so the assembler emits a $d
 * mapping symbol for the two API pointers discovered by pack_mod_v2. */
.thumb_func
f120_api_end:
    bx lr
    .balign 4
.section .note.GNU-stack,"",%progbits

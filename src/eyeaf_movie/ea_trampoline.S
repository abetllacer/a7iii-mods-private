.syntax unified
.thumb
.section .text

/* viewUnified2.so (ILCE-7M3 4.04, ref base 0x1436c000) API table, relocated by RLC1 (same entry as Face Track 120p):
 *   [0] +0x2eddb3 Thumb  WrapperSettingUtil::isMovieRecording()
 */
.balign 4
.global ea_api
.hidden ea_api
ea_api:
    .word 0x14659db3

.thumb_func
ea_api_end:
    bx lr
    .balign 4
.section .note.GNU-stack,"",%progbits

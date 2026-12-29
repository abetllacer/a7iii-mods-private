.syntax unified
.thumb
.section .text
/* viewUnified2.so 4.04 (ref base 0x1436c000), relocated by RLC1:
 *   +0x2eddb3 Thumb WrapperSettingUtil::isMovieRecording */
.balign 4
.global ccnr_vu_api
.hidden ccnr_vu_api
ccnr_vu_api:
    .word 0x14659db3
.balign 4
.global ccnr_trampoline_end
.hidden ccnr_trampoline_end
.thumb_func
ccnr_trampoline_end:
    bx lr
    .balign 4
.section .note.GNU-stack,"",%progbits

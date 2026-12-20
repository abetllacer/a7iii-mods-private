.syntax unified
.thumb
.section .text
/* viewUnified2.so 4.04 (ref base 0x1436c000), relocated by RLC1 at load time:
 *   [0] +0x2eddb3 Thumb WrapperSettingUtil::isMovieRecording (same word as Pro 422 Advanced / Cinema HUD)
 *   [1] +0x2ef585 Thumb WrapperSettingUtil::isPlaybackOpen() (static; returns 1 when
 *       CmnForUseMultipleViewStatus::getCurrentViewPbBase() reports a playback view: a load of one global mask) */
.balign 4
.global og_vu_api
.hidden og_vu_api
og_vu_api:
    .word 0x14659db3
    .word 0x1465b585
/* a Thumb mark right after the word closes the data region, so the packer sees an 8-byte table, not the tables
 * that follow in .rodata (same layout as p4a_trampoline.S) */
.balign 4
.global og_trampoline_end
.hidden og_trampoline_end
.thumb_func
og_trampoline_end:
    bx lr
    .balign 4
.section .note.GNU-stack,"",%progbits

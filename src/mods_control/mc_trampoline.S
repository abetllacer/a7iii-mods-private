.syntax unified
.thumb
.section .text

/* libObj.so (ILCE-7M3 FW 4.04, ref base 0x062c0000) & libtestcmd.so (ref base 0x0567a000) API table, relocated by RLC1.
 *   [0] +0x5e1079 Thumb  ux::gfxeng::GraphicsEngine::sys_getInstance()
 *   [1] +0x5e1427 Thumb  ux::gfxeng::GraphicsEngine::postRender()         (16-byte FP)
 *   [2] +0x60dfb1 Thumb  ux_get_canvas()
 *   [3] +0x611fb5 Thumb  ux_set_scissor(int16_t x, int16_t y, uint16_t w, uint16_t h)
 *   [4] +0x6120e9 Thumb  ux_begin_scene(const void *clear_color_or_null)
 *   [5] +0x61211f Thumb  ux_end_scene()
 *   [6] +0x812345 Thumb  GraphicsContext3DOGL::fillRect(canvas, const CColor *, const Rect16 *)
 *   [7] +0x5e1321 Thumb  GraphicsEngine full-redraw request               (32-byte FP)
 *   [8] +0x614ca9 Thumb  "full redraws pending" reader                    (48-byte FP)
 *   [9]  0x0567c800      libtestcmd.so + 0x2800 (mlv2_slot -> ShimState *)
 */
.balign 4
.global mc_api
.hidden mc_api
mc_api:
    .word 0x068a1079
    .word 0x068a1427
    .word 0x068cdfb1
    .word 0x068d1fb5
    .word 0x068d20e9
    .word 0x068d211f
    .word 0x06ad2345
    .word 0x068a1321
    .word 0x068d4ca9
    .word 0x0567c800

/* Hook at libObj.so +0x863fb8 (ref VA 0x06b23fb8, EventManager::push + 0x30).
 * Zero overlap with RecipeLab (+0x863f88..+0x863f93), FilmSims3D (+0x863f9c..+0x863fa7),
 * and AboutCredits (+0x863fac..+0x863fb7).
 * Original 12 bytes at 0x06b23fb8:
 *   +0x30: b8 f1 01 0f   cmp.w r8, #1
 *   +0x34: 04 d1         bne   0x06b23fc8
 *   +0x36: 22 68         ldr   r2, [r4]
 *   +0x38: 29 46         mov   r1, r5
 *   +0x3a: e3 68         ldr   r3, [r4, #0xc]
 * Followed by:
 *   +0x3c: 90 68 98 47   ldr r0, [r2, #8]; blx r3
 *   +0x40: ...           0x06b23fc8
 */
.balign 4
.global mc_ev_hook_entry
.hidden mc_ev_hook_entry
.thumb_func
mc_ev_hook_entry:
    push.w {r4, r5, r6, r7, r8, lr}   /* 24 bytes: keeps 8-byte SP alignment */
    mov r0, r4
    mov r1, r5
    mov r2, r6
    bl mc_ev_push
    cmp r0, #0
    pop.w {r4, r5, r6, r7, r8, lr}    /* preserves APSR Z flag & leaves r0 intact */
    bne 2f
    cmp.w r8, #1
    bne 1f
    ldr r2, [r4]
    mov r1, r5
    ldr r3, [r4, #0xc]
    ldr.w pc, .Lev_cont
1:
    ldr.w pc, .Lev_skip
2:
    cmp r0, #1
    bne 3f
    ldr.w pc, .Lev_swallow
3:
    ldr.w pc, .Lev_swallow_quiet
    .balign 4
.Lev_cont:
    .word 0x06b23fc5                  /* libObj.so +0x863fc4 | 1 (RLC1 relocated) */
.Lev_skip:
    .word 0x06b23fc9                  /* libObj.so +0x863fc8 | 1 (RLC1 relocated) */
.Lev_swallow:
    .word 0x06b24007                  /* libObj.so +0x864006 | 1 (unlock mutex, notify UI & return 0) */
.Lev_swallow_quiet:
    .word 0x06b24027                  /* libObj.so +0x864026 | 1 (unlock mutex & return 0) */

/* Hook at libObj.so +0x805842 (ref VA 0x06ac5842, WidgetSystem::render).
 * Original 10 bytes at 0x06ac5842 (2-mod-4):
 *   b0 b5   push {r4, r5, r7, lr}
 *   82 b0   sub sp, #8
 *   00 af   add r7, sp, #0
 *   04 46   mov r4, r0
 *   39 46   mov r1, r7
 * When ModsControl is opaquely covering the full screen, skip drawing Sony's ~50 hidden
 * widgets and jump to 0x06ac5886 (with r5 = 0) to clear WidgetSystem's dirty bit cleanly.
 */
.balign 4
.global mc_ws_hook_entry
.hidden mc_ws_hook_entry
.thumb_func
mc_ws_hook_entry:
    push {r0, r1, r2, r3, r4, lr}     /* 24 bytes: keeps 8-byte SP alignment */
    bl mc_ws_should_skip
    cmp r0, #0
    pop {r0, r1, r2, r3, r4, lr}      /* preserves APSR Z flag */
    push {r4, r5, r7, lr}
    sub sp, #8
    add r7, sp, #0
    mov r4, r0
    bne 1f
    mov r1, r7
    ldr.w pc, .Lws_cont
1:
    movs r5, #0
    ldr.w pc, .Lws_skip
    .balign 4
.Lws_cont:
    .word 0x06ac584d                  /* libObj.so +0x80584c | 1 (RLC1 relocated) */
.Lws_skip:
    .word 0x06ac5887                  /* libObj.so +0x805886 | 1 (RLC1 relocated) */
.thumb

.syntax unified
.thumb
.section .text

/* libObj.so (ILCE-7M3 FW 4.04, ref base 0x062c0000) GPU / GraphicsEngine API table, relocated by RLC1.
 *   [0] +0x5e1079 Thumb  ux::gfxeng::GraphicsEngine::sys_getInstance()
 *   [1] +0x5e1427 Thumb  ux::gfxeng::GraphicsEngine::postRender()         (16-byte FP only)
 *   [2] +0x60dfb1 Thumb  ux_get_canvas()
 *   [3] +0x611fb5 Thumb  ux_set_scissor(int16_t x, int16_t y, uint16_t w, uint16_t h)
 *   [4] +0x6120e9 Thumb  ux_begin_scene(const void *clear_color_or_null)
 *   [5] +0x61211f Thumb  ux_end_scene()
 *   [6] +0x812345 Thumb  GraphicsContext3DOGL::fillRect(canvas, const CColor *, const Rect16 *)
 *   [7] +0x5e1321 Thumb  GraphicsEngine full-redraw request               (32-byte FP)
 *   [8] +0x614ca9 Thumb  "full redraws pending" reader                    (48-byte FP only)
 */
.balign 4
.global about_obj_api
.hidden about_obj_api
about_obj_api:
    .word 0x068a1079
    .word 0x068a1427
    .word 0x068cdfb1
    .word 0x068d1fb5
    .word 0x068d20e9
    .word 0x068d211f
    .word 0x06ad2345
    .word 0x068a1321
    .word 0x068d4ca9

/* Hook at libObj.so +0x863fac (ref VA 0x06b23fac, EventManager::push + 0x24).
 * Zero overlap with RecipeLab (+0x863f88..+0x863f93) and FilmSims3D (+0x863f9c..+0x863fa7).
 * Register state on entry: r4 = mgr, r5 = ev, r6 = notify, r8 = event category (1 or 3), mutex held.
 */
.balign 4
.global about_ev_hook_entry
.hidden about_ev_hook_entry
.thumb_func
about_ev_hook_entry:
    push.w {r4, r5, r6, r7, r8, lr}   /* 24 bytes: keeps 8-byte SP alignment */
    mov r0, r4
    mov r1, r5
    mov r2, r6
    bl about_ev_push
    cmp r0, #0
    pop.w {r4, r5, r6, r7, r8, lr}    /* preserves APSR Z flag */
    bne 1f
    /* Replay exact 12 replaced bytes at 0x06b23fac with original r4, r5, r6, r8, lr, sp */
    ldr r2, [r4]
    ldr r3, [r4, #8]
    mov r1, r5
    ldr.w r0, [r2, r8, lsl #2]
    blx r3
    ldr.w pc, .Lev_resume
1:
    ldr.w pc, .Lev_swallow
    .balign 4
.Lev_resume:
    .word 0x06b23fb9                  /* libObj.so +0x863fb8 | 1 (RLC1 relocated) */
.Lev_swallow:
    .word 0x06b24027                  /* libObj.so +0x864026 | 1 (unlock mutex & return 0) */
.thumb

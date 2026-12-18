.syntax unified
.thumb
.section .text

/* Arrivederci Cinema — ILCE-7M3 (FW 4.04) libObj.so EventManager::push+0x14 hook.
 * libObj.so ref base 0x062c0000; EventManager::push+0x14 = ref VA 0x06b23f9c.
 *
 * Upstream attribution: SMOD v2 trampoline pattern from AlphaPrism-dev/prism-research
 * (ivica00, MIT License) and ZVE10-Plugin A7 III port (GPL-3.0).
 *
 * Displaced 12 bytes at libObj.so +0x863f9c (verified against FW 4.04 libObj.so):
 *   01 28 80 46 01 d0 03 28 36 d1 20 46
 */
.balign 4
.global ac_hook_entry
.hidden ac_hook_entry
.thumb_func
ac_hook_entry:
    push {r0, lr}
    mov r0, r5
    bl ac_event_filter
    mov r3, r0
    pop.w {r0, lr}
    cbnz r3, 2f
    cmp r0, #1
    mov r8, r0
    beq 1f
    cmp r0, #3
    beq 1f
    ldr.w pc, ac_resume_exit
1:  mov r0, r4
    ldr.w pc, ac_resume_body
2:  movs r0, #0
    add.w r7, r7, #8
    mov sp, r7
    pop.w {r4, r5, r6, r7, r8, pc}

.balign 4
.global ac_resume_body
.hidden ac_resume_body
ac_resume_body:
    .word 0x06b23fa9
.global ac_resume_exit
.hidden ac_resume_exit
ac_resume_exit:
    .word 0x06b24015

/* libObj.so (ILCE-7M3 FW 4.04, ref base 0x062c0000) GPU / GraphicsEngine API table, relocated by RLC1:
 *   [0] +0x5e1079 Thumb  ux::gfxeng::GraphicsEngine::sys_getInstance()
 *   [1] +0x5e1427 Thumb  ux::gfxeng::GraphicsEngine::postRender() (16-byte firmware fingerprint)
 *   [2] +0x60dfb1 Thumb  ux_get_canvas()
 *   [3] +0x611fb5 Thumb  ux_set_scissor(int16_t x, int16_t y, uint16_t w, uint16_t h)
 *   [4] +0x6120e9 Thumb  ux_begin_scene(const void *clear_color_or_null)
 *   [5] +0x61211f Thumb  ux_end_scene()
 *   [6] +0x812345 Thumb  GraphicsContext3DOGL::fillRect(canvas, const CColor *, const Rect16 *) */
.balign 4
.global ac_obj_api
.hidden ac_obj_api
ac_obj_api:
    .word 0x068a1079
    .word 0x068a1427
    .word 0x068cdfb1
    .word 0x068d1fb5
    .word 0x068d20e9
    .word 0x068d211f
    .word 0x06ad2345

.balign 4
.global ac_trampoline_end
.hidden ac_trampoline_end
.thumb_func
ac_trampoline_end:
    bx lr
    .balign 4

.section .note.GNU-stack,"",%progbits

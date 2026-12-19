.syntax unified
.thumb
.section .text

/* libObj.so (ILCE-7M3 4.04, ref base 0x062c0000) GraphicsEngine API table, relocated by RLC1 at load time.
 *   [0] +0x5e1079 Thumb  ux::gfxeng::GraphicsEngine::sys_getInstance()
 *   [1] +0x5e1427 Thumb  ux::gfxeng::GraphicsEngine::postRender()  (16-byte firmware fingerprint only)
 * Same table as LV Probe / Cinema HUD: False Color's watcher runs in the shared PRH1 postRender hub (slot 5). */
.balign 4
.global fc_obj_api
.hidden fc_obj_api
fc_obj_api:
    .word 0x068a1079
    .word 0x068a1427

.section .note.GNU-stack,"",%progbits

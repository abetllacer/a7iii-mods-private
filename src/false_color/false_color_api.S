.syntax unified
.thumb
.section .text

/* libObj.so (ILCE-7M3 4.04, ref base 0x062c0000) GraphicsEngine API table, relocated by RLC1 at load time.
 *   [0] +0x5e1079 Thumb  ux::gfxeng::GraphicsEngine::sys_getInstance()
 *   [1] +0x5e1427 Thumb  ux::gfxeng::GraphicsEngine::postRender()  (16-byte firmware fingerprint only)
 *   [2] +0x60dfb1 Thumb  ux_get_canvas()                                  } on-screen legend (v2.6), the calls
 *   [3] +0x611fb5 Thumb  ux_set_scissor(int16 x, int16 y, uint16 w, uint16 h)  } Cinema HUD draws its steady
 *   [4] +0x6120e9 Thumb  ux_begin_scene(const void *clear_or_null)         } red frame with (camera-verified
 *   [5] +0x61211f Thumb  ux_end_scene()                                    } 2026-12-17); each has a 16-byte
 *   [6] +0x812345 Thumb  GraphicsContext3DOGL::fillRect(canvas, const CColor *, const Rect16 *)  fingerprint
 *   [7] +0x5e1321 Thumb  GraphicsEngine full-redraw request (no symbol; called by updateResource), 32-byte fingerprint
 * Same table as LV Probe / Cinema HUD: False Color's watcher runs in the shared PRH1 postRender hub (slot 5). */
.balign 4
.global fc_obj_api
.hidden fc_obj_api
fc_obj_api:
    .word 0x068a1079
    .word 0x068a1427
    .word 0x068cdfb1
    .word 0x068d1fb5
    .word 0x068d20e9
    .word 0x068d211f
    .word 0x06ad2345
    .word 0x068a1321

.section .note.GNU-stack,"",%progbits

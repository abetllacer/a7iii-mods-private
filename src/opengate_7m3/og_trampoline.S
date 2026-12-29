.syntax unified
.thumb
.section .text
/* viewUnified2.so 4.04 (ref base 0x1436c000), relocated by RLC1 at load time:
 *   [0] +0x2eddb3 Thumb WrapperSettingUtil::isMovieRecording (same word as Pro 422 Advanced / Cinema HUD)
 *   [1] +0x2ef585 Thumb WrapperSettingUtil::isPlaybackOpen() (static; returns 1 when
 *       CmnForUseMultipleViewStatus::getCurrentViewPbBase() reports a playback view: a load of one global mask)
 */
.balign 4
.global og_vu_api
.hidden og_vu_api
og_vu_api:
    .word 0x14659db3
    .word 0x1465b585
/* a7 (2026-12-22) power-on repair tick, libObj.so 4.04 (ref base 0x062C0000), the same words as Cinema HUD /
 * False Color: [0] +0x5e1079 GraphicsEngine::sys_getInstance(), [1] +0x5e1427 GraphicsEngine::postRender()
 * (16-byte fingerprint only; never called). */
.global og_obj_api
.hidden og_obj_api
og_obj_api:
    .word 0x068a1079
    .word 0x068a1427
/* a7mods change 5 (2026-12-20) / a6 (2026-12-22): two Open Gate hooks (libObj layout dispatcher, libmpr tkhd,
 * below). Reference-layout addresses (tools/native_camera/mlv2/reference_layout_ilce7m3.txt: libObj 0x062C0000,
 * libmpr 0x075EF000); Mod Loader v2 relocates every .word (RLC1) and the hook targets to the live bases. Originals
 * checked in libObj 1117453a... / libmpr 16b0260a... (build_opengate_7m3.py re-checks them on each build); no
 * load-time relocation lands in a hook window.
 * a6: the libObj OsalSndMsg word (og_vu_api[2]) and the two layout-message hooks are gone; the libObj layout
 * dispatcher hook stays as a pass-through (refreshes the tag hook's 4K 24p flag, no rewrite). */
/* libmpr.so 4.04 (ref base 0x075EF000), relocated by RLC1:
 *   [0] +0x7F9875 Thumb stream_seek(stream, write_flag, off64, whence)
 *   [1] +0x7F988B Thumb stream_write_chunk(stream, write_flag, buf, 0, len64, out_sz, accum_sz)
 */
.balign 4
.global og_mpr_api
.hidden og_mpr_api
og_mpr_api:
    .word 0x07de8875
    .word 0x07de888b
/* a Thumb mark right after the word closes the data region, so the packer sees the table, not the tables
 * that follow in .rodata (same layout as p4a_trampoline.S) */
.balign 4
.global og_trampoline_end
.hidden og_trampoline_end
.thumb_func
og_trampoline_end:
    bx lr
    .balign 4

.balign 4
/* Hook 3: libObj OBJRENDERER live layout dispatcher entry, +0x2A2DA4 (reference 0x06562DA4); r3 = target column.
 * a6: kept as a pass-through only (no rewrite): og_ds_col_c refreshes the cached "4K 24p" flag of the tag hook at
 * every live-view layout, as a5's layout hooks did (camera-run a4 / a5). Original 14 bytes (unique; the first 12 occur 5 times): 2de9f047 push.w {r4-r10,lr}; 84b0 sub sp,#0x10;
 * 04af add r7,sp,#0x10; 0546 mov r5,r0; 8846 mov r8,r1; 3c6a ldr r4,[r7,#0x20]. None PC-relative.
 * Resume at +0x2A2DB2 (mov sl, r2), which still needs r2 and r3. */
.global og_ds_col_hook
.hidden og_ds_col_hook
.thumb_func
og_ds_col_hook:
    push {r0, r1, r2, r3, ip, lr}      @ 24 bytes, keeps 8-byte alignment
    mov r0, r2
    mov r1, r3
    bl og_ds_col_c
    pop {r0, r1, r2, r3, ip, lr}
    push.w {r4, r5, r6, r7, r8, r9, r10, lr}
    sub sp, #0x10
    add r7, sp, #0x10
    mov r5, r0
    mov r8, r1
    ldr r4, [r7, #0x20]
    ldr.w ip, 4f
    bx ip
.balign 4
4:  .word 0x06562db3  /* resume at libObj+0x2A2DB2 (Thumb) */

/* ---- 3:2 file tag: libmpr.so tkhd payload serializer, +0x817914 (reference 0x07E06914), one caller +0x817c38.
 * Same function as the a6400 OpenGate v3 tkhd hook (AlphaPrism-dev/prism-research mods/opengate_v3): desc = the
 * first stack argument, width / height (16.16) at desc+0x5C / desc+0x60 (4.04: copied from desc+8 to r7 and
 * written from r7+0x54 / r7+0x58 to the box at +0x24 / +0x28). The hook jumps straight to og_tkhd_c (AAPCS: 4
 * register + 3 stack arguments, as the caller set them up). Original 12 bytes, all PC-independent:
 * 2de9f04f push.w {r4-r11,lr}; b7b0 sub sp,#0xdc; 04af add r7,sp,#0x10; 4ff00008 mov.w r8,#0. */
.balign 4
.global og_tkhd_orig
.hidden og_tkhd_orig
.thumb_func
og_tkhd_orig:
    push.w {r4, r5, r6, r7, r8, r9, r10, r11, lr}
    sub sp, #0xdc
    add r7, sp, #0x10
    mov.w r8, #0
    ldr.w pc, 5f
.balign 4
5:  .word 0x07e06921  /* resume at libmpr+0x817920 (Thumb) */

/* ---- 3:2 pasp (PixelAspectRatioBox): libmpr.so VisualSampleEntry (avc1) serializer, +0x80D270
 * (reference 0x07DFC270). Callers: +0x80D866 (size/build), +0x80D59E (write). Original 12 bytes, unique,
 * zero relocations, zero PC-relative instructions:
 *   2de9f04f push.w {r4-r11,lr}; abb0 sub sp,#0xac; 06af add r7,sp,#0x18; 9046 mov r8,r2; 0023 movs r3,#0. */
.balign 4
.global og_avc1_orig
.hidden og_avc1_orig
.thumb_func
og_avc1_orig:
    push.w {r4, r5, r6, r7, r8, r9, r10, r11, lr}
    sub sp, #0xac
    add r7, sp, #0x18
    mov r8, r2
    movs r3, #0
    ldr.w pc, 6f
.balign 4
6:  .word 0x07dfc27d  /* resume at libmpr+0x80D27C (Thumb) */
/* Thumb mark: closes the last literal so the packer sees a 4-byte pool, not the .rodata that follows */
.global og_hooks_end
.hidden og_hooks_end
.thumb_func
og_hooks_end:
    bx lr
    .balign 4
.section .note.GNU-stack,"",%progbits

.syntax unified
.thumb
.section .text
/* viewUnified2.so 4.04 (ref base 0x1436c000), relocated by RLC1 at load time:
 *   [0] +0x2eddb3 Thumb WrapperSettingUtil::isMovieRecording (same word as Pro 422 Advanced / Cinema HUD)
 *   [1] +0x2ef585 Thumb WrapperSettingUtil::isPlaybackOpen() (static; returns 1 when
 *       CmnForUseMultipleViewStatus::getCurrentViewPbBase() reports a playback view: a load of one global mask)
 * (og_vu_api[2] follows below: libObj OsalSndMsg) */
.balign 4
.global og_vu_api
.hidden og_vu_api
og_vu_api:
    .word 0x14659db3
    .word 0x1465b585
/* a7mods change 5 (2026-12-20): Open Gate hooks. Reference-layout addresses
 * (tools/native_camera/mlv2/reference_layout_ilce7m3.txt: libBizFw 0x05596000, libObj 0x062C0000,
 * libmpr 0x075EF000); Mod Loader v2 relocates every .word below (RLC1) and the hook targets to the live bases.
 * Every original was checked in the 4.04 libraries (build_opengate_7m3.py re-checks them on each build):
 * libBizFw 5ae5eaf8..., libObj 1117453a..., libmpr 16b0260a...; no load-time relocation lands in any hook window.
 *
 * [2] libObj +0x101F3C PLT ObjAvbbcCmn::OsalSndMsg (ARM state, bit 0 clear): the desqueeze libObj send */
    .word 0x063c1f3c
/* a Thumb mark right after the word closes the data region, so the packer sees an 8-byte table, not the tables
 * that follow in .rodata (same layout as p4a_trampoline.S) */
.balign 4
.global og_trampoline_end
.hidden og_trampoline_end
.thumb_func
og_trampoline_end:
    bx lr
    .balign 4

/* ---- LV Desqueeze (upstream AlexAzarcoya97/prism-mods baf5237 mods/liveview_desqueeze_7m3, MIT; adapted: the C
 * side gates on Open Gate R726 being applied, see og_ds_dispatch in opengate_7m3.c) ---- */

/* Hook 1: libBizFw VdfCh::setYUVLayout entry, +0x39464 (reference 0x055CF464), r0 = this, r1 = prm.
 * Original 14 bytes: b0b5 push {r4,r5,r7,lr}; 92b0 sub sp,#0x48; 04af add r7,sp,#0x10; 0546 mov r5,r0;
 * 0c46 mov r4,r1; f3f7f0ea blx 0x2ca50 (PLT getPrintLevel, ARM). The 12-byte jump ends inside the blx, so the hook
 * covers 14 bytes and the replay resumes at +0x39472. */
.global og_ds_biz_hook
.hidden og_ds_biz_hook
.thumb_func
og_ds_biz_hook:
    push {r4, lr}
    bl og_ds_biz_c
    pop {r4, pc}

.global og_ds_biz_orig
.hidden og_ds_biz_orig
.thumb_func
og_ds_biz_orig:
    push {r4, r5, r7, lr}
    sub sp, #0x48
    add r7, sp, #0x10
    mov r5, r0
    mov r4, r1
    ldr.w ip, 1f
    blx ip
    ldr.w ip, 2f
    bx ip
.balign 4
1:  .word 0x055c2a50  /* libBizFw+0x2ca50 PLT getPrintLevel (ARM state) */
2:  .word 0x055cf473  /* resume at libBizFw+0x39472 (Thumb) */

/* Hook 2: libObj OBJRENDERER::ExecCommandSetYuvLayout send site, +0x2540FA (reference 0x065140FA).
 * Original 14 bytes: 3046 mov r0,r6; 6649 ldr r1,[pc,#0x198] (0x0059000e); 07f11402 add.w r2,r7,#0x14;
 * 2823 movs r3,#0x28; adf61aef blx 0x101f3c (PLT OsalSndMsg). og_ds_obj_c(this, msg) sends and returns the
 * OsalSndMsg result in r0; resume at +0x254108, which reads only r5. */
.global og_ds_obj_hook
.hidden og_ds_obj_hook
.thumb_func
og_ds_obj_hook:
    mov r0, r6
    add.w r1, r7, #0x14
    bl og_ds_obj_c
    ldr.w ip, 3f
    bx ip
.balign 4
3:  .word 0x06514109  /* resume at libObj+0x254108 (Thumb) */

/* Hook 3: libObj OBJRENDERER live layout dispatcher entry, +0x2A2DA4 (reference 0x06562DA4); r3 = target column.
 * Original 14 bytes (unique; the first 12 occur 5 times): 2de9f047 push.w {r4-r10,lr}; 84b0 sub sp,#0x10;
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
/* Thumb mark: closes the last literal so the packer sees a 4-byte pool, not the .rodata that follows */
.global og_hooks_end
.hidden og_hooks_end
.thumb_func
og_hooks_end:
    bx lr
    .balign 4
.section .note.GNU-stack,"",%progbits

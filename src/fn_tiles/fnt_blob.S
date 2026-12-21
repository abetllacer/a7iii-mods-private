/* fnt_blob.S — entries of the permanent-page stubs (see fnt_blob.c). Each passes the page base (pc & ~0xfff) in r3,
 * the one argument register Sony's calls leave free (root initSettingNode and the 4 manager methods take <= 3). */
.syntax unified
.thumb
.section .text.fnt_entry,"ax",%progbits

.macro FNT_ENTRY name, target
.balign 4
.global \name
.thumb_func
\name:
    mov r3, pc
    bfc r3, #0, #12
    b.w \target
.endm

FNT_ENTRY fnt_e_root_init, fnt_c_root_init
FNT_ENTRY fnt_e_get,       fnt_c_get
FNT_ENTRY fnt_e_gray,      fnt_c_gray
FNT_ENTRY fnt_e_vgray,     fnt_c_vgray
FNT_ENTRY fnt_e_set,       fnt_c_set

.section .note.GNU-stack,"",%progbits

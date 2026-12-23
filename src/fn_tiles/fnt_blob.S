/* fnt_blob.S — entries of the permanent-page stubs (see fnt_blob.c). Each passes the page base (pc & ~0xfff) in r3,
 * the one argument register Sony's calls leave free (root initSettingNode and the 5 manager methods take <= 3). */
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

/* +0x58 press stub: the caller's r4 (ViewFnMenu object at Fn action 0x11) and lr go to fnt_c_press as its 5th and 6th
 * arguments (the stack words pushed here). */
.balign 4
.global fnt_e_press
.thumb_func
fnt_e_press:
    push {r4, lr}
    mov r3, pc
    bfc r3, #0, #12
    bl fnt_c_press
    pop {r4, pc}

.section .note.GNU-stack,"",%progbits

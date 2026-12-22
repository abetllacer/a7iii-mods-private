/* fnt_api.S — FnTiles firmware addresses (ILCE-7M3 FW 4.04 reference layout), relocated by RLC1 at load time,
 * and the GEN_Label::setText trampoline. Every function is checked against fnt_fw.h before use. */
.syntax unified
.thumb
.section .text

.balign 4
.global fnt_api
.hidden fnt_api
fnt_api:
    .word 0x068a1079   /* [0]  libObj +0x5e1079 GraphicsEngine::sys_getInstance (Thumb)                      */
    .word 0x1465ac15   /* [1]  vu2 +0x2eec15 WrapperSettingUtil::isMovieMode (Thumb)                          */
    .word 0x063c5a04   /* [2]  libObj +0x105a04 dlopen PLT entry (ARM)                                        */
    .word 0x063c4ae4   /* [3]  libObj +0x104ae4 dlsym PLT entry (ARM)                                         */
    .word 0x063cd26b   /* [4]  libObj +0x10d26b GEN_Label::setTextDirect(const char *) (Thumb)                */
    .word 0x06ad59ff   /* [5]  libObj +0x8159ff icon index lookup (Thumb; Mods Tab Look may hook it)          */
    .word 0x06ad59e9   /* [6]  libObj +0x8159e9 icon table base (Thumb)                                       */
    .word 0x15712ec0   /* [7]  CC +0x918ec0 _ZTV18CmnViewSettingNode                                          */
    .word 0x1547c869   /* [8]  CC +0x682869 CmnViewSettingNode::initSettingNode (Thumb)                       */
    .word 0x157e6ca8   /* [9]  CC +0x9ecca8 properties object of cmnViewSettingNodeRootDriveMode (.bss)       */
    .word 0x15863d98   /* [10] CC +0xa69d98 properties object of cmnViewSettingNodeRootFlashMode (.bss)       */
    .word 0x1586c440   /* [11] CC +0xa72440 cmnViewSettingNodeRootDriveMode (.bss)                            */
    .word 0x1586dcf4   /* [12] CC +0xa73cf4 cmnViewSettingNodeRootFlashMode (.bss)                            */
    .word 0x14dcdc18   /* [13] vu2 +0xa61c18 CmnViewProcessDataMgr singleton object                           */
    .word 0x14beb718   /* [14] vu2 +0x87f718 _ZTV21CmnViewProcessDataMgr (0x70 bytes)                         */
    .word 0x144cd950   /* [15] vu2 +0x161950 manager singleton getter (fingerprint only)                      */
    .word 0x063cdcc4   /* [16] libObj +0x10dcc4 GEN_Label::setText(unsigned) (hooked, address for the log)    */
    .word 0x06ad5a7c   /* [17] libObj +0x815a7c icon record by index (hooked, address for the log)           */
    .word 0x1574c538   /* [18] CC +0x952538 _ZTV27CmnViewSettingNodeDriveMode (Drive Mode item's class)        */
    .word 0x1572ad28   /* [19] CC +0x930d28 _ZTV27CmnViewSettingNodeFlashMode (Flash Mode item's class)        */
    .word 0x157d2f50   /* [20] CC +0x9d8f50 properties object of cmnViewSettingNodeRootWirelessFlash (.bss)   */
    .word 0x1586cfa8   /* [21] CC +0xa72fa8 cmnViewSettingNodeRootWirelessFlash (.bss; class = [7])           */

/* Original first 12 bytes of GEN_Label::setText(unsigned) (libObj +0x10dcc4), then back to +0x10dcd0. The flags of
 * "cmp r3, r1" reach the "beq" at +0x10dcd4: add r7,sp,#0 and ldr.w pc keep them. */
.balign 4
.global fnt_settext_orig
.hidden fnt_settext_orig
.thumb_func
fnt_settext_orig:
    ldr.w r3, [r0, #0x2dc]
    push.w {r4, r5, r6, r7, r8, lr}
    cmp r3, r1
    add r7, sp, #0
    ldr.w pc, [pc, #0]
    .word 0x063cdcd1

/* Hook entry for GEN_Label::setText(label, resid): our text IDs go to setTextDirect, everything else to Sony. */
.balign 4
.global fnt_settext_entry
.hidden fnt_settext_entry
.thumb_func
fnt_settext_entry:
    push {r0, r1, r2, r3, r4, lr}
    bl fnt_settext
    cmp r0, #0
    pop {r0, r1, r2, r3, r4, lr}
    beq fnt_settext_orig
    bx lr

.section .note.GNU-stack,"",%progbits

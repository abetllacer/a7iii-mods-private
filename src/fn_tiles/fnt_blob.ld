/* Flat stub blob at FNT_BLOB_OFF of the permanent page. Only .text may exist (checked by build_fn_tiles.py). */
SECTIONS
{
    . = 0x40;
    .text : { *(.text.fnt_entry) *(.text .text.*) }
    /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment) *(.note*) *(.ARM.attributes) }
}
